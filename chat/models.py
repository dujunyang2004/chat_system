from django.conf import settings
from django.db import models


class Room(models.Model):
    """A public group room or a private room shared by exactly two users."""

    class Kind(models.TextChoices):
        GROUP = "group", "公共房间"
        DIRECT = "direct", "私聊"

    name = models.CharField("Название / 名称", max_length=80, blank=True)
    kind = models.CharField(
        max_length=10, choices=Kind.choices, default=Kind.GROUP, db_index=True
    )
    # Something like "3:17" so each pair of users has exactly one direct room.
    direct_key = models.CharField(max_length=64, unique=True, null=True, blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="created_rooms",
    )
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["id"]

    def __str__(self) -> str:
        if self.kind == self.Kind.DIRECT:
            return f"Direct #{self.direct_key or self.pk}"
        return self.name or f"Room #{self.pk}"

    def can_access(self, user) -> bool:
        if not getattr(user, "is_authenticated", False) or not user.is_active:
            return False
        if self.kind == self.Kind.GROUP:
            return True
        return self.members.filter(user_id=user.pk).exists()

    def display_name_for(self, user) -> str:
        if self.kind == self.Kind.GROUP:
            return self.name
        other = (
            self.members.select_related("user")
            .exclude(user_id=getattr(user, "pk", None))
            .first()
        )
        return other.user.username if other else ""

    def peer_for(self, user):
        if self.kind != self.Kind.DIRECT:
            return None
        membership = (
            self.members.select_related("user")
            .exclude(user_id=getattr(user, "pk", None))
            .first()
        )
        return membership.user if membership else None

    def recipient_ids(self) -> list[int]:
        """Active users who should receive events from this room."""
        User = get_user_model()
        if self.kind == self.Kind.GROUP:
            return list(User.objects.filter(is_active=True).values_list("id", flat=True))
        return list(
            self.members.filter(user__is_active=True).values_list("user_id", flat=True)
        )


class RoomMember(models.Model):
    room = models.ForeignKey(Room, on_delete=models.CASCADE, related_name="members")
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="room_memberships"
    )
    joined_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["room", "user"], name="unique_room_member")
        ]

    def __str__(self) -> str:
        return f"{self.user} in {self.room}"


class Message(models.Model):
    room = models.ForeignKey(Room, on_delete=models.CASCADE, related_name="messages")
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="messages"
    )
    body = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["id"]
        indexes = [
            models.Index(fields=["room", "created_at"], name="message_room_created_idx"),
        ]

    def __str__(self) -> str:
        return f"{self.author}: {self.body[:40]}"


# Imported at the bottom to avoid a circular import while Django loads models.
from django.contrib.auth import get_user_model  # noqa: E402
