"""Tests stay light: at most 2 threads for NumPy and PyTorch (set before either is imported)."""

import os

from recsys.compute import MAX_CORES, THREAD_VARIABLES

for variable in THREAD_VARIABLES:
    os.environ[variable] = str(MAX_CORES)
