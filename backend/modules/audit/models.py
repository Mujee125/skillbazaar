import uuid

from django.db import models
from django.db.models import Q
from django.db.models.functions import Now


class ActorType(models.TextChoices):
    ADMIN = "admin"
    USER = "user"
    SYSTEM = "system"


class AuditEvent(models.Model):
    """One line in the ledger book. Ids only, no ForeignKey (module rule 3).

    Never put tokens, OTP codes or raw phone numbers in prior_value/new_value.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    actor_type = models.CharField(max_length=10, choices=ActorType.choices)
    actor_id = models.UUIDField(null=True, blank=True)
    action_type = models.CharField(max_length=60)
    target_type = models.CharField(max_length=40)
    target_id = models.UUIDField()
    justification = models.TextField(null=True, blank=True)
    prior_value = models.JSONField(null=True, blank=True)
    new_value = models.JSONField(null=True, blank=True)
    created_at = models.DateTimeField(db_default=Now(), editable=False)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=(
                    Q(actor_type="system", actor_id__isnull=True)
                    | (~Q(actor_type="system") & Q(actor_id__isnull=False))
                ),
                name="audit_actor_id_matches_type",
            ),
            models.CheckConstraint(
                condition=Q(actor_type__in=["admin", "user", "system"]),
                name="audit_actor_type_valid",
            ),
        ]
        indexes = [
            models.Index(fields=["actor_id", "created_at"]),
            models.Index(fields=["target_type", "target_id"]),
        ]
