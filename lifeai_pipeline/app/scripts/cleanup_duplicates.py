from app.models.db import SessionLocal
from app.models.orm import Molecule
from sqlalchemy import func

def dedupe_molecules():
    db = SessionLocal()
    groups = db.query(Molecule.run_id, Molecule.canonical_smiles, func.max(Molecule.score).label("best_score"))\
               .group_by(Molecule.run_id, Molecule.canonical_smiles).all()
    for run_id, canonical, best_score in groups:
        keep = db.query(Molecule).filter(
            Molecule.run_id == run_id, Molecule.canonical_smiles == canonical, Molecule.score == best_score
        ).order_by(Molecule.id).first()
        db.query(Molecule).filter(
            Molecule.run_id == run_id, Molecule.canonical_smiles == canonical, Molecule.id != keep.id
        ).delete(synchronize_session=False)
    db.commit()
    db.close()

if __name__ == "__main__":
    dedupe_molecules()