"""Construction de Thompson : expression régulière → AEFND avec ε-transitions (AFN-ε).

Les règles suivent celles du cours (TD2, « Algorithme de Thompson ») :
règle 1 symbole, règle 2 union R+S, règle 3 concaténation RS (fR --ε--> iS),
règle 4 étoile R* (quatre ε-transitions ajoutées).

Chaque sous-expression r est traduite en un *fragment* (s, f) : un AFN ayant
un unique état initial s, sans transition entrante, et un unique état final f,
sans transition sortante. Les fragments sont combinés par induction
structurelle sur l'arbre syntaxique :

    ∅       s     f                 (aucune transition)
    ε       s --ε--> f
    a       s --a--> f
    r|t     s --ε--> s_r ... f_r --ε--> f,   s --ε--> s_t ... f_t --ε--> f
    r·t     s_r ... f_r --ε--> s_t ... f_t   (s = s_r, f = f_t)
    r*      s --ε--> s_r ... f_r --ε--> f,  f_r --ε--> s_r,  s --ε--> f
    r+      comme r* sans la transition s --ε--> f
    r?      s --ε--> s_r ... f_r --ε--> f,  s --ε--> f
"""
from __future__ import annotations

from typing import Dict, List, Optional, Set, Tuple

from .automates import AFN, EPS
from .expressions import (Concat, Epsilon, Etoile, Option, Plus, Regex,
                          Symbole, Union, Vide)


class ConstructeurThompson:
    def __init__(self):
        self.compteur = 0
        self.delta: Dict[Tuple[int, Optional[str]], Set[int]] = {}
        self.etapes: List[str] = []  # journal pédagogique de la construction

    def nouvel_etat(self) -> int:
        q = self.compteur
        self.compteur += 1
        return q

    def ajouter(self, p: int, a: Optional[str], q: int) -> None:
        self.delta.setdefault((p, a), set()).add(q)

    def construire(self, r: Regex) -> Tuple[int, int]:
        """Renvoie le fragment (initial, final) associé à r."""
        if isinstance(r, Concat):
            s1, f1 = self.construire(r.g)
            s2, f2 = self.construire(r.d)
            self.ajouter(f1, EPS, s2)
            self._journal(r, s1, f2)
            return s1, f2

        if isinstance(r, Union):
            s1, f1 = self.construire(r.g)
            s2, f2 = self.construire(r.d)
            s, f = self.nouvel_etat(), self.nouvel_etat()
            self.ajouter(s, EPS, s1)
            self.ajouter(s, EPS, s2)
            self.ajouter(f1, EPS, f)
            self.ajouter(f2, EPS, f)
            self._journal(r, s, f)
            return s, f

        if isinstance(r, (Etoile, Plus, Option)):
            s1, f1 = self.construire(r.e)
            s, f = self.nouvel_etat(), self.nouvel_etat()
            self.ajouter(s, EPS, s1)
            self.ajouter(f1, EPS, f)
            if not isinstance(r, Plus):      # on peut sauter r  (r*, r?)
                self.ajouter(s, EPS, f)
            if not isinstance(r, Option):    # on peut répéter r  (r*, r+)
                self.ajouter(f1, EPS, s1)
            self._journal(r, s, f)
            return s, f

        # cas de base
        s, f = self.nouvel_etat(), self.nouvel_etat()
        if isinstance(r, Symbole):
            self.ajouter(s, r.c, f)
        elif isinstance(r, Epsilon):
            self.ajouter(s, EPS, f)
        elif not isinstance(r, Vide):
            raise TypeError(f"nœud inconnu : {r!r}")
        self._journal(r, s, f)
        return s, f

    REGLES = {Symbole: "règle 1 (symbole)", Union: "règle 2 (union)",
              Concat: "règle 3 (concaténation)", Etoile: "règle 4 (étoile de Kleene)",
              Plus: "extension r⁺ = rr*", Option: "extension r? = r+ε",
              Epsilon: "cas de base ε", Vide: "cas de base ∅"}

    def _journal(self, r: Regex, s: int, f: int) -> None:
        regle = self.REGLES.get(type(r), "")
        self.etapes.append(f"{r.texte():<14} i = q{s}, f = q{f}   [{regle}]")


def thompson(r: Regex, journal: Optional[List[str]] = None) -> AFN:
    """Construit l'AFN de Thompson de l'expression r.

    Propriétés (voir rapport) : au plus 2|r| états, un seul état final,
    au plus deux transitions sortantes par état, aucune transition entrante
    sur l'état initial ni sortante depuis l'état final."""
    c = ConstructeurThompson()
    s, f = c.construire(r)
    if journal is not None:
        journal.extend(c.etapes)
    return AFN(range(c.compteur), r.alphabet(), c.delta, s, {f})
