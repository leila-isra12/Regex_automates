"""Point d'entrée : lance l'interface graphique.

    python main.py                 # interface graphique
    python main.py "(a|b)*abb"     # interface graphique pré-remplie
    python -m regauto --help       # interface en ligne de commande
"""
import sys

from regauto.gui import lancer

if __name__ == "__main__":
    lancer(sys.argv[1] if len(sys.argv) > 1 else "")
