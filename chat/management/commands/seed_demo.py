from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand

from chat.models import Message, Room, RoomMember

DEMO_PASSWORD = "DemoPass123!"


class Command(BaseCommand):
    help = "Create demo users, a public room, a direct chat and sample messages."

    def handle(self, *args, **options):
        User = get_user_model()
        demo_users = []
        for username in ("demo1", "demo2"):
            user, created = User.objects.get_or_create(username=username)
            if created:
                user.set_password(DEMO_PASSWORD)
                user.save(update_fields=["password"])
            demo_users.append(user)

        demo1, demo2 = demo_users

        room, _ = Room.objects.get_or_create(
            kind=Room.Kind.GROUP,
            name="公共聊天室 / Общий чат",
            defaults={"created_by": demo1},
        )

        if not room.messages.exists():
            Message.objects.create(
                room=room,
                author=demo1,
                body="欢迎来到聊天室！ / Добро пожаловать в чат!",
            )
            Message.objects.create(
                room=room,
                author=demo2,
                body="你好！这是中文和俄语双语的课程项目。 / Привет! Это двуязычный учебный проект.",
            )

        direct_key = f"{min(demo1.pk, demo2.pk)}:{max(demo1.pk, demo2.pk)}"
        direct, _ = Room.objects.get_or_create(
            direct_key=direct_key,
            defaults={
                "kind": Room.Kind.DIRECT,
                "name": "",
                "created_by": demo1,
            },
        )
        RoomMember.objects.get_or_create(room=direct, user=demo1)
        RoomMember.objects.get_or_create(room=direct, user=demo2)

        # Keep console output in ASCII: Windows consoles may use a legacy code page
        # that cannot encode Chinese characters.
        self.stdout.write(self.style.SUCCESS("Demo data is ready."))
        self.stdout.write("  demo1 / DemoPass123!")
        self.stdout.write("  demo2 / DemoPass123!")
        self.stdout.write(f"  public room id: {room.pk}")
