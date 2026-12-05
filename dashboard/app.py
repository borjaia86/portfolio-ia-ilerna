"""Panel de métricas de IALerna (OE5).

Muestra los 4 indicadores de la propuesta sobre el histórico anónimo de
preguntas: temas más consultados, herramientas más usadas, tiempos de
respuesta y preguntas sin respuesta. Además agrupa las preguntas con
k-means para descubrir temas no previstos.

Ejecución local (desde la raíz del proyecto):
    backend\\.venv\\Scripts\\streamlit run dashboard\\app.py

Fuente de datos: si existe MONGODB_URI (variable de entorno o secreto de
Streamlit) se lee de MongoDB Atlas; si no, del archivo JSONL del backend.
Desde la barra lateral se puede cambiar al histórico SIMULADO
(dashboard/datos_simulados, generado con generar_historial_simulado.py) para
enseñar el panel con suficientes preguntas.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

import pandas as pd
import streamlit as st

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "ml"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import datos  # noqa: E402
from agrupar_temas import agrupar, representantes  # noqa: E402
from clasificar import predecir_intencion  # noqa: E402

ARCHIVO_LOCAL = RAIZ / "backend" / "logs" / "interactions.jsonl"
ARCHIVO_SIMULADO = Path(__file__).resolve().parent / "datos_simulados" / "historial_simulado.jsonl"
NOMBRES_INTENCION = {
    "experiencia": "Experiencia",
    "formacion": "Formación",
    "proyectos": "Proyectos",
    "habilidades": "Habilidades",
    "contacto": "Contacto",
    "fuera_de_ambito": "Fuera de ámbito",
}
MINIMO_PARA_AGRUPAR = 20
TURQUESA, NARANJA = "#00a3b8", "#f7a72f"  # colores de la web


def secreto(nombre: str, defecto: str = "") -> str:
    try:
        return st.secrets.get(nombre, os.environ.get(nombre, defecto))
    except FileNotFoundError:  # sin archivo de secretos en local
        return os.environ.get(nombre, defecto)


@st.cache_data(ttl=300, show_spinner="Cargando interacciones…")
def cargar(simulado: bool) -> tuple[pd.DataFrame, datos.Calidad, str]:
    uri = secreto("MONGODB_URI")
    if simulado:
        registros = datos.cargar_jsonl(ARCHIVO_SIMULADO)
        origen = "histórico SIMULADO (datos ficticios para la demostración)"
    elif uri:
        registros = datos.cargar_mongodb(uri, secreto("MONGODB_DB", "ialerna"), secreto("MONGODB_COLLECTION", "interactions"))
        origen = "MongoDB Atlas"
    else:
        registros = datos.cargar_jsonl(ARCHIVO_LOCAL)
        origen = f"archivo local ({ARCHIVO_LOCAL.name})"
    df, calidad = datos.limpiar(registros)
    return df, calidad, origen


@st.cache_data(show_spinner="Clasificando preguntas…")
def clasificar(preguntas: tuple[str, ...]) -> list[str]:
    return predecir_intencion(list(preguntas))


st.set_page_config(page_title="IALerna · Métricas", layout="wide")
st.title("IALerna · Panel de métricas")

if not secreto("GEMINI_API_KEY"):
    st.error("Falta GEMINI_API_KEY: es necesaria para clasificar las preguntas.")
    st.stop()
os.environ["GEMINI_API_KEY"] = secreto("GEMINI_API_KEY")

simulado = st.sidebar.toggle(
    "Usar histórico simulado",
    value=not secreto("MONGODB_URI") and ARCHIVO_SIMULADO.exists(),
    help="Datos ficticios generados con dashboard/generar_historial_simulado.py para enseñar el panel.",
)
df, calidad, origen = cargar(simulado)
st.caption(f"Fuente: {origen} · {calidad.filas_validas} interacciones válidas")
if simulado:
    st.warning("Estás viendo un histórico simulado: las cifras son de ejemplo, no de uso real.")

if df.empty:
    st.info("Todavía no hay interacciones registradas.")
    st.stop()

df["intencion"] = [NOMBRES_INTENCION.get(i, i) for i in clasificar(tuple(df["question"]))]
tasa_pendientes, pendientes = datos.sin_respuesta(df)
tiempos = datos.tiempos_respuesta(df)

col1, col2, col3, col4 = st.columns(4)
col1.metric("Preguntas", len(df))
col2.metric("Respondidas", f"{1 - tasa_pendientes:.0%}")
col3.metric("Tiempo mediano", f"{tiempos['p50']:.1f} s")
col4.metric("Bajo 10 s", f"{tiempos['bajo_objetivo']:.0%}")

izquierda, derecha = st.columns(2)
with izquierda:
    st.subheader("1. Temas más consultados")
    st.bar_chart(datos.temas(df["intencion"]), x="intencion", y="preguntas", horizontal=True, x_label="tema", y_label="preguntas", color=TURQUESA)
with derecha:
    st.subheader("2. Herramientas más usadas")
    herramientas = datos.uso_herramientas(df)
    if herramientas.empty:
        st.write("Sin datos de herramientas.")
    else:
        st.bar_chart(herramientas, x="herramienta", y=["usos", "vacias"], horizontal=True, stack=False, x_label="herramienta", y_label="veces", color=[TURQUESA, NARANJA])
        st.caption("«vacias»: la herramienta no tenía datos para responder.")

izquierda, derecha = st.columns(2)
with izquierda:
    st.subheader("3. Tiempos de respuesta")
    latencias = (df.loc[df["status"] == "ok", "latency_ms"] / 1000).rename("segundos")
    # Tramos de 1 segundo con eje numérico (con texto, "10 s" se ordenaba antes que "2 s").
    tramos = latencias.astype(int).value_counts().sort_index().rename_axis("segundos").reset_index(name="preguntas")
    st.bar_chart(tramos, x="segundos", y="preguntas", x_label="segundos (tramos de 1 s)", y_label="preguntas", color=TURQUESA)
    st.caption(f"Percentil 50: {tiempos['p50']} s · percentil 90: {tiempos['p90']} s · máximo: {tiempos['max']} s · objetivo: menos de 10 s")
with derecha:
    st.subheader("4. Preguntas sin respuesta")
    st.metric("Sin respuesta", f"{tasa_pendientes:.0%}")
    st.dataframe(
        pendientes.assign(empty_tools=pendientes["empty_tools"].apply(", ".join)).rename(
            columns={"timestamp": "fecha", "question": "pregunta", "status": "estado", "empty_tools": "sin datos en"}
        ),
        hide_index=True,
        width="stretch",
    )

st.subheader("Temas descubiertos con k-means")
if len(df) < MINIMO_PARA_AGRUPAR:
    st.info(f"Se necesitan al menos {MINIMO_PARA_AGRUPAR} preguntas para agrupar (hay {len(df)}).")
else:
    idiomas = df["language"].where(df["language"] != "desconocido", "es").tolist()
    agrupacion = agrupar(df["question"].tolist(), idiomas)
    st.caption(f"k = {agrupacion.k}, elegido por el coeficiente de silueta.")
    for grupo in range(agrupacion.k):
        miembros = df[agrupacion.etiquetas == grupo]
        dominante = miembros["intencion"].value_counts()
        with st.expander(f"Grupo {grupo + 1}: {len(miembros)} preguntas · mayoría {dominante.index[0]}"):
            # Sin repetir: una misma pregunta puede aparecer varias veces en el histórico.
            unicas = list(dict.fromkeys(representantes(agrupacion, df["question"].tolist(), grupo, n=15)))
            for pregunta in unicas[:5]:
                st.write(f"· {pregunta}")

with st.expander("Calidad de los datos"):
    st.write(
        {
            "filas originales": calidad.filas_originales,
            "filas válidas": calidad.filas_validas,
            "duplicados eliminados": calidad.duplicados,
            "preguntas vacías descartadas": calidad.preguntas_vacias,
            "sin idioma (preguntas con error)": calidad.sin_idioma,
        }
    )
