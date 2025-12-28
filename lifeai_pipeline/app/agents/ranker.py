from typing import List, Dict


def rank_candidates(candidates: List[Dict], top_k: int = 10) -> List[Dict]:
    sorted_c = sorted(candidates, key=lambda x: x.get("score", 0.0), reverse=True)
    return sorted_c[:top_k]
