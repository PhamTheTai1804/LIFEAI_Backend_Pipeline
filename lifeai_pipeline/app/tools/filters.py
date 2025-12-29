
from typing import Dict, List

def violation_breakdown(descriptors: Dict[str, float], filters: Dict[str, float]) -> List[Dict]:
    v: List[Dict] = []

    def add(rule: str, value: float, threshold: float):
        v.append({"rule": rule, "value": value, "threshold": threshold})

    if descriptors["mw"] > filters.get("mw", float("inf")):
        add("mw", descriptors["mw"], filters.get("mw"))
    if descriptors["logp"] > filters.get("logp", float("inf")):
        add("logp", descriptors["logp"], filters.get("logp"))
    if descriptors["hbd"] > filters.get("hbd", float("inf")):
        add("hbd", descriptors["hbd"], filters.get("hbd"))
    if descriptors["hba"] > filters.get("hba", float("inf")):
        add("hba", descriptors["hba"], filters.get("hba"))
    if descriptors["tpsa"] > filters.get("tpsa", float("inf")):
        add("tpsa", descriptors["tpsa"], filters.get("tpsa"))

    return v

def count_violations(descriptors: Dict[str, float], filters: Dict[str, float]) -> int:
    return len(violation_breakdown(descriptors, filters))
