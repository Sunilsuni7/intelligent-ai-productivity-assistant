<div align="center">

# AssistantOS — Intelligent AI Personal Computer Assistant

**Full-Stack AI Productivity, Document Intelligence, Real-Time Analytics & Secure Local PC Monitoring Platform**

[![Live Demo](https://img.shields.io/badge/Live%20App-Vercel-000000?style=for-the-badge&logo=vercel)](https://intelligent-ai-productivity-assistant.vercel.app/)
[![Backend API](https://img.shields.io/badge/Backend%20API-Render-46E3B7?style=for-the-badge&logo=render&logoColor=000)](https://assistantos-backend.onrender.com/api/health)
[![React 19](https://img.shields.io/badge/React-19-61DAFB?style=for-the-badge&logo=react&logoColor=000)](https://react.dev/)
[![FastAPI](https://img.shields.io/badge/FastAPI-Python-009688?style=for-the-badge&logo=fastapi&logoColor=fff)](https://fastapi.tiangolo.com/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-Production-4169E1?style=for-the-badge&logo=postgresql&logoColor=fff)](https://www.postgresql.org/)

</div>

---

## 1. Project Title and Description

**Intelligent AI Personal Computer Assistant (AssistantOS)** is a full-stack, multi-user personal productivity and computer assistant web application. It combines conversational Google Gemini AI with tool execution, task and recurring reminder management, real-time browser desktop notifications, document intelligence (PDF/DOCX/TXT), browser voice interaction, real-time analytics, and a loopback-only Local Windows PC Agent.

---

## 2. Live Demo Link

- **Live Frontend (Vercel):** [https://intelligent-ai-productivity-assistant.vercel.app/](https://intelligent-ai-productivity-assistant.vercel.app/)
- **Backend API (Render):** [https://assistantos-backend.onrender.com](https://assistantos-backend.onrender.com)
- **Health Check Endpoint:** [https://assistantos-backend.onrender.com/api/health](https://assistantos-backend.onrender.com/api/health)

---

## 3. Project Overview

AssistantOS is designed as a secure, user-isolated productivity workspace:
- **Cloud Web Application:** Users register/sign in from any browser, manage tasks, schedule recurring reminders, upload and query documents, converse with an AI assistant, and inspect real-time productivity analytics backed by PostgreSQL on Render.
- **Local Windows PC Companion:** When run locally on a user's Windows computer, a separate loopback-only `local_agent/` service (`127.0.0.1:8765`) streams real hardware telemetry (CPU, RAM, disk, battery, network, uptime, running processes) and performs allowlisted local actions with explicit confirmation.

---

## 4. Key Features

- **JWT Authentication & Multi-User Isolation:** Secure registration, login, `bcrypt` password hashing, token revocation on logout (`revoked_tokens`), and strict per-user isolation across all database entities.
- **Conversational AI Assistant & Agent:** Multi-turn session memory, Gemini tool-calling (`gemini-3.5-flash` with `gemini-3.5-flash-lite` fallback), deterministic offline fallback, risk-tiered safety checks, and confirmation dialogs for sensitive actions.
- **Tasks, Recurring Reminders & Calendar:** Priorities (`low`, `medium`, `high`, `urgent`), statuses (`pending`, `in_progress`, `completed`), due dates/times, categories, search/filter/sort, duplicate prevention, recurring reminders (`daily`, `weekly`, `monthly`, `custom`), Monthly/Weekly calendar views, and in-app notification bell.
- **Real-Time Browser Desktop Notifications:** Uses the browser `Notification` API with centralized polling, `BroadcastChannel` + `localStorage` + database (`desktop_delivered`) deduplication, click-to-navigate to `/reminders`, and permission controls in Settings.
- **Document Intelligence (PDF, DOCX, TXT):** Upload validation (extension, MIME type, binary signatures, size limit, encrypted/corrupted checks, filename sanitization), map-reduce summarization for long documents, key-point extraction, single-document and multi-document grounded Q&A with page/section citations.
- **Browser Voice Assistant:** Web Speech API (`SpeechRecognition`) with live recognized-text preview, duplicate-submission prevention, microphone error fallback to text chat, and client-side Text-to-Speech (`speechSynthesis`) Play/Stop controls.
- **Local Windows PC Agent & Monitoring:** Loopback-only (`127.0.0.1:8765`) telemetry via `psutil`, CPU/RAM history charts, searchable/sortable process monitor, allowlisted local actions (`open_app`, `open_url`, `open_folder`), and guarded user-process termination.
- **Real-Time Analytics Dashboard:** SQLAlchemy aggregations across tasks, reminders, AI tool usage, documents, and PC metric snapshots with `Today`, `7d`, `30d`, and `Custom` date filters plus configurable auto-refresh.

---

## 5. Technology Stack

| Layer | Technologies |
| :--- | :--- |
| **Frontend** | React 19, Vite 8, Tailwind CSS 4, React Router 7, Axios, Recharts 3, Lucide Icons |
| **Backend** | Python 3.13, FastAPI, Uvicorn, SQLAlchemy, Alembic, Pydantic, APScheduler |
| **AI & Documents** | Google GenAI SDK (`google-genai`), `pypdf`, `python-docx` |
| **Auth & Security** | `PyJWT`, `bcrypt`, `email-validator`, CORS middleware, input/upload sanitization |
| **Local PC Agent** | `psutil`, loopback FastAPI daemon (`127.0.0.1:8765`), `X-Agent-Token` pairing |
| **Database** | PostgreSQL (`psycopg2-binary`) in production, SQLite in local development |
| **Testing** | `pytest`, `httpx`, Vitest 5, React Testing Library, `jsdom` |
| **Hosting** | Vercel (Frontend SPA), Render (FastAPI Backend + Managed PostgreSQL) |

---

## 6. Frontend Architecture

- Located in `frontend/` (`React 19 + Vite`).
- **Routing (`frontend/src/App.jsx`):** Protected routes wrapped in `<AuthProvider>`, `<AppProvider>`, `<BrowserRouter>`, and `<DesktopNotificationBridge />`.
- **Pages (`frontend/src/pages/`):** `Dashboard`, `AIAssistant`, `Tasks`, `Reminders`, `Documents`, `Memory`, `PCMonitoring`, `Analytics`, `ActivityHistory`, `Settings`, `Login`, `Register`, `ForgotPassword`.
- **API Layer (`frontend/src/services/`):** Centralized Axios client (`api.js`) reading `import.meta.env.VITE_API_BASE_URL` (falling back to `http://localhost:8000` only in local dev), attaching JWT `Authorization: Bearer` headers and `X-Session-Id`.
- **SPA Routing (`frontend/vercel.json`):** Rewrites all routes `/(.*)` to `/index.html` so browser refreshes on deep routes work cleanly.

---

## 7. Backend Architecture

- Located in `app/` (`FastAPI`).
- **Entrypoint (`app/main.py`):** Configures CORS from `CORS_ORIGINS`, disables `debug`, `/docs`, and `/redoc` when `ENVIRONMENT=production`, initializes the APScheduler reminder loop, and mounts `auth_router` and `router`.
- **Modular Services:**
  - `app/auth/` — User registration, login, JWT creation/verification, token revocation.
  - `app/agent/` & `app/ai/` — Planner, executor, tool registry, risk/confirmation policy, Gemini integration, and deterministic fallback handlers.
  - `app/tasks/` & `app/reminders/` — Task and recurring reminder persistence.
  - `app/documents/` — Secure upload validation, disk storage in `DOCUMENT_STORAGE_DIR`, chunking, summarization, key points, and Q&A.
  - `app/analytics/` — Real-time dashboard aggregation (`dashboard_service.py`).
  - `app/api/routes.py` — Protected REST endpoints + `/health` and `/api/health`.

---

## 8. Database Architecture

- Managed with **SQLAlchemy ORM** (`app/models/orm.py`) and **Alembic** (`alembic/versions/`).
- **Development:** SQLite (`productivity.db` by default).
- **Production:** Managed **PostgreSQL** on Render via `DATABASE_URL` (`postgresql+psycopg2://...`).
- **Core Tables:** `users`, `revoked_tokens`, `chat_sessions`, `chat_messages`, `tasks`, `reminders`, `notifications`, `documents`, `document_chunks`, `memories`, `tool_activity`, `audit_logs`, `user_preferences`, `device_connections`, `pc_metric_snapshots`, `pending_confirmations`.

---

## 9. AI Integration (Gemini)

- Uses the official `google-genai` SDK configured via `GEMINI_API_KEY`.
- **Models:** Primary `gemini-3.5-flash` with automatic fallback to `gemini-3.5-flash-lite` and controlled retry handling for transient API/quota errors.
- **Deterministic Fallback:** When Gemini is unavailable or hits quota limits, `app/ai/assistant.py` and `app/documents/service.py` fall back to deterministic tool routing (tasks, overdue items, schedule summaries, analytics summaries, and extractive document summaries/excerpts) without fabricating facts.

---

## 10. Authentication and Security

- Passwords hashed with `bcrypt`; plain-text passwords are never stored.
- JWT access tokens (`HS256`) validated on every protected endpoint via `get_current_user`; logout persists token JTI in `revoked_tokens`.
- Strict `user_id` filtering on all tasks, reminders, notifications, documents, chats, memories, PC snapshots, and analytics.
- Document uploads validate extension, MIME type, binary signatures (`%PDF-`, ZIP `word/document.xml`), file size (`MAX_DOCUMENT_SIZE_BYTES`), encrypted PDFs, and strip directory traversal from filenames.
- Production mode disables FastAPI `debug` and Swagger/Redoc docs, restricts CORS to `CORS_ORIGINS`, and excludes `.env`, `*.db`, `*.bak`, and `uploads/` via `.gitignore`.

---

## 11. Desktop Notifications

- Implemented via `frontend/src/services/desktopNotificationManager.js` and `DesktopNotificationBridge.jsx`.
- **Permission Flow:** Users explicitly click **Enable Notifications** in **Settings** (`Enabled`, `Blocked`, `Not Enabled`, `Unsupported` states) and can test with **Test Notification**.
- **Deduplication:** Combines backend `Notification.dedupe_key` (`reminder_due:{id}:{date}:{time}`) + `desktop_delivered` persistence, `localStorage` lock, `BroadcastChannel`, and browser notification `tag` so refreshes and multiple tabs never show duplicates.
- **Click Navigation:** Clicking a desktop notification focuses the browser window and navigates to `/reminders`.

---

## 12. Local Windows PC Agent

- Located in `local_agent/` (`metrics.py`, `actions.py`, `server.py`).
- **Security:** Binds **strictly to `127.0.0.1:8765`** (never `0.0.0.0`), validates `X-Agent-Token` pairing headers, and rejects unauthorized browser `Origin` headers (`403`).
- **Capabilities:** Collects Windows OS, CPU, RAM, disk, battery, network, uptime, and running process telemetry (`psutil`), flags high-resource processes, enforces an explicit action allowlist (`open_app`, `open_url`, `open_folder`, `refresh_metrics`, `get_system_info`), and requires confirmation + PID/name revalidation before terminating non-critical user processes.

---

## 13. Project Folder Structure

```text
intelligent-ai-productivity-assistant-main/
├── alembic/                      # Alembic migrations (0001 through 0007)
├── app/
│   ├── agent/                    # AI agent loop, safety, tool registry, tools
│   ├── ai/                       # Gemini client, intent detection, fallback
│   ├── analytics/                # Real-time dashboard aggregation service
│   ├── api/                      # FastAPI REST endpoints (routes.py)
│   ├── auth/                     # JWT auth, bcrypt, dependencies
│   ├── database/                 # SQLAlchemy engine & session setup
│   ├── documents/                # Upload validation, PDF/DOCX/TXT extraction, Q&A
│   ├── memory/                   # Persistent user memory & preferences
│   ├── models/                   # SQLAlchemy ORM models
│   ├── planning/                 # Multi-step task planning helpers
│   ├── reminders/                # Reminder manager & APScheduler
│   ├── schemas/                  # Pydantic request/response schemas
│   ├── security/                 # Input sanitization & key-redaction validators
│   ├── tasks/                    # Task manager
│   ├── voice/                    # Local voice helpers (cloud-safe conditional imports)
│   └── main.py                   # FastAPI application entrypoint
├── local_agent/                  # Loopback-only Windows PC Agent (127.0.0.1:8765)
├── frontend/                     # React 19 + Vite frontend
│   ├── src/components/           # UI components & DesktopNotificationBridge
│   ├── src/context/              # AuthContext & AppContext
│   ├── src/pages/                # Dashboard, AIAssistant, Tasks, Reminders, etc.
│   ├── src/services/             # Axios API clients & desktopNotificationManager
│   ├── src/test/                 # Vitest test suite
│   ├── .env.example              # Frontend env template
│   └── vercel.json               # Vercel SPA rewrite rules
├── tests/                        # Backend pytest suite
├── .env.example                  # Backend env template
├── .gitignore                    # Excludes .env, *.db, *.bak, uploads, dist, node_modules
├── docker-compose.yml            # Local PostgreSQL container config
├── render.yaml                   # Render FastAPI + PostgreSQL Blueprint
├── requirements.txt              # Cloud Python dependencies
└── requirements-local.txt        # Local-only dependencies (includes PyAudio)
```

---

## 14. Installation and Setup

### Prerequisites
- Python 3.11+ (tested on Python 3.13)
- Node.js 18+ and npm
- Git
- Google Gemini API key (optional; deterministic fallback works without it)

### Clone Repository
```bash
git clone https://github.com/Sunilsuni7/intelligent-ai-productivity-assistant.git
cd intelligent-ai-productivity-assistant
```

---

## 15. Environment Variables

Copy `.env.example` to `.env` in the project root (never commit `.env`):

```env
ENVIRONMENT=development
DATABASE_URL=sqlite:///./productivity.db
GEMINI_API_KEY=your_gemini_api_key_here
GEMINI_MODEL=gemini-3.5-flash
GEMINI_FALLBACK_MODEL=gemini-3.5-flash-lite
GEMINI_TIMEOUT_SECONDS=20
GEMINI_MAX_RETRIES=2
JWT_SECRET_KEY=your_jwt_secret_key_here
JWT_ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=60
CORS_ORIGINS=http://localhost:5173,http://127.0.0.1:5173
MAX_DOCUMENT_SIZE_BYTES=10485760
DOCUMENT_STORAGE_DIR=uploads/documents
LOCAL_AGENT_PORT=8765
```

For the frontend (`frontend/.env.example` -> `frontend/.env`):

```env
VITE_API_BASE_URL=http://localhost:8000
```

---

## 16. Backend Setup

```bash
# Cloud/standard backend dependencies
pip install -r requirements.txt

# Optional: for local Windows microphone capture via PyAudio
pip install -r requirements-local.txt

# Run database migrations
python -m alembic upgrade head

# Start FastAPI backend
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

---

## 17. Frontend Setup

```bash
cd frontend
npm install
npm run dev -- --host 127.0.0.1 --port 5173
```

Open `http://127.0.0.1:5173` in your browser.

---

## 18. Database and Alembic Migrations

All schema changes are tracked in `alembic/versions/` (`0001_initial_schema` through `0007_desktop_notifications`):

```bash
# Apply all migrations to head
python -m alembic upgrade head

# Check current revision
python -m alembic current
```

---

## 19. Deployment Architecture (Vercel + Render + PostgreSQL)

```text
User Browser (HTTPS)
   │
   ▼
Vercel Frontend (React 19 + Vite)
https://intelligent-ai-productivity-assistant.vercel.app
   │  VITE_API_BASE_URL + JWT Bearer Auth
   ▼
Render Web Service (FastAPI + Uvicorn)
https://assistantos-backend.onrender.com
   │
   ├──▶ Render Managed PostgreSQL (DATABASE_URL)
   └──▶ Google Gemini API (GEMINI_API_KEY)
```

- **Render (`render.yaml`):** Builds with `pip install -r requirements.txt`, runs `python -m alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port $PORT`, health-checks `/api/health`, and connects to managed PostgreSQL.
- **Vercel (`frontend/vercel.json`):** Root directory `frontend`, build command `npm run build`, output directory `dist`, `VITE_API_BASE_URL=https://assistantos-backend.onrender.com`, and SPA rewrites to `/index.html`.
- **CORS:** Set `CORS_ORIGINS=https://intelligent-ai-productivity-assistant.vercel.app` in Render environment settings.

---

## 20. API Documentation

- **Health:** `GET /health`, `GET /api/health`
- **Auth:** `POST /api/auth/register`, `POST /api/auth/login`, `POST /api/auth/logout`, `GET /api/auth/me`
- **AI Chat:** `POST /api/chat`, `GET /api/chat/sessions`, `POST /api/chat/sessions`, `GET /api/chat/history`, `DELETE /api/chat/history`
- **Tasks & Reminders:** `GET/POST /api/tasks`, `PUT/DELETE /api/tasks/{id}`, `GET/POST /api/reminders`, `PUT/DELETE /api/reminders/{id}`, `GET /api/reminders/due`, `GET /api/calendar`
- **Notifications:** `GET /api/notifications`, `POST /api/notifications/{id}/read`, `POST /api/notifications/read-all`, `POST /api/notifications/{id}/desktop-delivered`, `DELETE /api/notifications/{id}`
- **Documents:** `GET /api/documents`, `POST /api/documents/upload`, `POST /api/documents/{id}/summarize`, `POST /api/documents/{id}/key-points`, `POST /api/documents/{id}/ask`, `POST /api/documents/ask-multi`, `DELETE /api/documents/{id}`
- **PC Monitoring (Local Agent):** `GET /api/pc/status`, `POST /api/pc/agent/connect`, `POST /api/pc/agent/disconnect`, `GET /api/pc/metrics`, `GET /api/pc/processes`, `POST /api/pc/actions/execute`, `POST /api/pc/processes/terminate`
- **Analytics:** `GET /api/analytics/overview`, `GET /api/analytics/productivity`, `GET /api/analytics/dashboard`, `GET /api/analytics/tasks`, `GET /api/analytics/reminders`, `GET /api/analytics/ai`, `GET /api/analytics/documents`, `GET /api/analytics/pc`

---

## 21. Testing

```bash
# Backend test suite (pytest)
python -m pytest -q

# Frontend test suite (Vitest)
cd frontend
npm run test

# Frontend production build
npm run build
```

---

## 22. Limitations

- **Local Windows PC Agent:** Runs on the user's own Windows machine bound strictly to `127.0.0.1:8765`. A cloud-hosted Render backend cannot reach a user's private `127.0.0.1` loopback port over the internet, so live PC hardware monitoring and local actions require running the backend and `local_agent` locally on the user's computer.
- **Browser Desktop Notifications:** Require explicit browser permission and deliver while the web app is open (including background tabs and minimized windows). Notifications when the browser is completely closed require a separate Web Push implementation (Service Worker `push` + VAPID keys), which is not currently enabled.
- **Voice Input:** Depends on browser support for the Web Speech API (`SpeechRecognition` / `webkitSpeechRecognition`) and microphone permissions; unsupported browsers fall back to text chat.

---

## 23. Future Enhancements

- Web Push (`Service Worker` + VAPID) for reminder delivery when the browser is completely closed.
- Secure outbound WebSocket tunnel/relay for pairing the Local Windows PC Agent with the cloud-hosted backend.
- Multi-language speech recognition and downloadable analytics reports.

---

## 24. Author and GitHub Profile

- **Author:** Sunil
- **GitHub Profile:** [https://github.com/Sunilsuni7](https://github.com/Sunilsuni7)
- **Repository:** [https://github.com/Sunilsuni7/intelligent-ai-productivity-assistant](https://github.com/Sunilsuni7/intelligent-ai-productivity-assistant)
