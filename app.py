"""Interfaz web (Streamlit) del asistente de soporte técnico de TI.

La interfaz se comunica con la API REST (Flask). Si no se define la variable de entorno API_URL,
la API se levanta en un hilo dentro del mismo proceso (modo para Streamlit Community Cloud).
"""
import os
import threading
import time
import uuid

import matplotlib.pyplot as plt
import pandas as pd
import requests
import streamlit as st

import config

st.set_page_config(page_title="Asistente de soporte de TI", page_icon="🛠️", layout="wide")

API = config.API_URL
API_EXTERNA = "API_URL" in os.environ


@st.cache_resource(show_spinner="Iniciando el servicio de inferencia...")
def iniciar_api_local():
    """Levanta la API Flask en un hilo (una sola vez por proceso)."""
    from werkzeug.serving import make_server
    import api
    servidor = make_server(config.API_HOST, config.API_PUERTO, api.obtener_app(), threaded=True)
    hilo = threading.Thread(target=servidor.serve_forever, daemon=True)
    hilo.start()
    return servidor


def llamar(metodo, ruta, **kwargs):
    """Llama a la API y devuelve (datos, mensaje_de_error)."""
    try:
        r = requests.request(metodo, f"{API}{ruta}", timeout=90, **kwargs)
    except requests.exceptions.ConnectionError:
        return None, "No se pudo conectar con el servicio de inferencia. Intenta de nuevo en unos segundos."
    except requests.exceptions.Timeout:
        return None, "El servicio tardó demasiado en responder. Intenta de nuevo."
    try:
        datos = r.json()
    except ValueError:
        return None, f"Respuesta inesperada del servicio (código {r.status_code})."
    if r.status_code >= 400:
        return None, datos.get("error", f"Error {r.status_code}")
    return datos, None


if not API_EXTERNA:
    iniciar_api_local()
    for _ in range(40):
        if llamar("GET", "/api/salud")[0]:
            break
        time.sleep(0.5)

# ------------------------------------------------------------------ estado de la sesión
if "sesion" not in st.session_state:
    st.session_state.sesion = str(uuid.uuid4())
    st.session_state.mensajes = [{
        "rol": "assistant",
        "texto": "¡Hola! Soy el asistente de soporte de TI. Cuéntame tu problema o envía una foto de tu equipo "
                 "(impresora, router, laptop o monitor).",
        "detalle": None, "imagen": None}]


def enviar(texto, archivo):
    contenido = archivo.getvalue() if archivo is not None else None
    st.session_state.mensajes.append({"rol": "user", "texto": texto or "(foto del equipo)",
                                      "detalle": None, "imagen": contenido})
    datos = {"sesion": st.session_state.sesion}
    if texto:
        datos["texto"] = texto
    archivos = {"imagen": (archivo.name, contenido, archivo.type or "image/jpeg")} if archivo else None
    resp, error = llamar("POST", "/api/agente", data=datos, files=archivos)
    if error:
        st.session_state.mensajes.append({"rol": "assistant", "texto": f"⚠️ {error}", "detalle": None,
                                          "imagen": None, "error": True})
    else:
        st.session_state.mensajes.append({"rol": "assistant", "texto": resp["respuesta"],
                                          "detalle": resp, "imagen": None})


# ------------------------------------------------------------------ barra lateral
with st.sidebar:
    st.header("🛠️ Soporte de TI")
    salud, err_salud = llamar("GET", "/api/salud")
    if salud:
        st.success("Servicio activo")
        st.caption(f"Clasificador de texto: {salud['modelo_texto']}  \n"
                   f"Clasificador visual: {'disponible' if salud['modelo_visual'] else 'no disponible'}")
    else:
        st.error(err_salud)
    if st.button("Nueva conversación", width="stretch"):
        llamar("POST", "/api/reiniciar", data={"sesion": st.session_state.sesion})
        for k in ("sesion", "mensajes"):
            st.session_state.pop(k, None)
        st.rerun()
    st.markdown("**Consultas frecuentes**")
    for ejemplo in ["No tengo internet", "Mi impresora no imprime", "Olvidé mi contraseña",
                    "¿Cuál es el horario de soporte?", "Quiero abrir un ticket"]:
        if st.button(ejemplo, width="stretch", key=f"ej_{ejemplo}"):
            st.session_state.pendiente = ejemplo
    st.divider()
    st.caption("Privacidad: las fotos se procesan en memoria y no se almacenan; la bitácora no guarda el "
               "contenido de tus mensajes. No escribas contraseñas ni datos personales.")

tab_chat, tab_metricas, tab_monitoreo, tab_acerca = st.tabs(
    ["💬 Asistente", "📊 Métricas del modelo", "🩺 Monitoreo", "ℹ️ Acerca del sistema"])

# ------------------------------------------------------------------ asistente
with tab_chat:
    st.subheader("Asistente de soporte técnico")
    st.caption("Escribe tu consulta o adjunta una foto con el clip del cuadro de texto (JPG o PNG, máx. 5 MB).")
    for m in st.session_state.mensajes:
        with st.chat_message(m["rol"]):
            if m.get("error"):
                st.error(m["texto"])
            else:
                st.write(m["texto"])
            if m.get("imagen"):
                st.image(m["imagen"], width=220)
            d = m.get("detalle")
            if d:
                chips = []
                if d.get("intencion"):
                    chips.append(f"Intención: **{d['intencion']}**"
                                 + (f" ({d['confianza_texto']:.0%})" if d.get("confianza_texto") is not None else ""))
                if d.get("clase_imagen"):
                    chips.append(f"Equipo en la foto: **{d['clase_imagen']}** ({d['confianza_imagen']:.0%})")
                chips.append(f"Acción: **{d['accion']}**")
                st.caption("  ·  ".join(chips))
                with st.expander("Razonamiento del agente"):
                    for linea in d["traza"]:
                        st.write("• " + linea)
                    st.json(d["estado"], expanded=False)

    entrada = st.chat_input("Describe tu problema...", accept_file=True, file_type=["jpg", "jpeg", "png"],
                            max_chars=config.MAX_CARACTERES_TEXTO)
    if entrada:
        texto = (getattr(entrada, "text", None) or "").strip()
        archivos = list(getattr(entrada, "files", None) or [])
        if not texto and not archivos:
            st.warning("Escribe un mensaje o adjunta una foto.")
        else:
            with st.spinner("Analizando..."):
                enviar(texto, archivos[0] if archivos else None)
            st.rerun()
    if st.session_state.get("pendiente"):
        texto = st.session_state.pop("pendiente")
        with st.spinner("Analizando..."):
            enviar(texto, None)
        st.rerun()

# ------------------------------------------------------------------ métricas
with tab_metricas:
    datos, error = llamar("GET", "/api/metricas")
    if error:
        st.error(error)
    else:
        c, v = datos["chatbot"], datos["visual"]
        st.subheader("Clasificador de intenciones (texto)")
        a, b, c3, d = st.columns(4)
        a.metric("Accuracy SVM (prueba)", f"{c['accuracy_svm']:.3f}")
        b.metric("Accuracy Naive Bayes", f"{c['accuracy_naive_bayes']:.3f}")
        c3.metric("Validación cruzada (5)", f"{c['cv_media']:.3f} ± {c['cv_desviacion']:.3f}")
        d.metric("Ejemplos (entren./prueba)", f"{c['entrenamiento']} / {c['prueba']}")
        filas = [{"intención": k, "precision": r["precision"], "recall": r["recall"],
                  "f1": r["f1-score"], "soporte": int(r["support"])}
                 for k, r in c["reporte"].items() if k in c["clases"]]
        st.dataframe(pd.DataFrame(filas).round(3), hide_index=True, width="stretch")
        fig, ax = plt.subplots(figsize=(6, 5))
        ax.imshow(c["matriz"], cmap="Blues")
        ax.set_xticks(range(len(c["clases"])), c["clases"], rotation=60, ha="right", fontsize=7)
        ax.set_yticks(range(len(c["clases"])), c["clases"], fontsize=7)
        for i, fila in enumerate(c["matriz"]):
            for j, n in enumerate(fila):
                ax.text(j, i, n, ha="center", va="center", fontsize=7)
        ax.set_title("Matriz de confusión (prueba)", fontsize=9)
        st.pyplot(fig)
        st.divider()
        st.subheader("Clasificador visual (ResNet50 con transferencia de aprendizaje)")
        if v:
            a, b, c3, d = st.columns(4)
            a.metric("Accuracy", f"{v['accuracy']:.3f}")
            b.metric("Precision (macro)", f"{v['precision_macro']:.3f}")
            c3.metric("Recall (macro)", f"{v['recall_macro']:.3f}")
            d.metric("F1 (macro)", f"{v['f1_macro']:.3f}")
            st.dataframe(pd.DataFrame(v["por_clase"]).round(3), hide_index=True, width="stretch")
        else:
            st.info("Las métricas del clasificador visual no están cargadas en este despliegue.")

# ------------------------------------------------------------------ monitoreo
with tab_monitoreo:
    st.subheader("Monitoreo del servicio")
    st.button("Actualizar")
    datos, error = llamar("GET", "/api/metricas")
    if error:
        st.error(error)
    else:
        s = datos["servicio"]
        a, b, c3, d, e = st.columns(5)
        a.metric("Peticiones", s["peticiones_total"])
        b.metric("Errores", s["errores_total"])
        c3.metric("Tasa de error", f"{s['tasa_error']:.1%}")
        d.metric("Latencia media", f"{s['latencia_media_ms']:.0f} ms")
        e.metric("Latencia p95", f"{s['latencia_p95_ms']:.0f} ms")
        izq, der = st.columns(2)
        with izq:
            st.markdown("**Peticiones por servicio**")
            if s["peticiones_por_ruta"]:
                st.bar_chart(pd.Series(s["peticiones_por_ruta"]))
        with der:
            st.markdown("**Acciones del agente**")
            if s["acciones_del_agente"]:
                st.bar_chart(pd.Series(s["acciones_del_agente"]))
        st.markdown("**Últimos errores controlados**")
        if s["ultimos_errores"]:
            st.dataframe(pd.DataFrame(s["ultimos_errores"]), hide_index=True, width="stretch")
        else:
            st.caption("Sin errores registrados.")
        st.caption(f"Tiempo activo: {s['tiempo_activo_s']} s. La bitácora completa se guarda en logs/app.log.")

# ------------------------------------------------------------------ acerca
with tab_acerca:
    st.subheader("Cómo funciona")
    st.markdown(
        "- **Chatbot (NLP):** normaliza el texto, aplica stemming en español, TF-IDF y un SVM lineal que "
        "clasifica la intención.\n"
        "- **Clasificador visual:** ResNet50 preentrenada en ImageNet con una capa de clasificación propia "
        "que reconoce impresora, router, laptop o monitor.\n"
        "- **Agente híbrido:** la capa reactiva responde de inmediato saludos, horario y despedidas; la capa "
        "deliberativa mantiene memoria de la conversación, combina texto e imagen y sigue un plan de "
        "diagnóstico paso a paso, con escalamiento a ticket.\n"
        "- **API REST (Flask)** con servicios de inferencia y **monitoreo** de peticiones, errores y latencia.")
    st.subheader("Límites y uso responsable")
    st.markdown(
        "- Es un asistente de apoyo para incidentes comunes; no sustituye al personal técnico.\n"
        "- Puede equivocarse: cuando su confianza es baja pide aclaración o escala a un ticket.\n"
        "- El clasificador visual solo distingue cuatro tipos de equipo y puede fallar con fotos oscuras, "
        "lejanas o con varios equipos.\n"
        "- No introduzcas contraseñas ni datos personales en el chat.")
