import pytest

from modules.accounts.models import (
    Account,
    AccountStatus,
    AccountType,
    OtpChallenge,
    User,
)
from modules.accounts.services import AccountNotActive, OtpInvalid, issue_otp, sign_in
from modules.accounts.tests.support import sent_code, wrong_code

pytestmark = pytest.mark.django_db

PHONE = "+923001234567"
IP = "198.51.100.1"
CUSTOMER = AccountType.CUSTOMER
PROVIDER = AccountType.PROVIDER


def _login(sender, account_type):
    issue_otp(PHONE, IP)
    return sign_in(PHONE, sent_code(sender), IP, account_type)


def test_first_customer_login_creates_user_and_active_account(sender):
    user, account, created = _login(sender, CUSTOMER)
    assert created is True
    assert user.phone_number == PHONE
    assert user.is_active is True
    assert account.account_type == CUSTOMER
    assert account.status == AccountStatus.ACTIVE
    assert User.objects.count() == 1


def test_provider_login_adds_a_second_account_to_the_same_user(sender):
    first, _, _ = _login(sender, CUSTOMER)
    second, provider, created = _login(sender, PROVIDER)
    assert created is True
    assert second.pk == first.pk
    assert provider.status == AccountStatus.ACTIVE
    assert User.objects.count() == 1
    assert Account.objects.count() == 2


def test_second_login_reuses_user_and_account(sender):
    _login(sender, CUSTOMER)
    _, _, created = _login(sender, CUSTOMER)
    assert created is False
    assert User.objects.count() == 1
    assert Account.objects.count() == 1


def test_wrong_code_creates_nothing(sender):
    issue_otp(PHONE, IP)
    with pytest.raises(OtpInvalid):
        sign_in(PHONE, wrong_code(sent_code(sender)), IP, CUSTOMER)
    assert User.objects.count() == 0


def test_suspended_account_is_refused_after_a_correct_code(sender):
    _login(sender, CUSTOMER)
    Account.objects.update(status=AccountStatus.SUSPENDED)
    issue_otp(PHONE, IP)
    with pytest.raises(AccountNotActive):
        sign_in(PHONE, sent_code(sender), IP, CUSTOMER)
    assert not OtpChallenge.objects.filter(phone_number=PHONE).exists()


def test_inactive_user_is_refused(sender):
    _login(sender, CUSTOMER)
    User.objects.update(is_active=False)
    issue_otp(PHONE, IP)
    with pytest.raises(AccountNotActive):
        sign_in(PHONE, sent_code(sender), IP, CUSTOMER)


def test_unknown_account_type_does_not_use_up_the_code(sender):
    issue_otp(PHONE, IP)
    with pytest.raises(ValueError):
        sign_in(PHONE, sent_code(sender), IP, "ADMIN")
    assert OtpChallenge.objects.filter(phone_number=PHONE).exists()
