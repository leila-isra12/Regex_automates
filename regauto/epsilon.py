"""Élimination des transitions vides : AEFND-ε → AEFND sans ε-transitions.

C'est l'étape « Élimination des transitions ε » du schéma du cours (TD2, partie D) :

    Expression régulière → (Thompson) AFN-ε → (élimination des ε) AFN sans ε
                         → (déterminisation) AFD → (minimisation) AFD minimal

Pour chaque état q on calcule sa ε-fermeture E(q) (états accessibles par des
ε-transitions, q compris), puis :

    δ'(q, a) = ∪_{p ∈ E(q)} δ(p, a)          pour tout symbole a
    q est final  ⇔  E(q) contient un état final

On ne garde que les états utiles : l'état initial et les états atteints par
une transition étiquetée par un symbole, puis on retire les états inaccessibles.
"""
from __future__ import annotations

from collections import deque
from typing import Dict, FrozenSet, List, Optional, Set, Tuple

from .automates import AFN, EPS


def nom_etats(ensemble, prefixe: str = "q") -> str:
    return "{" + ",".join(f"{prefixe}{q}" for q in sorted(ensemble)) + "}"


def eliminer_epsilon(afn: AFN, journal: Optional[List[str]] = None) -> AFN:
    symboles = sorted(afn.alphabet)
    utiles: Set[int] = {afn.initial}
    for (p, a), cibles in afn.delta.items():
        if a is not EPS:
            utiles |= cibles

    fermetures: Dict[int, FrozenSet[int]] = {q: afn.eps_cloture({q}) for q in utiles}
    delta: Dict[Tuple[int, Optional[str]], Set[int]] = {}
    for q in utiles:
        for a in symboles:
            cibles = set(afn.transiter(fermetures[q], a))
            if cibles:
                delta[(q, a)] = cibles

    # états accessibles depuis l'état initial
    vus = {afn.initial}
    file = deque([afn.initial])
    while file:
        q = file.popleft()
        for a in symboles:
            for r in delta.get((q, a), ()):
                if r not in vus:
                    vus.add(r)
                    file.append(r)
    delta = {k: v for k, v in delta.items() if k[0] in vus}
    finals = {q for q in vus if fermetures[q] & afn.finals}

    if journal is not None:
        journal.append("ε-fermetures E(q) des états conservés :")
        for q in sorted(vus):
            marque = "   (final : contient " + nom_etats(fermetures[q] & afn.finals) + ")" \
                if q in finals else ""
            journal.append(f"  E(q{q}) = {nom_etats(fermetures[q])}{marque}")
        supprimes = sorted(afn.etats - vus)
        if supprimes:
            journal.append("")
            journal.append("États supprimés (atteints seulement par ε, ou inaccessibles) :")
            journal.append("  " + ", ".join(f"q{q}" for q in supprimes))
    return AFN(vus, afn.alphabet, delta, afn.initial, finals)
