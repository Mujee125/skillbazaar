from django.db import transaction

from .models import ActorType, AuditEvent

# Key names that must never appear in audit values (substring, case-insensitive).
# A guard against careless logging, not proof that no secret is stored.
FORBIDDEN_KEY_PARTS = ("token", "otp", "code", "phone", "secret", "password")


class AuditError(Exception):
    pass


def _check_keys(value):
    if isinstance(value, dict):
        for key, inner in value.items():
            lowered = str(key).lower()
            if any(part in lowered for part in FORBIDDEN_KEY_PARTS):
                raise AuditError(f"Audit values may not contain the key {key!r}")
            _check_keys(inner)
    elif isinstance(value, (list, tuple)):
        for item in value:
            _check_keys(item)


def record_event(
    *,
    actor_type,
    actor_id,
    action_type,
    target_type,
    target_id,
    justification=None,
    prior_value=None,
    new_value=None,
):
    """Append one audit row. Call it inside the same atomic() block as the action."""
    if not transaction.get_connection().in_atomic_block:
        raise AuditError("record_event must run inside transaction.atomic()")
    if actor_type not in ActorType.values:
        raise AuditError(f"Unknown actor type: {actor_type!r}")
    if actor_type == ActorType.SYSTEM and actor_id is not None:
        raise AuditError("A system event must not have an actor id")
    if actor_type != ActorType.SYSTEM and actor_id is None:
        raise AuditError("An admin or user event needs an actor id")
    _check_keys(prior_value)
    _check_keys(new_value)
    return AuditEvent.objects.create(
        actor_type=actor_type,
        actor_id=actor_id,
        action_type=action_type,
        target_type=target_type,
        target_id=target_id,
        justification=justification,
        prior_value=prior_value,
        new_value=new_value,
    )
