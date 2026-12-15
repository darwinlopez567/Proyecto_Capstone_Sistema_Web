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
    "crear_usuario": ("Creó usuario", "amber"),
    "editar_usuario": ("Editó usuario", "blue"),
    "cambiar_permisos": ("Cambió permisos", "blue"),
    "desactivar_usuario": ("Desactivó usuario", "red"),
    "activar_usuario": ("Activó usuario", "green"),
    "rechazar_desbloqueo": ("Rechazó desbloqueo", "red"),
    "reenviar_contrasena": ("Reenvió contraseña temporal", "amber"),
    "procesar_carga": ("Procesó carga", "green"),
}


def action_label(action: str) -> str:
    return ACTIONS.get(action, (action.replace("_", " ").capitalize(), ""))[0]


def action_tone(action: str) -> str:
    return ACTIONS.get(action, ("", "purple"))[1] or "purple"
