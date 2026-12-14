"""Déterminisation d'un AFN par la construction des sous-ensembles (Rabin–Scott)."""
from __future__ import annotations

from collections import deque
from typing import Dict, FrozenSet, List, Optional, Tuple

from .automates import AFD, AFN


def nom_ensemble(e: FrozenSet[int]) -> str:
    return "{" + ",".join(f"q{q}" for q in sorted(e)) + "}"


class TableSousEnsembles:
    """Trace de l'algorithme : pour chaque état D de l'AFD, le sous-ensemble
    T d'états de l'AFN, et pour chaque symbole a, la cible ε-clôture(Transiter(T, a))."""

    def __init__(self, symboles: List[str]):
        self.symboles = symboles
        self.lignes: List[Tuple[int, FrozenSet[int], Dict[str, Optional[FrozenSet[int]]]]] = []


def determiniser(afn: AFN, table: Optional[TableSousEnsembles] = None) -> AFD:
    """Construit l'AFD des parties accessibles de l'AFN.

    L'ensemble vide n'est pas créé : l'AFD obtenu est partiel (une transition
    absente correspond au puits ∅). Seuls les sous-ensembles accessibles depuis
    ε-clôture({q0}) sont construits."""
    symboles = sorted(afn.alphabet)
    depart = afn.eps_cloture({afn.initial})
    numero: Dict[FrozenSet[int], int] = {depart: 0}
    file = deque([depart])
    delta: Dict[Tuple[int, str], int] = {}
    if table is not None:
        table.symboles = symboles
    while file:
        T = file.popleft()
        cibles: Dict[str, Optional[FrozenSet[int]]] = {}
        for a in symboles:
            U = afn.eps_cloture(afn.transiter(T, a))
            if not U:
                cibles[a] = None
                continue
            if U not in numero:
                numero[U] = len(numero)
                file.append(U)
            delta[(numero[T], a)] = numero[U]
            cibles[a] = U
        if table is not None:
            table.lignes.append((numero[T], T, cibles))
    finals = {n for T, n in numero.items() if T & afn.finals}
    noms = {n: nom_ensemble(T) for T, n in numero.items()}
    return AFD(numero.values(), symboles, delta, 0, finals, noms)


def explication(afd: AFD, table: TableSousEnsembles, afn: AFN) -> List[str]:
    """Rédaction de la méthode des sous-ensembles comme dans le corrigé du TD2."""
    n = len(table.lignes)
    puits = f"S{n}"
    numero = {T: k for k, T, _ in table.lignes}
    a_puits = any(U is None for _, _, c in table.lignes for U in c.values())
    L = ["Méthode des sous-ensembles : chaque état de l'AEFD est un",
         "sous-ensemble d'états de l'AEFND ; il est final s'il contient",
         f"un état final de l'AEFND ({nom_ensemble(frozenset(afn.finals))}).", "",
         f"État initial : S0 = {nom_ensemble(table.lignes[0][1]) if n else '{}'}", ""]
    deja = {0}
    for k, T, cibles in table.lignes:
        L.append(f"Depuis S{k} = {nom_ensemble(T)} :")
        for a in table.symboles:
            U = cibles[a]
            if U is None:
                L.append(f"  δ'(S{k}, {a}) = ∅ = {puits}")
                continue
            j = numero[U]
            nouveau = j not in deja
            deja.add(j)
            L.append(f"  δ'(S{k}, {a}) = {nom_ensemble(U)} = S{j}" + ("   ← on pose S%d" % j if nouveau else ""))
    if a_puits:
        L += ["", f"Les transitions non définies mènent à l'ensemble vide,",
              f"qui est l'état puits : {puits} = ∅ (il boucle sur lui-même)."]
    # table de transition
    larg = max([len(nom_ensemble(T)) for _, T, _ in table.lignes] + [8])
    L += ["", "Table de transition de l'automate déterministe :", "",
          f"  {'État':<6}{'Ensemble':<{larg + 2}}" + "".join(f"{a:>5}" for a in table.symboles)]
    L.append("  " + "─" * (6 + larg + 2 + 5 * len(table.symboles)))
    for k, T, cibles in table.lignes:
        fl = ("→" if k == 0 else " ") + ("*" if k in afd.finals else " ")
        L.append(f"{fl}{'S%d' % k:<6}{nom_ensemble(T):<{larg + 2}}" +
                 "".join(f"{('S%d' % numero[cibles[a]]) if cibles[a] is not None else puits:>5}"
                         for a in table.symboles))
    if a_puits:
        L.append(f"  {puits:<6}{'∅':<{larg + 2}}" + "".join(f"{puits:>5}" for _ in table.symboles))
    L += ["", "(→ état initial, * état final)", "",
          "État initial : S0",
          "États finaux : F' = {" + ", ".join(f"S{k}" for k in sorted(afd.finals)) + "}"]
    if a_puits:
        L.append(f"État puits : {puits} = ∅")
    return L
