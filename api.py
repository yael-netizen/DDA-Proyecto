"""API REST (Flask) con los servicios de inferencia del asistente de soporte de TI."""
import time
import uuid
from collections import OrderedDict

from flask import Flask, jsonify, request
from werkzeug.exceptions import HTTPException

import config
from agente import AgenteSoporte, nuevo_estado
from monitor import Monitor, configurar_bitacora
from nlp import ClasificadorIntenciones
from vision import ClasificadorVisual, ErrorImagen, ModeloNoDisponible

log = configurar_bitacora()


class ErrorPeticion(Exception):
    def __init__(self, mensaje, codigo=400):
        super().__init__(mensaje)
        self.mensaje, self.codigo = mensaje, codigo


def crear_app():
    app = Flask(__name__)
    app.json.ensure_ascii = False
    app.config["MAX_CONTENT_LENGTH"] = config.MAX_BYTES_IMAGEN + 512 * 1024
    monitor = Monitor()
    texto_clf = ClasificadorIntenciones()
    visual_clf = ClasificadorVisual()
    agente = AgenteSoporte(texto_clf, visual_clf)
    sesiones = OrderedDict()
    log.info("API lista | modelo_texto=%s | modelo_visual=%s", texto_clf.metricas["modelo"],
             "disponible" if visual_clf.disponible else "NO disponible")

    # ------------------------------------------------------------ utilidades
    def leer_texto(requerido):
        texto = (request.form.get("texto") or (request.get_json(silent=True) or {}).get("texto") or "").strip()
        if requerido and not texto:
            raise ErrorPeticion("El campo 'texto' es obligatorio.")
        if len(texto) > config.MAX_CARACTERES_TEXTO:
            raise ErrorPeticion(f"El texto supera {config.MAX_CARACTERES_TEXTO} caracteres.", 413)
        return texto or None

    def leer_imagen(requerida):
        archivo = request.files.get("imagen")
        if archivo is None:
            if requerida:
                raise ErrorPeticion("El campo 'imagen' es obligatorio.")
            return None
        contenido = archivo.read(config.MAX_BYTES_IMAGEN + 1)
        return contenido

    def estado_de(sesion):
        if sesion not in sesiones:
            sesiones[sesion] = nuevo_estado()
            while len(sesiones) > config.MAX_SESIONES:
                sesiones.popitem(last=False)
        sesiones.move_to_end(sesion)
        return sesiones[sesion]

    # ------------------------------------------------------------ monitoreo y errores
    @app.before_request
    def _inicio():
        request._t0 = time.perf_counter()

    @app.after_request
    def _fin(resp):
        if request.path.startswith("/api/") and request.path not in ("/api/metricas", "/api/salud"):
            seg = time.perf_counter() - getattr(request, "_t0", time.perf_counter())
            detalle = None
            if resp.status_code >= 400 and resp.is_json:
                detalle = resp.get_json().get("error")
            monitor.registrar(request.path, resp.status_code, seg, detalle)
            log.info("%s %s -> %s (%.0f ms)", request.method, request.path, resp.status_code, seg * 1000)
        return resp

    @app.errorhandler(ErrorPeticion)
    def _error_peticion(e):
        return jsonify(error=e.mensaje, codigo=e.codigo), e.codigo

    @app.errorhandler(ErrorImagen)
    def _error_imagen(e):
        return jsonify(error=str(e), codigo=422), 422

    @app.errorhandler(ModeloNoDisponible)
    def _sin_modelo(e):
        return jsonify(error=str(e), codigo=503), 503

    @app.errorhandler(404)
    def _no_encontrado(_):
        return jsonify(error="Ruta no encontrada.", codigo=404), 404

    @app.errorhandler(405)
    def _metodo(_):
        return jsonify(error="Método no permitido.", codigo=405), 405

    @app.errorhandler(Exception)
    def _inesperado(e):
        if isinstance(e, HTTPException):
            mensajes = {400: "Petición mal formada.", 413: "El archivo supera el límite de 5 MB.",
                        415: "Tipo de contenido no admitido."}
            return jsonify(error=mensajes.get(e.code, e.description), codigo=e.code), e.code
        log.exception("Error inesperado")
        return jsonify(error="Error interno del servicio. Intenta de nuevo.", codigo=500), 500

    # ------------------------------------------------------------ servicios
    @app.get("/api/salud")
    def salud():
        return jsonify(estado="ok", modelo_texto=texto_clf.metricas["modelo"],
                       modelo_visual=visual_clf.disponible, clases_visual=visual_clf.clases,
                       sesiones_activas=len(sesiones))

    @app.post("/api/intencion")
    def intencion():
        texto = leer_texto(True)
        etiqueta, conf = texto_clf.predecir(texto)
        return jsonify(intencion=etiqueta, confianza=round(conf, 4))

    @app.post("/api/imagen")
    def imagen():
        contenido = leer_imagen(True)
        clase, conf, probas = visual_clf.predecir(contenido)
        return jsonify(clase=clase, confianza=round(conf, 4),
                       probabilidades={k: round(v, 4) for k, v in probas.items()})

    @app.post("/api/agente")
    def agente_endpoint():
        texto = leer_texto(False)
        contenido = leer_imagen(False)
        if texto is None and contenido is None:
            raise ErrorPeticion("Envía un 'texto', una 'imagen' o ambos.")
        sesion = request.form.get("sesion") or str(uuid.uuid4())
        estado = estado_de(sesion)
        resultado = agente.decidir(texto, contenido, estado)
        monitor.contar_accion(resultado["accion"])
        resultado["sesion"] = sesion
        return jsonify(resultado)

    @app.post("/api/reiniciar")
    def reiniciar():
        sesion = request.form.get("sesion") or (request.get_json(silent=True) or {}).get("sesion")
        if sesion:
            sesiones.pop(sesion, None)
        return jsonify(estado="reiniciado")

    @app.get("/api/metricas")
    def metricas():
        return jsonify(servicio=monitor.resumen(), chatbot=texto_clf.metricas, visual=visual_clf.metricas)

    return app


app = None


def obtener_app():
    global app
    if app is None:
        app = crear_app()
    return app


if __name__ == "__main__":
    obtener_app().run(host=config.API_HOST, port=config.API_PUERTO)
