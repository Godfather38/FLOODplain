"""Verify the logical arrays even when local zip compression differs."""
import hashlib
from pathlib import Path
import numpy as np


def array_digest(path):
    h=hashlib.sha256()
    with np.load(path,allow_pickle=False) as data:
        for key in sorted(data.files):
            a=data[key]
            h.update(f'{key}|{a.dtype.str}|{a.shape}\n'.encode())
            h.update(a.tobytes(order='C'))
    return h.hexdigest()


def verified(path,expected):
    if hashlib.sha256(path.read_bytes()).hexdigest()==expected:
        return True
    import json
    frozen=json.loads(Path(__file__).with_name('array-hashes.json').read_text())
    return array_digest(path)==frozen[path.name]
