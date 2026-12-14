"""Enchaînement complet, selon le schéma du cours (TD2, partie D) :

    expression → arbre syntaxique → (Thompson) AEFND-ε
               → (élimination des ε) AEFND → (sous-ensembles) AEFD
               → (Moore) AEFD minimal → (équations) langage reconnu
"""
from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Dict, List

from .automates import AFD, AFN
from .determinisation import TableSousEnsembles, determiniser
from .epsilon import eliminer_epsilon
from .expressions import Regex, analyser
from .minimisation import minimiser, preparer
from .thompson import thompson


@dataclass
class Resultat:
    source: str
    ast: Regex
    afn: AFN            # AEFND-ε de Thompson
    afd: AFD            # AEFD (partiel : le puits ∅ est implicite)
    afd_min: AFD        # AEFD minimal complet
    journal_thompson: List[str] = field(default_factory=list)
    table: TableSousEnsembles = None
    journal_min: list = field(default_factory=list)
    methode: str = "moore"
    durees: Dict[str, float] = field(default_factory=dict)
    afn_sans_eps: AFN = None
    journal_eps: List[str] = field(default_factory=list)
    afd_complet: AFD = None  # AEFD complété par le puits (entrée de la minimisation)

    def tester(self, mot: str) -> Dict[str, bool]:
        return {"AEFND-ε": self.afn.accepte(mot), "AEFND": self.afn_sans_eps.accepte(mot),
                "AEFD": self.afd.accepte(mot), "AFD minimal": self.afd_min.accepte(mot)}

    def statistiques(self) -> Dict[str, str]:
        m = self.afd_min
        return {
            "Taille de l'expression |r|": str(self.ast.taille()),
            "Alphabet": "{" + ", ".join(sorted(self.ast.alphabet())) + "}",
            "AEFND-ε (Thompson)": f"{len(self.afn.etats)} états, {self.afn.nb_transitions()} transitions "
                                  f"(dont {self.afn.nb_eps_transitions()} ε)",
            "AEFND sans ε": f"{len(self.afn_sans_eps.etats)} états, {self.afn_sans_eps.nb_transitions()} transitions",
            "AEFD": f"{len(self.afd_complet.etats)} états" +
                    (" (dont le puits ∅)" if self.afd_complet.puits is not None else ""),
            "AEFD minimal": f"{len(m.etats)} états" + (" (dont 1 puits)" if m.puits is not None else ""),
        }


def construire(source: str, methode: str = "moore") -> Resultat:
    """Exécute toute la chaîne de traitement (lève ErreurSyntaxe si besoin)."""
    durees = {}
    t = time.perf_counter()
    ast = analyser(source)
    durees["analyse"] = time.perf_counter() - t

    journal_t: List[str] = []
    t = time.perf_counter()
    afn = thompson(ast, journal_t)
    durees["thompson"] = time.perf_counter() - t

    journal_e: List[str] = []
    t = time.perf_counter()
    afn_se = eliminer_epsilon(afn, journal_e)
    durees["epsilon"] = time.perf_counter() - t

    table = TableSousEnsembles([])
    t = time.perf_counter()
    afd = determiniser(afn_se, table)
    durees["determinisation"] = time.perf_counter() - t

    journal_m: list = []
    t = time.perf_counter()
    afd_complet = preparer(afd)
    afd_min = minimiser(afd, methode, journal_m)
    durees["minimisation"] = time.perf_counter() - t

    return Resultat(source, ast, afn, afd, afd_min, journal_t, table, journal_m, methode, durees,
                    afn_se, journal_e, afd_complet)
