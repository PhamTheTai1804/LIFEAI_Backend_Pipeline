
from typing import Dict, Optional, Tuple, List
from rdkit import Chem
from rdkit.Chem import Descriptors, Crippen, rdMolDescriptors, QED

def validate_and_sanitize(smiles: str) -> Tuple[bool, Optional[str], List[Dict]]:
    warnings: List[Dict] = []
    try:
        mol = Chem.MolFromSmiles(smiles)
        if mol is None:
            warnings.append({"code": "INVALID_SMILES", "message": "MolFromSmiles returned None"})
            return False, None, warnings
        try:
            Chem.SanitizeMol(mol)
        except Exception as e:
            warnings.append({"code": "INVALID_SMILES", "message": f"Sanitize failed: {e}"})
            return False, None, warnings

        can = Chem.MolToSmiles(mol, isomericSmiles=True)
        return True, can, warnings
    except Exception as e:
        warnings.append({"code": "INVALID_SMILES", "message": f"Exception: {e}"})
        return False, None, warnings

def sanitize_smiles(smiles: str) -> Optional[str]:
    valid, can, _ = validate_and_sanitize(smiles)
    return can if valid else None

def compute_descriptors(smiles: str) -> Dict[str, float]:
    mol = Chem.MolFromSmiles(smiles)
    if mol is None:
        raise ValueError("Invalid SMILES")
    mw = Descriptors.MolWt(mol)
    logp = Crippen.MolLogP(mol)
    hbd = rdMolDescriptors.CalcNumHBD(mol)
    hba = rdMolDescriptors.CalcNumHBA(mol)
    tpsa = rdMolDescriptors.CalcTPSA(mol)
    rotb = rdMolDescriptors.CalcNumRotatableBonds(mol)
    qed = QED.qed(mol)
    return {
        "mw": float(mw),
        "logp": float(logp),
        "hbd": int(hbd),
        "hba": int(hba),
        "tpsa": float(tpsa),
        "rotb": int(rotb),
        "qed": float(qed),
    }
