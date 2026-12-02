"""
convert_normativas.py — Punto de entrada ligero al Motor IBM Docling (100% CPU-Only)
"""

import sys

from jullbrain.transforms.docling_converter import main

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n[!] Proceso detenido por el usuario de forma segura.")
        sys.exit(0)
