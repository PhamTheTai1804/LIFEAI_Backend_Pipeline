from typing import Dict

def create_plan(
    objective: str,
    seeds: list,
    rounds: int = 3,
    candidates_per_round: int = 50,
    top_k: int = 10,                      
    filters: Dict = None,
    max_violations: int = 1,
    penalty: float = 0.1                   
) -> Dict:
    if filters is None:
        filters = {
            "mw": 500,
            "logp": 5,
            "hbd": 5,
            "hba": 10,
            "tpsa": 140,
        }

    rounds = max(1, int(rounds))
    candidates_per_round = max(1, int(candidates_per_round))
    top_k = max(1, int(top_k))
    max_violations = max(0, int(max_violations))
    penalty = float(penalty)

    return {
        "objective": objective,
        "seeds": seeds,
        "rounds": rounds,
        "candidates_per_round": candidates_per_round,
        "top_k": top_k,                    
        "filters": filters,
        "max_violations": max_violations,
        "penalty": penalty,
    }
