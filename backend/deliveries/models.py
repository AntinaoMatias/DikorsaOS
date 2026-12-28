import uuid
from django.conf import settings
from django.db import models


class DeliveryItem(models.Model):
    class Status(models.TextChoices):
        POR_LLEGAR = "por_llegar", "Por llegar"
        EN_ENTREGA = "en_entrega", "En entrega"
        ENTREGADO = "entregado", "Entregado"

    class Origin(models.TextChoices):
        ETIQUETA = "etiqueta", "Etiqueta"
        ETIQUETA_ENTREGA = "etiqueta_entrega", "Etiqueta de entrega"
        MANUAL = "manual", "Manual"
        BUSQUEDA = "busqueda", "Búsqueda"
        DEVLINE = "devline", "Devline"

    id = models.CharField(max_length=64, primary_key=True, default=uuid.uuid4, editable=False)
    codigo = models.CharField(max_length=80, blank=True, default="", db_index=True)
    codigo_normalizado = models.CharField(max_length=80, blank=True, default="", db_index=True)
    product = models.ForeignKey(
        "inventory.Product",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="deliveries",
    )
    # Mostrado en negrita arriba de la tarjeta Kanban y al copiar para WhatsApp
    modelo = models.CharField(max_length=150, blank=True, default="")
    descripcion = models.CharField(max_length=255)
    proveedor = models.CharField(max_length=150, blank=True, default="")
    notas = models.TextField(blank=True, default="")
    cantidad = models.PositiveIntegerField(default=1)
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.EN_ENTREGA,
        db_index=True,
    )
    origen = models.CharField(max_length=20, choices=Origin.choices, default=Origin.MANUAL)

    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="created_deliveries",
    )
    created_by_name = models.CharField(max_length=120, default="Sistema")
    delivered_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="completed_deliveries",
    )
    delivered_by_name = models.CharField(max_length=120, blank=True, null=True)
    delivered_at = models.DateTimeField(blank=True, null=True)

    is_deleted = models.BooleanField(default=False, db_index=True)
    deleted_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="deleted_deliveries",
    )
    deleted_by_name = models.CharField(max_length=120, blank=True, null=True)
    deleted_at = models.DateTimeField(blank=True, null=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "dikorsaos_deliveries"
        ordering = ["-updated_at"]
        indexes = [
            models.Index(fields=["status", "-updated_at"]),
            models.Index(fields=["is_deleted", "status"]),
            models.Index(fields=["codigo_normalizado"]),
        ]

    def save(self, *args, **kwargs):
        self.codigo_normalizado = (self.codigo or "").replace("-", "").strip().upper()
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.descripcion} ({self.codigo}) - {self.status}"


class DeliveryStatusHistory(models.Model):
    """Línea de tiempo dentro de cada tarjeta de entrega."""
    delivery = models.ForeignKey(
        DeliveryItem,
        on_delete=models.CASCADE,
        related_name="history",
    )
    from_status = models.CharField(max_length=20, choices=DeliveryItem.Status.choices, blank=True, null=True)
    to_status = models.CharField(max_length=20, choices=DeliveryItem.Status.choices)
    changed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="delivery_status_changes",
    )
    changed_by_name = models.CharField(max_length=120, default="Sistema")
    note = models.CharField(max_length=255, blank=True, default="")
    changed_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        db_table = "dikorsaos_delivery_history"
        ordering = ["-changed_at"]

    def __str__(self):
        return f"{self.delivery_id}: {self.from_status or 'NUEVO'} -> {self.to_status}"
