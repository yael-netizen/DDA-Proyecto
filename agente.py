"""Agente inteligente híbrido: capa reactiva (reflejos) + capa deliberativa (plan y memoria).

Percepción : texto del usuario y/o clase detectada en la foto.
Memoria    : estado de la sesión (caso abierto, paso del plan, intentos, ticket pendiente).
Decisión   : reglas reactivas para consultas simples; planificación y fusión de evidencia
             (texto + imagen) para los casos técnicos.
Acción     : responder, pedir aclaración, pedir foto, avanzar el plan o crear un ticket.
"""
import csv
import random
import re
from datetime import datetime

import config
from respuestas import (CLASE_A_INTENCION, INTENCION_A_CLASE, INTENCIONES_DE_EQUIPO,
                        INTENCIONES_REACTIVAS, INTENCIONES_TECNICAS, NOMBRE_EQUIPO, PLANES,
                        RESPUESTAS_DIRECTAS, SIN_ENTENDER)

# Reflejo: el usuario informa que el paso anterior no resolvió el problema
PATRON_SIN_EXITO = re.compile(
    r"\b(sigue|persiste|continua|no funciono|no sirvio|no resolvio|no se arreglo|igual)\b")
PATRON_RESUELTO = re.compile(r"\b(ya funciono|ya quedo|se arreglo|ya sirvio|resuelto|problema resuelto)\b")


def nuevo_estado():
    return {"caso": None, "paso": 0, "equipo": None, "esperando_ticket": False,
            "ticket": None, "turnos": 0}


def _sin_acentos(texto):
    from nlp import normalizar
    return normalizar(texto)


class AgenteSoporte:
    def __init__(self, clasificador_texto, clasificador_visual):
        self.texto = clasificador_texto
        self.visual = clasificador_visual

    # ---------------------------------------------------------------- percepción
    def percibir(self, texto, contenido_imagen):
        percepcion = {"intencion": None, "conf_texto": None, "clase": None, "conf_imagen": None,
                      "imagen_error": None}
        if texto:
            percepcion["intencion"], percepcion["conf_texto"] = self.texto.predecir(texto)
        if contenido_imagen is not None:
            clase, conf, _ = self.visual.predecir(contenido_imagen)
            percepcion["clase"], percepcion["conf_imagen"] = clase, conf
        return percepcion

    # ---------------------------------------------------------------- acciones
    def _crear_ticket(self, descripcion, estado):
        folio = f"TKT-{random.randint(10000, 99999)}"
        config.CARPETA_DATOS.mkdir(parents=True, exist_ok=True)
        nuevo = not config.ARCHIVO_TICKETS.exists()
        with open(config.ARCHIVO_TICKETS, "a", newline="", encoding="utf-8-sig") as f:
            w = csv.writer(f)
            if nuevo:
                w.writerow(["folio", "fecha", "caso", "equipo", "descripcion"])
            w.writerow([folio, datetime.now().isoformat(timespec="seconds"),
                        estado["caso"] or "", estado["equipo"] or "", descripcion.strip()[:300]])
        estado["ticket"] = folio
        estado["esperando_ticket"] = False
        return folio

    def _paso_del_plan(self, estado):
        plan = PLANES[estado["caso"]]
        i = estado["paso"]
        if i < len(plan):
            estado["paso"] += 1
            texto = f"Paso {i + 1} de {len(plan)}: {plan[i]}"
            if estado["paso"] >= len(plan):
                texto += " Si el problema continúa, escribe 'ticket' y lo escalo con un técnico."
            else:
                texto += " Cuéntame si se resolvió o si sigue igual."
            return texto, "avanzar_plan"
        estado["esperando_ticket"] = True
        return ("Ya agotamos los pasos de diagnóstico. Voy a escalar tu caso con un técnico: "
                "descríbeme brevemente el problema para generar el ticket."), "escalar_a_ticket"

    # ---------------------------------------------------------------- decisión
    def decidir(self, texto, contenido_imagen, estado):
        traza = []
        estado["turnos"] += 1
        p = self.percibir(texto, contenido_imagen)
        if p["intencion"]:
            traza.append(f"Percepción (texto): intención '{p['intencion']}' con confianza {p['conf_texto']:.0%}.")
        if p["clase"]:
            traza.append(f"Percepción (imagen): clase '{p['clase']}' con confianza {p['conf_imagen']:.0%}.")
        salida = {"intencion": p["intencion"], "confianza_texto": p["conf_texto"],
                  "clase_imagen": p["clase"], "confianza_imagen": p["conf_imagen"],
                  "ticket": None}

        # 1) Memoria: el usuario estaba describiendo el problema para el ticket
        if estado["esperando_ticket"] and texto:
            folio = self._crear_ticket(texto, estado)
            traza.append("Memoria: había un ticket pendiente; se registra la descripción.")
            salida["ticket"] = folio
            salida.update(intencion="ticket", confianza_texto=None)
            return self._cerrar(salida, f"Listo, generé tu ticket {folio}. TI te contactará pronto.",
                                "crear_ticket", traza, estado)

        # 2) Reflejos sobre el avance del caso abierto
        if texto and estado["caso"]:
            limpio = _sin_acentos(texto)
            if PATRON_RESUELTO.search(limpio):
                traza.append("Reflejo: el usuario confirma que el problema se resolvió.")
                salida.update(intencion=estado["caso"], confianza_texto=None)
                estado["caso"], estado["paso"] = None, 0
                return self._cerrar(salida, "¡Qué bueno que se resolvió! Cierro el caso. ¿Necesitas algo más?",
                                    "cerrar_caso", traza, estado)
            if PATRON_SIN_EXITO.search(limpio) and p["intencion"] not in INTENCIONES_TECNICAS:
                traza.append("Reflejo: el usuario indica que el paso anterior no funcionó; se continúa el plan.")
                salida.update(intencion=estado["caso"], confianza_texto=None)
                respuesta, accion = self._paso_del_plan(estado)
                return self._cerrar(salida, respuesta, accion, traza, estado)

        # 3) Fusión de evidencia texto + imagen
        intencion = p["intencion"]
        imagen_ok = p["clase"] is not None and p["conf_imagen"] >= config.UMBRAL_IMAGEN
        if p["clase"] is not None and not imagen_ok:
            traza.append(f"Decisión: confianza visual {p['conf_imagen']:.0%} menor al umbral "
                         f"{config.UMBRAL_IMAGEN:.0%}; la foto no se usa como evidencia.")
            if not texto:
                return self._cerrar(salida, "No logré identificar el equipo en la foto con suficiente seguridad. "
                                    "¿Puedes enviar otra imagen más cercana o describir el problema?",
                                    "pedir_otra_foto", traza, estado)
        intencion_img = CLASE_A_INTENCION.get(p["clase"]) if imagen_ok else None

        if (texto is None or intencion in ("saludo", "ayuda", "fuera_de_alcance")) and intencion_img:
            traza.append(f"Fusión: sin tema técnico en el texto; la imagen sugiere '{intencion_img}'.")
            intencion = intencion_img
            estado["equipo"] = p["clase"]
        elif imagen_ok and intencion in INTENCIONES_DE_EQUIPO:
            if intencion == intencion_img:
                traza.append("Fusión: texto e imagen coinciden; evidencia reforzada.")
                estado["equipo"] = p["clase"]
            else:
                traza.append("Fusión: texto e imagen se contradicen; se pide aclaración.")
                return self._cerrar(
                    salida,
                    f"Tu mensaje habla de '{intencion}', pero la foto parece {NOMBRE_EQUIPO[p['clase']]} "
                    f"({p['conf_imagen']:.0%}). ¿De qué equipo es el problema?",
                    "pedir_aclaracion", traza, estado)

        if intencion is None:
            return self._cerrar(salida, SIN_ENTENDER, "responder", traza, estado)
        salida["intencion"] = intencion

        # 4) Capa reactiva
        if intencion in INTENCIONES_REACTIVAS:
            traza.append(f"Capa reactiva: '{intencion}' se responde de inmediato.")
            return self._cerrar(salida, random.choice(RESPUESTAS_DIRECTAS[intencion]), "responder", traza, estado)
        if intencion == "fuera_de_alcance":
            traza.append("Capa reactiva: consulta fuera del dominio de soporte de TI.")
            return self._cerrar(salida, SIN_ENTENDER, "rechazar_fuera_de_alcance", traza, estado)
        if intencion == "ticket":
            estado["esperando_ticket"] = True
            traza.append("Capa deliberativa: el usuario pide un ticket; se pasa a recopilar la descripción.")
            return self._cerrar(salida, "Claro, describe brevemente el problema para generar tu ticket "
                                "(no incluyas contraseñas ni datos personales).", "pedir_descripcion", traza, estado)

        # 5) Confianza baja en el texto sin apoyo de imagen
        if texto and p["conf_texto"] is not None and p["conf_texto"] < config.UMBRAL_TEXTO and not intencion_img \
                and estado["caso"] is None:
            traza.append(f"Decisión: confianza {p['conf_texto']:.0%} menor al umbral "
                         f"{config.UMBRAL_TEXTO:.0%}; se pide aclaración.")
            return self._cerrar(salida, "No estoy seguro de haber entendido. ¿Tu problema es con "
                                f"'{intencion}'? Puedes describirlo con otras palabras o enviarme una foto del equipo.",
                                "pedir_aclaracion", traza, estado)

        # 6) Capa deliberativa: abrir o continuar el plan de diagnóstico
        if estado["caso"] != intencion:
            traza.append(f"Capa deliberativa: se abre el caso '{intencion}' con un plan de "
                         f"{len(PLANES[intencion])} paso(s).")
            estado["caso"], estado["paso"] = intencion, 0
        else:
            traza.append("Capa deliberativa: se continúa el caso abierto con el siguiente paso.")
        prefijo = ""
        if intencion_img and not texto:
            prefijo = (f"Por la imagen, parece {NOMBRE_EQUIPO[p['clase']]} ({p['conf_imagen']:.0%}). ")
        elif p["clase"] and imagen_ok and intencion not in INTENCIONES_DE_EQUIPO:
            prefijo = (f"(La foto parece {NOMBRE_EQUIPO[p['clase']]}, pero atiendo primero tu mensaje.) ")
        respuesta, accion = self._paso_del_plan(estado)
        return self._cerrar(salida, prefijo + respuesta, accion, traza, estado)

    def _cerrar(self, salida, respuesta, accion, traza, estado):
        traza.append(f"Acción: {accion}.")
        salida.update({"respuesta": respuesta, "accion": accion, "traza": traza,
                       "estado": {k: estado[k] for k in ("caso", "paso", "equipo", "esperando_ticket", "turnos")}})
        return salida
