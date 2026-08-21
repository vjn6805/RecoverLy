# Recoverly

An AI-powered payment-recovery agent that diagnoses why a payment failed before deciding whether and how to recover it.

## Overview

Recoverly implements a diagnosis-first approach to payment recovery using three core architectural patterns:

1. **Blackboard System** - Multiple specialist AI agents (Bank/Network, Customer Behavior, UX/Funnel) independently analyze each failure. A Controller commits a diagnosis only when agents agree.

2. **Quorum Gate** - High-risk actions require 2-of-3 independent AI verifier approval before execution.

3. **Saga with Event Sourcing** - Recovery workflows execute as logged, reversible state machines with complete audit trails.

## Architecture

```
┌─────────────┐     ┌─────────────┐     ┌─────────────┐
│  Specialist │     │  Specialist │     │  Specialist │
│   Agents    │     │   Agents    │     │   Agents    │
│ (3 agents)  │     │ (3 agents)  │     │ (3 agents)  │
└──────┬──────┘     └──────┬──────┘     └──────┬──────┘
       │                   │                   │
       └───────────────────┼───────────────────┘
                           ▼
                  ┌─────────────────┐
                  │    Controller   │  ← Blackboard convergence
                  └────────┬────────┘
                           ▼
                  ┌─────────────────┐
                  │  Policy Engine  │  ← Deterministic rules
                  └────────┬────────┘
                           ▼
                  ┌─────────────────┐
                  │   Quorum Gate   │  ← 2-of-3 verification
                  └────────┬────────┘
                           ▼
                  ┌─────────────────┐
                  │    Saga Engine  │  ← Multi-step execution
                  └────────┬────────┘
                           ▼
                  ┌─────────────────┐
                  │ Outcome Sim.    │
                  └─────────────────┘
```

## Quick Start

### Prerequisites

- Python 3.11+
- Node.js 18+ (for frontend)
- Anthropic API key (optional - mock mode works without)

### Backend Setup

```bash
cd backend
python -m venv venv
source venv/bin/activate  # or venv\Scripts\activate on Windows
pip install -r requirements.txt

# Copy environment template
cp ../.env.example .env
# Edit .env with your settings

# Generate synthetic data
python ../scripts/generate_dataset.py

# Load data into database
python ../scripts/seed_database.py

# Start API server
python -m app.main
```

### Frontend Setup

```bash
cd frontend
npm install
npm run dev
```

### Run Demo

```bash
python scripts/run_demo.py
```

## API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/health` | Health check |
| POST | `/api/dataset/generate` | Generate synthetic data |
| POST | `/api/dataset/load` | Load data into database |
| POST | `/api/dataset/reset` | Reset database |
| GET | `/api/cases` | List cases |
| GET | `/api/cases/{id}` | Get case details |
| GET | `/api/cases/{id}/agents` | Get agent analyses |
| GET | `/api/cases/{id}/diagnosis` | Get diagnosis |
| GET | `/api/cases/{id}/policy` | Get policy decision |
| GET | `/api/cases/{id}/quorum` | Get quorum votes |
| GET | `/api/cases/{id}/saga` | Get saga execution |
| GET | `/api/cases/{id}/events` | Get audit trail |
| GET | `/api/cases/{id}/outcome` | Get outcome |
| POST | `/api/batch/run` | Run batch recovery |
| GET | `/api/batch/{id}` | Get batch status |
| GET | `/api/metrics` | Get metrics |
| GET | `/api/metrics/summary` | Get metrics summary |
| GET | `/api/dashboard/overview` | Dashboard overview |
| GET | `/api/dashboard/human-review` | Human review queue |

## Configuration

Key environment variables:

| Variable | Default | Description |
|----------|---------|-------------|
| `AI_MODE` | `mock` | `mock` or `live` - controls AI calls |
| `ANTHROPIC_API_KEY` | - | Required for live mode |
| `DATABASE_URL` | `sqlite:///./recoverly.db` | Database connection |
| `DATASET_SIZE` | `300` | Number of synthetic records |
| `DATASET_SEED` | `42` | Random seed for reproducibility |
| `QUORUM_REQUIRED_VOTES` | `2` | Votes needed for approval |
| `QUORUM_TOTAL_VERIFIERS` | `3` | Total verifiers to call |

## Demo Scenarios

The synthetic dataset includes cases designed to demonstrate:

1. **Clean diagnosis → recovery** - Insufficient funds with agent agreement
2. **Blackboard disagreement** → Needs human review
3. **Quorum split** → Action blocked, escalated
4. **Policy stop** - Retry limit exceeded
5. **Do-not-contact** - Reminder blocked by customer preference
6. **Risk block** - Escalated without retry

## Project Structure

```
recoverly/
├── backend/
│   ├── app/
│   │   ├── api/          # FastAPI routes
│   │   ├── models/       # SQLAlchemy models
│   │   ├── schemas/      # Pydantic schemas
│   │   ├── services/     # Business services
│   │   ├── agents/       # AI agent clients
│   │   ├── orchestration/# Blackboard, Controller, Saga
│   │   ├── policies/     # Deterministic policy engine
│   │   ├── quorum/       # Quorum voting
│   │   ├── saga/         # State machine
│   │   ├── events/       # Event sourcing
│   │   ├── simulation/   # Outcome simulation
│   │   ├── metrics/      # Metrics calculation
│   │   └── utils/        # Logging, IDs, validation
│   ├── tests/
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── components/
│   │   ├── pages/
│   │   ├── hooks/
│   │   └── services/
│   └── package.json
├── data/
│   └── generated/
├── scripts/
├── docs/
├── .env.example
└── README.md
```

## Testing

```bash
cd backend
pytest tests/ -v
```

## License

MIT