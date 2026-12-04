"""Módulo de visión por computadora: ResNet50 (ImageNet) + cabeza de clasificación entrenada."""
import io
import json
import threading

import numpy as np
from PIL import Image, UnidentifiedImageError

import config


class ErrorImagen(ValueError):
    """La imagen recibida no es válida (formato, tamaño o contenido)."""


class ModeloNoDisponible(RuntimeError):
    """Faltan los archivos del clasificador visual."""


class ClasificadorVisual:
    ARCHIVO_CABEZA = "cabeza_visual.npz"
    ARCHIVO_METRICAS = "metricas_visual.json"

    def __init__(self, carpeta=config.CARPETA_MODELO_VISUAL):
        self.carpeta = carpeta
        self._base = None
        self._lock = threading.Lock()
        self.clases = []
        self.metricas = None
        self.disponible = False
        ruta = self.carpeta / self.ARCHIVO_CABEZA
        if ruta.exists():
            datos = np.load(ruta, allow_pickle=False)
            self._pesos, self._sesgo = datos["pesos"], datos["sesgo"]
            self.clases = [str(c) for c in datos["clases"]]
            self.disponible = True
        ruta_m = self.carpeta / self.ARCHIVO_METRICAS
        if ruta_m.exists():
            self.metricas = json.loads(ruta_m.read_text(encoding="utf-8"))

    def _cargar_base(self):
        # La CNN base se carga la primera vez que llega una imagen (arranque más rápido y menos memoria)
        with self._lock:
            if self._base is None:
                from tensorflow import keras
                pesos = None if config.PESOS_RESNET.lower() == "none" else config.PESOS_RESNET
                self._base = keras.applications.ResNet50(
                    weights=pesos, include_top=False, input_shape=(224, 224, 3), pooling="avg")
        return self._base

    @staticmethod
    def validar(contenido):
        """Valida tamaño y formato; devuelve la imagen RGB lista para procesar."""
        if not contenido:
            raise ErrorImagen("La imagen está vacía.")
        if len(contenido) > config.MAX_BYTES_IMAGEN:
            raise ErrorImagen("La imagen supera el límite de 5 MB.")
        try:
            imagen = Image.open(io.BytesIO(contenido))
            formato = imagen.format
            imagen.load()
        except (UnidentifiedImageError, OSError):
            raise ErrorImagen("El archivo no es una imagen válida.")
        if formato not in config.FORMATOS_IMAGEN:
            raise ErrorImagen("Formato no admitido; usa JPG o PNG.")
        return imagen.convert("RGB")

    def predecir(self, contenido):
        """Devuelve (clase, confianza, probabilidades por clase)."""
        if not self.disponible:
            raise ModeloNoDisponible("El clasificador visual no está instalado en este despliegue.")
        imagen = self.validar(contenido)
        import tensorflow as tf
        from tensorflow import keras
        arreglo = tf.image.resize(np.asarray(imagen, dtype="float32"), (224, 224))
        arreglo = keras.applications.resnet50.preprocess_input(arreglo.numpy())
        base = self._cargar_base()
        rasgos = base.predict(arreglo[None, ...], verbose=0)[0]
        logits = rasgos @ self._pesos + self._sesgo
        e = np.exp(logits - logits.max())
        probas = e / e.sum()
        i = int(np.argmax(probas))
        return self.clases[i], float(probas[i]), {c: float(p) for c, p in zip(self.clases, probas)}
