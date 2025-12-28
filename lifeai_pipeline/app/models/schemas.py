from typing import List, Optional, Dict
from pydantic import BaseModel


class RunCreate(BaseModel):
    objective: str
    seeds: List[str]
    rounds: int = 3
    top_k: int = 10
    candidates_per_round: int = 50
    filters: Optional[Dict[str, float]] = None
    max_violations: int = 1


class RunStatus(BaseModel):
    id: int
    status: str


class MoleculeOut(BaseModel):
    smiles: str
    canonical_smiles: str
    descriptors: Dict[str, float]
    score: float
    violations: int


class RunResults(BaseModel):
    run_id: int
    top: List[MoleculeOut]


class TraceEntryOut(BaseModel):
    actor: str
    action: str
    data: Dict
