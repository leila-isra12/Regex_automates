"""Calcul de la disposition (positions des nœuds, tracé des arcs) d'un graphe.

On utilise Graphviz (`dot -Tplain`) s'il est installé, ce qui donne des
dessins de bonne qualité ; sinon un placement par niveaux (parcours en
largeur) écrit à la main sert de solution de repli : l'application reste
utilisable sans aucune dépendance externe.
"""
from __future__ import annotations

import math
import shlex
import subprocess
from collections import deque
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

from .automates import AFD, AFN
from .export import aretes_groupees, graphviz_disponible
from .expressions import Regex

Point = Tuple[float, float]


@dataclass
class Graphe:
    """Description abstraite d'un graphe à dessiner."""
    noeuds: Dict[str, dict] = field(default_factory=dict)  # id -> {label, forme, info}
    aretes: List[Tuple[str, str, str]] = field(default_factory=list)
    initial: Optional[str] = None
    sens: str = "LR"


@dataclass
class Disposition:
    largeur: float
    hauteur: float
    noeuds: Dict[str, Tuple[float, float, float, float]]  # id -> (x, y, l, h), en pouces
    aretes: List[Tuple[str, str, List[Point], str, Optional[Point]]]


# ---------------------------------------------------------------------------
def graphe_automate(a, cacher_puits: bool = False, prefixe: str = "") -> Graphe:
    """prefixe : « q » pour les AEFND (q0, q1, ...), « S » pour l'AEFD (S0, S1, ...)."""
    g = Graphe(sens="LR")
    for q in sorted(a.etats):
        if cacher_puits and isinstance(a, AFD) and q == a.puits:
            continue
        info = a.noms.get(q, "") if isinstance(a, AFD) else ""
        if isinstance(a, AFD) and q == a.puits:
            info = (info + "  (état puits)").strip()
        g.noeuds[str(q)] = {"label": f"{prefixe}{q}", "forme": "double" if q in a.finals else "cercle",
                            "info": info}
    for (p, q), lab in aretes_groupees(a, cacher_puits).items():
        g.aretes.append((str(p), str(q), lab))
    g.initial = str(a.initial)
    return g


def graphe_arbre(r: Regex) -> Graphe:
    g = Graphe(sens="TB")
    compteur = [0]

    def visiter(n: Regex) -> str:
        i = f"n{compteur[0]}"
        compteur[0] += 1
        g.noeuds[i] = {"label": n.etiquette(), "forme": "boite" if n.enfants() else "ellipse",
                       "info": n.texte()}
        for e in n.enfants():
            g.aretes.append((i, visiter(e), ""))
        return i

    visiter(r)
    return g


# ---------------------------------------------------------------------------
def _dot_source(g: Graphe) -> str:
    def q(s):
        return '"' + s.replace("\\", "\\\\").replace('"', '\\"') + '"'

    l = ["digraph G {", f"  rankdir={g.sens}; nodesep=0.35; ranksep=0.5;",
         '  node [fontname="Helvetica", fontsize=14];', '  edge [fontname="Helvetica", fontsize=13];']
    if g.initial is not None:
        l.append('  "__debut" [shape=point, width=0.05];')
    for i, n in g.noeuds.items():
        forme = {"cercle": "circle", "double": "doublecircle", "boite": "box",
                 "ellipse": "ellipse"}[n["forme"]]
        l.append(f"  {q(i)} [shape={forme}, label={q(n['label'])}];")
    if g.initial is not None:
        l.append(f'  "__debut" -> {q(g.initial)};')
    for p, r, lab in g.aretes:
        l.append(f"  {q(p)} -> {q(r)} [label={q(lab)}];" if lab else f"  {q(p)} -> {q(r)};")
    l.append("}")
    return "\n".join(l)


def _bezier(points: List[Point], pas: int = 8) -> List[Point]:
    """Échantillonne une B-spline Graphviz (suite de courbes de Bézier cubiques)."""
    res = [points[0]]
    for i in range(0, len(points) - 3, 3):
        p0, p1, p2, p3 = points[i:i + 4]
        for k in range(1, pas + 1):
            t = k / pas
            u = 1 - t
            res.append((u ** 3 * p0[0] + 3 * u * u * t * p1[0] + 3 * u * t * t * p2[0] + t ** 3 * p3[0],
                        u ** 3 * p0[1] + 3 * u * u * t * p1[1] + 3 * u * t * t * p2[1] + t ** 3 * p3[1]))
    return res


def disposition_graphviz(g: Graphe) -> Disposition:
    sortie = subprocess.run(["dot", "-Tplain"], input=_dot_source(g).encode("utf-8"),
                            capture_output=True, check=True, timeout=20).stdout.decode("utf-8")
    noeuds, aretes = {}, []
    largeur = hauteur = 0.0
    for ligne in sortie.splitlines():
        t = shlex.split(ligne)
        if not t:
            continue
        if t[0] == "graph":
            largeur, hauteur = float(t[2]), float(t[3])
        elif t[0] == "node":
            noeuds[t[1]] = (float(t[2]), hauteur - float(t[3]), float(t[4]), float(t[5]))
        elif t[0] == "edge":
            n = int(t[3])
            pts = [(float(t[4 + 2 * k]), hauteur - float(t[5 + 2 * k])) for k in range(n)]
            reste = t[4 + 2 * n:]
            lab, pos = "", None
            if len(reste) >= 5:  # label xl yl style color
                lab, pos = reste[0], (float(reste[1]), hauteur - float(reste[2]))
            aretes.append((t[1], t[2], _bezier(pts), lab, pos))
    return Disposition(largeur, hauteur, noeuds, aretes)


def disposition_simple(g: Graphe) -> Disposition:
    """Placement de repli : niveaux = distance (BFS) depuis la racine/l'état initial."""
    racine = g.initial or next(iter(g.noeuds))
    succ: Dict[str, List[str]] = {i: [] for i in g.noeuds}
    for p, q, _ in g.aretes:
        if p in succ and q in succ:
            succ[p].append(q)
    niveau = {racine: 0}
    file = deque([racine])
    while file:
        p = file.popleft()
        for q in succ[p]:
            if q not in niveau:
                niveau[q] = niveau[p] + 1
                file.append(q)
    for i in g.noeuds:  # nœuds inaccessibles
        niveau.setdefault(i, max(niveau.values()) + 1)
    couches: Dict[int, List[str]] = {}
    for i in g.noeuds:
        couches.setdefault(niveau[i], []).append(i)
    pas_n, pas_c = 1.4, 1.1
    noeuds = {}
    if g.initial is not None:
        noeuds["__debut"] = (0.2, 0.0, 0.05, 0.05)
    decalage = 1.0 if g.initial is not None else 0.6
    hmax = max(len(c) for c in couches.values())
    for k, c in couches.items():
        for j, i in enumerate(c):
            pos_c = (j - (len(c) - 1) / 2) * pas_c + (hmax - 1) / 2 * pas_c + 0.6
            pos_n = decalage + k * pas_n
            x, y = (pos_n, pos_c) if g.sens == "LR" else (pos_c, pos_n)
            noeuds[i] = (x, y, 0.5, 0.5)
    if g.initial is not None:
        x0, y0 = noeuds[racine][:2]
        noeuds["__debut"] = (x0 - 0.8, y0, 0.05, 0.05)

    aretes = []
    if g.initial is not None:
        aretes.append(("__debut", racine, [noeuds["__debut"][:2], noeuds[racine][:2]], "", None))
    paires = {(p, q) for p, q, _ in g.aretes}
    for p, q, lab in g.aretes:
        (x1, y1), (x2, y2) = noeuds[p][:2], noeuds[q][:2]
        if p == q:  # boucle au-dessus du nœud
            pts = ([(x1 + 0.12, y1 - 0.2)]
                   + [(x1 + 0.25 * math.cos(math.pi * k / 12), y1 - 0.45 - 0.22 * math.sin(math.pi * k / 12))
                      for k in range(0, 13)]
                   + [(x1 - 0.12, y1 - 0.2)])
            aretes.append((p, q, pts, lab, (x1, y1 - 0.8)))
            continue
        # courbure : arcs de retour, arcs dans les deux sens, ou entre nœuds d'une même couche
        courbe = (q, p) in paires or niveau[q] <= niveau[p] or abs(niveau[q] - niveau[p]) > 1
        dx, dy = x2 - x1, y2 - y1
        d = math.hypot(dx, dy) or 1
        h = -(0.35 + 0.08 * d) if courbe else 0.0  # arcs « en avant » courbés au-dessus
        if courbe and niveau[q] <= niveau[p]:
            h = -(0.3 + 0.3 * d)  # arcs de retour sous les nœuds, d'autant plus bas qu'ils sont longs
        cx, cy = (x1 + x2) / 2 - dy / d * h, (y1 + y2) / 2 + dx / d * h
        pts = [((1 - t) ** 2 * x1 + 2 * (1 - t) * t * cx + t * t * x2,
                (1 - t) ** 2 * y1 + 2 * (1 - t) * t * cy + t * t * y2) for t in [k / 20 for k in range(21)]]
        lx, ly = (x1 + x2) / 2 - dy / d * h / 2, (y1 + y2) / 2 + dx / d * h / 2  # milieu de l'arc
        aretes.append((p, q, pts, lab, (lx, ly - 0.12) if lab else None))
    xs = [v[0] for v in noeuds.values()]
    ys = [v[1] for v in noeuds.values()]
    # recadrage avec une marge
    mx, my = min(xs) - 0.6, min(ys) - 1.0
    noeuds = {i: (x - mx, y - my, l, h) for i, (x, y, l, h) in noeuds.items()}
    aretes = [(p, q, [(x - mx, y - my) for x, y in pts], lab, (pos[0] - mx, pos[1] - my) if pos else None)
              for p, q, pts, lab, pos in aretes]
    return Disposition(max(xs) - mx + 0.6, max(ys) - my + 0.6, noeuds, aretes)


def disposer(g: Graphe) -> Disposition:
    if graphviz_disponible():
        try:
            return disposition_graphviz(g)
        except (OSError, subprocess.SubprocessError, ValueError, IndexError):
            pass
    return disposition_simple(g)
