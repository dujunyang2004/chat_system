"""Database operations used by HTTP views and WebSocket consumers."""

from __future__ import annotations

from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import Q

from .i18n import translate
from .models import Message, Room, RoomMember

MAX_MESSAGE_LENGTH = 2000
MAX_ROOM_NAME_LENGTH = 80


class ServiceError(Exception):
    """A validation or permission error whose text can be shown to the user."""


def serialize_message(message: Message) -> dict:
    return {
        "id": message.id,
        "room_id": message.room_id,
        "author_id": message.author_id,
        "author_username": message.author.username,
        "body": message.body,
        "created_at": message.created_at.isoformat(),
    }


def serialize_room(
    room: Room, user, active_user_count: int | None = None
) -> dict:
    User = get_user_model()
    if active_user_count is None:
        active_user_count = User.objects.filter(is_active=True).count()

    last_message = (
        room.messages.select_related("author").order_by("-id").first()
    )
    data = {
        "id": room.id,
        "kind": room.kind,
        "name": room.display_name_for(user),
        "member_count": (
            active_user_count
            if room.kind == Room.Kind.GROUP
            else room.members.filter(user__is_active=True).count()
        ),
        "last_message": serialize_message(last_message) if last_message else None,
        "created_at": room.created_at.isoformat(),
    }
    if room.kind == Room.Kind.DIRECT:
        peer = room.peer_for(user)
        data["peer_id"] = peer.id if peer else None
        data["peer_username"] = peer.username if peer else ""
    else:
        data["peer_id"] = None
        data["peer_username"] = None
    return data


def build_rooms_payload(user) -> list[dict]:
    User = get_user_model()
    active_user_count = User.objects.filter(is_active=True).count()
    rooms = (
        Room.objects.filter(Q(kind=Room.Kind.GROUP) | Q(members__user=user))
        .distinct()
        .prefetch_related("members__user")
    )
    payload = [serialize_room(room, user, active_user_count) for room in rooms]

    def sort_key(room_data: dict) -> str:
        last = room_data.get("last_message")
        return last["created_at"] if last else room_data["created_at"]

    payload.sort(key=sort_key, reverse=True)
    return payload


def _active_user(user_id: int, lang: str):
    User = get_user_model()
    user = User.objects.filter(pk=user_id, is_active=True).first()
    if user is None:
        raise ServiceError(translate(lang, "user_not_found"))
    return user


def _accessible_room(room_id: int, user, lang: str) -> Room:
    room = Room.objects.filter(pk=room_id).first()
    if room is None or not room.can_access(user):
        raise ServiceError(translate(lang, "room_not_found"))
    return room


def create_message(
    user_id: int, room_id: int, raw_body: str, lang: str
) -> tuple[dict, list[int]]:
    user = _active_user(user_id, lang)
    room = _accessible_room(room_id, user, lang)

    body = raw_body.strip() if isinstance(raw_body, str) else ""
    if not body:
        raise ServiceError(translate(lang, "message_empty"))
    if len(body) > MAX_MESSAGE_LENGTH:
        raise ServiceError(translate(lang, "message_too_long"))

    message = Message.objects.create(room=room, author=user, body=body)
    return serialize_message(message), room.recipient_ids()


def create_group_room(
    user_id: int, raw_name: str, lang: str
) -> tuple[dict, list[int]]:
    User = get_user_model()
    user = _active_user(user_id, lang)

    name = raw_name.strip() if isinstance(raw_name, str) else ""
    if not name:
        raise ServiceError(translate(lang, "room_name_required"))
    if len(name) > MAX_ROOM_NAME_LENGTH:
        raise ServiceError(translate(lang, "room_name_too_long"))
    if Room.objects.filter(kind=Room.Kind.GROUP, name__iexact=name).exists():
        raise ServiceError(translate(lang, "room_name_taken"))

    room = Room.objects.create(
        name=name, kind=Room.Kind.GROUP, created_by=user
    )
    active_user_count = User.objects.filter(is_active=True).count()
    payload = serialize_room(room, user, active_user_count)
    recipients = list(
        User.objects.filter(is_active=True).values_list("id", flat=True)
    )
    return payload, recipients


def create_direct_room(
    actor_id: int, peer_id: int | None, lang: str
) -> dict:
    actor = _active_user(actor_id, lang)
    if peer_id is None or not isinstance(peer_id, int):
        raise ServiceError(translate(lang, "user_not_found"))
    if actor_id == peer_id:
        raise ServiceError(translate(lang, "self_direct"))

    peer = get_user_model().objects.filter(pk=peer_id, is_active=True).first()
    if peer is None:
        raise ServiceError(translate(lang, "user_not_found"))

    key = f"{min(actor_id, peer_id)}:{max(actor_id, peer_id)}"
    with transaction.atomic():
        room, created = Room.objects.get_or_create(
            direct_key=key,
            defaults={
                "name": "",
                "kind": Room.Kind.DIRECT,
                "created_by": actor,
            },
        )
        RoomMember.objects.get_or_create(room=room, user=actor)
        RoomMember.objects.get_or_create(room=room, user=peer)

    return {
        "created": created,
        "actor_room": serialize_room(room, actor),
        "peer_room": serialize_room(room, peer),
        "peer_id": peer_id,
        "recipients": room.recipient_ids(),
    }
