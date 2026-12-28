from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    class Role(models.TextChoices):
        ADMIN = "admin", "Administrador"
        VENDEDOR = "vendedor", "Vendedor"
        BODEGUERO = "bodeguero", "Bodeguero"

    role = models.CharField(
        max_length=20,
        choices=Role.choices,
        default=Role.BODEGUERO,
        db_index=True,
    )

    # Control de sesiones ("Cerrar sesiones" y sincronización de rol/estado)
    sessions_revoked_at = models.DateTimeField(null=True, blank=True)
    token_version = models.PositiveIntegerField(default=1)

    # Preferencias de interfaz por usuario (antes en localStorage/D1)
    view_mode = models.CharField(max_length=20, default="cards")
    search_layout = models.CharField(max_length=20, default="auto")
    last_tab = models.CharField(max_length=40, default="search")
    inv_last_section = models.CharField(max_length=80, blank=True, default="")
    recent_searches = models.JSONField(default=list, blank=True)

    class Meta:
        db_table = "dikorsaos_users"


class RolePermission(models.Model):
    role = models.CharField(max_length=20, choices=User.Role.choices, unique=True)
    ver_ventas = models.BooleanField(default=True)
    ver_auditoria = models.BooleanField(default=True)
    gestionar_auditoria = models.BooleanField(default=False)
    exportar_datos = models.BooleanField(default=False)
    ajustes_avanzados = models.BooleanField(default=False)
    crear_productos = models.BooleanField(default=True)
    gestionar_entregas = models.BooleanField(default=True)

    # Permisos granulares agregados para paridad con Ubikate v1.2 (beta)
    ver_ubicaciones = models.BooleanField(default=False)
    gestionar_inventario = models.BooleanField(default=False)
    validar_inventario = models.BooleanField(default=False)
    ver_alertas = models.BooleanField(default=False)
    editar_criterios_alertas = models.BooleanField(default=False)
    quitar_fuera_ubicacion = models.BooleanField(default=False)
    cerrar_sesiones_globales = models.BooleanField(default=False)

    updated_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="updated_role_permissions",
    )
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "dikorsaos_role_permissions"

    def __str__(self):
        return f"Permisos: {self.role}"
