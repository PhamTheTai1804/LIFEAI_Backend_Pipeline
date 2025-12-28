import random
from typing import List, Optional
from rdkit.Chem import rdmolops
from rdkit import Chem
from rdkit.Chem import RWMol

from app.tools.rdkit_tool import sanitize_smiles


HALOGENS = ["F", "Cl", "Br", "I"]


def _mol_from_smiles(smiles: str) -> Optional[Chem.Mol]:
    try:
        mol = Chem.MolFromSmiles(smiles)
        if mol is None:
            return None
        Chem.SanitizeMol(mol)
        return mol
    except Exception:
        return None


def canonical_smiles_from_mol(mol: Chem.Mol) -> str:
    return Chem.MolToSmiles(mol, isomericSmiles=True)


def mutate_add_methyl(smiles: str) -> Optional[str]:
    # Adds a methyl group by attaching a carbon atom to a random non-hydrogen atom
    mol = _mol_from_smiles(smiles)
    if mol is None:
        return None
    rw = RWMol(mol)
    atom_idxs = [a.GetIdx() for a in rw.GetAtoms() if a.GetSymbol() != "H"]
    if not atom_idxs:
        return None
    idx = random.choice(atom_idxs)
    new_idx = rw.AddAtom(Chem.Atom("C"))
    rw.AddBond(idx, new_idx, Chem.BondType.SINGLE)
    try:
        new_m = rw.GetMol()
        Chem.SanitizeMol(new_m)
        return canonical_smiles_from_mol(new_m)
    except Exception:
        return None


def mutate_remove_methyl(smiles: str) -> Optional[str]:
    # Removes a terminal carbon atom to shorten the molecule structure
    mol = _mol_from_smiles(smiles)
    if mol is None:
        return None
    rw = RWMol(mol)
    terminal_c = [a.GetIdx() for a in rw.GetAtoms() if a.GetSymbol() == "C" and a.GetDegree() == 1]
    if not terminal_c:
        return None
    idx = random.choice(terminal_c)
    rw.RemoveAtom(idx)
    try:
        new_m = rw.GetMol()
        Chem.SanitizeMol(new_m)
        return canonical_smiles_from_mol(new_m)
    except Exception:
        return None


def mutate_swap_halogen(smiles: str) -> Optional[str]:
    # Replaces one halogen atom with another to explore halogen substitutions
    mol = _mol_from_smiles(smiles)
    if mol is None:
        return None
    rw = RWMol(mol)
    halogen_atoms = [a.GetIdx() for a in rw.GetAtoms() if a.GetSymbol() in HALOGENS]
    if not halogen_atoms:
        return None
    idx = random.choice(halogen_atoms)
    atom = rw.GetAtomWithIdx(idx)
    current = atom.GetSymbol()
    choices = [h for h in HALOGENS if h != current]
    new_symbol = random.choice(choices)
    atom.SetAtomicNum(Chem.Atom(new_symbol).GetAtomicNum())
    try:
        new_m = rw.GetMol()
        Chem.SanitizeMol(new_m)
        return canonical_smiles_from_mol(new_m)
    except Exception:
        return None


def _combine_and_attach(base_mol: Chem.Mol, attach_mol: Chem.Mol) -> Optional[Chem.Mol]:
    try:
        combo = rdmolops.CombineMols(base_mol, attach_mol)
        rw = RWMol(combo)
        base_len = base_mol.GetNumAtoms()
        base_candidates = [a.GetIdx() for a in rw.GetAtoms()[:base_len] if rw.GetAtomWithIdx(a.GetIdx()).GetSymbol() != 'H' and rw.GetAtomWithIdx(a.GetIdx()).GetDegree() < 4]
        if not base_candidates:
            return None
        attach_idx = random.choice(base_candidates)
        rw.AddBond(attach_idx, base_len, Chem.BondType.SINGLE)
        new_m = rw.GetMol()
        Chem.SanitizeMol(new_m)
        return new_m
    except Exception:
        return None


def mutate_add_aromatic_ring(smiles: str) -> Optional[str]:
    # Generates a mutated molecule by adding an aromatic benzene ring
    mol = _mol_from_smiles(smiles)
    if mol is None:
        return None
    benz = Chem.MolFromSmiles("c1ccccc1")
    if benz is None:
        return None
    new_m = _combine_and_attach(mol, benz)
    if new_m is None:
        return None
    try:
        return canonical_smiles_from_mol(new_m)
    except Exception:
        return None


def mutate_add_heterocycle(smiles: str) -> Optional[str]:
    # Attaches a heteroaromatic ring (pyridine) to the molecule to increase chemical diversity
    mol = _mol_from_smiles(smiles)
    if mol is None:
        return None
    pyr = Chem.MolFromSmiles("c1ccncc1")
    if pyr is None:
        return None
    new_m = _combine_and_attach(mol, pyr)
    if new_m is None:
        return None
    try:
        return canonical_smiles_from_mol(new_m)
    except Exception:
        return None





def mutate_random_substitution(smiles: str) -> Optional[str]:
    # replace a random atom with another common atom (N, O, S)
    mol = _mol_from_smiles(smiles)
    if mol is None:
        return None
    rw = RWMol(mol)
    candidates = [a for a in rw.GetAtoms() if a.GetSymbol() not in ("H", "C")]
    if not candidates:
        candidates = [a for a in rw.GetAtoms() if a.GetSymbol() != "H"]
    if not candidates:
        return None
    atom = random.choice(candidates)
    choices = ["N", "O", "S", "C"]
    new = random.choice([c for c in choices if c != atom.GetSymbol()])
    atom.SetAtomicNum(Chem.Atom(new).GetAtomicNum())
    try:
        new_m = rw.GetMol()
        Chem.SanitizeMol(new_m)
        return canonical_smiles_from_mol(new_m)
    except Exception:
        return None


def mutate_smiles(smiles: str) -> Optional[str]:
    ops = [mutate_add_methyl, mutate_remove_methyl, mutate_swap_halogen, mutate_random_substitution,mutate_add_aromatic_ring,mutate_add_heterocycle]
    random.shuffle(ops)
    for op in ops:
        out = op(smiles)
        if out:
            can = sanitize_smiles(out)
            if can:
                return can
    return None


def generate_from_seeds(seeds: List[str], n: int) -> List[str]:
    proposals = []
    seen = set()
    attempts = 0
    while len(proposals) < n and attempts < n * 10:
        seed = random.choice(seeds)
        prop = mutate_smiles(seed)
        attempts += 1
        if not prop:
            continue
        if prop in seen:
            continue
        seen.add(prop)
        proposals.append(prop)
    return proposals
