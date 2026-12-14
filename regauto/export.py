"""Export des automates et de l'arbre syntaxique au format DOT (Graphviz)."""
from __future__ import annotations

import shutil
import subprocess
from typing import Dict, Iterable, Optional, Tuple, Union as U

from .automates import AFD, AFN
from .expressions import Regex


def _echapper(s: str) -> str:
    return s.replace("\\", "\\\\").replace('"', '\\"')


def aretes_groupees(automate: U[AFN, AFD], cacher_puits: bool = False) -> Dict[Tuple[int, int], str]:
    """Regroupe les transitions p→q de même extrémités : étiquette « a,b »."""
    groupes: Dict[Tuple[int, int], list] = {}
    for p, a, q in automate.transitions():
        if cacher_puits and isinstance(automate, AFD) and automate.puits in (p, q):
            continue
        groupes.setdefault((p, q), []).append("ε" if a is None else a)
    return {k: ",".join(v) for k, v in groupes.items()}


def vers_dot(automate: U[AFN, AFD], titre: str = "", surligner: Iterable[int] = (),
             afficher_noms: bool = False, cacher_puits: bool = False, prefixe: str = "") -> str:
    surligner = set(surligner)
    etats = sorted(automate.etats)
    if cacher_puits and isinstance(automate, AFD) and automate.puits is not None:
        etats = [q for q in etats if q != automate.puits]
    lignes = ["digraph automate {", '  rankdir=LR; fontname="Helvetica";', '  node [shape=circle, fontname="Helvetica"];',
              '  edge [fontname="Helvetica"];']
    if titre:
        lignes.append(f'  label="{_echapper(titre)}"; labelloc=t;')
    lignes.append('  debut [shape=point, width=0.01, label=""];')
    for q in etats:
        attrs = []
        if q in automate.finals:
            attrs.append("shape=doublecircle")
        etiquette = f"{prefixe}{q}"
        if afficher_noms and isinstance(automate, AFD) and q in automate.noms:
            etiquette = f"{prefixe}{q}\\n{_echapper(automate.noms[q])}"
        attrs.append(f'label="{etiquette}"')
        if q in surligner:
            attrs.append('style=filled, fillcolor="#ffd966"')
        lignes.append(f"  q{q} [{', '.join(attrs)}];")
    lignes.append(f"  debut -> q{automate.initial};")
    for (p, q), lab in aretes_groupees(automate, cacher_puits).items():
        lignes.append(f'  q{p} -> q{q} [label="{_echapper(lab)}"];')
    lignes.append("}")
    return "\n".join(lignes)


def arbre_vers_dot(r: Regex) -> str:
    lignes = ["digraph ast {", '  node [shape=box, style=rounded, fontname="Helvetica"];']
    compteur = [0]

    def visiter(n: Regex) -> int:
        i = compteur[0]
        compteur[0] += 1
        forme = "" if n.enfants() else ', shape=ellipse'
        lignes.append(f'  n{i} [label="{_echapper(n.etiquette())}"{forme}];')
        for e in n.enfants():
            j = visiter(e)
            lignes.append(f"  n{i} -> n{j};")
        return i

    visiter(r)
    lignes.append("}")
    return "\n".join(lignes)


def graphviz_disponible() -> bool:
    return shutil.which("dot") is not None


def rendre(dot: str, chemin: str, fmt: Optional[str] = None) -> None:
    """Produit une image (png, pdf, svg...) avec Graphviz."""
    fmt = fmt or chemin.rsplit(".", 1)[-1]
    if not graphviz_disponible():
        raise RuntimeError("Graphviz (commande 'dot') n'est pas installé")
    subprocess.run(["dot", f"-T{fmt}", "-o", chemin], input=dot.encode("utf-8"), check=True)
