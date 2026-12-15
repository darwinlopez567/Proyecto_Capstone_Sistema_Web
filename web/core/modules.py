# Módulos del sistema: el código se guarda en la bitácora y en los permisos.

from django.db import models


class Module(models.TextChoices):
    ACCESS = "acceso", "Acceso seguro"
    USERS = "usuarios", "Usuarios y permisos"
    STRUCTURES = "estructuras", "Estructuras"
    RULES = "reglas", "Reglas de validación"
    UPLOADS = "carga", "Carga y ejecución ELT"
    ERRORS = "errores", "Archivos con errores"
    HISTORY = "historico", "Histórico y reproceso"
    REOPENINGS = "reapertura", "Reapertura de periodos"
    MONITORING = "monitoreo", "Monitoreo y alertas"
    INDICATORS = "indicadores", "Indicadores"
    AUDIT = "auditoria", "Trazabilidad"
