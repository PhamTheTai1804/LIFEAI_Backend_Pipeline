from typing import Dict, Optional, Tuple

from rdkit import Chem
from rdkit.Chem import Descriptors, Crippen, rdMolDescriptors, QED


def sanitize_smiles(smiles: str) -> Optional[str]:
    try:
        mol = Chem.MolFromSmiles(smiles)
        if mol is None:
            return None
        Chem.SanitizeMol(mol)
        can = Chem.MolToSmiles(mol, isomericSmiles=True)
        return can
    except Exception:
        return None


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
