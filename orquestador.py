"""
orquestador.py — Punto de entrada ligero al Centro de Control Terminal JullBrain (100% IBM CPU-Only)
"""

import sys

from jullbrain.interfaces.cli import JullBrainOrquestador, main

__all__ = ["JullBrainOrquestador", "main"]

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n\nSesión finalizada. Progreso guardado.")
        sys.exit(0)
