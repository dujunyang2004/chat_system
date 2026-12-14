# Описание страниц приложения

Курсовой проект «Система чата»  
Дисциплина: «Разработка веб-приложений на Python»

## Назначение документа

Документ содержит перечень страниц веб-приложения, их адреса, назначение, используемые представления и шаблоны. В проектном репозитории маршруты описаны в `chat/urls.py` (и `config/urls.py` для панели администратора), а прототипы представлений — в `chat/views.py`.

Приложение построено как одностраничный чат: после входа пользователь работает на главной странице, а переходы между комнатами и личными чатами выполняются без полной перезагрузки. Поэтому отдельные страницы для каждой комнаты не создаются; список чатов и активное окно находятся на странице `/`.

## 1. Страницы приложения

| № | Страница | Адрес | Методы | Доступ | Представление | Шаблон | Описание |
|---|---|---|---|---|---|---|---|
| 1 | Главная страница чата | `/` | GET | Только авторизованные пользователи | `chat.views.index` | `chat/index.html` | Основная рабочая область: список публичных комнат и личных чатов, история активного чата, форма отправки сообщения, индикатор набора, модальные окна создания комнаты и выбора собеседника. |
| 2 | Вход | `/login/` | GET, POST | Гости | `chat.views.login_view` | `chat/login.html` | Форма входа по имени и паролю. При успешной проверке открывается сессия и выполняется переход на главную страницу или на безопасный адрес `next`. При ошибке выводится сообщение на китайском и русском языках. |
| 3 | Регистрация | `/register/` | GET, POST | Гости | `chat.views.register_view` | `chat/register.html` | Форма создания учетной записи: имя пользователя, пароль и повтор пароля. Проверяются уникальность имени, длина и совпадение паролей. После регистрации пользователь автоматически входит в систему. |
| 4 | Выход | `/logout/` | POST | Авторизованные пользователи | `chat.views.logout_view` | — | Завершает сессию, снимает статус присутствия и перенаправляет на страницу входа. GET-запрос не допускается. |
| 5 | Панель администрирования | `/admin/` | GET, POST | Суперпользователь Django | стандартный admin Django | `admin/` | Служебная страница для просмотра и изменения пользователей, комнат, участников личных комнат и сообщений. |

Страницы 1–3 используют общий базовый шаблон `chat/base.html`. Страница входа и регистрации расширяют его с помощью блока `content`, а главная страница подключает CSS и JavaScript чата.

## 2. Служебные маршруты

Служебные маршруты не являются самостоятельными HTML-страницами, но обеспечивают работу главной страницы.

| Адрес | Метод | Представление | Назначение |
|---|---|---|---|
| `/events/?tab=<id>` | GET | `chat.views.events_stream` | Поток Server-Sent Events: присутствие, новые сообщения, создание комнат, индикатор набора. |
| `/presence/leave/` | POST | `chat.views.presence_leave_api` | Удаление SSE-подписок вкладки при закрытии или обновлении страницы. |
| `/rooms/` | GET | `chat.views.rooms_api` | Список публичных комнат и личных чатов текущего пользователя. |
| `/users/` | GET | `chat.views.users_api` | Список других активных пользователей для выбора собеседника. |
| `/rooms/create/` | POST | `chat.views.create_room_api` | Создание публичной комнаты и рассылка события `room.created`. |
| `/rooms/<room_id>/messages/` | GET, POST | `chat.views.messages_api` | GET — история сообщений с постраничной загрузкой; POST — отправка нового сообщения. |
| `/direct/<user_id>/` | POST | `chat.views.create_direct_api` | Получение существующего или создание нового личного чата с пользователем. |
| `/typing/` | POST | `chat.views.typing_api` | Передача события «пользователь печатает». |

Все служебные POST-маршруты требуют авторизации и CSRF-токен. GET-маршруты истории и списков также проверяют авторизацию и права доступа к чату.

## 3. Маршруты страниц

Маршруты страниц приложения объявлены в `chat/urls.py`:

```python
urlpatterns = [
    path("", views.index, name="index"),
    path("login/", views.login_view, name="login"),
    path("register/", views.register_view, name="register"),
    path("logout/", views.logout_view, name="logout"),
]
```

Маршрут панели администрирования объявлен в `config/urls.py`:

```python
path("admin/", admin.site.urls)
```

Имена маршрутов (`index`, `login`, `register`, `logout`) используются в шаблонах и представлениях через `reverse` и тег `{% url %}`.

## 4. Прототипы представлений

В проекте представления уже реализованы; ниже приведены их прототипы и назначение. Полный код находится в `chat/views.py`.

| Представление | Маршрут | Методы | Декораторы | Результат |
|---|---|---|---|---|
| `index(request)` | `/` | GET | `@login_required`, `@ensure_csrf_cookie` | `render` шаблона `chat/index.html` с начальными данными `js_config`. |
| `login_view(request)` | `/login/` | GET, POST | — | GET: форма `chat/login.html`; POST: вход и редирект на `next` или главную. |
| `register_view(request)` | `/register/` | GET, POST | — | GET: форма `chat/register.html`; POST: создание пользователя, вход и редирект. |
| `logout_view(request)` | `/logout/` | POST | `@require_POST` | Выход из сессии и редирект на `/login/`. |
| `events_stream(request)` | `/events/` | GET | `@require_GET` | `StreamingHttpResponse` с типом `text/event-stream`. |
| `rooms_api(request)` | `/rooms/` | GET | `@require_GET` | JSON-список комнат и личных чатов. |
| `users_api(request)` | `/users/` | GET | `@require_GET` | JSON-список других активных пользователей. |
| `create_room_api(request)` | `/rooms/create/` | POST | `@require_POST` | JSON с созданной комнатой; событие `room.created`. |
| `create_direct_api(request, user_id)` | `/direct/<user_id>/` | POST | `@require_POST` | JSON с личным чатом и признаком его создания. |
| `messages_api(request, room_id)` | `/rooms/<room_id>/messages/` | GET, POST | `@require_http_methods(["GET", "POST"])` | GET: JSON с историей и `has_more`; POST: JSON с новым сообщением. |
| `typing_api(request)` | `/typing/` | POST | `@require_POST` | JSON `{"ok": true}`; событие `typing` другим участникам. |
| `presence_leave_api(request)` | `/presence/leave/` | POST | `@require_POST` | HTTP 204; удаление SSE-подписок вкладки. |

### Прототип главной страницы

```python
@login_required
@ensure_csrf_cookie
def index(request):
    """Главная страница чата.

    Передаёт в шаблон список комнат, пользователей, онлайн-статусы
    и словарь интерфейсных строк для JavaScript.
    """
    ...
    return render(request, "chat/index.html", {"js_config": js_config})
```

### Прототип входа и регистрации

```python
def login_view(request):
    """GET — форма входа, POST — проверка и открытие сессии."""
    if request.method == "POST":
        form = LoginForm(request, data=request.POST, lang=lang)
        if form.is_valid():
            login(request, form.get_user())
            return redirect(next_url)
    else:
        form = LoginForm(request, lang=lang)
    return render(request, "chat/login.html", {"form": form, ...})
```

```python
def register_view(request):
    """GET — форма регистрации, POST — создание пользователя и вход."""
    if request.method == "POST":
        form = RegisterForm(request.POST, lang=lang)
        if form.is_valid():
            user = form.save()
            login(request, user)
            return redirect(next_url)
    else:
        form = RegisterForm(lang=lang)
    return render(request, "chat/register.html", {"form": form, ...})
```

## 5. Шаблоны и статические файлы

| Файл | Назначение |
|---|---|
| `chat/templates/chat/base.html` | Базовый каркас HTML: мета-теги, подключение CSS, язык страницы, CSRF-токен. |
| `chat/templates/chat/login.html` | Страница входа. |
| `chat/templates/chat/register.html` | Страница регистрации. |
| `chat/templates/chat/index.html` | Главная страница чата: боковая панель, область сообщений, модальные окна. |
| `chat/static/chat/css/app.css` | Стили всех страниц, адаптивная верстка. |
| `chat/static/chat/js/chat.js` | Логика главной страницы: загрузка истории, SSE, отправка сообщений, комнаты и личные чаты. |

## 6. Связь страниц с настоящим временем

Главная страница открывает `EventSource` на `/events/?tab=<id>`. Сервер помещает события в очередь подписчика, а браузер обрабатывает их без перезагрузки страницы:

- `presence.snapshot` и `presence.update` — онлайн-статусы;
- `message.new` — новое сообщение;
- `room.created` — новая комната или личный чат;
- `typing` — индикатор «печатает…».

При повторном подключении SSE клиент заново получает список чатов и последние сообщения активного чата. Это позволяет не потерять данные после временного разрыва соединения.
