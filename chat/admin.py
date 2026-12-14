from django.contrib import admin

from .models import Message, Room, RoomMember


@admin.register(Room)
class RoomAdmin(admin.ModelAdmin):
    list_display = ("id", "name", "kind", "direct_key", "created_by", "created_at")
    list_filter = ("kind", "created_at")
    search_fields = ("name", "direct_key")


@admin.register(RoomMember)
class RoomMemberAdmin(admin.ModelAdmin):
    list_display = ("room", "user", "joined_at")
    search_fields = ("room__name", "user__username")


@admin.register(Message)
class MessageAdmin(admin.ModelAdmin):
    list_display = ("id", "room", "author", "short_body", "created_at")
    list_filter = ("room", "created_at")
    search_fields = ("body", "author__username")

    @admin.display(description="消息 / сообщение")
    def short_body(self, obj):
        return obj.body[:60]
