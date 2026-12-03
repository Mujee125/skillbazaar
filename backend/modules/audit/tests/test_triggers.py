import uuid

import pytest
from django.db import DatabaseError, connection, transaction

from modules.audit.models import AuditEvent
from modules.audit.services import record_event


def add_event():
    with transaction.atomic():
        return record_event(
            actor_type="admin",
            actor_id=uuid.uuid4(),
            action_type="SESSIONS_REVOKED",
            target_type="account",
            target_id=uuid.uuid4(),
        )


@pytest.mark.django_db
def test_insert_still_works():
    event = add_event()
    assert AuditEvent.objects.filter(pk=event.pk).exists()


@pytest.mark.django_db
def test_update_is_refused():
    event = add_event()
    with pytest.raises(DatabaseError, match="append-only"):
        with transaction.atomic():
            AuditEvent.objects.filter(pk=event.pk).update(action_type="CHANGED")
    event.refresh_from_db()
    assert event.action_type == "SESSIONS_REVOKED"


@pytest.mark.django_db
def test_delete_is_refused():
    event = add_event()
    with pytest.raises(DatabaseError, match="append-only"):
        with transaction.atomic():
            AuditEvent.objects.filter(pk=event.pk).delete()
    assert AuditEvent.objects.filter(pk=event.pk).exists()


@pytest.mark.django_db
def test_truncate_is_refused_when_the_flag_is_off():
    add_event()
    with connection.cursor() as cursor:
        # SET LOCAL ends with the test transaction, so it cannot leak into other tests
        cursor.execute("SET LOCAL audit.allow_truncate = 'off'")
        with pytest.raises(DatabaseError, match="append-only"):
            with transaction.atomic():
                cursor.execute("TRUNCATE audit_auditevent")
    assert AuditEvent.objects.count() == 1
