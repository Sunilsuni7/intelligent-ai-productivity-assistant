# AssistantOS — Intelligent AI Personal Computer Assistant

A full-stack, multi-user AI personal productivity and computer assistant powered by **FastAPI**, **React 19 + Vite**, **Google Gemini**, **SQLAlchemy + Alembic**, and a loopback-only **Local PC Agent**.

---

## 1. Project Overview

AssistantOS combines conversational AI, tool-calling automation, personal task/reminder management, in-app notifications, calendar scheduling, document intelligence, browser voice interaction, real-time analytics, and secure local PC hardware/process monitoring behind JWT-authenticated, user-isolated APIs.

---

## 2. Main Features

- **Authentication & Multi-User Isolation**: Registration, login, logout token revocation, bcrypt password hashing, JWT bearer auth, and strict per-user data isolation.
- **AI Assistant & Agent**: Multi-turn context-aware chat with Gemini (`gemini-3.5-flash` + `gemini-3.5-flash-lite` fallback), deterministic offline fallback, risk-tiered tool execution, and explicit confirmation prompts for sensitive actions.
- **Advanced Productivity Management**: Tasks (`low`/`medium`/`high`/`urgent`, `pending`/`in_progress`/`completed`, due dates & times, categories, search/filter/sort, duplicate prevention), recurring reminders (`daily`/`weekly`/`monthly`/`custom`), interactive Monthly/Weekly Calendar, and in-app Notification bell.
- **Document Intelligence**: Secure PDF, DOCX, and TXT upload (MIME, magic-byte, size, encrypted/corrupted, and path-traversal checks), map-reduce summarization, key-point extraction, single-doc & multi-doc grounded Q&A with page/section citations.
- **Voice Assistant**: Browser-native Web Speech API recognition with live transcript preview, duplicate-submission guard, error fallback to text chat, and client-side Text-to-Speech Play/Stop controls.
- **Local PC Agent & Monitoring**: Loopback-only (`127.0.0.1:8765`) telemetry daemon reporting Windows CPU, RAM, disk, battery, network, uptime, running processes, allowlisted local actions, and guarded process termination.
- **Real-Time Analytics Dashboard**: Live SQLAlchemy aggregations across tasks, reminders, AI tool usage, documents, and PC performance snapshots with date filters (`Today`, `7d`, `30d`, `Custom`) and configurable auto-refresh.

---

## 3. Technology Stack

- **Backend**: Python 3.13, FastAPI, Uvicorn, SQLAlchemy, Alembic, Pydantic, APScheduler, `google-genai`, `pypdf`, `python-docx`, `psutil`, `bcrypt`, `PyJWT`
- **Frontend**: React 19, Vite 8, Tailwind CSS, React Router, Axios, Recharts, Lucide Icons
- **Database**: SQLite (local development) / PostgreSQL (`psycopg2-binary`, production)
- **Testing**: `pytest`, Vitest, React Testing Library

---

## 4. System Architecture

```text
React 19 + Vite SPA (http://127.0.0.1:5173)
   │  JWT Bearer Token + VITE_API_BASE_URL
   ▼
FastAPI Backend API (http://127.0.0.1:8000)
   ├── Auth & User Isolation (JWT + bcrypt + RevokedToken)
   ├── AI Agent & Tool Registry (Gemini + Deterministic Fallback)
   ├── Tasks, Reminders, Calendar, Notifications, Memory, Analytics
   ├── Document Service (PDF/DOCX/TXT + Chunking + Safe Disk Storage)
   ├── SQLAlchemy ORM + Alembic Migrations (SQLite / PostgreSQL)
   └── Local Agent Broker ──(X-Agent-Token, 127.0.0.1 only)──▶ Local PC Agent (127.0.0.1:8765)
```

---

## 5. Project Folder Structure

```text
intelligent-ai-productivity-assistant-main/
├── alembic/                  # Alembic migration scripts (0001 through 0006)
├── app/
│   ├── agent/                # Agent loop, planner, executor, safety, tools
│   ├── ai/                   # Gemini client, intent detection, fallback
│   ├── analytics/            # Real-time dashboard aggregation & legacy metrics
│   ├── api/                  # FastAPI routes
│   ├── auth/                 # JWT, password hashing, user dependencies
│   ├── database/             # SQLAlchemy engine, session, table setup
│   ├── documents/            # Secure upload validation, extraction, Q&A
│   ├── memory/               # Persistent user memory & preferences
│   ├── models/               # SQLAlchemy ORM models
│   ├── reminders/            # Reminder manager & APScheduler
│   ├── schemas/              # Pydantic request/response schemas
│   ├── tasks/                # Task manager
│   └── main.py               # FastAPI app entrypoint
├── local_agent/              # Loopback-only Windows/OS PC monitoring agent
├── frontend/                 # React 19 + Vite frontend
│   ├── src/components/       # Reusable UI components
│   ├── src/context/          # AuthContext & AppContext
│   ├── src/pages/            # Dashboard, AIAssistant, Tasks, Reminders, Documents, PCMonitoring, Analytics, etc.
│   ├── src/services/         # Axios API clients
│   ├── src/test/             # Vitest test suite
│   └── vercel.json           # Vercel SPA routing fallback
├── tests/                    # Backend pytest suite
├── .env.example              # Backend environment template
├── render.yaml               # Render backend + PostgreSQL blueprint
├── docker-compose.yml        # Local PostgreSQL service
└── requirements.txt          # Python dependencies
```

---

## 6. Prerequisites

- Python 3.11+ (tested on Python 3.13)
- Node.js 18+ and npm
- Google Gemini API key (optional; deterministic fallbacks work without it)
- PostgreSQL 15+ (optional; SQLite works out of the box for local development)

---

## 7. Installation Instructions

```bash
# 1. Clone or open the project root
cd intelligent-ai-productivity-assistant-main

# 2. Install backend dependencies
pip install -r requirements.txt

# 3. Install frontend dependencies
cd frontend
npm install
cd ..
```

---

## 8. Environment Configuration

Copy `.env.example` to `.env` in the project root and configure your values:

```bash
cp .env.example .env
```

Key variables:
- `ENVIRONMENT`: `development` or `production`
- `DATABASE_URL`: `sqlite:///./productivity.db` (dev) or `postgresql+psycopg2://...` (prod)
- `GEMINI_API_KEY`: Your Google Gemini API key (never commit `.env`)
- `JWT_SECRET_KEY`: Strong random secret for signing JWT tokens
- `CORS_ORIGINS`: Comma-separated allowed frontend origins

For frontend production builds, copy `frontend/.env.example` to `frontend/.env` and set `VITE_API_BASE_URL` to your deployed backend URL.

---

## 9. Database Setup and Migrations

Run Alembic migrations to initialize or upgrade the database to the latest revision (`0006_phase8_pc_monitoring`):

```bash
python -m alembic upgrade head
```

To verify current migration status:

```bash
python -m alembic current
```

---

## 10. Backend Startup

```bash
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

Health check endpoint: `GET http://127.0.0.1:8000/api/health`  
Swagger docs (development only): `http://127.0.0.1:8000/docs`

---

## 11. Frontend Startup

```bash
cd frontend
npm run dev -- --host 127.0.0.1 --port 5173
```

Open `http://127.0.0.1:5173` in your browser.

---

## 12. Local PC Agent Startup

The Local PC Agent (`local_agent/`) can be started directly from the **PC Monitoring** page (`Connect Agent`) or manually on your Windows machine:

```bash
python -m local_agent.server
```

It binds **exclusively to `127.0.0.1:8765`** and requires `X-Agent-Token` pairing authentication.

---

## 13. Testing Instructions

```bash
# Backend tests (pytest)
python -m pytest -q

# Frontend tests (Vitest)
cd frontend
npm run test

# Frontend production build
npm run build
```

---

## 14. API Documentation

- **Auth**: `/api/auth/register`, `/api/auth/login`, `/api/auth/logout`, `/api/auth/me`
- **Chat**: `/api/chat`, `/api/chat/sessions`, `/api/chat/history`
- **Tasks & Reminders**: `/api/tasks`, `/api/reminders`, `/api/notifications`, `/api/calendar`
- **Documents**: `/api/documents`, `/api/documents/upload`, `/api/documents/{id}/summarize`, `/api/documents/{id}/key-points`, `/api/documents/{id}/ask`, `/api/documents/ask-multi`
- **PC Monitoring**: `/api/pc/status`, `/api/pc/agent/connect`, `/api/pc/agent/disconnect`, `/api/pc/metrics`, `/api/pc/processes`, `/api/pc/actions/execute`, `/api/pc/processes/terminate`
- **Analytics**: `/api/analytics/overview`, `/api/analytics/productivity`, `/api/analytics/dashboard`, `/api/analytics/tasks`, `/api/analytics/reminders`, `/api/analytics/ai`, `/api/analytics/documents`, `/api/analytics/pc`

---

## 15. Deployment Instructions

### Backend (Render)
1. Push repository to GitHub (ensure `.env`, `*.db`, and `*.bak` are ignored via `.gitignore`).
2. Create a new **Blueprint** or **Web Service** on Render using `render.yaml`:
   - **Build Command**: `pip install -r requirements.txt`
   - **Start Command**: `python -m alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port $PORT`
   - **Health Check Path**: `/api/health`
3. Set environment variables: `ENVIRONMENT=production`, `DATABASE_URL` (Render PostgreSQL), `JWT_SECRET_KEY`, `GEMINI_API_KEY`, and `CORS_ORIGINS` (your Vercel frontend URL).

### Frontend (Vercel)
1. Import the `frontend/` directory in Vercel (includes `frontend/vercel.json` for SPA fallback).
2. **Build Command**: `npm run build`
3. **Output Directory**: `dist`
4. Set environment variable `VITE_API_BASE_URL` to your deployed Render backend URL.

---

## 16. Security Notes

- Passwords are hashed with `bcrypt`; JWTs are revoked on logout (`revoked_tokens` table).
- All user data (tasks, reminders, notifications, chat, memory, documents, PC snapshots, analytics) is isolated by `user_id`.
- Document uploads validate extension, MIME type, binary signatures, size limits, and sanitize filenames to prevent path traversal.
- In production (`ENVIRONMENT=production`), FastAPI debug mode and `/docs` / `/redoc` are disabled.
- Never expose `GEMINI_API_KEY`, `JWT_SECRET_KEY`, or `LOCAL_AGENT_TOKEN` in client code or logs.

---

## 17. Known Limitations

- **Local PC Agent Scope**: Local PC monitoring and local actions (`local_agent/`) run on the user's own Windows computer bound to `127.0.0.1:8765`. A cloud-hosted backend (e.g. Render) cannot directly reach a user's private `127.0.0.1` loopback port over the public internet; local monitoring and local PC actions require running the local agent on the user's machine alongside a local backend or secure local pairing.
- **Voice Input**: Relies on browser support for `window.SpeechRecognition` / `window.webkitSpeechRecognition` and microphone permissions; unsupported browsers fall back cleanly to text chat.
