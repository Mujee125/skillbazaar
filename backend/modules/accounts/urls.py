from django.urls import path

from .views import RequestCodeView, VerifyCodeView

urlpatterns = [
    path("auth/otp/request", RequestCodeView.as_view(), name="otp-request"),
    path("auth/otp/verify", VerifyCodeView.as_view(), name="otp-verify"),
]
