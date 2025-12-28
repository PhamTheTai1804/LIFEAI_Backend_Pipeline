from typing import Dict


def count_violations(descriptors: Dict[str, float], filters: Dict[str, float]) -> int:
    violations = 0
    if descriptors["mw"] > filters.get("mw", float("inf")):
        violations += 1
    if descriptors["logp"] > filters.get("logp", float("inf")):
        violations += 1
    if descriptors["hbd"] > filters.get("hbd", float("inf")):
        violations += 1
    if descriptors["hba"] > filters.get("hba", float("inf")):
        violations += 1
    if descriptors["tpsa"] > filters.get("tpsa", float("inf")):
        violations += 1
    return violations
