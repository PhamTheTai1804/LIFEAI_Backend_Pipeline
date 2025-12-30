# LIFE AI — Agentic Molecule Generation & Screening Pipeline 🚀

A compact, runnable backend implementation of an agentic molecule proposal + screening pipeline. This project demonstrates engineering foundations for iterative molecule design and prioritization using RDKit and a simple agent loop (Planner → Generator → RDKit tooling → Screening → Ranker) while providing an auditable trace of activity.

## 🎥 Video Demo 👉 [Xem video demo trên Google Drive](https://drive.google.com/file/d/1xMt3i5uBV3hGVXryTZKUKe2sXbOzdcF3/view?usp=drive_link)


## ✅ System requirements
- **OS:** Linux / macOS / Windows (WSL recommended for Windows development)
- **Python:** 3.9+ (3.10 recommended)
- **Chemistry toolkit:** RDKit 
- **Optional:** Docker & docker-compose for containerized deployment
- **Database:** SQLite 

Quick setup (recommended with conda):

```bash
conda env create -f environment.yml
conda activate lifeai
pip install -r requirements.txt
```

> Note: RDKit is best installed via conda (see `environment.yml`). Running the service without RDKit will break chemistry features.



## ▶️ How to run 

**Docker:**
```bash
docker compose up --build -d
# view logs
docker compose logs -f app
```

Local (dev):

1. Create & activate conda env:
```bash
conda env create -f environment.yml
conda activate lifeai
```

2. Start Redis (quick):
```bash
docker run -d --name redis -p 6379:6379 redis:7
```

3. Start worker:
```bash
# unix/mac
export CELERY_BROKER_URL=redis://localhost:6379/0
export CELERY_RESULT_BACKEND=redis://localhost:6379/0
celery -A app.workers.worker:celery_app worker --loglevel=info --concurrency=1
```

4. Start API (dev):
```bash
uvicorn app.main:app --reload --port 8000
```

5. Run tests:
```bash
pytest -q
```


## 📡 API Reference (core endpoints)

All endpoints are exposed by FastAPI (default port 8000).

### 1. POST /runs — Start a new run
- Request body (example):

```json
{
  "objective": "Generate drug-like molecules; maximize QED; keep ≤ 1 rule violation.",
  "seeds": ["CCO", "CCN"],
  "rounds": 3,
  "candidates_per_round": 50,
  "filters": {"mw": 500, "logp": 5, "hbd": 5, "hba": 10, "tpsa": 140},
  "max_violations": 1,
  "top_k": 10
}
```
- Response: `{"run_id": <id>}`
- Starts an asynchronous pipeline run (non-blocking).


### 2. GET /runs/{run_id}/status — Check run status
- Response example: `{"id": 1, "status": "running"}`
- Statuses: `queued`, `running`, `finished`, `failed`.

### 3. GET /runs/{run_id}/results — Get ranked candidates
- Query parameters: `limit` (optional, default 50).
- Returns deduplicated candidates (by canonical SMILES) ordered by score.
- Response example:

```json
{
    "run_id": 21,
    "top_k": 10,
    "limit": 10,
    "top": [
        {
            "smiles": "CCC(O)CC",
            "canonical_smiles": "CCC(O)CC",
            "descriptors": {
                "mw": 88.15,
                "logp": 1.1673,
                "hbd": 1,
                "hba": 1,
                "tpsa": 20.23,
                "rotb": 2,
                "qed": 0.5368317574835781
            },
            "score": 0.5368317574835781,
            "violations": 0
        },
        ...]
}
```

### 4. GET /runs/{run_id}/trace — Execution trace
- Returns chronological trace entries recorded during the run (actor, action, data).
- Useful for audit and debugging.
- Response example:

```json
{
    "run_id": 21,
    "trace": [
        {
            "run_id": 21
        },
        {
            "ts": "2025-12-29T15:28:41Z",
            "duration_ms": null,
            "run_id": 21,
            "round": null,
            "actor": "worker",
            "action": "run_started",
            "level": "info",
            "input": {
                "run_id": 21
            },
            "output": {
                "status": "running"
            },
            "warnings": [],
            "error": null,
            "meta": {}
        },
          ...]
}
```
## 🔁 Asynchronous runs (Celery)

Runs are executed asynchronously using Celery. The project provides a small Celery app in `app/workers/worker.py` (defaults to Redis):

- Broker / backend are read from env vars: `CELERY_BROKER_URL` and `CELERY_RESULT_BACKEND` (both default to `redis://localhost:6379/0`).
- The Celery configuration sets `task_soft_time_limit = 300` (seconds) and `worker_prefetch_multiplier = 1`.
- A single task is provided: `run_pipeline_task(self, run_id)`, which imports and calls `execute_run(run_id)` (import occurs inside the task to avoid circular imports).

How runs are enqueued
- The API endpoint `POST /runs` creates a `Run` record and enqueues the work via `run_pipeline_task.delay(run.id)`. This call returns immediately and does not block until the run completes; monitor progress with `GET /runs/{run_id}/status` and inspect recorded trace entries with `GET /runs/{run_id}/trace`.

Running the worker (example)

```bash
# ensure a broker is running (e.g., Redis)
export CELERY_BROKER_URL=redis://localhost:6379/0
export CELERY_RESULT_BACKEND=redis://localhost:6379/0
celery -A app.workers.worker worker --loglevel=info
```

This setup keeps the API responsive while heavy runs are processed by background workers.
## 🔬 Pipeline behavior & implementation details

- **Planner (`app.agents.planner`):** creates an execution `plan` (rounds, candidates, filters, max_violations, top_k, seeds).
- **Generator (`app.agents.generator`):** proposes new candidate SMILES from seeds using mutation operators. Proposals are sanitized using RDKit before acceptance.
- **RDKit tooling (`app.tools.rdkit_tool`):** sanitizes SMILES and computes descriptors: **MW, LogP, HBD, HBA, TPSA, Rotatable Bonds, QED**.
- **Filters (`app.tools.filters`):** applies rule-based checks (Lipinski-like + TPSA) and counts violations.
- **Scoring (`app.tools.scoring`):** assigns a numeric score (e.g., `QED - penalty * violations`) to each passed molecule.
- **Ranker (`app.agents.ranker`):** selects top_k candidates (by score) to present as results.
- **Persistence & Trace:** `Run`, `Molecule`, and `TraceEntry` are stored in the DB (`app.models.orm`) for reproducibility and audit.



## 🚀 Next steps & improvements
- Improve generator diversity with chem-aware transformations (scaffold hopping, reaction-based rules, ML-backed proposals).
- Enrich trace structure (timestamp, duration_ms, structured I/O, warnings/errors).
- Add integration tests for end-to-end runs and API endpoints using `httpx`.
- Add CI (GitHub Actions) to run tests and linters on push.
- Replace SQLite with Postgres for production workloads and add authentication for the API.
