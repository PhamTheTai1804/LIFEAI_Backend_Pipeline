from typing import Dict


def score_molecule(descriptors: Dict[str, float], violations: int, penalty: float = 0.1) -> float:
    return float(descriptors.get("qed", 0.0) - penalty * violations)
