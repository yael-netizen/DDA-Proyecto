# Asistente de soporte técnico de TI (MBIA2602 - Proyecto final)

Aplicación web que atiende incidentes comunes de una mesa de ayuda de TI. Integra tres componentes en una sola solución:

1. **Chatbot de NLP**: normalización, tokenización, stemming en español, TF-IDF y SVM lineal para clasificar la intención del usuario (15 intenciones).
2. **Clasificador visual**: ResNet50 con transferencia de aprendizaje que reconoce el equipo de una foto (impresora, router, laptop o monitor).
3. **Agente inteligente híbrido**: capa reactiva (respuestas inmediatas) y capa deliberativa (memoria, fusión de texto e imagen, plan de diagnóstico y escalamiento a ticket).

La interfaz está hecha con **Streamlit** y los servicios de inferencia se exponen mediante una **API REST con Flask**.

## Estructura

| Archivo | Función |
|---|---|
| `app.py` | Interfaz web (chat, métricas, monitoreo) |
| `api.py` | API REST (Flask), validación de entradas y manejo de errores |
| `agente.py` | Agente híbrido: percepción, memoria, decisión y acciones |
| `nlp.py` | Preprocesamiento, TF-IDF y clasificador de intenciones |
| `vision.py` | ResNet50 (ImageNet) + capa de clasificación entrenada |
| `monitor.py` | Bitácora (`logs/app.log`) y contadores de peticiones, errores y latencia |
| `respuestas.py` | Planes de diagnóstico y respuestas |
| `datos_intenciones.csv` | Conjunto de datos textual |
| `modelo_visual/` | Capa entrenada (`cabeza_visual.npz`) y métricas del clasificador visual |
| `entrenamiento_y_exportacion_visual.ipynb` | Notebook de Colab: entrenamiento, evaluación y exportación del modelo visual |
| `pruebas/ejecutar_pruebas.py` | Pruebas funcionales de la aplicación integrada |

## Ejecución local

```bash
pip install -r requirements.txt
streamlit run app.py
```

La interfaz queda en http://localhost:8501. La API se inicia automáticamente dentro del mismo proceso (puerto 5001). Para usar una API ya desplegada aparte, define la variable `API_URL`.

## API REST

| Método y ruta | Descripción |
|---|---|
| `GET /api/salud` | Estado del servicio y de los modelos |
| `POST /api/intencion` | `texto` -> intención y confianza |
| `POST /api/imagen` | `imagen` (JPG/PNG, máx. 5 MB) -> clase y probabilidades |
| `POST /api/agente` | `texto` y/o `imagen` y `sesion` -> respuesta del agente, acción y razonamiento |
| `POST /api/reiniciar` | Reinicia la memoria de una sesión |
| `GET /api/metricas` | Métricas de los modelos y del servicio |

Errores controlados: 400 (datos faltantes), 413 (texto o archivo demasiado grande), 422 (imagen no válida), 503 (modelo visual no disponible), 404 y 405 en formato JSON.

## Despliegue

**Streamlit Community Cloud** (https://share.streamlit.io): New app -> repositorio `yael-netizen/DDA-Proyecto` -> archivo principal `app.py` -> en *Advanced settings* elegir Python 3.12.

**Cloudflare Tunnel** (alternativa desde una computadora local):

```bash
streamlit run app.py
cloudflared tunnel --url http://localhost:8501
```

## Pruebas

```bash
python pruebas/ejecutar_pruebas.py
```

Las pruebas de imagen usan las fotos de `pruebas/imagenes/`.
