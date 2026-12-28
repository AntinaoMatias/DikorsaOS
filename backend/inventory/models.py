from django.conf import settings
from django.db import models


class Brand(models.Model):
    """Espejo de Devline accion=marcas (usa mismo ID de Devline)."""
    id = models.PositiveIntegerField(primary_key=True)
    nombre = models.CharField(max_length=150, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "dikorsaos_brands"
        ordering = ["nombre"]

    def __str__(self):
        return self.nombre


class VehicleModel(models.Model):
    """Espejo de Devline accion=modelos (usa mismo ID de Devline)."""
    id = models.PositiveIntegerField(primary_key=True)
    marca = models.ForeignKey(
        Brand,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="modelos",
    )
    nombre = models.CharField(max_length=200, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "dikorsaos_vehicle_models"
        ordering = ["nombre"]

    def __str__(self):
        return self.nombre


class ProductType(models.Model):
    """Espejo de Devline accion=tipos (usa mismo ID de Devline)."""
    id = models.PositiveIntegerField(primary_key=True)
    modelo = models.ForeignKey(
        VehicleModel,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="tipos",
    )
    nombre = models.CharField(max_length=200, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "dikorsaos_product_types"
        ordering = ["nombre"]

    def __str__(self):
        return self.nombre


class Supplier(models.Model):
    """Espejo de Devline accion=proveedores (usa mismo ID de Devline)."""
    id = models.PositiveIntegerField(primary_key=True)
    nombre = models.CharField(max_length=200, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "dikorsaos_suppliers"
        ordering = ["nombre"]

    def __str__(self):
        return self.nombre


class Product(models.Model):
    """Espejo principal de productos Devline (reporte_inv_cantidad).

    Nota de auditoría real (5.329 filas):
    - Hay 1 fila con NOMBRE vacío (MD711), por eso blank=True, default="".
    - PRECIO VENTA trae 6 decimales, 2 'NaN' y 2 ''; usar DecimalField(12, 2)
      y convertir NaN/'' -> 0 en el parser de sincronización.
    - Existen 11 CODIGO PROD duplicados en Devline; decidir en sync si se
      fusiona (suma stock / elige fila más reciente) o se cambia a PK autoincremental.
    """
    codigo = models.CharField(max_length=80, primary_key=True)
    codigo_normalizado = models.CharField(max_length=80, blank=True, default="", db_index=True)
    nombre = models.CharField(max_length=255, blank=True, default="", db_index=True)
    aplicacion = models.TextField(blank=True, default="")
    ubicacion = models.CharField(max_length=120, blank=True, default="", db_index=True)
    stock = models.IntegerField(default=0)
    precio_compra = models.DecimalField(max_digits=12, decimal_places=0, default=0)
    precio_venta = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    cod_original = models.CharField(max_length=120, blank=True, default="", db_index=True)
    cod_proveedor = models.CharField(max_length=120, blank=True, default="", db_index=True)

    marca = models.ForeignKey(Brand, on_delete=models.SET_NULL, null=True, blank=True, related_name="productos")
    modelo = models.ForeignKey(VehicleModel, on_delete=models.SET_NULL, null=True, blank=True, related_name="productos")
    tipo = models.ForeignKey(ProductType, on_delete=models.SET_NULL, null=True, blank=True, related_name="productos")
    proveedor = models.ForeignKey(Supplier, on_delete=models.SET_NULL, null=True, blank=True, related_name="productos")

    nombre_marca = models.CharField(max_length=150, blank=True, default="")
    nombre_modelo = models.CharField(max_length=200, blank=True, default="")
    tipo_label = models.CharField(max_length=200, blank=True, default="")

    raw_json = models.JSONField(blank=True, null=True)
    is_active = models.BooleanField(default=True, db_index=True)
    # Permite excluir productos nuevos (< exclude_new_days, ej. 90 días) en Alertas
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    synced_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "dikorsaos_products"
        indexes = [
            models.Index(fields=["ubicacion"]),
            models.Index(fields=["nombre"]),
            models.Index(fields=["codigo_normalizado"]),
        ]

    def save(self, *args, **kwargs):
        self.codigo_normalizado = (self.codigo or "").replace("-", "").strip().upper()
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.codigo} - {self.nombre}"


class ProductApplication(models.Model):
    """Espejo de Devline accion=carga_aplicaciones (modelos compatibles por código).

    Auditoría real: 5.721 filas, 5.721 id_aplicacion numéricos únicos.
    """
    id_aplicacion = models.PositiveIntegerField(primary_key=True)
    codigo_producto = models.CharField(max_length=80, db_index=True)
    product = models.ForeignKey(
        Product,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="aplicaciones_compatibles",
    )
    nombre_modelo = models.CharField(max_length=120, db_index=True)
    synced_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "dikorsaos_product_applications"
        ordering = ["codigo_producto", "nombre_modelo"]
        indexes = [
            models.Index(fields=["codigo_producto", "nombre_modelo"]),
        ]

    def __str__(self):
        return f"{self.codigo_producto} -> {self.nombre_modelo}"


class SalesRecord(models.Model):
    """Espejo de solo lectura de Devline grid_ventas_por_usuario.

    Nota de auditoría real (441 filas):
    - cantidad_producto puede ser negativa (ej. -1), por eso IntegerField.
    - porc_margen y margen pueden ser negativos (ej. -53%, $-17.887).
    - 119 filas vienen con 'SIN_CODIGO', por eso product es nullable.
    - Hay 2 filas idénticas reales en la respuesta; dedupe_hash debe incluir
      un índice de ocurrencia dentro del mismo lote/fecha/clave para no colisionar.
    """
    fecha = models.DateField(db_index=True)
    vendedor_cod = models.CharField(max_length=50, default="todos", db_index=True)
    codigo_producto = models.CharField(max_length=80, db_index=True)
    product = models.ForeignKey(
        Product,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="ventas",
    )
    nombre_producto = models.CharField(max_length=255)
    cantidad_producto = models.IntegerField(default=1)
    cantidad_descuento = models.DecimalField(max_digits=5, decimal_places=2, default=0)
    valor = models.DecimalField(max_digits=12, decimal_places=0, default=0)
    costo_venta = models.DecimalField(max_digits=12, decimal_places=0, default=0)
    iva_venta = models.DecimalField(max_digits=12, decimal_places=0, default=0)
    porc_margen = models.DecimalField(max_digits=6, decimal_places=2, default=0)
    margen = models.DecimalField(max_digits=12, decimal_places=0, default=0)
    dedupe_hash = models.CharField(max_length=64, unique=True)
    raw_json = models.JSONField(blank=True, null=True)
    synced_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "dikorsaos_sales_records"
        ordering = ["-fecha", "-id"]
        indexes = [
            models.Index(fields=["fecha", "vendedor_cod"]),
            models.Index(fields=["codigo_producto", "fecha"]),
        ]

    def __str__(self):
        return f"{self.fecha} | {self.codigo_producto} (${self.valor})"


class SyncLog(models.Model):
    """Registro de cada sincronización contra los endpoints de Devline."""
    class Status(models.TextChoices):
        OK = "OK", "Correcto"
        ERROR = "ERROR", "Error"
        PARTIAL = "PARTIAL", "Parcial"

    endpoint = models.CharField(max_length=80, db_index=True)
    status = models.CharField(max_length=15, choices=Status.choices, db_index=True)
    records_fetched = models.PositiveIntegerField(default=0)
    records_saved = models.PositiveIntegerField(default=0)
    error_message = models.TextField(blank=True, default="")
    started_at = models.DateTimeField(auto_now_add=True, db_index=True)
    finished_at = models.DateTimeField(blank=True, null=True)

    class Meta:
        db_table = "dikorsaos_sync_logs"
        ordering = ["-started_at"]

    def __str__(self):
        return f"[{self.status}] {self.endpoint} ({self.records_saved}/{self.records_fetched})"


class MetaKV(models.Model):
    """Configuración global (ej. label_width_mm='90', label_height_mm='30', sessions_revoked_at_ms)."""
    key = models.CharField(max_length=100, primary_key=True)
    value = models.TextField(blank=True, default="")
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "dikorsaos_meta_kv"

    def __str__(self):
        return f"{self.key} = {self.value[:40]}"


class InventoryCount(models.Model):
    """Sección de conteo físico de bodega (equivalente a D1 inventory_counts)."""
    class Status(models.TextChoices):
        EN_PROCESO = "en_proceso", "En proceso"
        PENDIENTE = "pendiente", "Pendiente de validación"
        VALIDADO = "validado", "Validado"

    ubicacion = models.CharField(max_length=120, db_index=True)
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.EN_PROCESO,
        db_index=True,
    )
    assigned_to = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="assigned_counts",
    )
    assigned_to_name = models.CharField(max_length=150, blank=True, default="")
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="created_counts",
    )
    submitted_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="submitted_counts",
    )
    submitted_at = models.DateTimeField(null=True, blank=True)
    validated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="validated_counts",
    )
    validated_at = models.DateTimeField(null=True, blank=True)
    estimated_total = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    missing_json = models.JSONField(default=list, blank=True)
    return_note = models.TextField(blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "dikorsaos_inventory_counts"
        ordering = ["-updated_at"]
        indexes = [
            models.Index(fields=["status", "ubicacion"]),
        ]

    def __str__(self):
        return f"{self.ubicacion} ({self.status})"


class InventoryCountItem(models.Model):
    """Ítem contado dentro de una sección de inventario físico."""
    section = models.ForeignKey(
        InventoryCount,
        on_delete=models.CASCADE,
        related_name="items",
    )
    product = models.ForeignKey(
        Product,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="count_items",
    )
    codigo = models.CharField(max_length=80, db_index=True)
    qty = models.IntegerField(default=0)
    stock_sistema = models.IntegerField(default=0)
    prev_loc = models.CharField(max_length=120, blank=True, default="")
    fix_invalid_loc = models.BooleanField(default=False)
    # Preserva el orden de inserción (.push()) en borradores
    orden = models.PositiveIntegerField(default=0)

    class Meta:
        db_table = "dikorsaos_inventory_count_items"
        ordering = ["orden", "id"]

    def __str__(self):
        return f"{self.codigo} x{self.qty} ({self.section.ubicacion})"


class OutOfLocationFlag(models.Model):
    """Avisos 'Fuera de ubicación' (equivalente a D1 out_of_location_flags)."""
    codigo = models.CharField(max_length=80, db_index=True)
    product = models.ForeignKey(
        Product,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="out_of_location_flags",
    )
    ubicacion_origen = models.CharField(max_length=120)
    section = models.ForeignKey(
        InventoryCount,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="flags",
    )
    marked_by = models.CharField(max_length=150, blank=True, default="")
    marked_at = models.DateTimeField(auto_now_add=True)
    is_active = models.BooleanField(default=True, db_index=True)
    cleared_by = models.CharField(max_length=150, blank=True, default="")
    cleared_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "dikorsaos_out_of_location_flags"
        ordering = ["-marked_at"]
        indexes = [
            models.Index(fields=["codigo", "is_active"]),
        ]

    def __str__(self):
        estado = "activo" if self.is_active else "quitado"
        return f"{self.codigo} fuera de {self.ubicacion_origen} ({estado})"


class AlertCriteria(models.Model):
    """Parámetros globales de Alertas (equivalente a D1 meta_kv alerts_criteria_v1)."""
    star_min_12m = models.PositiveIntegerField(default=12)
    include_common = models.BooleanField(default=False)
    common_min_12m = models.PositiveIntegerField(default=4)
    exclude_new_days = models.PositiveIntegerField(default=90)
    overstock_months = models.PositiveIntegerField(default=6)
    snooze_days = models.PositiveIntegerField(default=15)
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="updated_alert_criteria",
    )
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "dikorsaos_alert_criteria"

    def __str__(self):
        return f"Criterios Alertas (⭐>={self.star_min_12m}, snooze {self.snooze_days}d)"


class AlertOrderSnooze(models.Model):
    """Botón 'Ya pedí' en Alertas (equivalente a D1 meta_kv alerts_snoozed_v1)."""
    codigo = models.CharField(max_length=80, unique=True)
    product = models.ForeignKey(
        Product,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="alert_snoozes",
    )
    nombre = models.CharField(max_length=255, blank=True, default="")
    ordered_by = models.CharField(max_length=150, blank=True, default="")
    ordered_at = models.DateTimeField(auto_now_add=True)
    days = models.PositiveIntegerField(default=15)
    until_at = models.DateTimeField(db_index=True)

    class Meta:
        db_table = "dikorsaos_alert_snoozes"
        ordering = ["-ordered_at"]

    def __str__(self):
        return f"{self.codigo} silenciado hasta {self.until_at:%Y-%m-%d}"


class ProductLiquidation(models.Model):
    """Exclusión manual permanente de alertas y precio de liquidación (alerts_liquidation_v1)."""
    codigo = models.CharField(max_length=80, unique=True)
    product = models.ForeignKey(
        Product,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="liquidations",
    )
    nombre = models.CharField(max_length=255, blank=True, default="")
    costo = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True)
    margen_pct = models.DecimalField(max_digits=6, decimal_places=2, null=True, blank=True)
    precio_liquidacion = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True)
    marked_by = models.CharField(max_length=150, blank=True, default="")
    marked_at = models.DateTimeField(auto_now_add=True)
    is_active = models.BooleanField(default=True, db_index=True)

    class Meta:
        db_table = "dikorsaos_product_liquidations"
        ordering = ["-marked_at"]

    def __str__(self):
        return f"Liquidación: {self.codigo} (${self.precio_liquidacion or 0})"
