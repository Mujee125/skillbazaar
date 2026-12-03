import uuid

import pytest
from django.db import IntegrityError, transaction

from modules.audit.models import ActorType, AuditEvent


def make(**overrides):
    data = {
        "actor_type": ActorType.ADMIN,
        "actor_id": uuid.uuid4(),
        "action_type": "SESSIONS_REVOKED",
        "target_type": "account",
        "target_id": uuid.uuid4(),
    }
    data.update(overrides)
    return AuditEvent.objects.create(**data)


@pytest.mark.django_db
def test_row_roundtrip():
    target = uuid.uuid4()
    event = make(
        target_id=target,
        justification="support recovery",
        prior_value={"status": "ACTIVE"},
        new_value={"status": "SUSPENDED"},
    )
    event.refresh_from_db()
    assert event.created_at is not None
    assert event.target_id == target
    assert event.new_value == {"status": "SUSPENDED"}


@pytest.mark.django_db
def test_system_event_has_no_actor_id():
    event = make(actor_type=ActorType.SYSTEM, actor_id=None)
    event.refresh_from_db()
    assert event.actor_id is None


@pytest.mark.django_db
def test_admin_without_actor_id_is_rejected():
    with pytest.raises(IntegrityError):
        with transaction.atomic():
            make(actor_id=None)


@pytest.mark.django_db
def test_system_with_actor_id_is_rejected():
    with pytest.raises(IntegrityError):
        with transaction.atomic():
            make(actor_type=ActorType.SYSTEM)


@pytest.mark.django_db
def test_unknown_actor_type_is_rejected():
    with pytest.raises(IntegrityError):
        with transaction.atomic():
            make(actor_type="banana")
