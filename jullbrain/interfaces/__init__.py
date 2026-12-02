"""
jullbrain.interfaces — Consola TUI Rich y API REST Zero-Trust / OpenRAG Workspace
"""

from jullbrain.interfaces.api import app, run_server
from jullbrain.interfaces.cli import JullBrainOrquestador

__all__ = [
    "app",
    "run_server",
    "JullBrainOrquestador",
]
