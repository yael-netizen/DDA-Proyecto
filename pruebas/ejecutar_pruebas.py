"""Pruebas funcionales de la aplicación integrada (API + agente).

Uso (desde la carpeta del proyecto):   python pruebas/ejecutar_pruebas.py
Las pruebas de imagen usan las fotos de pruebas/imagenes/ (impresora.jpg, router.jpg, laptop.jpg,
monitor.jpg); si no existen o el clasificador visual no está instalado, esas pruebas se omiten.
Genera pruebas/resultados_pruebas.json y pruebas/resultados_pruebas.csv.
"""
import csv
import io
import json
import sys
import tempfile
import uuid
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

import config  # noqa: E402

config.ARCHIVO_TICKETS = Path(tempfile.mkdtemp()) / "tickets_prueba.csv"   # no ensucia data/tickets.csv

import api  # noqa: E402

app = api.obtener_app()
cliente = app.test_client()
RESULTADOS = []


def registrar(codigo, descripcion, entrada, esperado, obtenido, ok):
    RESULTADOS.append({"id": codigo, "descripcion": descripcion, "entrada": entrada,
                       "esperado": esperado, "obtenido": obtenido, "resultado": "OK" if ok else "FALLA"})


def agente(sesion, texto=None, imagen=None):
    datos = {"sesion": sesion}
    if texto:
        datos["texto"] = texto
    if imagen is not None:
        datos["imagen"] = (io.BytesIO(imagen), "foto.jpg")
    r = cliente.post("/api/agente", data=datos, content_type="multipart/form-data")
    return r.status_code, r.get_json()


def nueva():
    return "prueba-" + uuid.uuid4().hex[:8]


# ---------------------------------------------------------------- servicios y validaciones
r = cliente.get("/api/salud")
registrar("S1", "Servicio disponible", "GET /api/salud", "200 y estado ok",
          f"{r.status_code} {r.get_json().get('estado')}", r.status_code == 200 and r.get_json()["estado"] == "ok")

r = cliente.post("/api/intencion", json={"texto": "no puedo conectarme a la vpn"})
registrar("S2", "Servicio de intención", "POST /api/intencion 'no puedo conectarme a la vpn'", "intención vpn",
          f"{r.status_code} {r.get_json().get('intencion')}", r.get_json().get("intencion") == "vpn")

r = cliente.post("/api/intencion", json={"texto": "   "})
registrar("E1", "Texto vacío", "POST /api/intencion con texto en blanco", "400 con mensaje de error",
          f"{r.status_code} {r.get_json().get('error')}", r.status_code == 400)

r = cliente.post("/api/intencion", json={"texto": "a" * 600})
registrar("E2", "Texto demasiado largo", "POST /api/intencion con 600 caracteres", "413 con mensaje de error",
          f"{r.status_code} {r.get_json().get('error')}", r.status_code == 413)

r = cliente.post("/api/imagen", data={"imagen": (io.BytesIO(b"esto no es una imagen"), "x.jpg")},
                 content_type="multipart/form-data")
visual_disponible = bool(cliente.get("/api/salud").get_json()["modelo_visual"])
esperado = "422 (archivo no es imagen)" if visual_disponible else "503 (modelo visual no instalado)"
registrar("E3", "Archivo que no es imagen", "POST /api/imagen con bytes de texto", esperado,
          f"{r.status_code} {r.get_json().get('error')}", r.status_code in ((422,) if visual_disponible else (503,)))

r = cliente.post("/api/agente", data={"sesion": "x"}, content_type="multipart/form-data")
registrar("E4", "Petición sin datos", "POST /api/agente sin texto ni imagen", "400 con mensaje de error",
          f"{r.status_code} {r.get_json().get('error')}", r.status_code == 400)

r = cliente.get("/api/no_existe")
registrar("E5", "Ruta inexistente", "GET /api/no_existe", "404 en JSON", f"{r.status_code} {r.get_json().get('error')}",
          r.status_code == 404)

r = cliente.get("/api/intencion")
registrar("E6", "Método no permitido", "GET /api/intencion", "405 en JSON", f"{r.status_code} {r.get_json().get('error')}",
          r.status_code == 405)

# ---------------------------------------------------------------- agente (solo texto)
s = nueva()
_, d = agente(s, "Hola")
registrar("A1", "Reflejo: saludo", "'Hola'", "intención saludo, acción responder",
          f"{d['intencion']} / {d['accion']}", d["intencion"] == "saludo" and d["accion"] == "responder")

_, d = agente(nueva(), "¿cuál es el horario de soporte?")
registrar("A2", "Reflejo: horario", "'¿cuál es el horario de soporte?'", "intención horario",
          f"{d['intencion']} / {d['accion']}", d["intencion"] == "horario")

_, d = agente(nueva(), "cuéntame un chiste")
registrar("A3", "Consulta fuera de alcance", "'cuéntame un chiste'", "acción rechazar_fuera_de_alcance",
          f"{d['intencion']} / {d['accion']}", d["accion"] == "rechazar_fuera_de_alcance")

_, d = agente(nueva(), "algo raro pasa")
registrar("A4", "Confianza baja", "'algo raro pasa'", "pide aclaración",
          f"{d['accion']} ({d['confianza_texto']:.0%})", d["accion"] == "pedir_aclaracion")

s = nueva()
_, d1 = agente(s, "mi impresora no imprime")
_, d2 = agente(s, "sigue igual")
_, d3 = agente(s, "sigue igual")
_, d4 = agente(s, "sigue igual")
registrar("A5", "Plan de diagnóstico con memoria", "'mi impresora no imprime' + 3 veces 'sigue igual'",
          "pasos 1, 2, 3 y escalamiento a ticket",
          " > ".join([d1["accion"], d2["accion"], d3["accion"], d4["accion"]]),
          [d1["accion"], d2["accion"], d3["accion"], d4["accion"]] ==
          ["avanzar_plan", "avanzar_plan", "avanzar_plan", "escalar_a_ticket"]
          and d1["estado"]["caso"] == "impresora")
_, d5 = agente(s, "La impresora del piso 2 hace ruido y no jala")
registrar("A6", "Creación de ticket", "descripción del problema tras el escalamiento", "folio TKT-xxxxx",
          str(d5.get("ticket")), bool(d5.get("ticket")) and d5["accion"] == "crear_ticket")

s = nueva()
agente(s, "no tengo internet")
_, d = agente(s, "ya funcionó, gracias")
registrar("A7", "Cierre de caso resuelto", "'no tengo internet' y después 'ya funcionó, gracias'",
          "acción cerrar_caso", d["accion"], d["accion"] == "cerrar_caso")

s = nueva()
_, d = agente(s, "quiero abrir un ticket")
_, d2 = agente(s, "mi cuenta de correo no recibe mensajes")
registrar("A8", "Ticket solicitado por el usuario", "'quiero abrir un ticket' + descripción",
          "pide descripción y genera folio", f"{d['accion']} > {d2['accion']} ({d2.get('ticket')})",
          d["accion"] == "pedir_descripcion" and d2["accion"] == "crear_ticket")

# ---------------------------------------------------------------- imagen
muestras = {c: RAIZ / "pruebas" / "imagenes" / f"{c}.jpg" for c in ("impresora", "router", "laptop", "monitor")}
if visual_disponible and all(p.exists() for p in muestras.values()):
    for i, (clase, ruta) in enumerate(muestras.items(), 1):
        r = cliente.post("/api/imagen", data={"imagen": (io.BytesIO(ruta.read_bytes()), ruta.name)},
                         content_type="multipart/form-data")
        j = r.get_json()
        registrar(f"I{i}", f"Clasificación visual: {clase}", f"POST /api/imagen con {ruta.name}",
                  f"clase {clase}", f"{j.get('clase')} ({j.get('confianza', 0):.0%})", j.get("clase") == clase)
    _, d = agente(nueva(), "Mi impresora no imprime", muestras["impresora"].read_bytes())
    registrar("F1", "Fusión texto + imagen coincidentes", "'Mi impresora no imprime' + foto de impresora",
              "caso impresora sin contradicción", f"{d['accion']} / {d['estado']['caso']}",
              d["estado"]["caso"] == "impresora" and d["accion"] != "pedir_aclaracion")
    _, d = agente(nueva(), "Mi impresora no imprime", muestras["router"].read_bytes())
    registrar("F2", "Fusión texto + imagen contradictorios", "'Mi impresora no imprime' + foto de router",
              "pide aclaración", d["accion"], d["accion"] == "pedir_aclaracion")
    _, d = agente(nueva(), None, muestras["monitor"].read_bytes())
    registrar("F3", "Solo imagen", "foto de monitor", "abre el caso de pantalla",
              f"{d['accion']} / {d['estado']['caso']}", d["estado"]["caso"] == "pantalla")
    _, d = agente(nueva(), "Necesito ayuda con este equipo", muestras["router"].read_bytes())
    registrar("F4", "Texto general + imagen", "'Necesito ayuda con este equipo' + foto de router",
              "abre el caso wifi", f"{d['accion']} / {d['estado']['caso']}", d["estado"]["caso"] == "wifi")
else:
    print("(Pruebas de imagen omitidas: falta el modelo visual o las fotos en pruebas/imagenes/)")

# ---------------------------------------------------------------- resultados
ancho = max(len(x["descripcion"]) for x in RESULTADOS)
for x in RESULTADOS:
    print(f"[{x['resultado']:>5}] {x['id']:<3} {x['descripcion']:<{ancho}}  ->  {x['obtenido']}")
ok = sum(x["resultado"] == "OK" for x in RESULTADOS)
print(f"\nPruebas superadas: {ok} de {len(RESULTADOS)}")
(RAIZ / "pruebas" / "resultados_pruebas.json").write_text(
    json.dumps(RESULTADOS, ensure_ascii=False, indent=1), encoding="utf-8")
with open(RAIZ / "pruebas" / "resultados_pruebas.csv", "w", newline="", encoding="utf-8-sig") as f:
    w = csv.DictWriter(f, fieldnames=list(RESULTADOS[0]))
    w.writeheader()
    w.writerows(RESULTADOS)
sys.exit(0 if ok == len(RESULTADOS) else 1)
