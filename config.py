"""Configuración central del asistente de soporte técnico de TI."""
import os
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
CSV_INTENCIONES = RAIZ / "datos_intenciones.csv"
CARPETA_MODELO_VISUAL = Path(os.getenv("MODELO_VISUAL_DIR", RAIZ / "modelo_visual"))
CARPETA_LOGS = RAIZ / "logs"
CARPETA_DATOS = RAIZ / "data"
ARCHIVO_TICKETS = CARPETA_DATOS / "tickets.csv"

SEMILLA = 42

# Servicio REST (Flask)
API_HOST = os.getenv("API_HOST", "127.0.0.1")
API_PUERTO = int(os.getenv("API_PUERTO", "5001"))
API_URL = os.getenv("API_URL", f"http://{API_HOST}:{API_PUERTO}")

# Pesos de la CNN base. "imagenet" en producción; "none" solo para pruebas de integración sin red.
PESOS_RESNET = os.getenv("PESOS_RESNET", "imagenet")

# Límites de validación de entradas
MAX_CARACTERES_TEXTO = 500
MAX_BYTES_IMAGEN = 5 * 1024 * 1024
FORMATOS_IMAGEN = {"JPEG", "PNG"}
MAX_SESIONES = 300

# Umbrales de decisión del agente
UMBRAL_IMAGEN = 0.60
UMBRAL_TEXTO = 0.45
