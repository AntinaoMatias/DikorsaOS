from django.db import models

# Create your models here.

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