"""Pont entre la page web (Pyodide) et le paquetage regauto.

Reprend les textes de l'interface Tkinter (regauto/gui.py) ; les dessins sont
produits en DOT et rendus dans le navigateur par Graphviz (Viz.js).
Chaque fonction publique renvoie une chaîne JSON.
"""
import json

from regauto.automates import equivalents
from regauto.determinisation import explication as explication_determinisation
from regauto.disposition import graphe_arbre, graphe_automate
from regauto.epsilon import nom_etats
from regauto.expressions import ErreurSyntaxe
from regauto.langage import langage_reconnu
from regauto.minimisation import explication_moore
from regauto.pipeline import construire

_res = None


def _q(s):
    return '"' + str(s).replace("\\", "\\\\").replace('"', '\\"') + '"'


def _dot(g, vue):
    """Source DOT d'un Graphe ; chaque nœud reçoit l'id SVG « vue-id »."""
    l = ["digraph G {", f"  rankdir={g.sens}; nodesep=0.35; ranksep=0.5; bgcolor=transparent;",
         '  node [fontname="Helvetica", fontsize=14];', '  edge [fontname="Helvetica", fontsize=13];']
    if g.initial is not None:
        l.append('  "__debut" [shape=none, label="", width=0, height=0];')
    for i, n in g.noeuds.items():
        forme = {"cercle": "circle", "double": "doublecircle", "boite": "box",
                 "ellipse": "ellipse"}[n["forme"]]
        attrs = f"shape={forme}, label={_q(n['label'])}, id={_q(vue + '-' + i)}"
        if n.get("info"):
            attrs += f", tooltip={_q(n['info'])}"
        if forme == "box":
            attrs += ", style=rounded"
        l.append(f"  {_q(i)} [{attrs}];")
    if g.initial is not None:
        l.append(f'  "__debut" -> {_q(g.initial)};')
    for p, r, lab in g.aretes:
        l.append(f"  {_q(p)} -> {_q(r)} [label={_q(lab)}];" if lab else f"  {_q(p)} -> {_q(r)};")
    l.append("}")
    return "\n".join(l)


def _erreur(e):
    return {"ok": False, "message": e.message, "position": e.position, "illustration": e.illustration()}


def _quintuplet(etats, alphabet, initial, finals, prefixe):
    def ens(xs):
        return "{" + ", ".join(f"{prefixe}{q}" for q in sorted(xs)) + "}"
    return [f"  A = {{{', '.join(sorted(alphabet))}}}", f"  Q = {ens(etats)}",
            f"  I = {ens([initial])}", f"  F = {ens(finals)}"]


def _textes(r):
    sym = sorted(r.afn.alphabet)
    t = {}
    stats = "\n".join(f"{k} :\n    {v}" for k, v in r.statistiques().items())
    t["arbre"] = (f"Expression analysée (notation du cours) :\n    {r.ast.texte()}\n\n{stats}\n\n"
                  "Priorités : * ⁺ ?  >  concaténation  >  + (union)\n\n"
                  "Survolez un nœud pour voir sa sous-expression.")

    L = ["Algorithme de Thompson → AEFND avec transitions vides (AFN-ε)", "",
         "Règles (TD2) :",
         "  1. symbole a   : i --a--> f",
         "  2. union R+S   : i --ε--> iR, i --ε--> iS, fR --ε--> f, fS --ε--> f",
         "  3. concat. RS  : fR --ε--> iS",
         "  4. étoile R*   : i --ε--> iR, i --ε--> f, fR --ε--> iR, fR --ε--> f",
         "", "Construction (sous-expressions, de l'intérieur vers l'extérieur) :"]
    L += [f"  {e}" for e in r.journal_thompson]
    L += ["", f"Automate (Q, A, E, I, F) — {len(r.afn.etats)} états :"]
    L += _quintuplet(r.afn.etats, r.afn.alphabet, r.afn.initial, r.afn.finals, "q")
    L += ["  E :"] + [f"    q{p:<3} --{'ε' if a is None else a}--> q{q}" for p, a, q in r.afn.transitions()]
    t["afn"] = "\n".join(L)

    s = r.afn_sans_eps
    L = ["Élimination des transitions ε (AFN-ε → AFN sans transitions vides)", "",
         "Pour chaque état q : E(q) = ε-fermeture de q",
         "  δ'(q, a) = ∪ δ(p, a) pour p ∈ E(q)",
         "  q est final si E(q) contient un état final", ""]
    L += r.journal_eps
    L += ["", "Table de transition de l'AEFND obtenu :", "",
          "  État " + "".join(f"{a:<18}" for a in sym)]
    L.append("  " + "─" * (5 + 18 * len(sym)))
    for q in sorted(s.etats):
        fl = ("→" if q == s.initial else " ") + ("*" if q in s.finals else " ")
        L.append(f"{fl}{'q%d' % q:<5}" + "".join(
            f"{(nom_etats(s.succ(q, a)) if s.succ(q, a) else '–'):<18}" for a in sym))
    L += ["", f"Automate (Q, A, E, I, F) — {len(s.etats)} états :"]
    L += _quintuplet(s.etats, s.alphabet, s.initial, s.finals, "q")
    t["sans_eps"] = "\n".join(L)

    t["afd"] = "\n".join(explication_determinisation(r.afd, r.table, s))

    m = r.afd_min
    if r.methode == "moore":
        L = ["Minimisation par la méthode de Moore", ""]
        L += explication_moore(r.afd_complet, r.journal_min, m)
    else:
        L = ["Minimisation par l'algorithme de Hopcroft (complément au cours)", "",
             "Coupures (séparateur, symbole) :"]
        L += [f"  {j}" for j in r.journal_min] or ["  (aucune)"]
        L += ["", "Classes :"] + [f"  {q} = {m.noms[q]}" + (" (puits)" if q == m.puits else "")
                                  for q in sorted(m.etats)]
    mots = m.mots_acceptes(5, 40)
    L += ["", "Mots acceptés de longueur ≤ 5 :",
          "  " + (", ".join(w or "ε" for w in mots) if mots else "(aucun)")]
    t["min"] = "\n".join(L)

    expr, etapes = langage_reconnu(m)
    t["langage"] = "\n".join(etapes)
    return t, (expr.texte() if expr is not None else "∅")


def build(source, methode="moore"):
    global _res
    try:
        r = construire(source, methode)
    except ErreurSyntaxe as e:
        return json.dumps(_erreur(e))
    except RecursionError:
        return json.dumps({"ok": False, "message": "expression trop profonde", "position": 0,
                           "illustration": source})
    _res = r
    textes, langage = _textes(r)
    try:
        verifie, _ = equivalents(construire(langage).afd_min, r.afd_min)
    except ErreurSyntaxe:
        verifie = False
    stats = r.statistiques()
    return json.dumps({
        "ok": True,
        "texte": r.ast.texte(),
        "alphabet": sorted(r.afn.alphabet),
        "dots": {
            "arbre": _dot(graphe_arbre(r.ast), "arbre"),
            "afn": _dot(graphe_automate(r.afn, prefixe="q"), "afn"),
            "sans_eps": _dot(graphe_automate(r.afn_sans_eps, prefixe="q"), "sans_eps"),
            "afd": _dot(graphe_automate(r.afd, prefixe="S"), "afd"),
            "afd_puits": _dot(graphe_automate(r.afd_complet, prefixe="S"), "afd"),
            "min": _dot(graphe_automate(r.afd_min, cacher_puits=True), "min"),
            "min_puits": _dot(graphe_automate(r.afd_min), "min"),
        },
        "textes": textes,
        "langage": langage,
        "verifie": verifie,
        "stats": stats,
        "ms": sum(r.durees.values()) * 1000,
    }, ensure_ascii=False)


def step(mot, i, puits=False):
    """États actifs après lecture des i premiers symboles de mot."""
    r = _res
    if r is None:
        return json.dumps({})
    i = max(0, min(len(mot), int(i)))
    prefixe = mot[:i]
    ens_afn = r.afn.trace(prefixe)[-1]
    ens_se = r.afn_sans_eps.trace(prefixe)[-1]
    q_afd = r.afd.trace(prefixe)[-1]
    q_min = r.afd_min.trace(prefixe)[-1]
    puits_afd = r.afd_complet.puits
    if q_afd is None:
        actif_afd = [] if not puits or puits_afd is None else [str(puits_afd)]
    else:
        actif_afd = [str(q_afd)]
    actif_min = [] if q_min is None or (not puits and q_min == r.afd_min.puits) else [str(q_min)]
    fini = i == len(mot)
    res = {
        "i": i,
        "fini": fini,
        "actifs": {"afn": [str(q) for q in ens_afn], "sans_eps": [str(q) for q in ens_se],
                   "afd": actif_afd, "min": actif_min},
        "detail": [["lu", prefixe or "ε"], ["AEFND-ε", nom_etats(ens_afn)], ["AEFND", nom_etats(ens_se)],
                   ["AEFD", f"S{puits_afd} = ∅ (puits)" if q_afd is None else f"S{q_afd}"],
                   ["minimal", str(q_min) + (" (puits)" if q_min == r.afd_min.puits else "")]],
    }
    if fini:
        verdicts = r.tester(mot)
        res["accepte"] = verdicts["AFD minimal"]
        res["desaccord"] = len(set(verdicts.values())) != 1
        res["inconnus"] = sorted(set(mot) - r.afn.alphabet)
    return json.dumps(res, ensure_ascii=False)


def compare(e1, e2):
    try:
        r1 = construire(e1)
        r2 = construire(e2)
    except ErreurSyntaxe as e:
        return json.dumps(_erreur(e), ensure_ascii=False)
    ok, contre = equivalents(r1.afd_min, r2.afd_min)
    out = {"ok": True, "equivalentes": ok, "etats": len(r1.afd_min.etats)}
    if not ok:
        out["contre"] = contre
        out["dans"] = 1 if r1.afd_min.accepte(contre) else 2
    return json.dumps(out, ensure_ascii=False)
