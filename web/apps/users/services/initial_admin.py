# Administrador inicial: al instalar el sistema no hay usuarios, así que se crea
# uno con el correo y la contraseña temporal del .env. En el primer ingreso se
# le pide cambiar la contraseña.

from django.contrib.auth import get_user_model

from core.interfaces import AuditEntry, AuditLogger
from core.modules import Module
from core.permissions import Role


class InitialAdminService:
    def __init__(self, audit: AuditLogger):
        self.audit = audit

    def ensure(self, email: str, password: str):
        """Crea el administrador si no existe ninguno; devuelve el usuario creado o None."""
        email = (email or "").strip().lower()
        if not email or not password:
            return None
        users = get_user_model().objects
        if users.filter(role=Role.ADMIN).exists() or users.filter(email__iexact=email).exists():
            return None
        admin = users.create_user(
            email=email,
            password=password,
            first_name="Administrador",
            last_name="del sistema",
            role=Role.ADMIN,
            must_change_password=True,
        )
        entry = AuditEntry(None, Module.USERS, "crear_administrador_inicial", "usuario", str(admin.pk))
        self.audit.log(entry)
        return admin
