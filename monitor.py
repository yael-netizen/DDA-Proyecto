"""Monitoreo básico: bitácora en archivo y contadores de uso, errores y latencia."""
import logging
import threading
import time
from collections import Counter, deque
from logging.handlers import RotatingFileHandler

import config


def configurar_bitacora():
    config.CARPETA_LOGS.mkdir(parents=True, exist_ok=True)
    log = logging.getLogger("soporte_ti")
    if not log.handlers:
        log.setLevel(logging.INFO)
        formato = logging.Formatter("%(asctime)s | %(levelname)s | %(message)s")
        archivo = RotatingFileHandler(config.CARPETA_LOGS / "app.log", maxBytes=500_000,
                                      backupCount=2, encoding="utf-8")
        archivo.setFormatter(formato)
        consola = logging.StreamHandler()
        consola.setFormatter(formato)
        log.addHandler(archivo)
        log.addHandler(consola)
    return log


class Monitor:
    """Contadores en memoria. No guarda el contenido de los mensajes ni de las fotos."""

    def __init__(self):
        self.inicio = time.time()
        self._lock = threading.Lock()
        self.peticiones = Counter()
        self.errores = Counter()
        self.latencias = deque(maxlen=500)
        self.ultimos_errores = deque(maxlen=15)
        self.acciones = Counter()

    def registrar(self, ruta, codigo, segundos, detalle=None):
        with self._lock:
            self.peticiones[ruta] += 1
            self.latencias.append(segundos * 1000)
            if codigo >= 400:
                self.errores[ruta] += 1
                self.ultimos_errores.append({"hora": time.strftime("%H:%M:%S"), "ruta": ruta,
                                             "codigo": codigo, "detalle": detalle or ""})

    def contar_accion(self, accion):
        with self._lock:
            self.acciones[accion] += 1

    def resumen(self):
        with self._lock:
            lat = sorted(self.latencias)
            total = sum(self.peticiones.values())
            n_err = sum(self.errores.values())
            return {
                "tiempo_activo_s": int(time.time() - self.inicio),
                "peticiones_total": total,
                "errores_total": n_err,
                "tasa_error": round(n_err / total, 3) if total else 0.0,
                "latencia_media_ms": round(sum(lat) / len(lat), 1) if lat else 0.0,
                "latencia_p95_ms": round(lat[int(0.95 * (len(lat) - 1))], 1) if lat else 0.0,
                "peticiones_por_ruta": dict(self.peticiones),
                "errores_por_ruta": dict(self.errores),
                "acciones_del_agente": dict(self.acciones),
                "ultimos_errores": list(self.ultimos_errores),
            }
