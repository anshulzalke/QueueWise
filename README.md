# QueueWise – Smart Virtual Queue Management System

**"Wait Anywhere. Know Your Turn."**

QueueWise is a full-stack virtual queue management system designed for clinics, diagnostic centers, salons, banks, and service desks. Customers join queues via link or QR code without logging in, track live wait windows over WebSockets, receive deduplicated multi-stage return alerts, confirm arrival in two steps, and rejoin at the tail of the queue if a grace period expires.

---

## Tech Stack

- **Backend:** Python 3.11+, FastAPI, SQLAlchemy 2.0 (Async + `psycopg`), Alembic, Pydantic v2, JWT (`python-jose` + `bcrypt`), Native FastAPI WebSockets, `qrcode[pil]`
- **Database:** PostgreSQL 16 (Docker Compose or local PostgreSQL)
- **Frontend:** React 18, TypeScript, Vite, Tailwind CSS (Light/Dark mode), React Router, Axios, Recharts, Lucide Icons
- **Testing:** `pytest`, `pytest-asyncio`, `httpx`

---

## Architecture Highlights

- **Strict Server-Side Token State Machine:** `WAITING` → `ON_THE_WAY` → `ARRIVED` → `CALLED` → `SERVING` → `COMPLETED`, plus `CALLED` → `GRACE_PERIOD` → `NO_SHOW` (with `ARRIVED` override or `CANCELLED` from any active state), backed by an immutable `queue_events` audit log.
- **Race-Condition Safety:**
  - `Call Next` uses PostgreSQL `SELECT ... FOR UPDATE SKIP LOCKED` + optimistic `version` checks so two staff desks cannot claim the same token.
  - Daily sequential token numbers (`G-001`, `L-001`, ...) are generated inside a `Service`-row-locked transaction backed by a composite unique constraint.
- **Modular Dynamic ETA Engine:** `ETAPredictor` interface (`RollingAverageETAPredictor`) adapts to recent service completion durations and active counters, persists `eta_predictions`, and freezes updates while the queue is paused.
- **Deduplicated Multi-Stage Notifications:** Background scheduler sweeps expired grace periods and evaluates configured alert intervals (e.g., `30, 15, 5` min) with DB-level deduplication in `notification_logs` via `NotificationProvider` (`WebSocketNotificationProvider` + Browser Notification API).
- **Privacy & Tenant Isolation:** Public tracking and waiting-room display endpoints never expose sequential DB IDs or customer phone numbers. All staff/owner endpoints enforce JWT `business_id` scoping and `OWNER`/`STAFF` RBAC.

---

## Quick Start

### 1. Environment Configuration
Copy the example environment files and customize secrets as needed:

```bash
cp .env.example .env
cp backend/.env.example backend/.env
cp frontend/.env.example frontend/.env
```

Key backend variables (`backend/.env`):
- `DATABASE_URL` – PostgreSQL connection string (`postgresql+psycopg://...`)
- `JWT_SECRET` – Signing secret for JWT access tokens
- `CORS_ORIGINS` – Comma-separated allowed frontend origins
- `PUBLIC_APP_BASE_URL` – Base frontend URL encoded into downloadable QR codes

### 2. Start PostgreSQL
Using Docker Compose:
```bash
docker compose up -d
```
*(Or ensure a local PostgreSQL instance is running with the `queuewise` role and `queuewise` / `queuewise_test` databases.)*

### 3. Backend Setup, Migrations & Seed Data
```bash
cd backend
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/alembic upgrade head
.venv/bin/python -m app.seed
.venv/bin/uvicorn app.main:app --reload
```

Seeded demo workspace (**CityCare Diagnostics**, slug `citycare-diagnostics`):
- **Owner:** `owner@citycare.dev` / `OwnerPass123!`
- **Staff:** `staff@citycare.dev` / `StaffPass123!`

### 4. Frontend Setup
```bash
cd frontend
npm install
npm run dev
```
Open `http://localhost:5173`.

---

## Application Routes

### Public Routes (No Login Required)
- `/` – Landing page with links to demo queue, display board, login, and registration
- `/q/:businessSlug` – Customer Join Queue page
- `/track/:publicTrackingId` – Customer Live Tracking page (WebSocket + Browser/Toast Alerts + Two-Step Arrival + No-Show Rejoin)
- `/display/:businessSlug` – Waiting-Room Display Screen (*Now Serving*, *Up Next*, *Recently Completed*, zero PII)

### Protected Staff & Owner Routes
- `/login` & `/register` – Staff login & new business registration
- `/dashboard/console` – Receptionist Queue Console (Call Next, Walk-in issuance, Arrival verification, Grace countdowns, Pause/Resume/Open/Close)
- `/dashboard/services` – Services, Counters & Team Management
- `/dashboard/settings` – Policies (grace period, alert stages, max rejoin attempts, working hours) & downloadable PNG/SVG QR Code
- `/dashboard/analytics` – Owner Analytics Dashboard (Recharts daily throughput, peak hours, wait/service duration, no-show rate)

---

## Running Tests & Build Checks

### Backend Integration Tests (`pytest`)
Requires the `queuewise_test` database on the configured PostgreSQL server:
```bash
cd backend
.venv/bin/pytest -v
```

### Frontend Typecheck & Production Build
```bash
cd frontend
npm run build
```
