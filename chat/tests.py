import json
import queue
import re

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.urls import reverse

from . import events
from .models import Message, Room, RoomMember
from .services import (
    create_direct_room,
    create_group_room,
    create_message,
    serialize_message,
)


class AuthAndPageTests(TestCase):
    def test_index_requires_login(self):
        response = self.client.get(reverse("chat:index"))
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("chat:login"), response["Location"])

    def test_register_creates_user_and_logs_in(self):
        response = self.client.post(
            reverse("chat:register"),
            {
                "username": "student",
                "password1": "StrongPass123",
                "password2": "StrongPass123",
            },
        )
        self.assertRedirects(response, reverse("chat:index"))
        user = get_user_model().objects.get(username="student")
        self.assertEqual(str(self.client.session["_auth_user_id"]), str(user.pk))

        page = self.client.get(reverse("chat:index"))
        self.assertEqual(page.status_code, 200)
        html = page.content.decode()
        self.assertIn("聊天室", html)
        self.assertIn('name="csrf-token"', html)
        self.assertNotIn('name="csrf-token" content=""', html)

        script = re.search(
            r'<script id="chat-config" type="application/json">(.*?)</script>',
            html,
            re.S,
        ).group(1)
        js_config = json.loads(script)
        self.assertEqual(js_config["t"]["new_room"], "新建房间 / Новая комната")
        self.assertEqual(js_config["t"]["send"], "发送 / Отправить")

    def test_duplicate_username_is_rejected(self):
        get_user_model().objects.create_user("student", password="StrongPass123")
        response = self.client.post(
            reverse("chat:register"),
            {
                "username": "student",
                "password1": "AnotherPass123",
                "password2": "AnotherPass123",
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "用户名已被使用")
        self.assertContains(response, "Это имя пользователя уже занято")
        self.assertEqual(self.client.session.get("_auth_user_id"), None)

    def test_passwords_must_match(self):
        response = self.client.post(
            reverse("chat:register"),
            {
                "username": "someone",
                "password1": "StrongPass123",
                "password2": "DifferentPass123",
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "两次输入的密码不一致")

    def test_login_and_logout(self):
        user = get_user_model().objects.create_user("student", password="StrongPass123")
        response = self.client.post(
            reverse("chat:login"),
            {"username": "student", "password": "StrongPass123"},
        )
        self.assertRedirects(response, reverse("chat:index"))

        logout_response = self.client.post(reverse("chat:logout"))
        self.assertRedirects(logout_response, reverse("chat:login"))
        self.assertNotIn("_auth_user_id", self.client.session)

        session = self.client.session
        self.assertNotEqual(session.get("_auth_user_id"), str(user.pk))

    def test_invalid_login_shows_both_languages(self):
        response = self.client.post(
            reverse("chat:login"),
            {"username": "nobody", "password": "wrong"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "用户名或密码错误")
        self.assertContains(response, "Неверное имя пользователя или пароль")

    def test_login_page_shows_both_languages(self):
        page = self.client.get(reverse("chat:login"))
        self.assertEqual(page.status_code, 200)
        self.assertContains(page, "登录 / Вход")
        self.assertContains(page, "用户名 / Имя пользователя")
        self.assertContains(page, "还没有账户？ / Нет аккаунта?")
        self.assertNotContains(page, "lang-switch")


class EventBrokerTests(TestCase):
    def setUp(self):
        events.reset()

    def tearDown(self):
        events.reset()

    @staticmethod
    def drain(subscriber):
        values = []
        while True:
            try:
                values.append(subscriber.queue.get_nowait())
            except queue.Empty:
                return values

    def test_presence_lifecycle(self):
        observer = events.subscribe(200, "tab-observer")
        self.drain(observer)

        first = events.subscribe(100, "tab-1")
        online_event = observer.queue.get(timeout=1)
        self.assertEqual(online_event["type"], "presence.update")
        self.assertEqual(online_event["user_id"], 100)
        self.assertTrue(online_event["online"])
        self.assertTrue(events.is_online(100))

        second = events.subscribe(100, "tab-2")
        offline_or_online = [
            item for item in self.drain(observer) if item.get("type") == "presence.update"
        ]
        self.assertEqual(offline_or_online, [])
        self.assertEqual(events.subscriber_count(100), 2)

        events.unsubscribe(100, first.id)
        self.assertEqual(
            [item for item in self.drain(observer) if item.get("type") == "presence.update"],
            [],
        )
        self.assertTrue(events.is_online(100))

        events.unsubscribe(100, second.id)
        offline_event = observer.queue.get(timeout=1)
        self.assertEqual(offline_event["type"], "presence.update")
        self.assertEqual(offline_event["user_id"], 100)
        self.assertFalse(offline_event["online"])
        self.assertFalse(events.is_online(100))

    def test_leave_tab_only_removes_that_tab(self):
        observer = events.subscribe(200, "tab-observer")
        first = events.subscribe(100, "tab-1")
        second = events.subscribe(100, "tab-2")
        self.drain(observer)
        self.drain(first)
        self.drain(second)

        events.leave_tab(100, "tab-1")
        self.assertIsNone(first.queue.get_nowait())
        self.assertTrue(events.is_online(100))
        self.assertEqual(events.subscriber_count(100), 1)
        self.assertEqual(self.drain(observer), [])

        events.leave_tab(100, "tab-2")
        self.assertIsNone(second.queue.get_nowait())
        offline_event = observer.queue.get(timeout=1)
        self.assertFalse(offline_event["online"])

    def test_broadcast_reaches_only_recipients(self):
        first = events.subscribe(100, "tab-1")
        second = events.subscribe(200, "tab-2")
        self.drain(first)
        self.drain(second)

        events.broadcast([100], {"type": "message.new", "message": {"id": 1}})
        self.assertEqual(first.queue.get_nowait()["type"], "message.new")
        with self.assertRaises(queue.Empty):
            second.queue.get_nowait()


class ChatApiTests(TestCase):
    def setUp(self):
        events.reset()
        User = get_user_model()
        self.alice = User.objects.create_user("alice", password="StrongPass123")
        self.bob = User.objects.create_user("bob", password="StrongPass123")
        self.charlie = User.objects.create_user("charlie", password="StrongPass123")
        self.client.force_login(self.alice)

    def tearDown(self):
        events.reset()

    def post_json(self, url, payload):
        return self.client.post(
            url, data=json.dumps(payload), content_type="application/json"
        )

    def drain(self, subscriber):
        while True:
            try:
                subscriber.queue.get_nowait()
            except queue.Empty:
                return

    def test_create_public_room_is_announced(self):
        bob_subscriber = events.subscribe(self.bob.id, "bob-tab")
        self.drain(bob_subscriber)

        response = self.post_json(reverse("chat:create_room"), {"name": "Study"})
        self.assertEqual(response.status_code, 201)
        data = response.json()
        self.assertEqual(data["room"]["kind"], Room.Kind.GROUP)
        self.assertEqual(Room.objects.get(pk=data["room"]["id"]).created_by, self.alice)

        event = bob_subscriber.queue.get(timeout=1)
        self.assertEqual(event["type"], "room.created")
        self.assertEqual(event["room"]["name"], "Study")

    def test_duplicate_room_name_is_rejected(self):
        create_group_room(self.alice.id, "Study", "zh")
        response = self.post_json(reverse("chat:create_room"), {"name": "study"})
        self.assertEqual(response.status_code, 400)
        error = response.json()["error"]
        self.assertIn("已存在同名房间", error)
        self.assertIn("Комната с таким названием уже существует", error)
        self.assertEqual(Room.objects.filter(kind=Room.Kind.GROUP).count(), 1)

    def test_send_message_persists_and_broadcasts(self):
        room, _ = create_group_room(self.alice.id, "Study", "zh")
        bob_subscriber = events.subscribe(self.bob.id, "bob-tab")
        self.drain(bob_subscriber)

        response = self.post_json(
            reverse("chat:messages_api", args=[room["id"]]),
            {"body": "Hello from Django"},
        )
        self.assertEqual(response.status_code, 201)
        self.assertEqual(Message.objects.count(), 1)
        event = bob_subscriber.queue.get(timeout=1)
        self.assertEqual(event["type"], "message.new")
        self.assertEqual(event["message"]["body"], "Hello from Django")

    def test_empty_and_too_long_messages_are_rejected(self):
        room, _ = create_group_room(self.alice.id, "Study", "zh")
        url = reverse("chat:messages_api", args=[room["id"]])

        empty_response = self.post_json(url, {"body": "   "})
        self.assertEqual(empty_response.status_code, 400)

        long_response = self.post_json(url, {"body": "x" * 2001})
        self.assertEqual(long_response.status_code, 400)
        self.assertEqual(Message.objects.count(), 0)

    def test_history_is_paginated(self):
        room, _ = create_group_room(self.alice.id, "Study", "zh")
        room_obj = Room.objects.get(pk=room["id"])
        for index in range(3):
            Message.objects.create(room=room_obj, author=self.alice, body=f"m{index}")

        response = self.client.get(
            reverse("chat:messages_api", args=[room_obj.id]), {"limit": 2}
        )
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(len(data["messages"]), 2)
        self.assertTrue(data["has_more"])
        self.assertEqual(data["messages"][0]["body"], "m1")
        self.assertEqual(data["messages"][1]["body"], "m2")

    def test_direct_chat_is_private(self):
        result = create_direct_room(self.alice.id, self.bob.id, "zh")
        room = result["actor_room"]
        self.assertEqual(result["created"], True)
        self.assertEqual(room["kind"], Room.Kind.DIRECT)
        self.assertEqual(room["name"], "bob")
        self.assertEqual(RoomMember.objects.filter(room_id=room["id"]).count(), 2)

        url = reverse("chat:messages_api", args=[room["id"]])
        self.assertEqual(self.client.get(url).status_code, 200)

        self.client.force_login(self.charlie)
        self.assertEqual(self.client.get(url).status_code, 404)
        forbidden_response = self.post_json(url, {"body": "intrusion"})
        self.assertEqual(forbidden_response.status_code, 400)
        self.assertEqual(Message.objects.count(), 0)

    def test_direct_creation_is_idempotent(self):
        first = self.post_json(reverse("chat:create_direct", args=[self.bob.id]), {})
        second = self.post_json(reverse("chat:create_direct", args=[self.bob.id]), {})
        self.assertEqual(first.status_code, 201)
        self.assertEqual(second.status_code, 200)
        self.assertEqual(first.json()["room"]["id"], second.json()["room"]["id"])
        self.assertEqual(Room.objects.filter(kind=Room.Kind.DIRECT).count(), 1)

    def test_cannot_start_direct_chat_with_self(self):
        response = self.post_json(reverse("chat:create_direct", args=[self.alice.id]), {})
        self.assertEqual(response.status_code, 400)

    def test_typing_event_is_sent_to_other_member(self):
        room, _ = create_group_room(self.alice.id, "Study", "zh")
        bob_subscriber = events.subscribe(self.bob.id, "bob-tab")
        self.drain(bob_subscriber)

        response = self.post_json(
            reverse("chat:typing"),
            {"room_id": room["id"], "is_typing": True},
        )
        self.assertEqual(response.status_code, 200)
        event = bob_subscriber.queue.get(timeout=1)
        self.assertEqual(event["type"], "typing")
        self.assertEqual(event["username"], "alice")
        self.assertTrue(event["is_typing"])

    def test_rooms_api_lists_public_and_own_direct_chats(self):
        create_group_room(self.alice.id, "Study", "zh")
        create_direct_room(self.alice.id, self.bob.id, "zh")

        response = self.client.get(reverse("chat:rooms_api"))
        self.assertEqual(response.status_code, 200)
        rooms = response.json()["rooms"]
        self.assertEqual(len(rooms), 2)
        kinds = {room["kind"] for room in rooms}
        self.assertEqual(kinds, {Room.Kind.GROUP, Room.Kind.DIRECT})

        self.client.force_login(self.charlie)
        charlie_rooms = self.client.get(reverse("chat:rooms_api")).json()["rooms"]
        self.assertEqual(len(charlie_rooms), 1)
        self.assertEqual(charlie_rooms[0]["kind"], Room.Kind.GROUP)

    def test_users_api_excludes_current_user(self):
        response = self.client.get(reverse("chat:users_api"))
        self.assertEqual(response.status_code, 200)
        usernames = {user["username"] for user in response.json()["users"]}
        self.assertEqual(usernames, {"bob", "charlie"})

    def test_events_endpoint_rejects_anonymous_requests(self):
        self.client.logout()
        response = self.client.get(reverse("chat:events_stream"))
        self.assertEqual(response.status_code, 401)

    def test_serialize_message_shape(self):
        room, _ = create_group_room(self.alice.id, "Study", "zh")
        message, _ = create_message(self.alice.id, room["id"], "hello", "zh")
        self.assertEqual(set(message), {"id", "room_id", "author_id", "author_username", "body", "created_at"})
        self.assertEqual(message, serialize_message(Message.objects.get(pk=message["id"])))


@override_settings(ALLOWED_HOSTS=["testserver"])
class PasswordHashingTests(TestCase):
    def test_password_is_not_stored_in_clear_text(self):
        user = get_user_model().objects.create_user("hashcheck", password="StrongPass123")
        self.assertNotEqual(user.password, "StrongPass123")
        self.assertTrue(user.check_password("StrongPass123"))
        self.assertFalse(user.check_password("wrong"))
