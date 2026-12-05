# IALerna

**IALerna** es un portfolio profesional conversacional. En lugar de leer un currículum
cerrado, el visitante pregunta en lenguaje natural (español o inglés) y un agente de IA
responde con un resumen y bloques visuales (experiencia, formación, habilidades,
proyectos, contacto…) construidos **solo** con los datos validados del perfil.

Proyecto final del Curso de Especialización en Inteligencia Artificial y Big Data
(Ilerna, módulo MC088) — Borja González González.

| Pieza | Qué hace | Tecnología |
|---|---|---|
| Frontend | Web estática con la conversación y los bloques visuales (ES/EN) | Astro 5, React, TypeScript, Tailwind CSS |
| Backend | Agente con llamadas a funciones, *harness* y guardarraíles | Python 3.12, FastAPI, Google Gemini |
| Datos del perfil | 9 colecciones JSON validadas con JSON Schema al arrancar | JSON Schema (`jsonschema`) |
| Analítica | Registro anónimo de preguntas, clasificador de intención y k-means | scikit-learn, embeddings de Gemini |
| Panel | 4 métricas sobre el histórico de preguntas | Streamlit, pandas, MongoDB Atlas |
| Integración continua | Pruebas y build en cada *push* | GitHub Actions |

---

## Objetivos y resultados

| Objetivo | Criterio | Resultado |
|---|---|---|
| OE1 · Datos validados | 9 colecciones JSON válidas al 100 % | 9/9 (el backend no arranca si alguna falla) |
| OE2 · Agente fiable | ≥ 90 % de un banco de preguntas sin inventar | 32/32 (`backend/evaluacion/resultados/informe.md`) |
| OE3 · Interfaz | ≥ 8 bloques visuales, ES/EN, móvil | 11 tipos de bloque, ES/EN, adaptable |
| OE4 · Clasificador | F1 macro ≥ 0,80 + k-means | F1 0,986 (TF-IDF: 0,667); k-means con ARI 0,84 |
| OE5 · Panel | 4 métricas sobre el histórico anónimo | Temas, herramientas, tiempos y preguntas sin respuesta |
| OE6 · Despliegue 0 € | Servicios gratuitos + CI desde GitHub | Guía en [`docs/DEPLOYMENT.md`](docs/DEPLOYMENT.md) |

---

## Arquitectura

```
 Visitante ──▶ Frontend (Cloudflare Pages)
                  │  POST /api/v1/chat/stream (SSE)
                  ▼
              Backend FastAPI (Render)
                  │  harness: reintentos, modelo de respaldo, tiempo máximo
                  │  guardarraíles: esquema de salida, ámbito, límites, CORS
                  ├──▶ Gemini ⇄ herramientas get_* ──▶ app/data/*.json (validados)
                  └──▶ registro anónimo ──▶ MongoDB Atlas (o JSONL en local)
                                                  │
                                                  ▼
                                    Panel Streamlit: clasificador + k-means + 4 métricas
```

Detalle del flujo del agente en [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md).

---

## Estructura

```
portfolio-ia-ilerna/
├── backend/            API FastAPI + agente Gemini
│   ├── app/
│   │   ├── ai/           Bucle de llamadas a funciones y harness (ModelCaller)
│   │   ├── analytics/    Registro anónimo de interacciones (MongoDB / JSONL)
│   │   ├── data/         Datos del perfil (JSON) y sus JSON Schema
│   │   ├── prompts/      Instrucciones del sistema (ámbito, grounding, idioma)
│   │   ├── schemas/      Contratos Pydantic (AgentResponse, ChatRequest)
│   │   ├── tools/        Herramientas get_* que lee el modelo
│   │   └── utils/        Validación de datos con JSON Schema
│   ├── evaluacion/     Banco de 32 preguntas y evaluador (OE2)
│   └── tests/          Pruebas con pytest
├── frontend/           Web Astro + React (ES/EN)
├── ml/                 Dataset sintético, embeddings, clasificador y k-means (OE4)
├── dashboard/          Panel Streamlit, ETL e histórico simulado (OE5)
├── docs/               Arquitectura y manual de despliegue
└── .github/workflows/  Integración continua
```

---

## Puesta en marcha en local (Windows)

Requisitos: Python 3.12, Node.js 20 y una clave gratuita de
[Google AI Studio](https://aistudio.google.com/apikey).

### 1. Backend

```powershell
cd backend
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env      # y rellenar GEMINI_API_KEY
python run.py
```

API en `http://127.0.0.1:8000` y documentación interactiva en `/docs`.

### 2. Frontend

```powershell
cd frontend
npm install
copy .env.example .env      # PUBLIC_API_URL = URL del backend
npm run dev
```

Web en `http://localhost:4321`.

### 3. Panel de métricas

Desde la raíz del proyecto, con el entorno del backend:

```powershell
backend\.venv\Scripts\pip install -r dashboard\requirements.txt
backend\.venv\Scripts\streamlit run dashboard\app.py
```

Sin `MONGODB_URI` el panel lee `backend/logs/interactions.jsonl`. El interruptor
**Usar histórico simulado** muestra un histórico ficticio de 320 preguntas
(`dashboard/generar_historial_simulado.py`) para enseñar el panel con suficientes datos.

### 4. Aprendizaje automático (opcional)

```powershell
backend\.venv\Scripts\python ml\entrenar_clasificador.py   # entrena y guarda ml/modelos/
backend\.venv\Scripts\python ml\agrupar_temas.py           # k-means sobre el dataset
```

---

## Pruebas

```powershell
cd backend
.venv\Scripts\python -m pytest -q                 # 51 pruebas del backend
cd ..
backend\.venv\Scripts\python -m pytest dashboard -q  # 7 pruebas del ETL del panel
```

La evaluación contra el modelo real (OE2) consume cuota de la API y va aparte:

```powershell
cd backend
.venv\Scripts\python -m evaluacion.evaluar_agente
```

---

## Variables de entorno

Plantillas en `backend/.env.example` y `frontend/.env.example`. Los `.env` reales no
se suben al repositorio. Las variables `PUBLIC_*` del frontend viajan al navegador:
nunca contienen secretos (la clave de Gemini vive solo en el backend).

---

## Documentación

- [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md): flujo del agente, eventos SSE, herramientas y contrato de bloques.
- [`docs/DEPLOYMENT.md`](docs/DEPLOYMENT.md): manual de despliegue (Render, Cloudflare Pages, MongoDB Atlas, Streamlit) y verificación.
- [`backend/app/data/README.md`](backend/app/data/README.md): forma de los JSON del perfil.
- [`backend/app/schemas/README.md`](backend/app/schemas/README.md): contrato de bloques visuales.

---

Desarrollado por Borja González González.
