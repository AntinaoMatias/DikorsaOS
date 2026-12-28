import uuid
from django.conf import settings
from django.db import models
from django.utils import timezone


class AuditLog(models.Model):
    class Action(models.TextChoices):
        LOGIN = "LOGIN", "Inicio de sesión"
        CREATE = "CREATE", "Creación"
        UPDATE = "UPDATE", "Actualización"
        DELETE = "DELETE", "Eliminación"
        ROLLBACK = "ROLLBACK", "Reversión"

    id = models.CharField(max_length=80, primary_key=True, default=uuid.uuid4, editable=False)
    # default=timezone.now (en vez de auto_now_add) para preservar fechas reales al importar desde D1
    timestamp = models.DateTimeField(default=timezone.now, db_index=True)

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="audit_logs",
    )
    actor_name = models.CharField(max_length=120, default="Sistema")
    actor_role = models.CharField(max_length=30, blank=True, default="")

    action = models.CharField(max_length=20, choices=Action.choices, db_index=True)
    entity_name = models.CharField(max_length=150)
    entity_id = models.CharField(max_length=120, blank=True, default="", db_index=True)

    # Campos opcionales para cumplir minimización de datos (Ley 21.719)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    device_info = models.CharField(max_length=60, blank=True, default="")
    location = models.CharField(max_length=120, blank=True, default="")
    devline_status = models.CharField(max_length=40, blank=True, default="")
    user_agent = models.CharField(max_length=255, blank=True, default="")

    old_values = models.JSONField(blank=True, null=True)
    new_values = models.JSONField(blank=True, null=True)
    rollback_target = models.ForeignKey(
        "self",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="reverted_by",
    )

    class Meta:
        db_table = "dikorsaos_audit_logs"
        ordering = ["-timestamp"]
        indexes = [
            models.Index(fields=["action", "-timestamp"]),
            models.Index(fields=["entity_name", "entity_id"]),
        ]

    def __str__(self):
        return f"[{self.action}] {self.entity_name} por {self.actor_name}"
