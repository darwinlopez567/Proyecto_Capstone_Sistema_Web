from django import forms

from core.module_permissions import ASSIGNABLE, Action, normalize
from core.modules import Module


class PermissionsForm(forms.Form):
    """Matriz de permisos: una casilla por módulo y acción que aplica."""

    def __init__(self, *args, permissions: dict[str, set[str]], **kwargs):
        super().__init__(*args, **kwargs)
        for module, actions in ASSIGNABLE.items():
            for action in actions:
                name = self.field_name(module, action)
                initial = action in permissions.get(module, ())
                self.fields[name] = forms.BooleanField(
                    label=Action(action).label, required=False, initial=initial
                )

    @staticmethod
    def field_name(module: str, action: str) -> str:
        return f"{module}__{action}"

    def rows(self) -> list[dict]:
        rows = []
        for module, actions in ASSIGNABLE.items():
            cells = [self[self.field_name(module, a)] if a in actions else None for a in Action]
            rows.append({"label": Module(module).label, "cells": cells})
        return rows

    def permissions(self) -> dict[str, set[str]]:
        chosen: dict[str, set[str]] = {}
        for module, actions in ASSIGNABLE.items():
            selected = {a for a in actions if self.cleaned_data.get(self.field_name(module, a))}
            if selected:
                chosen[module] = selected
        return normalize(chosen)
