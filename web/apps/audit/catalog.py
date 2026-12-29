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
    "registrar_carga": ("Registró carga", "amber"),
    "descartar_carga": ("Descartó carga pendiente", "red"),
    "declarar_sin_datos": ("Declaró un periodo sin datos", "blue"),
    "anular_sin_datos": ("Anuló un periodo sin datos", "red"),
    "ejecutar_carga": ("Mandó a ejecutar una carga", "blue"),
    "descargar_errores": ("Descargó archivo de errores", "blue"),
    "enviar_errores": ("Envió archivo de errores por correo", "purple"),
    "procesar_carga": ("Procesó carga", "green"),
    "descargar_original": ("Descargó archivo original", "blue"),
    "configurar_entregas": ("Configuró el calendario de entregas", "blue"),
    "crear_catalogo": ("Creó elemento de catálogo", "amber"),
    "editar_catalogo": ("Editó elemento de catálogo", "blue"),
    "desactivar_catalogo": ("Desactivó elemento de catálogo", "red"),
    "activar_catalogo": ("Activó elemento de catálogo", "green"),
    "activar_estructura": ("Activó versión de estructura", "green"),
    "desactivar_estructura": ("Desactivó estructura", "red"),
    "importar_estructura": ("Cargó columnas desde Excel", "blue"),
    "exportar_bitacora": ("Descargó informe de bitácora", "blue"),
    "nombres_powerbi": ("Cambió nombres para Power BI", "blue"),
    "crear_borrador_reglas": ("Abrió borrador de reglas", "blue"),
    "crear_regla": ("Creó regla", "amber"),
    "editar_regla": ("Editó regla", "blue"),
    "activar_regla": ("Activó regla", "green"),
    "desactivar_regla": ("Desactivó regla", "red"),
    "eliminar_regla": ("Quitó regla del borrador", "red"),
    "publicar_reglas": ("Publicó versión de reglas", "green"),
    "activar_reglas": ("Activó versión de reglas", "green"),
    "descartar_borrador_reglas": ("Descartó borrador de reglas", "red"),
    "crear_limite": ("Creó límite", "amber"),
    "editar_limite": ("Editó límite", "blue"),
    "eliminar_limite": ("Eliminó límite", "red"),
    "revertir_cambio": ("Revirtió un cambio", "amber"),
}


def action_label(action: str) -> str:
    return ACTIONS.get(action, (action.replace("_", " ").capitalize(), ""))[0]


def action_tone(action: str) -> str:
    return ACTIONS.get(action, ("", "purple"))[1] or "purple"
