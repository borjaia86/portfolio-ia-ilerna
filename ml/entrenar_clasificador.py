"""Entrena el clasificador de intención de las preguntas (OE4).

Clases: experiencia, formacion, proyectos, habilidades, contacto,
fuera_de_ambito. Objetivo de la propuesta: F1 macro ≥ 0,80 en validación.

Proceso:
1. Carga `data/preguntas_sinteticas.csv` y separa un 20 % de test
   estratificado (no se toca hasta el final).
2. Compara dos modelos con validación cruzada estratificada de 5 particiones
   sobre el 80 % restante:
   - línea base: TF-IDF (palabras y bigramas) + regresión logística;
   - propuesta: embeddings de Gemini + regresión logística.
3. Elige el de mejor F1 macro en validación cruzada, lo reentrena con todo el
   80 % y lo evalúa una sola vez sobre el test.
4. Guarda el modelo (`modelos/clasificador_intencion.joblib`), las métricas
   (`resultados/metricas.json`) y la matriz de confusión
   (`resultados/matriz_confusion.csv`).

Uso (desde la carpeta raíz del proyecto):
    backend\\.venv\\Scripts\\python ml\\entrenar_clasificador.py
"""

from __future__ import annotations

import json
from datetime import datetime, timezone

import joblib
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import classification_report, confusion_matrix, f1_score
from sklearn.model_selection import StratifiedKFold, cross_val_score, train_test_split
from sklearn.pipeline import make_pipeline

from embeddings import DIMENSIONS, ML_DIR, MODEL as EMBEDDING_MODEL, embed

DATASET = ML_DIR / "data" / "preguntas_sinteticas.csv"
MODEL_FILE = ML_DIR / "modelos" / "clasificador_intencion.joblib"
RESULTS_DIR = ML_DIR / "resultados"

LABELS = ["experiencia", "formacion", "proyectos", "habilidades", "contacto", "fuera_de_ambito"]
SEED = 42
F1_OBJETIVO = 0.80


def main() -> None:
    df = pd.read_csv(DATASET)
    print(f"Dataset: {len(df)} preguntas")
    print(df.groupby(["intencion", "idioma"]).size().unstack().to_string(), "\n")

    train, test = train_test_split(df, test_size=0.2, stratify=df["intencion"], random_state=SEED)
    cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=SEED)

    candidatos = {
        "tfidf": (
            make_pipeline(
                TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True, strip_accents="unicode", lowercase=True),
                LogisticRegression(max_iter=2000, C=10),
            ),
            lambda textos: textos,
        ),
        "embeddings": (
            LogisticRegression(max_iter=2000, C=10),
            lambda textos: embed(list(textos)),
        ),
    }

    resultados_cv = {}
    for nombre, (modelo, features) in candidatos.items():
        X = features(train["pregunta"])
        scores = cross_val_score(modelo, X, train["intencion"], cv=cv, scoring="f1_macro")
        resultados_cv[nombre] = {"f1_macro_media": round(scores.mean(), 4), "f1_macro_std": round(scores.std(), 4)}
        print(f"[CV 5 particiones] {nombre:10s} F1 macro = {scores.mean():.3f} ± {scores.std():.3f}")

    mejor = max(resultados_cv, key=lambda n: resultados_cv[n]["f1_macro_media"])
    modelo, features = candidatos[mejor]
    modelo.fit(features(train["pregunta"]), train["intencion"])
    predicho = modelo.predict(features(test["pregunta"]))

    f1_test = f1_score(test["intencion"], predicho, average="macro")
    print(f"\nModelo elegido: {mejor}")
    print(f"[Test, {len(test)} preguntas no vistas] F1 macro = {f1_test:.3f} (objetivo ≥ {F1_OBJETIVO})")
    print(classification_report(test["intencion"], predicho, labels=LABELS, zero_division=0))

    matriz = pd.DataFrame(
        confusion_matrix(test["intencion"], predicho, labels=LABELS),
        index=[f"real_{label}" for label in LABELS],
        columns=[f"pred_{label}" for label in LABELS],
    )
    print(matriz.to_string(), "\n")

    errores = test.assign(predicho=predicho).query("intencion != predicho")
    if not errores.empty:
        print("Errores en test:")
        for row in errores.itertuples():
            print(f"  '{row.pregunta}' → real {row.intencion}, predicho {row.predicho}")

    RESULTS_DIR.mkdir(exist_ok=True)
    MODEL_FILE.parent.mkdir(exist_ok=True)
    matriz.to_csv(RESULTS_DIR / "matriz_confusion.csv", encoding="utf-8")
    metricas = {
        "fecha": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "dataset": {"preguntas": len(df), "train": len(train), "test": len(test)},
        "validacion_cruzada": resultados_cv,
        "modelo_elegido": mejor,
        "test": {
            "f1_macro": round(f1_test, 4),
            "objetivo_f1_macro": F1_OBJETIVO,
            "cumple_objetivo": bool(f1_test >= F1_OBJETIVO),
            "por_clase": classification_report(
                test["intencion"], predicho, labels=LABELS, output_dict=True, zero_division=0
            ),
        },
    }
    (RESULTS_DIR / "metricas.json").write_text(json.dumps(metricas, ensure_ascii=False, indent=2), encoding="utf-8")
    joblib.dump(
        {
            "tipo": mejor,
            "modelo": modelo,
            "etiquetas": LABELS,
            "embedding_model": EMBEDDING_MODEL if mejor == "embeddings" else None,
            "embedding_dimensions": DIMENSIONS if mejor == "embeddings" else None,
            "f1_macro_test": round(f1_test, 4),
        },
        MODEL_FILE,
    )
    print(f"Guardado: {MODEL_FILE.relative_to(ML_DIR.parent)} y {RESULTS_DIR.relative_to(ML_DIR.parent)}/")


if __name__ == "__main__":
    main()
