from django.urls import path

from . import views

app_name = "chat"

urlpatterns = [
    # ------------------------------------------------------------------
    # Страницы приложения
    # ------------------------------------------------------------------
    # Главная страница чата: список чатов, история, отправка сообщений.
    path("", views.index, name="index"),
    # Страница входа: форма и аутентификация пользователя.
    path("login/", views.login_view, name="login"),
    # Страница регистрации: создание учетной записи и автоматический вход.
    path("register/", views.register_view, name="register"),
    # Выход из учетной записи (только POST).
    path("logout/", views.logout_view, name="logout"),
    # ------------------------------------------------------------------
    # Служебные маршруты: SSE и JSON API
    # ------------------------------------------------------------------
    # Поток событий Server-Sent Events для одной вкладки браузера.
    path("events/", views.events_stream, name="events_stream"),
    # Уведомление сервера о закрытии вкладки.
    path("presence/leave/", views.presence_leave_api, name="presence_leave"),
    # Список публичных комнат и личных чатов пользователя.
    path("rooms/", views.rooms_api, name="rooms_api"),
    # Список других пользователей для выбора собеседника.
    path("users/", views.users_api, name="users_api"),
    # Создание публичной комнаты.
    path("rooms/create/", views.create_room_api, name="create_room"),
    # История сообщений (GET) и отправка сообщения (POST).
    path("rooms/<int:room_id>/messages/", views.messages_api, name="messages_api"),
    # Получение или создание личного чата с пользователем.
    path("direct/<int:user_id>/", views.create_direct_api, name="create_direct"),
    # Событие «пользователь печатает».
    path("typing/", views.typing_api, name="typing"),
]
