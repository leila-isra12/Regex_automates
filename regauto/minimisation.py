"""Minimisation d'un AFD : algorithmes de Moore et de Hopcroft.

Les deux algorithmes calculent la partition de Nerode des états accessibles
d'un AFD *complet* : deux états p et q sont équivalents ssi pour tout mot w,
δ*(p, w) ∈ F ⇔ δ*(q, w) ∈ F. L'automate quotient est l'AFD minimal (complet),
unique à renommage des états près.
"""
from __future__ import annotations

from typing import Dict, FrozenSet, List, Optional, Set

from .automates import AFD

Partition = List[FrozenSet[int]]


def _preparer(afd: AFD) -> AFD:
    """Complète l'automate puis ne garde que les états accessibles."""
    c = afd.completer()
    return c.restreindre(c.accessibles())


preparer = _preparer


def nom_classe(b) -> str:
    return "{" + ",".join(f"S{q}" for q in sorted(b)) + "}"


def nom_partition(p: Partition) -> str:
    return "{ " + ", ".join(nom_classe(b) for b in p) + " }"


def explication_moore(a: AFD, partitions: List[Partition], m: AFD) -> List[str]:
    """Rédaction de la méthode de Moore comme dans le cours (P0, P1, ... jusqu'à
    une partition stable, tables de signatures, automate minimal).
    `a` est l'AEFD complet (états S0, S1, ...), `m` l'automate minimal obtenu."""
    sym = a.symboles()
    F = sorted(a.finals & a.etats)
    NF = sorted(a.etats - a.finals)
    L = ["Deux états restent dans la même classe s'ils :",
         "  • ont le même statut (final ou non final) ;",
         "  • transitent vers les mêmes classes pour chaque symbole.", "",
         "Étape 1 : partition initiale P0",
         "On sépare les états finaux des états non finaux.",
         f"  Finaux     = {nom_classe(F)}",
         f"  Non finaux = {nom_classe(NF)}", "",
         f"  P0 = {nom_partition(partitions[0])}"]
    for k, P in enumerate(partitions):
        if len(P) <= 2 and k == 0:
            noms = ["X", "Y"] if len(P) == 2 else ["X"]
        else:
            noms = [f"X{i + 1}" for i in range(len(P))]
        classe = {q: noms[i] for i, b in enumerate(P) for q in b}
        L += ["", "  On note : " + ",  ".join(f"{noms[i]} = {nom_classe(b)}" for i, b in enumerate(P))]
        stable = k == len(partitions) - 1
        titre = "Vérification de la stabilité" if stable else f"Étape {k + 2} : construction de P{k + 1}"
        L += ["", titre,
              f"Pour chaque état, classe d'arrivée des transitions (classes de P{k}) :", "",
              "  État  " + "".join(f"{'δ(q,' + x + ')':>9}" for x in sym)]
        L.append("  " + "─" * (6 + 9 * len(sym)))
        for b in P:
            for q in sorted(b):
                L.append(f"  {'S%d' % q:<6}" + "".join(f"{classe[a.delta[(q, x)]]:>9}" for x in sym))
            L.append("")
        if stable:
            L += ["Aucune classe ne peut être davantage divisée.",
                  f"Ainsi P{k} = P{k + 1} : la partition est stable."]
        else:
            L += ["Les signatures distinctes donnent :", f"  P{k + 1} = {nom_partition(partitions[k + 1])}"]
    final = partitions[-1]
    L += ["", "Automate minimal",
          f"Les classes de P{len(partitions) - 1} deviennent les états de l'automate minimal.", ""]
    larg = max(len(m.noms.get(q, "")) for q in m.etats) + 2
    L.append(f"  {'État':<5}{'Classe':<{larg}}" + "".join(f"{x:<{larg}}" for x in sym) + "Final ?")
    L.append("  " + "─" * (5 + larg * (1 + len(sym)) + 8))
    for q in sorted(m.etats):
        fl = "→" if q == m.initial else " "
        L.append(f" {fl}{q:<5}{m.noms.get(q, ''):<{larg}}"
                 + "".join(f"{m.noms.get(m.delta[(q, x)], ''):<{larg}}" for x in sym)
                 + ("Oui" if q in m.finals else "Non") + ("   (puits)" if q == m.puits else ""))
    L += ["", f"État initial : {m.initial} = {m.noms.get(m.initial, '')}",
          "États finaux : " + (", ".join(f"{q} = {m.noms.get(q, '')}" for q in sorted(m.finals)) or "aucun"),
          "", f"L'automate passe de {len(a.etats)} états à {len(final)} états "
              f"après minimisation par la méthode de Moore."]
    return L


def _partition_depuis_classes(classes: Dict[int, int]) -> Partition:
    blocs: Dict[int, Set[int]] = {}
    for q, c in classes.items():
        blocs.setdefault(c, set()).add(q)
    return sorted((frozenset(b) for b in blocs.values()), key=min)


# ---------------------------------------------------------------------------
# Algorithme de Moore : raffinement itératif, O(n² |Σ|) dans le pire cas
# ---------------------------------------------------------------------------
def partition_moore(a: AFD, journal: Optional[List[Partition]] = None) -> Partition:
    """≡_0 sépare finals / non finals ; p ≡_{k+1} q ssi p ≡_k q et
    δ(p, x) ≡_k δ(q, x) pour tout symbole x. On s'arrête quand ≡_{k+1} = ≡_k."""
    symboles = a.symboles()
    classes = {q: (1 if q in a.finals else 0) for q in a.etats}
    while True:
        if journal is not None:
            journal.append(_partition_depuis_classes(classes))
        signatures = {q: (classes[q],) + tuple(classes[a.delta[(q, x)]] for x in symboles)
                      for q in a.etats}
        ids: Dict[tuple, int] = {}
        nouvelles = {}
        for q in sorted(a.etats):
            nouvelles[q] = ids.setdefault(signatures[q], len(ids))
        if len(ids) == len(set(classes.values())):
            return _partition_depuis_classes(classes)
        classes = nouvelles


# ---------------------------------------------------------------------------
# Algorithme de Hopcroft : O(n |Σ| log n)
# ---------------------------------------------------------------------------
def partition_hopcroft(a: AFD, journal: Optional[List[str]] = None) -> Partition:
    symboles = a.symboles()
    inverse: Dict[tuple, Set[int]] = {}
    for (q, x), r in a.delta.items():
        inverse.setdefault((r, x), set()).add(q)

    F = frozenset(a.finals & a.etats)
    NF = frozenset(a.etats - F)
    blocs: List[Set[int]] = [set(b) for b in (F, NF) if b]
    bloc_de: Dict[int, int] = {q: i for i, b in enumerate(blocs) for q in b}
    # liste d'attente des séparateurs (indice de bloc, symbole)
    if len(blocs) == 2:
        petit = 0 if len(blocs[0]) <= len(blocs[1]) else 1
        attente = {(petit, x) for x in symboles}
    else:
        attente = set()

    while attente:
        i, x = attente.pop()
        separateur = set(blocs[i])
        X: Set[int] = set()
        for r in separateur:
            X |= inverse.get((r, x), set())
        # blocs touchés par X
        touches: Dict[int, Set[int]] = {}
        for q in X:
            touches.setdefault(bloc_de[q], set()).add(q)
        for j, dedans in touches.items():
            if len(dedans) == len(blocs[j]):
                continue  # Y ⊆ X : pas de coupure
            dehors = blocs[j] - dedans
            blocs[j] = dedans
            k = len(blocs)
            blocs.append(dehors)
            for q in dehors:
                bloc_de[q] = k
            if journal is not None:
                journal.append(f"({nom_classe(separateur)}, {x}) coupe en {nom_classe(dedans)} | {nom_classe(dehors)}")
            for y in symboles:
                if (j, y) in attente:
                    attente.add((k, y))
                else:
                    attente.add((j, y) if len(dedans) <= len(dehors) else (k, y))
    return sorted((frozenset(b) for b in blocs), key=min)


# ---------------------------------------------------------------------------
# Automate quotient
# ---------------------------------------------------------------------------
def quotient(a: AFD, partition: Partition) -> AFD:
    classe = {q: i for i, b in enumerate(partition) for q in b}
    delta = {(classe[q], x): classe[r] for (q, x), r in a.delta.items()}
    finals = {classe[q] for q in a.finals if q in classe}

    noms = {i: nom_classe(b) for i, b in enumerate(partition)}
    m = AFD(range(len(partition)), a.alphabet, delta, classe[a.initial], finals, noms)
    # dans l'automate minimal, l'état puits est l'unique classe non co-accessible
    morts = m.etats - m.coaccessibles()
    m.puits = next(iter(morts)) if morts else None
    return m.renumeroter()


def minimiser(afd: AFD, methode: str = "moore", journal: Optional[list] = None) -> AFD:
    """AFD minimal complet équivalent à `afd`. methode ∈ {'moore', 'hopcroft'}."""
    a = _preparer(afd)
    if methode == "moore":
        p = partition_moore(a, journal)
    elif methode == "hopcroft":
        p = partition_hopcroft(a, journal)
    else:
        raise ValueError("méthode inconnue : " + methode)
    return quotient(a, p)
