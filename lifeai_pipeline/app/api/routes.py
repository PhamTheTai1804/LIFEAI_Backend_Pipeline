from http.client import HTTPException
from fastapi import APIRouter,Query, Depends, BackgroundTasks
from sqlalchemy.orm import Session
from sqlalchemy import func
from app.models.db import SessionLocal, engine
from app.models import orm
from app.models.schemas import RunCreate, RunStatus, RunResults, TraceEntryOut
from app.services.run_service import log_trace
from app.workers.worker import run_pipeline_task
from app.agents.planner import create_plan
from typing import Optional

router = APIRouter()


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


@router.post("/runs")
def create_run(defn: RunCreate, background_tasks: BackgroundTasks, db: Session = Depends(get_db)):
    plan = create_plan(defn.objective, defn.seeds, defn.rounds, defn.candidates_per_round, defn.top_k,defn.filters, defn.max_violations)
    run = orm.Run(status="queued", plan=plan)
    db.add(run)
    db.commit()
    db.refresh(run)
    run_pipeline_task.delay(run.id)
    log_trace(db, run, "api", "create_run", {"run_id": run.id})
    return {"run_id": run.id}


@router.get("/runs/{run_id}/status")
def get_status(run_id: int, db: Session = Depends(get_db)):
    run = db.query(orm.Run).filter(orm.Run.id == run_id).first()
    if not run:
        return {"error": "not found"}
    return {"id": run.id, "status": run.status}


@router.get("/runs/{run_id}/results")
def get_results(
    run_id: int,
    db: Session = Depends(get_db),
    limit: Optional[int] = Query(default=None),  
):
    run = db.query(orm.Run).filter(orm.Run.id == run_id).first()
    if not run:
        raise HTTPException(status_code=404, detail="Run not found")

    run_top_k = 10
    if run.plan and isinstance(run.plan, dict):
        run_top_k = int(run.plan.get("top_k", 10))

    effective_limit = run_top_k if limit is None else int(limit)
    effective_limit = max(1, min(effective_limit, 200))  

    rows = (
        db.query(orm.Molecule)
        .filter(
            orm.Molecule.run_id == run_id,
            orm.Molecule.passed_filters == 1,
        )
        .order_by(orm.Molecule.score.desc(), orm.Molecule.id.asc())
        .limit(effective_limit)
        .all()
    )

    out = [
        {
            "smiles": m.smiles,
            "canonical_smiles": m.canonical_smiles,
            "descriptors": m.descriptors,
            "score": m.score,
            "violations": m.violations,
        }
        for m in rows
    ]

    return {
        "run_id": run_id,
        "top_k": run_top_k,
        "limit": effective_limit,
        "top": out,
        "count": len(out),
    }




@router.get("/runs/{run_id}/trace")
def get_trace(run_id: int, db: Session = Depends(get_db)):
    entries = db.query(orm.TraceEntry).filter(orm.TraceEntry.run_id == run_id).order_by(orm.TraceEntry.id.asc()).all()
    out = []
    for e in entries:
        out.append({"actor": e.actor, "action": e.action, "data": e.data})
    return {"run_id": run_id, "trace": out}
