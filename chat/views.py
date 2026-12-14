import json
import queue

from django.contrib.auth import get_user_model, login, logout
from django.contrib.auth.decorators import login_required
from django.http import HttpResponse, JsonResponse, StreamingHttpResponse
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.csrf import ensure_csrf_cookie
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from . import events
from .forms import LoginForm, RegisterForm
from .i18n import BILINGUAL, get_language, translate
from .models import Room
from .services import (
    ServiceError,
    build_rooms_payload,
    create_direct_room,
    create_group_room,
    create_message,
    serialize_message,
)


def _safe_next(request, candidate: str, fallback_name: str = "chat:index") -> str:
    if candidate and url_has_allowed_host_and_scheme(
        candidate,
        allowed_hosts={request.get_host()},
        require_https=request.is_secure(),
    ):
        return candidate
    return reverse(fallback_name)


def _json_payload(request):
    """Return a JSON object or None when the request body is malformed."""
    if not request.body:
        return {}
    try:
        payload = json.loads(request.body.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        return None
    return payload if isinstance(payload, dict) else None


def _auth_error(lang: str):
    return JsonResponse({"error": translate(lang, "auth_required")}, status=401)


def login_view(request):
    """Страница входа.

    GET отображает форму, POST проверяет данные и открывает сессию.
    """
    if request.user.is_authenticated:
        return redirect("chat:index")

    lang = get_language(request)
    next_url = _safe_next(
        request,
        request.POST.get("next") or request.GET.get("next") or "",
    )

    if request.method == "POST":
        form = LoginForm(request, data=request.POST, lang=lang)
        if form.is_valid():
            login(request, form.get_user())
            return redirect(next_url)
    else:
        form = LoginForm(request, lang=lang)

    return render(
        request,
        "chat/login.html",
        {"form": form, "next": next_url, "page": "login"},
    )


def register_view(request):
    """Страница регистрации.

    GET показывает форму, POST создаёт пользователя и сразу выполняет вход.
    """
    if request.user.is_authenticated:
        return redirect("chat:index")

    lang = get_language(request)
    next_url = _safe_next(
        request,
        request.POST.get("next") or request.GET.get("next") or "",
    )

    if request.method == "POST":
        form = RegisterForm(request.POST, lang=lang)
        if form.is_valid():
            user = form.save()
            login(request, user)
            return redirect(next_url)
    else:
        form = RegisterForm(lang=lang)

    return render(
        request,
        "chat/register.html",
        {"form": form, "next": next_url, "page": "register"},
    )


@require_POST
def logout_view(request):
    """Завершает сессию пользователя и перенаправляет на страницу входа."""
    if request.user.is_authenticated:
        events.leave_user(request.user.pk)
    logout(request)
    return redirect("chat:login")


@login_required
@ensure_csrf_cookie
def index(request):
    """Главная страница чата.

    Доступна только авторизованным пользователям. Передаёт в шаблон
    начальные данные для JavaScript: список чатов, пользователей,
    онлайн-статусы и переводы интерфейса.
    """
    lang = get_language(request)
    User = get_user_model()
    online_ids = events.online_ids()
    users = list(
        User.objects.filter(is_active=True)
        .exclude(pk=request.user.pk)
        .order_by("username")
        .values("id", "username")
    )

    js_config = {
        "lang": lang,
        "t": BILINGUAL,
        "currentUser": {
            "id": request.user.pk,
            "username": request.user.username,
        },
        "rooms": build_rooms_payload(request.user),
        "users": users,
        "onlineIds": online_ids,
        "loginUrl": reverse("chat:login"),
    }

    return render(
        request,
        "chat/index.html",
        {"page": "chat", "js_config": js_config},
    )


@require_GET
def events_stream(request):
    """Поток Server-Sent Events для одной вкладки браузера.

    Подписывает клиента на события пользователя и отправляет присутствие,
    новые сообщения, комнаты, индикатор набора и статус соединения.
    """
    if not request.user.is_authenticated:
        return HttpResponse(status=401)

    tab_id = request.GET.get("tab", "")[:64]
    subscriber = events.subscribe(request.user.id, tab_id)
    user_id = request.user.id

    def stream():
        try:
            yield "retry: 3000\n\n"
            while True:
                try:
                    event = subscriber.queue.get(timeout=15)
                except queue.Empty:
                    # The write fails when the browser has closed the stream, so
                    # this heartbeat also detects disconnected tabs.
                    yield ": keep-alive\n\n"
                    continue
                if event is None:
                    break
                yield (
                    "data: "
                    + json.dumps(event, ensure_ascii=False, separators=(",", ":"))
                    + "\n\n"
                )
        finally:
            events.unsubscribe(user_id, subscriber.id)

    response = StreamingHttpResponse(stream(), content_type="text/event-stream")
    response["Cache-Control"] = "no-cache, no-transform"
    response["X-Accel-Buffering"] = "no"
    return response


@require_GET
def rooms_api(request):
    """JSON-список публичных комнат и личных чатов текущего пользователя."""
    lang = get_language(request)
    if not request.user.is_authenticated:
        return _auth_error(lang)
    return JsonResponse({"rooms": build_rooms_payload(request.user)})


@require_GET
def users_api(request):
    """JSON-список других активных пользователей для выбора собеседника."""
    lang = get_language(request)
    if not request.user.is_authenticated:
        return _auth_error(lang)
    users = list(
        get_user_model()
        .objects.filter(is_active=True)
        .exclude(pk=request.user.pk)
        .order_by("username")
        .values("id", "username")
    )
    return JsonResponse({"users": users})


@require_POST
def create_room_api(request):
    """Создаёт публичную комнату и рассылает событие room.created."""
    lang = get_language(request)
    if not request.user.is_authenticated:
        return _auth_error(lang)

    payload = _json_payload(request)
    if payload is None:
        return JsonResponse(
            {"error": translate(lang, "invalid_payload")}, status=400
        )

    try:
        room, recipient_ids = create_group_room(
            request.user.id, payload.get("name"), lang
        )
    except ServiceError as exc:
        return JsonResponse({"error": str(exc)}, status=400)

    events.broadcast(
        recipient_ids, {"type": "room.created", "room": room}
    )
    return JsonResponse({"room": room}, status=201)


@require_POST
def create_direct_api(request, user_id: int):
    """Возвращает существующий или создаёт новый личный чат с пользователем."""
    lang = get_language(request)
    if not request.user.is_authenticated:
        return _auth_error(lang)

    try:
        result = create_direct_room(request.user.id, user_id, lang)
    except ServiceError as exc:
        return JsonResponse({"error": str(exc)}, status=400)

    if result["created"]:
        events.broadcast(
            [request.user.id],
            {"type": "room.created", "room": result["actor_room"]},
        )
        events.broadcast(
            [result["peer_id"]],
            {"type": "room.created", "room": result["peer_room"]},
        )

    return JsonResponse(
        {"room": result["actor_room"], "created": result["created"]},
        status=201 if result["created"] else 200,
    )


@require_http_methods(["GET", "POST"])
def messages_api(request, room_id: int):
    """История сообщений (GET) и отправка нового сообщения (POST)."""
    lang = get_language(request)
    if not request.user.is_authenticated:
        return _auth_error(lang)

    if request.method == "POST":
        payload = _json_payload(request)
        if payload is None:
            return JsonResponse(
                {"error": translate(lang, "invalid_payload")}, status=400
            )
        try:
            message, recipient_ids = create_message(
                request.user.id, room_id, payload.get("body"), lang
            )
        except ServiceError as exc:
            return JsonResponse({"error": str(exc)}, status=400)

        events.broadcast(
            recipient_ids, {"type": "message.new", "message": message}
        )
        return JsonResponse({"message": message}, status=201)

    room = Room.objects.filter(pk=room_id).first()
    if room is None or not room.can_access(request.user):
        return JsonResponse(
            {"error": translate(lang, "room_not_found")}, status=404
        )

    try:
        limit = int(request.GET.get("limit", "50"))
    except (TypeError, ValueError):
        limit = 50
    limit = max(1, min(limit, 100))

    before = request.GET.get("before")
    queryset = room.messages.select_related("author").order_by("-id")
    if before:
        try:
            queryset = queryset.filter(id__lt=int(before))
        except (TypeError, ValueError):
            pass

    messages = list(queryset[: limit + 1])
    has_more = len(messages) > limit
    messages = list(reversed(messages[:limit]))

    return JsonResponse(
        {
            "messages": [serialize_message(message) for message in messages],
            "has_more": has_more,
        }
    )


@require_POST
def typing_api(request):
    """Передаёт событие «пользователь печатает» другим участникам комнаты."""
    lang = get_language(request)
    if not request.user.is_authenticated:
        return _auth_error(lang)

    payload = _json_payload(request)
    if payload is None:
        return JsonResponse(
            {"error": translate(lang, "invalid_payload")}, status=400
        )

    room_id = payload.get("room_id")
    is_typing = payload.get("is_typing")
    if (
        not isinstance(room_id, int)
        or isinstance(room_id, bool)
        or not isinstance(is_typing, bool)
    ):
        return JsonResponse(
            {"error": translate(lang, "invalid_payload")}, status=400
        )

    room = Room.objects.filter(pk=room_id).first()
    if room is None or not room.can_access(request.user):
        return JsonResponse(
            {"error": translate(lang, "room_not_found")}, status=404
        )

    recipient_ids = [
        user_id for user_id in room.recipient_ids() if user_id != request.user.id
    ]
    events.broadcast(
        recipient_ids,
        {
            "type": "typing",
            "room_id": room_id,
            "user_id": request.user.id,
            "username": request.user.username,
            "is_typing": is_typing,
        },
    )
    return JsonResponse({"ok": True})


@require_POST
def presence_leave_api(request):
    """Убирает SSE-подписки вкладки при закрытии или обновлении страницы."""
    lang = get_language(request)
    if not request.user.is_authenticated:
        return _auth_error(lang)

    tab_id = ""
    payload = _json_payload(request)
    if payload is not None:
        tab_id = payload.get("tab_id") or ""
    if not tab_id:
        tab_id = request.POST.get("tab_id") or ""
    if tab_id:
        events.leave_tab(request.user.id, str(tab_id))
    return HttpResponse(status=204)
