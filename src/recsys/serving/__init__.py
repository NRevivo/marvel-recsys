"""Online inference: needs only NumPy and an artifact written by scripts/export_model.py.

Nothing here may import FastAPI, PyTorch, pandas or the rest of the project
(tests/test_serving.py checks it), so the server stays small and training code cannot leak in.
"""
