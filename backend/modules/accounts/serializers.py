from rest_framework import serializers

from .models import AccountType


class RequestCodeSerializer(serializers.Serializer):
    phone = serializers.CharField(max_length=32)


class VerifyCodeSerializer(serializers.Serializer):
    phone = serializers.CharField(max_length=32)
    code = serializers.RegexField(r"^[0-9]{6}$")
    account_type = serializers.ChoiceField(choices=AccountType.choices)
