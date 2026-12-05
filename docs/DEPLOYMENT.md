# Manual de despliegue

IALerna se despliega en cuatro servicios con capa gratuita (coste 0 €). Todos leen
el mismo repositorio de GitHub y se actualizan solos con cada `git push` a la rama
principal.

| Servicio | Qué aloja | Plan |
|---|---|---|
| **MongoDB Atlas** | Histórico anónimo de preguntas (colección `interactions`) | M0 gratuito (512 MB) |
| **Render** | Backend FastAPI + agente Gemini | Free (se duerme tras 15 min sin uso) |
| **Cloudflare Pages** | Frontend estático (Astro) | Free |
| **Streamlit Community Cloud** | Panel de métricas | Gratuito |
| **GitHub Actions** | Integración continua: pruebas y build | Gratuito en repositorios públicos |

Orden recomendado: **1) MongoDB → 2) backend → 3) frontend → 4) panel**. Cada paso
necesita una URL o una cadena de conexión del anterior.

> Las claves (`GEMINI_API_KEY`, `MONGODB_URI`) solo se escriben en el panel de cada
> servicio. Nunca van en el repositorio ni en variables `PUBLIC_*`.

---

## 0. Requisitos previos

1. Repositorio en GitHub con el código (rama principal `main`).
2. Clave de Gemini creada en [Google AI Studio](https://aistudio.google.com/apikey)
   con el nivel gratuito.
3. Comprobación en local de que todo pasa:

   ```powershell
   cd backend; .venv\Scripts\python -m pytest -q; cd ..
   backend\.venv\Scripts\python -m pytest dashboard -q
   cd frontend; npm run build; cd ..
   ```

---

## 1. Base de datos: MongoDB Atlas

1. Crear una cuenta en [MongoDB Atlas](https://www.mongodb.com/cloud/atlas/register) y
   un clúster **M0 (Free)** en una región europea.
2. **Database Access** → crear un usuario de base de datos (por ejemplo `ialerna`) con
   el rol *Read and write to any database*. Guardar la contraseña.
3. **Network Access** → añadir `0.0.0.0/0`. Render y Streamlit no tienen IP fija en el
   plan gratuito, así que el acceso se protege con usuario y contraseña.
4. **Connect → Drivers** → copiar la cadena de conexión
   `mongodb+srv://ialerna:<contraseña>@<clúster>.mongodb.net/` y sustituir la contraseña.
5. No hace falta crear la base de datos ni la colección: el backend crea
   `ialerna.interactions` con la primera pregunta.

---

## 2. Backend: Render

1. [Render](https://render.com) → **New → Web Service** → conectar el repositorio.
2. Configuración:

   | Campo | Valor |
   |---|---|
   | Root Directory | `backend` |
   | Runtime | Python 3 |
   | Build Command | `pip install -r requirements.txt` |
   | Start Command | `python run.py` |
   | Instance Type | Free |

3. Variables de entorno (**Environment**):

   | Variable | Valor |
   |---|---|
   | `PYTHON_VERSION` | `3.12.8` |
   | `GEMINI_API_KEY` | la clave de AI Studio |
   | `HOST` | `0.0.0.0` |
   | `ENVIRONMENT` | `production` |
   | `RELOAD` | `false` |
   | `BACKEND_CORS_ORIGINS` | `["https://<proyecto>.pages.dev"]` (se completa en el paso 3) |
   | `MONGODB_URI` | la cadena de conexión del paso 1 |

   `PORT` lo pone Render. El modelo, los reintentos y el tiempo máximo tienen valores
   por defecto (ver `backend/.env.example`); solo se cambian si hace falta.

4. **Verificación:**
   - `https://<servicio>.onrender.com/health` responde `{"status":"ok"}`.
   - En los *logs* aparece «Datos del portfolio validados contra su JSON Schema». Si un
     JSON no es válido, el servicio no arranca y el log indica el archivo y el campo.

---

## 3. Frontend: Cloudflare Pages

1. [Cloudflare](https://dash.cloudflare.com) → **Workers & Pages → Create → Pages →
   Connect to Git** → elegir el repositorio.
2. Configuración del build:

   | Campo | Valor |
   |---|---|
   | Framework preset | Astro |
   | Root directory | `frontend` |
   | Build command | `npm run build` |
   | Build output directory | `dist` |

3. Variables de entorno: `PUBLIC_API_URL = https://<servicio>.onrender.com` y
   `NODE_VERSION = 22`.
4. Al terminar, copiar el dominio (`https://<proyecto>.pages.dev`), ponerlo en
   `BACKEND_CORS_ORIGINS` de Render y guardar (Render se redespliega solo).
5. **Verificación:** abrir la web, hacer una pregunta y comprobar en la pestaña
   *Network* que `/api/v1/chat/stream` responde `200`, sin errores de CORS.

> `PUBLIC_API_URL` se incrusta en el build: si cambia, hay que volver a desplegar.

---

## 4. Panel: Streamlit Community Cloud

1. [Streamlit Community Cloud](https://share.streamlit.io) → **Create app** → elegir el
   repositorio y la rama.
2. **Main file path:** `dashboard/app.py`. En *Advanced settings*, Python 3.12.
   Las dependencias se instalan desde `dashboard/requirements.txt` y el tema claro se lee
   de `.streamlit/config.toml`.
3. **Secrets** (formato TOML):

   ```toml
   GEMINI_API_KEY = "la clave de AI Studio"
   MONGODB_URI = "mongodb+srv://ialerna:<contraseña>@<clúster>.mongodb.net/"
   MONGODB_DB = "ialerna"
   MONGODB_COLLECTION = "interactions"
   ```

   El panel necesita la clave de Gemini para calcular los embeddings con los que el
   clasificador asigna un tema a cada pregunta.
4. **Verificación:** con el interruptor *Usar histórico simulado* desactivado, la línea
   «Fuente» debe decir *MongoDB Atlas* y el número de preguntas debe crecer al hacer
   preguntas en la web (los datos se guardan en caché 5 minutos).

---

## 5. Integración continua: GitHub Actions

El flujo `.github/workflows/ci.yml` se ejecuta en cada `push` y *pull request*:

| Trabajo | Qué comprueba |
|---|---|
| Backend y panel | `pytest` del backend (51 pruebas) y del ETL del panel (7 pruebas) |
| Frontend | `npm ci` y `npm run build` (incluye `astro check`) |

Render, Cloudflare Pages y Streamlit despliegan por su cuenta desde la rama
principal. Si una prueba falla, el aviso aparece en la pestaña **Actions** de GitHub
antes de dar por buena la versión. Las pruebas no llaman a Gemini: usan una clave
falsa y la evaluación real (`RUN_EVAL=1`) se lanza a mano.

---

## Lista de comprobación de una versión

1. Las pruebas pasan en GitHub Actions (marca verde en el *commit*).
2. `/health` responde `ok` en Render.
3. La web responde una pregunta en español y otra en inglés.
4. Una pregunta fuera de ámbito («¿quién ganó el Mundial?») se rechaza con educación.
5. La pregunta aparece en el panel con la fuente *MongoDB Atlas*.
6. Ninguna clave aparece en el repositorio (`git grep -n "AIza"` no devuelve nada).

---

## Problemas frecuentes

| Síntoma | Causa probable | Solución |
|---|---|---|
| La primera respuesta tarda ~50 s o da `502` | El backend estaba dormido (plan Free) | Esperar al arranque y repetir |
| Error de CORS en la consola | El dominio de Pages no está en `BACKEND_CORS_ORIGINS` | Añadirlo (lista JSON) y guardar |
| La web llama a `localhost` en producción | Falta `PUBLIC_API_URL` o no se redesplegó | Definirla en Cloudflare y redesplegar |
| Render marca el servicio como caído | Uvicorn escucha en `127.0.0.1` | `HOST=0.0.0.0` |
| El servicio no arranca y el log cita un JSON | Un archivo de `app/data/` no cumple su JSON Schema | Corregir el campo indicado |
| `429 Too Many Requests` | Límite de 10 preguntas/min por IP, o cuota de Gemini | Esperar un minuto |
| El panel dice «archivo local» en la nube | Faltan los *secrets* de MongoDB en Streamlit | Añadir `MONGODB_URI` y reiniciar la app |
| `ServerSelectionTimeoutError` de MongoDB | IP no permitida o contraseña errónea | Revisar *Network Access* y la cadena de conexión |
