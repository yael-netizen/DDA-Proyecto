"""Base de conocimiento: respuestas directas y planes de diagnóstico por intención."""

RESPUESTAS_DIRECTAS = {
    "saludo": ["¡Hola! Soy el asistente de soporte de TI. ¿En qué te puedo ayudar?",
               "¡Buen día! Cuéntame tu problema técnico y te ayudo."],
    "ayuda": ["Puedo ayudarte con: contraseñas, VPN, internet/Wi-Fi, impresoras, instalación de "
              "software, correo, equipo lento, pantallas, horario de soporte o crear un ticket. "
              "También puedes enviarme la foto de tu equipo."],
    "horario": ["El soporte de TI atiende de lunes a viernes de 8:00 a 18:00 h."],
    "agradecimiento": ["¡Con gusto! ¿Necesitas algo más?"],
    "despedida": ["¡Hasta luego! Que tengas un excelente día."],
}

SIN_ENTENDER = ("No logré entender tu consulta. Puedes escribir 'ayuda' para ver los temas que "
                "atiendo o enviarme una foto del equipo.")

# Plan de diagnóstico (pasos ordenados) para cada intención técnica
PLANES = {
    "contrasena": [
        "Entra al portal de autoservicio, elige 'Olvidé mi contraseña' y sigue los pasos de verificación.",
        "Si la cuenta sigue bloqueada, espera 15 minutos (el bloqueo por intentos fallidos se libera solo) "
        "e intenta de nuevo con la contraseña nueva.",
    ],
    "vpn": [
        "Revisa que tengas conexión a internet y cierra y abre el cliente VPN.",
        "Verifica tu usuario y contraseña corporativos y que la contraseña no haya expirado.",
        "Reinicia el equipo e intenta conectar de nuevo; si cambias de red (casa u otra), prueba otra red.",
    ],
    "wifi": [
        "Apaga y enciende el Wi-Fi de tu equipo, olvida la red y vuelve a conectarte.",
        "Revisa que el router tenga sus luces encendidas; si no, reinícialo 30 segundos desconectándolo de la corriente.",
        "Comprueba si otros equipos tienen internet; si ninguno tiene, el problema es del servicio.",
    ],
    "impresora": [
        "Revisa que la impresora esté encendida, con papel y tóner, y que sea la predeterminada en tu equipo.",
        "Cancela la cola de impresión y vuelve a imprimir.",
        "Apaga la impresora un minuto y enciéndela; verifica que no marque errores en su pantalla.",
    ],
    "software": [
        "La instalación de software se solicita por ticket, indicando el nombre del programa y el motivo.",
        "Solo se instalan programas autorizados por TI; si no está en el catálogo, se evalúa la solicitud.",
    ],
    "correo": [
        "Cierra y vuelve a abrir Outlook y revisa que tu buzón no esté lleno.",
        "Revisa que el modo 'Trabajar sin conexión' esté desactivado y que tu contraseña no haya expirado.",
    ],
    "equipo_lento": [
        "Reinicia el equipo y cierra los programas que no uses.",
        "Libera espacio en disco (al menos 10 % libre) y revisa en el Administrador de tareas qué programa consume más memoria.",
        "Instala las actualizaciones pendientes del sistema y vuelve a reiniciar.",
    ],
    "pantalla": [
        "Revisa que el monitor esté encendido y que los cables de energía y de video (HDMI o DisplayPort) estén bien conectados.",
        "Prueba con otro cable o puerto de video.",
        "Conecta el monitor a otro equipo para descartar una falla del propio monitor.",
    ],
}

# Relación entre la clase detectada en la imagen y la intención de soporte
CLASE_A_INTENCION = {"impresora": "impresora", "router": "wifi",
                     "laptop": "equipo_lento", "monitor": "pantalla"}
INTENCION_A_CLASE = {v: k for k, v in CLASE_A_INTENCION.items()}
NOMBRE_EQUIPO = {"impresora": "una impresora", "router": "un router",
                 "laptop": "una laptop", "monitor": "un monitor"}

INTENCIONES_REACTIVAS = {"saludo", "ayuda", "horario", "agradecimiento", "despedida"}
INTENCIONES_DE_EQUIPO = set(INTENCION_A_CLASE)          # dependen de un equipo físico
INTENCIONES_TECNICAS = set(PLANES)                       # tienen plan de diagnóstico
