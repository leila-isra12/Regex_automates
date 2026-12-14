"""Langage reconnu par un automate : méthode des équations (cours, « Langage
reconnu par un automate »).

À chaque état i on associe le langage Li des mots qui mènent de i à un état
final :
    Li = Σ_a a·Lδ(i,a)   (+ ε si i est final)
On résout le système par substitutions successives, en utilisant la propriété
du cours (lemme d'Arden) :
    Li = A·Li + B   ⟹   Li = A*·B
Le langage reconnu est L0 (état initial).
"""
from __future__ import annotations

from typing import Dict, List, Optional, Tuple

from .automates import AFD
from .expressions import Concat, Epsilon, Etoile, Regex, Symbole, Union, Vide

Coefs = Dict[int, Regex]


def _vide(r: Optional[Regex]) -> bool:
    return r is None or isinstance(r, Vide)


def _absorbe_epsilon(r: Regex) -> Optional[Regex]:
    """Propriétés du cours : ε + E* = E*  et  ε + EE* = ε + E*E = E*."""
    if isinstance(r, Etoile):
        return r
    if isinstance(r, Concat):
        if isinstance(r.d, Etoile) and r.d.e == r.g:
            return r.d
        if isinstance(r.g, Etoile) and r.g.e == r.d:
            return r.g
    return None


def union(a: Optional[Regex], b: Optional[Regex]) -> Optional[Regex]:
    if _vide(a):
        return b
    if _vide(b):
        return a
    if a == b:
        return a
    for x, y in ((a, b), (b, a)):
        if isinstance(x, Epsilon) and _absorbe_epsilon(y) is not None:
            return _absorbe_epsilon(y)
    return Union(a, b)


def _termes(r: Regex) -> List[str]:
    if isinstance(r, Union):
        return _termes(r.g) + _termes(r.d)
    return [r.texte()]


def concat(a: Optional[Regex], b: Optional[Regex]) -> Optional[Regex]:
    if _vide(a) or _vide(b):
        return None
    if isinstance(a, Epsilon):
        return b
    if isinstance(b, Epsilon):
        return a
    if isinstance(b, Concat):  # associativité : a(xy) = (ax)y, s'affiche sans parenthèses
        return Concat(concat(a, b.g), b.d)
    return Concat(a, b)


def etoile(a: Optional[Regex]) -> Regex:
    if _vide(a) or isinstance(a, Epsilon):
        return Epsilon()
    if isinstance(a, Etoile):
        return a
    return Etoile(a)


def _coef_texte(c: Regex) -> str:
    if isinstance(c, Epsilon):
        return ""
    t = c.texte()
    return f"({t})" if isinstance(c, Union) else t


def texte_equation(i: int, coefs: Coefs, const: Optional[Regex]) -> str:
    termes = [f"{_coef_texte(c)}L{j}" for j, c in sorted(coefs.items())]
    if not _vide(const):
        termes += _termes(const)
    return f"L{i} = " + (" + ".join(termes) if termes else "∅")


def langage_reconnu(m: AFD) -> Tuple[Optional[Regex], List[str]]:
    """Renvoie (expression du langage, étapes rédigées). None = langage vide."""
    utiles = m.accessibles() & m.coaccessibles()
    L: List[str] = []
    if m.initial not in utiles:
        return None, ["Aucun état final n'est accessible : le langage reconnu est ∅."]

    etats = sorted(utiles)
    eqs: Dict[int, Coefs] = {}
    cst: Dict[int, Optional[Regex]] = {}
    for i in etats:
        coefs: Coefs = {}
        for a in m.symboles():
            j = m.delta.get((i, a))
            if j in utiles:
                coefs[j] = union(coefs.get(j), Symbole(a))
        eqs[i] = coefs
        cst[i] = Epsilon() if i in m.finals else None

    L += ["On associe à chaque état i le langage Li des mots qui mènent",
          "de i à un état final (on ne garde pas l'état puits) :",
          "  Li = Σ a·Lj pour chaque transition i --a--> j,  + ε si i est final.", "",
          "Système d'équations :"]
    L += ["  " + texte_equation(i, eqs[i], cst[i]) for i in etats]

    ordre = [i for i in reversed(etats) if i != m.initial] + [m.initial]
    restants = list(etats)
    for i in ordre:
        L.append("")
        coefs, const = eqs[i], cst[i]
        if i in coefs:  # lemme d'Arden
            A = coefs.pop(i)
            avant = texte_equation(i, {**coefs, i: A}, const)
            As = etoile(A)
            eqs[i] = {j: concat(As, c) for j, c in coefs.items()}
            cst[i] = concat(As, const)
            L.append(f"Arden sur L{i} :  {avant}")
            L.append(f"  Li = A·Li + B  ⟹  Li = A*·B   avec A = {A.texte()}")
            L.append("  ⟹ " + texte_equation(i, eqs[i], cst[i]))
        else:
            L.append(texte_equation(i, eqs[i], cst[i]))
        restants.remove(i)
        if not restants:
            break
        # substitution de Li dans les équations restantes
        modifiees = []
        for k in restants:
            if i in eqs[k]:
                c = eqs[k].pop(i)
                for j, d in eqs[i].items():
                    eqs[k][j] = union(eqs[k].get(j), concat(c, d))
                cst[k] = union(cst[k], concat(c, cst[i]))
                modifiees.append(k)
        if modifiees:
            L.append(f"On remplace L{i} :")
            L += ["  " + texte_equation(k, eqs[k], cst[k]) for k in modifiees]

    r = cst[m.initial]
    L += ["", f"Le langage reconnu est L = L{m.initial} = {r.texte() if r is not None else '∅'}"]
    return r, L
