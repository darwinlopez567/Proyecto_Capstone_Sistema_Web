# Nombre visible y color de cada acción que se guarda en la bitácora.

ACTIONS = {
    "inicio_sesion": ("Inició sesión", "green"),
    "cierre_sesion": ("Cerró sesión", "purple"),
    "cierre_por_inactividad": ("Sesión cerrada por inactividad", "purple"),
    "intento_fallido": ("Intento fallido", "amber"),
    "cuenta_bloqueada": ("Cuenta bloqueada", "red"),
    "solicitud_desbloqueo": ("Solicitó desbloqueo", "amber"),
    "desbloqueo_cuenta": ("Desbloqueó cuenta", "green"),
    "cambio_contrasena": ("Cambió contraseña", "blue"),
    "solicitud_recuperacion": ("Solicitó recuperar contraseña", "amber"),
    "recuperacion_contrasena": ("Recuperó contraseña", "blue"),
    "crear_administrador_inicial": ("Creó el administrador inicial", "amber"),
    "crear_usuario": ("Creó usuario", "amber"),
    "editar_usuario": ("Editó usuario", "blue"),
    "cambiar_permisos": ("Cambió permisos", "blue"),
    "desactivar_usuario": ("Desactivó usuario", "red"),
    "activar_usuario": ("Activó usuario", "green"),
    "rechazar_desbloqueo": ("Rechazó desbloqueo", "red"),
    "reenviar_contrasena": ("Reenvió contraseña temporal", "amber"),
    "procesar_carga": ("Procesó carga", "green"),
    "crear_catalogo": ("Creó elemento de catálogo", "amber"),
    "editar_catalogo": ("Editó elemento de catálogo", "blue"),
    "desactivar_catalogo": ("Desactivó elemento de catálogo", "red"),
    "activar_catalogo": ("Activó elemento de catálogo", "green"),
    "activar_estructura": ("Activó versión de estructura", "green"),
    "desactivar_estructura": ("Desactivó estructura", "red"),
    "importar_estructura": ("Cargó columnas desde Excel", "blue"),
    "exportar_bitacora": ("Descargó informe de bitácora", "blue"),
    "nombres_powerbi": ("Cambió nombres para Power BI", "blue"),
}


def action_label(action: str) -> str:
    return ACTIONS.get(action, (action.replace("_", " ").capitalize(), ""))[0]


def action_tone(action: str) -> str:
    return ACTIONS.get(action, ("", "purple"))[1] or "purple"
