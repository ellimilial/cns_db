"""Conformer generation helpers that can be imported by spawned workers."""

import datamol


def generate_conformers_quietly(mol, **kwargs):
    """Mute RDKit logs in the process doing the work; exceptions still propagate."""
    with datamol.without_rdkit_log():
        return datamol.conformers.generate(mol, **kwargs)
