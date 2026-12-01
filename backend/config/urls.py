from django.contrib import admin
from django.urls import include, path

from config.health import health

urlpatterns = [
    path("admin/", admin.site.urls),
    path("v1/health", health, name="health"),
    path("v1/", include("modules.accounts.urls")),
]
