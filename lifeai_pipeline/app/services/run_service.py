
import time
from datetime import datetime, timezone
from collections import Counter

from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

from app.models.orm import Run, Molecule, TraceEntry
from app.models.db import SessionLocal, engine

from app.tools.rdkit_tool import sanitize_smiles, compute_descriptors, validate_and_sanitize
from app.tools.filters import count_violations, violation_breakdown
from app.tools.scoring import score_molecule
from app.agents.generator import generate_from_seeds
from app.agents.ranker import rank_candidates

# Create DB tables if not exist
import app.models.orm as orm
orm.Base.metadata.create_all(bind=engine)

def _utc_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

def log_trace(db: Session, run: Run, actor: str, action: str, data: dict):
    te = TraceEntry(run_id=run.id, actor=actor, action=action, data=data)
    db.add(te)
    db.commit()

def log_event(
    db: Session,
    run: Run,
    actor: str,
    action: str,
    *,
    round: int = None,
    level: str = "info",
    duration_ms: int = None,
    input: dict = None,
    output: dict = None,
    warnings: list = None,
    error: dict = None,
    meta: dict = None,
):
    payload = {
        "ts": _utc_iso(),
        "duration_ms": duration_ms,
        "run_id": run.id,
        "round": round,
        "actor": actor,
        "action": action,
        "level": level,
        "input": input or {},
        "output": output or {},
        "warnings": warnings or [],
        "error": error,
        "meta": meta or {},
    }
    log_trace(db, run, actor, action, payload)

def execute_run(run_id: int):
    db = SessionLocal()
    run = db.query(Run).filter(Run.id == run_id).first()
    if not run:
        return

    try:
        run.status = "running"
        db.commit()

        log_event(db, run, "worker", "run_started", input={"run_id": run.id}, output={"status": "running"})

        # Planner start
        log_event(db, run, "planner", "start", input={"plan": run.plan}, output={"ok": True})

        seeds = run.plan.get("seeds", [])
        rounds = int(run.plan.get("rounds", 3))
        cpr = int(run.plan.get("candidates_per_round", 50))
        filters = run.plan.get("filters", {}) or {}
        max_viol = int(run.plan.get("max_violations", 1))
        penalty = float(run.plan.get("penalty", 0.1))
        top_k = int(run.plan.get("top_k", 10))

        pool = set(seeds) if seeds else set()

        for r in range(1, rounds + 1):
            stats = Counter()
            fail_breakdown = Counter()

            # Generator propose
            t0 = time.perf_counter()
            proposals = generate_from_seeds(list(pool) or seeds, cpr)
            log_event(
                db, run, "generator", "propose",
                round=r,
                duration_ms=int((time.perf_counter() - t0) * 1000),
                input={"seeds": list(pool)[:20], "candidates_per_round": cpr},
                output={"proposed": len(proposals)}
            )

            unique_in_round = set()
            skipped_db_duplicates = 0
            props = []

            for i, smi in enumerate(proposals):
                # 1) validate + sanitize (expected wants this style)  
                t0 = time.perf_counter()
                valid, can, warns = validate_and_sanitize(smi)
                if not valid:
                    stats["invalid_smiles"] += 1
                    log_event(
                        db, run, "rdkit", "validate_sanitize",
                        round=r,
                        level="warning",
                        duration_ms=int((time.perf_counter() - t0) * 1000),
                        input={"smiles": smi},
                        output={"valid": False},
                        warnings=warns if warns else [{"code": "INVALID_SMILES", "message": "Sanitize failed"}],
                        meta={"molecule_index": i}
                    )
                    continue

                log_event(
                    db, run, "rdkit", "validate_sanitize",
                    round=r,
                    duration_ms=int((time.perf_counter() - t0) * 1000),
                    input={"smiles": smi},
                    output={"valid": True, "canonical_smiles": can},
                    meta={"molecule_index": i}
                )

                # 2) dedup within round
                if can in unique_in_round:
                    stats["dup_in_round"] += 1
                    log_event(
                        db, run, "screen", "dedup",
                        round=r,
                        input={"canonical_smiles": can},
                        output={"unique": False},
                        meta={"reason": "duplicate_in_round", "molecule_index": i}
                    )
                    continue
                unique_in_round.add(can)

                # 3) compute descriptors
                t0 = time.perf_counter()
                try:
                    desc = compute_descriptors(can)
                    log_event(
                        db, run, "rdkit", "compute_descriptors",
                        round=r,
                        duration_ms=int((time.perf_counter() - t0) * 1000),
                        input={"canonical_smiles": can},
                        output={"descriptors": desc},
                        meta={"molecule_index": i}
                    )
                except Exception as e:
                    stats["descriptor_error"] += 1
                    log_event(
                        db, run, "rdkit", "compute_descriptors",
                        round=r,
                        level="error",
                        duration_ms=int((time.perf_counter() - t0) * 1000),
                        input={"canonical_smiles": can},
                        output={"ok": False},
                        error={"code": "DESCRIPTORS_FAILED", "message": str(e)},
                        meta={"molecule_index": i}
                    )
                    continue

                # 4) filters + breakdown
                v_list = violation_breakdown(desc, filters)
                violations = len(v_list)
                passed = 1 if violations <= max_viol else 0

                log_event(
                    db, run, "screen", "apply_filters",
                    round=r,
                    input={"filters": filters, "max_violations": max_viol, "canonical_smiles": can},
                    output={"passed": bool(passed), "violations": violations, "violation_detail": v_list},
                    meta={"molecule_index": i}
                )

                if not passed:
                    stats["filtered_out"] += 1
                    for v in v_list:
                        fail_breakdown[v["rule"]] += 1

                # 5) scoring
                t0 = time.perf_counter()
                score = score_molecule(desc, violations, penalty)
                log_event(
                    db, run, "screen", "score",
                    round=r,
                    duration_ms=int((time.perf_counter() - t0) * 1000),
                    input={"qed": desc.get("qed", 0.0), "violations": violations, "penalty": penalty},
                    output={"score": score, "formula": "qed - penalty*violations"},
                    meta={"molecule_index": i}
                )

                # 6) persist molecule
                mol = Molecule(
                    run_id=run.id,
                    smiles=smi,
                    canonical_smiles=can,
                    descriptors=desc,
                    score=score,
                    passed_filters=passed,
                    violations=violations,
                )
                db.add(mol)
                try:
                    db.commit()
                    stats["stored"] += 1
                except IntegrityError:
                    db.rollback()
                    skipped_db_duplicates += 1
                    stats["dup_in_db"] += 1
                    log_event(
                        db, run, "screen", "dedup",
                        round=r,
                        input={"canonical_smiles": can},
                        output={"unique": False},
                        meta={"reason": "duplicate_in_db_unique_constraint", "molecule_index": i}
                    )
                    try:
                        db.expunge(mol)
                    except Exception:
                        pass
                    continue

                props.append({
                    "smiles": smi,
                    "canonical": can,
                    "descriptors": desc,
                    "score": score,
                    "violations": violations,
                    "passed": passed
                })

            log_event(
                db, run, "screen", "round_results",
                round=r,
                input={"round": r},
                output={
                    "proposed": len(proposals),
                    "unique": len(unique_in_round),
                    "skipped_duplicates": skipped_db_duplicates,
                    "stats": dict(stats),
                    "fail_breakdown": dict(fail_breakdown),
                    "passed": sum(1 for p in props if p["passed"] == 1),
                }
            )

            passed_list = [p for p in props if p["passed"] == 1]
            pool = set([p["canonical"] for p in passed_list]) or pool
            time.sleep(0.1)

        mols = db.query(Molecule).filter(Molecule.run_id == run.id, Molecule.passed_filters == 1).all()
        candidates = []
        for m in mols:
            candidates.append({
                "smiles": m.smiles,
                "canonical": m.canonical_smiles,
                "descriptors": m.descriptors,
                "score": m.score,
                "violations": m.violations
            })

        t0 = time.perf_counter()
        top = rank_candidates(candidates, top_k=top_k)
        log_event(
            db, run, "ranker", "final_rank",
            duration_ms=int((time.perf_counter() - t0) * 1000),
            input={"top_k": top_k, "candidates_passed": len(candidates)},
            output={"selected_count": len(top), "top_preview": [{"canonical": t.get("canonical"), "score": t.get("score")} for t in top[:10]]}
        )

        run.status = "finished"
        db.commit()
        log_event(db, run, "worker", "run_completed", input={"run_id": run.id}, output={"status": "finished"})

    except Exception as e:
        run.status = "failed"
        db.commit()
        log_event(
            db, run, "system", "error",
            level="error",
            input={},
            output={"ok": False},
            error={"code": "RUN_FAILED", "message": str(e)}
        )
    finally:
        db.close()
