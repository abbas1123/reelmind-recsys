"""Item feature helpers: multi-hot category encoding."""

from __future__ import annotations

import numpy as np
import pandas as pd
from scipy import sparse


def category_vocabulary(categories: pd.Series) -> list[str]:
    return sorted({g for gs in categories for g in gs})


def category_matrix(categories: pd.Series, vocab: list[str]) -> sparse.csr_matrix:
    """Multi-hot encoding, rows aligned with ``categories``."""
    col = {g: j for j, g in enumerate(vocab)}
    rows, cols = [], []
    for i, gs in enumerate(categories):
        for g in gs:
            if g in col:
                rows.append(i)
                cols.append(col[g])
    data = np.ones(len(rows), dtype=np.float32)
    return sparse.csr_matrix((data, (rows, cols)), shape=(len(categories), len(vocab)))
