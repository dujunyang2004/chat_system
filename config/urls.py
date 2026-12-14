from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    # Стандартная панель администрирования Django.
    path("admin/", admin.site.urls),
    # Страницы чата и служебные маршруты приложения.
    path("", include("chat.urls")),
]
