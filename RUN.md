# Running Recoverly

## Prerequisites

- Python 3.10+
- Poetry or pip for dependency management

## Quick Start (Mock Mode - No API Keys Required)
 
The application runs in mock mode by default, which simulates AI responses without requiring an Anthropic API key.

### 1. Install Dependencies

```bash
cd backend
pip install -r requirements.txt
```

Or with Poetry:
```bash
cd backend
poetry install
```

### 2. Generate Synthetic Data

```bash
cd ..
python scripts/generate_dataset.py
```

This creates 300 synthetic payment failure cases with hidden ground truth in `data/generated/`.

### 3. Seed the Database

```bash
python scripts/seed_database.py
```

This loads the synthetic data into SQLite (`recoverly.db`).

### 4. Start the Backend API

```bash
python -m uvicorn backend.app.main:app --host 0.0.0.0 --port 8000
```

The API will be available at:
- http://localhost:8000 - API root
- http://localhost:8000/docs - Swagger UI (OpenAPI docs)
- http://localhost:8000/redoc - ReDoc documentation

### 5. Run a Recovery Batch

Via API:
```bash
curl -X POST "http://localhost:8000/api/batch/run" \
  -H "Content-Type: application/json" \
  -d '{"limit": 50}'
```

Or via Python:
```python
from backend.app.orchestration.batch_runner import run_batch_recovery
import uuid

run_id = str(uuid.uuid4())
run_batch_recovery(run_id, limit=50)
```

### 6. View Results

Check batch status:
```bash
curl "http://localhost:8000/api/batch/{run_id}"
```

View dashboard:
```bash
curl "http://localhost:8000/api/dashboard/overview"
```

View metrics:
```bash
curl "http://localhost:8000/api/metrics/summary"
```

Inspect a case:
```bash
curl "http://localhost:8000/api/cases/{case_id}"
curl "http://localhost:8000/api/cases/{case_id}/agents"
curl "http://localhost:8000/api/cases/{case_id}/diagnosis"
curl "http://localhost:8000/api/cases/{case_id}/events"
curl "http://localhost:8000/api/cases/{case_id}/saga"
```

---

## Running with Live AI (Requires Anthropic API Key)

### 1. Configure Environment

Copy `.env.example` to `.env`:
```bash
cp .env.example .env
```

Edit `.env` and add your Anthropic API key:
```env
ANTHROPIC_API_KEY=your_anthropic_api_key_here
AI_MODE=live
```

### 2. Restart the Backend

The configuration is loaded at startup, so restart the server after changing `.env`.

```bash
python -m uvicorn backend.app.main:app --host 0.0.0.0 --port 8000
```

### Environment Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `ANTHROPIC_API_KEY` | (required for live mode) | Your Anthropic API key |
| `AI_MODE` | `mock` | `mock` or `live` |
| `DATABASE_URL` | `sqlite:///./recoverly.db` | Database connection string |
| `LOG_LEVEL` | `INFO` | Logging level |
| `QUORUM_REQUIRED_VOTES` | `2` | Votes needed for quorum approval |
| `QUORUM_TOTAL_VERIFIERS` | `3` | Total verifiers for quorum |
| `CONTROLLER_MIN_AGREEMENT` | `2` | Minimum agents that must agree |
| `CONTROLLER_MIN_CONFIDENCE` | `0.5` | Minimum confidence threshold |

---

## Frontend (React Dashboard)

### 1. Install Dependencies

```bash
cd frontend
npm install
```

### 2. Start Development Server

```bash
npm run dev
```

The dashboard will be available at http://localhost:5173

### 3. Build for Production

```bash
npm run build
```

---

## Resetting the Database

To start fresh:

```bash
python scripts/reset_database.py
```

This drops all tables and recreates them. You'll need to re-run `generate_dataset.py` and `seed_database.py`.

---

## Running Tests

```bash
cd backend
pytest
```

---

## Project Structure

```
recoverly/
├── backend/
│   ├── app/
│   │   ├── api/              # FastAPI endpoints
│   │   ├── agents/           # AI specialist agents
│   │   ├── events/           # Event sourcing & audit trail
│   │   ├── metrics/          # Metrics calculation
│   │   ├── models/           # SQLAlchemy models
│   │   ├── orchestration/    # Pipeline orchestration
│   │   ├── policies/         # Deterministic policy engine
│   │   ├── quorum/           # Quorum gate (2-of-3 voting)
│   │   ├── saga/             # Saga state machine
│   │   ├── schemas/          # Pydantic schemas
│   │   ├── services/         # Business services
│   │   ├── simulation/       # Outcome simulation
│   │   └── utils/            # Utilities
│   ├── tests/
│   └── requirements.txt
├── frontend/                 # React + Vite + Tailwind
├── data/generated/           # Synthetic datasets
├── scripts/                  # Utility scripts
├── docs/                     # Documentation
├── .env.example              # Environment template
└── .gitignore
```

---

## Key API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/health` | Health check |
| POST | `/api/dataset/generate` | Generate synthetic data |
| POST | `/api/dataset/reset` | Reset database |
| GET | `/api/cases` | List cases (paginated) |
| GET | `/api/cases/{id}` | Get case details |
| GET | `/api/cases/{id}/agents` | Get agent analyses |
| GET | `/api/cases/{id}/diagnosis` | Get diagnosis |
| GET | `/api/cases/{id}/policy` | Get policy decision |
| GET | `/api/cases/{id}/quorum` | Get quorum votes |
| GET | `/api/cases/{id}/saga` | Get saga execution |
| GET | `/api/cases/{id}/events` | Get audit trail |
| GET | `/api/cases/{id}/outcome` | Get outcome |
| POST | `/api/batch/run` | Run recovery batch |
| GET | `/api/batch/{run_id}` | Get batch status |
| GET | `/api/dashboard/overview` | Dashboard KPIs |
| GET | `/api/metrics/summary` | Metrics summary |

---

## Phase 3 Implementation Summary

Phase 3 (Saga Execution & Event Sourcing) implemented:

### Saga Module (`backend/app/saga/`)
- **states.py**: SagaState enum with 17 states, valid transitions map, validation
- **transitions.py**: SagaTransition, SagaTransitionLog, SagaStateMachine
- **compensation.py**: CompensationAction, CompensationRegistry, CompensationExecutor
- **executor.py**: SagaExecutor with step execution, state transitions, event emission
- **state_machine.py**: SagaOrchestrator tying everything together

### Events Module (`backend/app/events/`)
- **event_types.py**: EventType, EventActor enums with descriptions
- **event_store.py**: EventStore for appending/querying events
- **audit_service.py**: AuditService with typed logging methods for all event types

### Batch Runner Refactored
- Uses new SagaOrchestrator for explicit state machine execution
- Uses AuditService for structured event logging
- Proper compensation handling on step failures
- Correlation IDs propagated throughout

### Acceptance Criteria Met
- ✅ Diagnosed case flows through complete logged recovery attempt
- ✅ No undefined states (explicit transition validation)
- ✅ Reconstructable audit trail with correlation IDs
- ✅ Single failed case doesn't crash batch
- ✅ Immutable append-only events for every action/transition