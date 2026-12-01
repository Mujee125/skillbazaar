from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from modules.notifications.ports import SmsDeliveryError

from .phone import InvalidPhone
from .serializers import RequestCodeSerializer, VerifyCodeSerializer
from .services import (
    AccountNotActive,
    OtpBlocked,
    OtpInvalid,
    OtpRateLimited,
    OtpTooSoon,
    issue_otp,
    sign_in,
)


def _client_ip(request):
    # The connection address only. X-Forwarded-For is written by the client, so never trusted.
    return request.META.get("REMOTE_ADDR", "")


def _too_many(retry_after):
    reply = Response({"error": "too_many_requests", "retry_after": retry_after}, status=429)
    reply["Retry-After"] = str(retry_after)
    return reply


class _OpenView(APIView):
    authentication_classes = []  # no sessions or tokens yet (SB-E01-106)
    permission_classes = [AllowAny]


class RequestCodeView(_OpenView):
    def post(self, request):
        data = RequestCodeSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        try:
            issue_otp(data.validated_data["phone"], _client_ip(request))
        except InvalidPhone:
            return Response({"error": "invalid_phone"}, status=400)
        except (OtpTooSoon, OtpRateLimited) as exc:
            return _too_many(exc.retry_after)
        except SmsDeliveryError:
            return Response({"error": "sms_unavailable"}, status=503)
        return Response({"status": "sent"}, status=202)


class VerifyCodeView(_OpenView):
    def post(self, request):
        data = VerifyCodeSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        try:
            user, account, created = sign_in(
                data.validated_data["phone"],
                data.validated_data["code"],
                _client_ip(request),
                data.validated_data["account_type"],
            )
        except InvalidPhone:
            return Response({"error": "invalid_phone"}, status=400)
        except OtpInvalid:
            return Response({"error": "invalid_code"}, status=400)
        except OtpBlocked as exc:
            return _too_many(exc.retry_after)
        except AccountNotActive:
            return Response({"error": "account_not_active"}, status=403)
        return Response(
            {
                "phone": user.phone_number,
                "account_type": account.account_type,
                "new_account": created,
            }
        )
