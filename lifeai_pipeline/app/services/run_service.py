import time
from sqlalchemy.orm import Session
from app.models.orm import Run, Molecule, TraceEntry
from app.models.db import SessionLocal, engine
from app.tools.rdkit_tool import sanitize_smiles, compute_descriptors
from app.tools.filters import count_violations
from app.tools.scoring import score_molecule
from app.agents.generator import generate_from_seeds
from app.agents.ranker import rank_candidates
from app.agents.planner import create_plan
from sqlalchemy.exc import IntegrityError

# Create DB tables if not exist
import app.models.orm as orm
orm.Base.metadata.create_all(bind=engine)


def log_trace(db: Session, run: Run, actor: str, action: str, data: dict):
    te = TraceEntry(run_id=run.id, actor=actor, action=action, data=data)
    db.add(te)
    db.commit()


def execute_run(run_id: int):
    db = SessionLocal()
    run = db.query(Run).filter(Run.id == run_id).first()
    if not run:
        return
    try:
        run.status = "running"
        db.commit()
        log_trace(db, run, "planner", "start", {"plan": run.plan})

        seeds = run.plan.get("seeds", [])
        rounds = run.plan.get("rounds", 3)
        cpr = run.plan.get("candidates_per_round", 50)
        filters = run.plan.get("filters", {})
        max_viol = run.plan.get("max_violations", 1)
        penalty = run.plan.get("penalty", 0.1)
        top_k = run.plan.get("top_k", 10)

        pool = set(seeds)
        
        for r in range(rounds):
            props = []
            proposals = generate_from_seeds(list(pool), cpr)
            log_trace(db, run, "generator", "propose", {"round": r + 1, "n": len(proposals)})

            unique = set()
            skipped = 0

            for smi in proposals:
                can = sanitize_smiles(smi)
                if not can:
                    log_trace(db, run, "rdkit", "invalid_smiles", {"input": smi})
                    continue
                if can in unique:
                    continue
                unique.add(can)

                desc = compute_descriptors(can)
                violations = count_violations(desc, filters)
                passed = 1 if violations <= max_viol else 0
                score = score_molecule(desc, violations, penalty)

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
                    props.append({
                        "smiles": smi, "canonical": can, "descriptors": desc,
                        "score": score, "violations": violations, "passed": passed
                    })
                except IntegrityError:
                    db.rollback()
                    skipped += 1
                    try:
                        db.expunge(mol)
                    except Exception:
                        pass
                    continue

            log_trace(db, run, "screen", "round_results", {
                "round": r + 1,
                "proposed": len(proposals),
                "unique": len(unique),
                "skipped_duplicates": skipped
            })

            passed_list = [p for p in props if p["passed"] == 1]
            pool = set([p["canonical"] for p in passed_list]) or pool
            time.sleep(0.1)


        mols = db.query(Molecule).filter(Molecule.run_id == run.id, Molecule.passed_filters == 1).all()
        candidates = []
        for m in mols:
            candidates.append({"smiles": m.smiles, "canonical": m.canonical_smiles, "descriptors": m.descriptors, "score": m.score, "violations": m.violations})
        
            top = rank_candidates(candidates, top_k=top_k)  
            log_trace(db, run, "ranker", "final_rank", {"top_k": top_k, "selected_count": len(top)})


        run.status = "finished"
        db.commit()
    except Exception as e:
        run.status = "failed"
        db.commit()
        log_trace(db, run, "system", "error", {"error": str(e)})
    finally:
        db.close()
