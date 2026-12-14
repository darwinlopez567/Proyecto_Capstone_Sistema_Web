# Reglas de contraseña segura que usa Django al cambiar o recuperar la contraseña.

import re

from django.core.exceptions import ValidationError


class PasswordComplexityValidator:
    rules = (
        (r"[A-ZÁÉÍÓÚÑ]", "password_no_upper", "al menos una letra mayúscula"),
        (r"[a-záéíóúñ]", "password_no_lower", "al menos una letra minúscula"),
        (r"\d", "password_no_digit", "al menos un número"),
        (r"[^\w\s]|_", "password_no_symbol", "al menos un símbolo (por ejemplo ! @ # $ %)"),
    )

    def validate(self, password, user=None):
        errors = [
            ValidationError(f"La contraseña debe tener {text}.", code=code)
            for pattern, code, text in self.rules
            if not re.search(pattern, password)
        ]
        if errors:
            raise ValidationError(errors)

    def get_help_text(self):
        return "Debe tener una mayúscula, una minúscula, un número y un símbolo."


class DifferentFromCurrentValidator:
    def validate(self, password, user=None):
        if user is not None and user.pk and user.has_usable_password() and user.check_password(password):
            raise ValidationError(
                "La nueva contraseña no puede ser igual a la anterior.", code="password_reused"
            )

    def get_help_text(self):
        return "No puede repetir la contraseña anterior."
