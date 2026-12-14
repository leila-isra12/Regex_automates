"""Représentation des automates finis : AFN (avec ε-transitions) et AFD."""
from __future__ import annotations

from collections import deque
from itertools import product
from typing import Dict, FrozenSet, Iterable, Iterator, List, Optional, Set, Tuple

EPS = None  # étiquette des ε-transitions dans les AFN


def _cle_symbole(a):
    return (a is not None, a or "")


class AFN:
    """Automate fini non déterministe avec ε-transitions.

    Les états sont des entiers ; delta[(q, a)] est l'ensemble des successeurs
    de q par a, où a est un symbole ou EPS (None) pour une ε-transition.
    """

    def __init__(self, etats: Iterable[int], alphabet: Iterable[str],
                 delta: Dict[Tuple[int, Optional[str]], Set[int]],
                 initial: int, finals: Iterable[int]):
        self.etats: Set[int] = set(etats)
        self.alphabet: Set[str] = set(alphabet)
        self.delta = {k: set(v) for k, v in delta.items() if v}
        self.initial = initial
        self.finals: Set[int] = set(finals)

    # -- opérations de base -------------------------------------------------
    def succ(self, q: int, a: Optional[str]) -> Set[int]:
        return self.delta.get((q, a), set())

    def eps_cloture(self, ensemble: Iterable[int]) -> FrozenSet[int]:
        """ε-clôture : états accessibles par des ε-transitions (parcours en profondeur)."""
        pile = list(ensemble)
        vus = set(pile)
        while pile:
            q = pile.pop()
            for r in self.succ(q, EPS):
                if r not in vus:
                    vus.add(r)
                    pile.append(r)
        return frozenset(vus)

    def transiter(self, ensemble: Iterable[int], a: str) -> FrozenSet[int]:
        """Transiter(T, a) = union des δ(q, a) pour q dans T (sans clôture)."""
        res: Set[int] = set()
        for q in ensemble:
            res |= self.succ(q, a)
        return frozenset(res)

    def trace(self, mot: str) -> List[FrozenSet[int]]:
        """Ensembles d'états actifs après chaque préfixe du mot (simulation)."""
        courant = self.eps_cloture({self.initial})
        etapes = [courant]
        for a in mot:
            courant = self.eps_cloture(self.transiter(courant, a))
            etapes.append(courant)
        return etapes

    def accepte(self, mot: str) -> bool:
        return bool(self.trace(mot)[-1] & self.finals)

    # -- informations -------------------------------------------------------
    def transitions(self) -> Iterator[Tuple[int, Optional[str], int]]:
        for (q, a), cibles in sorted(self.delta.items(),
                                     key=lambda kv: (kv[0][0], _cle_symbole(kv[0][1]))):
            for r in sorted(cibles):
                yield q, a, r

    def nb_transitions(self) -> int:
        return sum(len(v) for v in self.delta.values())

    def nb_eps_transitions(self) -> int:
        return sum(len(v) for (q, a), v in self.delta.items() if a is EPS)

    def __repr__(self):
        return f"AFN({len(self.etats)} états, {self.nb_transitions()} transitions)"


class AFD:
    """Automate fini déterministe, éventuellement partiel.

    delta[(q, a)] = q' ; une transition absente mène implicitement à un
    état puits non représenté. `noms` associe à chaque état un libellé
    (par ex. le sous-ensemble d'états de l'AFN dont il provient).
    """

    def __init__(self, etats: Iterable[int], alphabet: Iterable[str],
                 delta: Dict[Tuple[int, str], int], initial: int,
                 finals: Iterable[int], noms: Optional[Dict[int, str]] = None):
        self.etats: Set[int] = set(etats)
        self.alphabet: Set[str] = set(alphabet)
        self.delta: Dict[Tuple[int, str], int] = dict(delta)
        self.initial = initial
        self.finals: Set[int] = set(finals)
        self.noms: Dict[int, str] = dict(noms or {})
        self.puits: Optional[int] = None  # état puits explicite, s'il existe

    def symboles(self) -> List[str]:
        return sorted(self.alphabet)

    def succ(self, q: Optional[int], a: str) -> Optional[int]:
        if q is None:
            return None
        return self.delta.get((q, a))

    def trace(self, mot: str) -> List[Optional[int]]:
        """États successifs (None = blocage, c.-à-d. puits implicite)."""
        q: Optional[int] = self.initial
        etapes = [q]
        for a in mot:
            q = self.succ(q, a)
            etapes.append(q)
        return etapes

    def accepte(self, mot: str) -> bool:
        return self.trace(mot)[-1] in self.finals

    def est_complet(self) -> bool:
        return all((q, a) in self.delta for q, a in product(self.etats, self.alphabet))

    def nb_transitions(self) -> int:
        return len(self.delta)

    # -- transformations ----------------------------------------------------
    def copie(self) -> "AFD":
        c = AFD(self.etats, self.alphabet, self.delta, self.initial, self.finals, self.noms)
        c.puits = self.puits
        return c

    def completer(self, alphabet: Optional[Iterable[str]] = None) -> "AFD":
        """Ajoute un état puits pour rendre la fonction de transition totale."""
        c = self.copie()
        if alphabet is not None:
            c.alphabet |= set(alphabet)
        if c.est_complet():
            return c
        p = max(c.etats, default=-1) + 1
        c.etats.add(p)
        c.noms[p] = "∅"
        c.puits = p
        for q, a in product(list(c.etats), c.alphabet):
            c.delta.setdefault((q, a), p)
        return c

    def accessibles(self) -> Set[int]:
        vus = {self.initial}
        file = deque([self.initial])
        while file:
            q = file.popleft()
            for a in self.symboles():
                r = self.delta.get((q, a))
                if r is not None and r not in vus:
                    vus.add(r)
                    file.append(r)
        return vus

    def coaccessibles(self) -> Set[int]:
        inverse: Dict[int, Set[int]] = {}
        for (q, a), r in self.delta.items():
            inverse.setdefault(r, set()).add(q)
        vus = set(self.finals)
        pile = list(vus)
        while pile:
            r = pile.pop()
            for q in inverse.get(r, ()):
                if q not in vus:
                    vus.add(q)
                    pile.append(q)
        return vus

    def restreindre(self, garder: Set[int]) -> "AFD":
        garder = set(garder) | {self.initial}
        delta = {(q, a): r for (q, a), r in self.delta.items() if q in garder and r in garder}
        c = AFD(garder, self.alphabet, delta, self.initial, self.finals & garder,
                {q: n for q, n in self.noms.items() if q in garder})
        c.puits = self.puits if self.puits in garder else None
        return c

    def emonder(self) -> "AFD":
        """Supprime les états inaccessibles et ceux qui ne mènent à aucun état
        final (dont l'état puits). L'automate obtenu peut être partiel."""
        return self.restreindre(self.accessibles() & self.coaccessibles())

    def renumeroter(self) -> "AFD":
        """Numérotation canonique par parcours en largeur (symboles triés).
        Deux AFD minimaux complets reconnaissent le même langage si et
        seulement si leurs formes canoniques sont identiques."""
        ordre: Dict[int, int] = {self.initial: 0}
        file = deque([self.initial])
        while file:
            q = file.popleft()
            for a in self.symboles():
                r = self.delta.get((q, a))
                if r is not None and r not in ordre:
                    ordre[r] = len(ordre)
                    file.append(r)
        delta = {(ordre[q], a): ordre[r] for (q, a), r in self.delta.items()
                 if q in ordre and r in ordre}
        c = AFD(ordre.values(), self.alphabet, delta, 0,
                {ordre[q] for q in self.finals if q in ordre},
                {ordre[q]: n for q, n in self.noms.items() if q in ordre})
        c.puits = ordre.get(self.puits) if self.puits is not None else None
        return c

    def signature(self):
        """Description hashable de l'automate (pour comparer des formes canoniques)."""
        return (frozenset(self.alphabet), self.initial, frozenset(self.finals),
                frozenset(self.delta.items()), len(self.etats))

    def transitions(self) -> Iterator[Tuple[int, str, int]]:
        for (q, a), r in sorted(self.delta.items()):
            yield q, a, r

    def mots_acceptes(self, longueur_max: int, limite: int = 200) -> List[str]:
        """Mots acceptés de longueur ≤ longueur_max, dans l'ordre hiérarchique."""
        res: List[str] = []
        niveau = [("", self.initial)]
        for _ in range(longueur_max + 1):
            for mot, q in niveau:
                if q in self.finals:
                    res.append(mot)
                    if len(res) >= limite:
                        return res
            suivant = []
            for mot, q in niveau:
                for a in self.symboles():
                    r = self.delta.get((q, a))
                    if r is not None:
                        suivant.append((mot + a, r))
            niveau = suivant
        return res

    def __repr__(self):
        return f"AFD({len(self.etats)} états, {self.nb_transitions()} transitions)"


def equivalents(a1: AFD, a2: AFD) -> Tuple[bool, Optional[str]]:
    """Teste L(a1) = L(a2) par parcours de l'automate produit.
    Renvoie (True, None) ou (False, contre-exemple le plus court)."""
    sigma = sorted(a1.alphabet | a2.alphabet)
    depart = (a1.initial, a2.initial)
    pere = {depart: None}
    file = deque([depart])
    while file:
        p = file.popleft()
        q1, q2 = p
        if (q1 in a1.finals) != (q2 in a2.finals):
            mot = []
            while pere[p] is not None:
                p, a = pere[p]
                mot.append(a)
            return False, "".join(reversed(mot))
        for a in sigma:
            s = (a1.succ(q1, a), a2.succ(q2, a))
            if s not in pere:
                pere[s] = (p, a)
                file.append(s)
    return True, None
