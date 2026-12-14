"""regauto — des expressions régulières aux automates finis minimaux.

Projet 2 du module « Langages formels, Décidabilité, Calculabilité »
(Master 1 IIA, Université Paris 8).
"""
import sys as _sys

# Les algorithmes sont récursifs sur l'arbre syntaxique, dont la profondeur
# croît linéairement avec la longueur d'une concaténation (a^n). On relève la
# limite par défaut (1000) pour traiter des expressions de quelques milliers de symboles.
if _sys.getrecursionlimit() < 10000:
    _sys.setrecursionlimit(10000)

from .automates import AFD, AFN, equivalents
from .determinisation import determiniser
from .expressions import ErreurSyntaxe, analyser
from .minimisation import minimiser
from .pipeline import Resultat, construire
from .thompson import thompson

__all__ = ["AFD", "AFN", "equivalents", "determiniser", "ErreurSyntaxe", "analyser",
           "minimiser", "Resultat", "construire", "thompson"]
__version__ = "1.0"
