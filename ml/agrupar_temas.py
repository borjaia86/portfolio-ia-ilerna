"""Agrupa preguntas por temas con k-means sobre embeddings (OE4).

A diferencia del clasificador, aquí no hay etiquetas: el objetivo es
descubrir temas que no estaban previstos en las 6 intenciones (por ejemplo,
muchas preguntas sobre salario o sobre un proyecto concreto), que señalan
qué información falta en el portfolio.

Hallazgo del desarrollo: aplicado directamente sobre los embeddings, k-means
separaba las preguntas por IDIOMA (español / inglés) y no por tema
(concordancia con las intenciones, ARI ≈ 0). El idioma desplaza todos los
vectores en una misma dirección, así que se resta a cada pregunta el vector
medio de su idioma ("centrado por idioma") y se vuelve a normalizar. Con eso
la concordancia sube a ARI ≈ 0,84 en el dataset sintético.

El número de grupos se elige probando k = 2…10 y quedándose con el de mejor
coeficiente de silueta (lo bien separado que está cada grupo de los demás).

Uso:
    backend\\.venv\\Scripts\\python ml\\agrupar_temas.py            # sobre el dataset sintético
La función `agrupar()` la reutiliza el panel con las preguntas reales.
"""

from __future__ import annotations

import json
from dataclasses import dataclass

import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.metrics import adjusted_rand_score, silhouette_score

from embeddings import ML_DIR, embed

SEED = 42


@dataclass
class Agrupacion:
    k: int
    etiquetas: np.ndarray
    silueta_por_k: dict[int, float]
    vectores: np.ndarray  # embeddings ya centrados por idioma


def centrar_por_idioma(X: np.ndarray, idiomas: list[str]) -> np.ndarray:
    """Resta el vector medio de cada idioma y vuelve a normalizar."""

    idiomas_arr = np.asarray(idiomas)
    centrado = X.copy()
    for idioma in np.unique(idiomas_arr):
        mascara = idiomas_arr == idioma
        centrado[mascara] -= X[mascara].mean(axis=0)
    return centrado / np.linalg.norm(centrado, axis=1, keepdims=True)


def agrupar(preguntas: list[str], idiomas: list[str], k_min: int = 2, k_max: int = 10) -> Agrupacion:
    """Elige k por silueta y devuelve el grupo de cada pregunta."""

    X = centrar_por_idioma(embed(preguntas), idiomas)
    k_max = min(k_max, len(preguntas) - 1)
    silueta: dict[int, float] = {}
    modelos: dict[int, KMeans] = {}
    for k in range(k_min, k_max + 1):
        modelo = KMeans(n_clusters=k, n_init=10, random_state=SEED).fit(X)
        silueta[k] = round(float(silhouette_score(X, modelo.labels_)), 4)
        modelos[k] = modelo
    mejor_k = max(silueta, key=silueta.get)
    return Agrupacion(mejor_k, modelos[mejor_k].labels_, silueta, X)


def representantes(agrupacion: Agrupacion, preguntas: list[str], grupo: int, n: int = 3) -> list[str]:
    """Las n preguntas más cercanas al centro del grupo: las más típicas del tema."""

    indices = np.where(agrupacion.etiquetas == grupo)[0]
    X = agrupacion.vectores
    centro = X[indices].mean(axis=0)
    cercanas = indices[np.argsort(-(X[indices] @ centro))][:n]
    return [preguntas[i] for i in cercanas]


def main() -> None:
    df = pd.read_csv(ML_DIR / "data" / "preguntas_sinteticas.csv")
    preguntas = df["pregunta"].tolist()
    resultado = agrupar(preguntas, df["idioma"].tolist())

    print("Silueta por k:", resultado.silueta_por_k)
    print(f"k elegido: {resultado.k}")
    ari = adjusted_rand_score(df["intencion"], resultado.etiquetas)
    print(f"Concordancia con las intenciones etiquetadas (ARI): {ari:.3f}\n")

    df["grupo"] = resultado.etiquetas
    grupos = []
    for grupo, filas in df.groupby("grupo"):
        dominante = filas["intencion"].value_counts()
        ejemplos = representantes(resultado, preguntas, grupo)
        grupos.append(
            {
                "grupo": int(grupo),
                "preguntas": len(filas),
                "intencion_dominante": dominante.index[0],
                "pureza": round(dominante.iloc[0] / len(filas), 3),
                "ejemplos": ejemplos,
            }
        )
        print(f"Grupo {grupo} ({len(filas)} preguntas, {dominante.index[0]} {dominante.iloc[0] / len(filas):.0%})")
        for ejemplo in ejemplos:
            print(f"   · {ejemplo}")

    salida = ML_DIR / "resultados" / "temas_kmeans.json"
    salida.parent.mkdir(exist_ok=True)
    salida.write_text(
        json.dumps(
            {"k": resultado.k, "silueta_por_k": resultado.silueta_por_k, "ari": round(ari, 4), "grupos": grupos},
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    print(f"\nGuardado: {salida.relative_to(ML_DIR.parent)}")


if __name__ == "__main__":
    main()
