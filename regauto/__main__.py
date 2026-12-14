"""Interface en ligne de commande.

Exemples :
    python -m regauto "(a+b)*ab"
    python -m regauto "(a+b)*ab" -m ab aab aba "" --tables
    python -m regauto "(a+b)*ab" --images sortie/ --format png
    python -m regauto --gui
"""
from __future__ import annotations

import argparse
import os
import sys

from .expressions import ErreurSyntaxe
from .export import arbre_vers_dot, graphviz_disponible, rendre, vers_dot
from .pipeline import construire


def afficher_tables(res) -> None:
    from .determinisation import explication
    from .langage import langage_reconnu
    from .minimisation import explication_moore

    print("\n=== Thompson (AEFND-ε) ===")
    print("\n".join("  " + e for e in res.journal_thompson))
    print("\n=== Élimination des transitions ε ===")
    print("\n".join(res.journal_eps))
    print("\n=== Déterminisation (méthode des sous-ensembles) ===")
    print("\n".join(explication(res.afd, res.table, res.afn_sans_eps)))
    print("\n=== Minimisation ===")
    if res.methode == "moore":
        print("\n".join(explication_moore(res.afd_complet, res.journal_min, res.afd_min)))
    else:
        print("\n".join("  " + j for j in res.journal_min))
    print("\n=== Langage reconnu (méthode des équations) ===")
    print("\n".join(langage_reconnu(res.afd_min)[1]))


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="regauto", description="Expression régulière → automate fini minimal")
    p.add_argument("expression", nargs="?", help="expression régulière (notation du cours), ex. \"(a+b)*ab\"")
    p.add_argument("-m", "--mots", nargs="*", default=[], help="mots à tester ('' pour le mot vide)")
    p.add_argument("--methode", choices=["moore", "hopcroft"], default="moore")
    p.add_argument("--tables", action="store_true", help="affiche toutes les étapes rédigées comme dans le cours")
    p.add_argument("--images", metavar="DOSSIER", help="exporte les automates (DOT et images)")
    p.add_argument("--format", default="png", help="format des images (png, pdf, svg)")
    p.add_argument("--gui", action="store_true", help="lance l'interface graphique")
    args = p.parse_args(argv)

    if args.gui or args.expression is None:
        from .gui import lancer
        lancer(args.expression or "")
        return 0

    try:
        res = construire(args.expression, args.methode)
    except ErreurSyntaxe as e:
        print("Erreur de syntaxe :", e.message, file=sys.stderr)
        print(e.illustration(), file=sys.stderr)
        return 2

    print(f"Expression : {res.ast.texte()}")
    for k, v in res.statistiques().items():
        print(f"  {k:<28} {v}")
    if args.tables:
        afficher_tables(res)
    if args.mots:
        print("\nTests d'appartenance :")
        for w in args.mots:
            r = res.tester(w)
            verdict = "accepté" if r["AFD minimal"] else "rejeté"
            accord = "" if len(set(r.values())) == 1 else "  /!\\ désaccord entre automates"
            print(f"  {w if w else 'ε':<20} {verdict}{accord}")
    if args.images:
        os.makedirs(args.images, exist_ok=True)
        fichiers = {
            "arbre": arbre_vers_dot(res.ast),
            "aefnd_epsilon_thompson": vers_dot(res.afn, "AEFND-ε (Thompson)", prefixe="q"),
            "aefnd_sans_epsilon": vers_dot(res.afn_sans_eps, "AEFND sans transitions vides", prefixe="q"),
            "aefd": vers_dot(res.afd_complet, "AEFD (sous-ensembles)", afficher_noms=True, prefixe="S"),
            "aefd_minimal": vers_dot(res.afd_min, "AEFD minimal", afficher_noms=True, cacher_puits=True),
        }
        for nom, dot in fichiers.items():
            chemin = os.path.join(args.images, nom)
            with open(chemin + ".dot", "w", encoding="utf-8") as f:
                f.write(dot)
            if graphviz_disponible():
                rendre(dot, f"{chemin}.{args.format}")
        print(f"\nFichiers écrits dans {args.images}"
              + ("" if graphviz_disponible() else " (DOT seulement : Graphviz absent)"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
