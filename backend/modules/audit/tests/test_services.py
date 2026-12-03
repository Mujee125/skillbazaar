import uuid

import pytest
from django.db import transaction

from modules.audit.models import AuditEvent
from modules.audit.services import AuditError, record_event


def call(**overrides):
    data = {
        "actor_type": "admin",
        "actor_id": uuid.uuid4(),
        "action_type": "SESSIONS_REVOKED",
        "target_type": "account",
        "target_id": uuid.uuid4(),
    }
    data.update(overrides)
    return record_event(**data)


@pytest.mark.django_db
def test_event_is_written_inside_a_transaction():
    target = uuid.uuid4()
    event = call(
        target_id=target,
        justification="support recovery",
        prior_value={"status": "ACTIVE"},
        new_value={"status": "SUSPENDED"},
    )
    saved = AuditEvent.objects.get(pk=event.pk)
    assert saved.target_id == target
    assert saved.new_value == {"status": "SUSPENDED"}


@pytest.mark.django_db(transaction=True)
def test_refused_outside_a_transaction():
    with pytest.raises(AuditError):
        call()
    assert AuditEvent.objects.count() == 0


@pytest.mark.django_db(transaction=True)
def test_rolled_back_action_leaves_no_row():
    with pytest.raises(RuntimeError):
        with transaction.atomic():
            call()
            raise RuntimeError("the action failed")
    assert AuditEvent.objects.count() == 0


@pytest.mark.django_db
def test_unknown_actor_type_is_refused():
    with pytest.raises(AuditError):
        call(actor_type="banana")
    assert AuditEvent.objects.count() == 0


@pytest.mark.django_db
def test_system_with_actor_id_is_refused():
    with pytest.raises(AuditError):
        call(actor_type="system", actor_id=uuid.uuid4())
    assert AuditEvent.objects.count() == 0


@pytest.mark.django_db
@pytest.mark.parametrize("actor_type", ["admin", "user"])
def test_admin_or_user_without_actor_id_is_refused(actor_type):
    with pytest.raises(AuditError):
        call(actor_type=actor_type, actor_id=None)
    assert AuditEvent.objects.count() == 0


@pytest.mark.django_db
@pytest.mark.parametrize(
    "field, value",
    [
        ("new_value", {"user": {"access_token": "x"}}),
        ("prior_value", {"phone": "+920000000000"}),
        ("new_value", {"items": [{"secret": "x"}]}),
        ("new_value", {"status_code": 1}),
        ("new_value", {"Password": "x"}),
    ],
)
def test_secret_key_names_are_refused(field, value):
    with pytest.raises(AuditError):
        call(**{field: value})
    assert AuditEvent.objects.count() == 0


@pytest.mark.django_db
def test_clean_values_pass():
    event = call(new_value={"status": "SUSPENDED", "count": 2, "items": [{"slot": 1}]})
    assert AuditEvent.objects.filter(pk=event.pk).exists()
