"""Expériences reproduisant les résultats du rapport (section « Résultats expérimentaux »).

    python experiences/experiences.py            # écrit les CSV (et les figures si matplotlib est installé)

Les fichiers sont écrits dans experiences/resultats/.
"""
import csv
import os
import re
import sys
import time

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(ICI, ".."))

from regauto import analyser, construire, determiniser, thompson  # noqa: E402
from regauto.minimisation import _preparer, partition_hopcroft, partition_moore  # noqa: E402

SORTIE = os.path.join(ICI, "resultats")
os.makedirs(SORTIE, exist_ok=True)


def chrono(f, *args, repetitions=3):
    """Meilleur temps sur quelques répétitions (en secondes)."""
    meilleur = float("inf")
    res = None
    for _ in range(repetitions):
        t = time.perf_counter()
        res = f(*args)
        meilleur = min(meilleur, time.perf_counter() - t)
    return meilleur, res


def ecrire_csv(nom, entete, lignes):
    with open(os.path.join(SORTIE, nom), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(entete)
        w.writerows(lignes)
    print(f"\n== {nom}")
    for l in [entete] + lignes:
        print("  " + " | ".join(str(x) for x in l))


# ---------------------------------------------------------------------------
def exp1_exemples():
    exemples = ["a", "a|b", "ab", "a*", "(a|b)*abb", "a(b|c)*d?", "(ab|ba)*", "a*b*",
                "(0|1(01*0)*1)*", "((a|b)(a|b))*", "(a|b)*a(a|b)(a|b)", "(a|ε)b+c?", "∅"]
    lignes = []
    for e in exemples:
        r = construire(e)
        m = r.afd_min
        lignes.append([e, r.ast.taille(), len(r.afn.etats), r.afn.nb_transitions(),
                       len(r.afd.etats), len(m.etats), int(m.puits is not None),
                       f"{sum(r.durees.values()) * 1000:.2f}"])
    ecrire_csv("exp1_exemples.csv", ["expression", "taille", "AFN_etats", "AFN_transitions",
                                     "AFD_etats", "min_etats", "dont_puits", "temps_ms"], lignes)
    return lignes


def exp2_explosion(nmax=14):
    lignes = []
    for n in range(1, nmax + 1):
        e = "(a|b)*a" + "(a|b)" * (n - 1)
        ast = analyser(e)
        afn = thompson(ast)
        t_det, afd = chrono(determiniser, afn, repetitions=1)
        a = _preparer(afd)
        t_min, p = chrono(partition_hopcroft, a, repetitions=1)
        lignes.append([n, ast.taille(), len(afn.etats), len(afd.etats), len(p),
                       f"{t_det * 1000:.2f}", f"{t_min * 1000:.2f}"])
    ecrire_csv("exp2_explosion.csv", ["n", "taille", "AFN_etats", "AFD_etats", "min_etats",
                                      "t_determinisation_ms", "t_minimisation_ms"], lignes)
    return lignes


def exp3_moore_hopcroft():
    """Deux familles : L_n (AFD déjà minimal, 2^n états) et
    M_n = (a^n)* sur {a}, un cycle de n états où Moore fait n itérations."""
    lignes = []
    for famille, gen, valeurs in (
            ("L_n", lambda n: "(a|b)*a" + "(a|b)" * (n - 1), range(4, 14)),
            ("cycle", lambda n: "(" + "a" * n + ")*", [8, 16, 32, 64, 128, 256, 512])):
        for n in valeurs:
            afd = determiniser(thompson(analyser(gen(n))))
            a = _preparer(afd)
            journal = []
            t_moore, p1 = chrono(partition_moore, a, journal, repetitions=1)
            t_hop, p2 = chrono(partition_hopcroft, a, repetitions=1)
            assert sorted(map(sorted, p1)) == sorted(map(sorted, p2))
            lignes.append([famille, n, len(a.etats), len(p1), len(journal) - 1,
                           f"{t_moore * 1000:.2f}", f"{t_hop * 1000:.2f}"])
    ecrire_csv("exp3_moore_hopcroft.csv", ["famille", "n", "etats_AFD", "etats_min",
                                           "iterations_Moore", "t_moore_ms", "t_hopcroft_ms"], lignes)
    return lignes


def exp4_retour_arriere(nmax=28, limite=3.0):
    """Expression pathologique (a?)^n a^n sur le mot a^n : le moteur à retour
    arrière de Python explore jusqu'à 2^n chemins ; l'AFD lit n symboles."""
    lignes = []
    re_trop_lent = False
    for n in range(2, nmax + 1, 2):
        e = "a?" * n + "a" * n
        mot = "a" * n
        res = construire(e)
        t_aut, ok = chrono(res.afd_min.accepte, mot)
        assert ok
        t_afn, ok2 = chrono(res.afn.accepte, mot)
        assert ok2
        if not re_trop_lent:
            motif = re.compile("(?:a?)" * n + "a" * n)
            t_re, m = chrono(motif.fullmatch, mot, repetitions=1)
            assert m
            re_trop_lent = t_re > limite
            t_re_txt = f"{t_re * 1000:.3f}"
        else:
            t_re_txt = ""
        lignes.append([n, len(res.afn.etats), len(res.afd_min.etats), t_re_txt,
                       f"{t_afn * 1000:.3f}", f"{t_aut * 1000:.4f}"])
    ecrire_csv("exp4_retour_arriere.csv", ["n", "AFN_etats", "min_etats", "t_re_python_ms",
                                           "t_simulation_AFN_ms", "t_AFD_ms"], lignes)
    return lignes


def exp5_longueur_mot():
    """Coût du test d'appartenance en fonction de |w| : simulation de l'AFN
    (O(|w|·m)) contre lecture dans l'AFD minimal (O(|w|))."""
    res = construire("(a|b)*a(a|b)(a|b)(a|b)(a|b)")
    lignes = []
    for L in [1000, 2000, 5000, 10000, 20000, 50000]:
        mot = ("ab" * L)[:L]
        t_afn, _ = chrono(res.afn.accepte, mot, repetitions=1)
        t_afd, _ = chrono(res.afd_min.accepte, mot)
        lignes.append([L, f"{t_afn * 1000:.1f}", f"{t_afd * 1000:.2f}"])
    ecrire_csv("exp5_longueur_mot.csv", ["longueur", "t_AFN_ms", "t_AFD_min_ms"], lignes)
    return lignes


# ---------------------------------------------------------------------------
def figures(l2, l3, l4, l5):
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        print("matplotlib absent : figures non produites")
        return
    plt.rcParams.update({"font.size": 11, "figure.figsize": (6, 3.6), "axes.grid": True,
                         "grid.alpha": 0.3, "axes.spines.top": False, "axes.spines.right": False})
    bleu, orange, vert = "#2a6fbb", "#e07b39", "#3a9a5b"

    n = [int(l[0]) for l in l2]
    fig, ax = plt.subplots()
    ax.semilogy(n, [l[2] for l in l2], "o-", color=bleu, label="AFN de Thompson")
    ax.semilogy(n, [l[3] for l in l2], "s-", color=orange, label="AFD (sous-ensembles)")
    ax.semilogy(n, [l[4] for l in l2], "^--", color=vert, label="AFD minimal")
    ax.semilogy(n, [2 ** k for k in n], ":", color="grey", label="$2^n$")
    ax.set_xlabel("n"), ax.set_ylabel("nombre d'états (échelle log)")
    ax.set_title(r"$L_n = (a|b)^*a(a|b)^{n-1}$")
    ax.legend()
    fig.tight_layout()
    fig.savefig(os.path.join(SORTIE, "fig_explosion.pdf"))

    fig, axes = plt.subplots(1, 2, figsize=(9, 3.4))
    for ax, fam in zip(axes, ("L_n", "cycle")):
        ls = [l for l in l3 if l[0] == fam]
        x = [l[2] for l in ls]
        ax.loglog(x, [float(l[5]) for l in ls], "o-", color=orange, label="Moore")
        ax.loglog(x, [float(l[6]) for l in ls], "s-", color=bleu, label="Hopcroft")
        ax.set_xlabel("états de l'AFD complet"), ax.set_ylabel("temps (ms)")
        ax.set_title("$L_n$ (déjà minimal)" if fam == "L_n" else "$(a^n)^*$ (cycle)")
        ax.legend()
    fig.tight_layout()
    fig.savefig(os.path.join(SORTIE, "fig_moore_hopcroft.pdf"))

    fig, ax = plt.subplots()
    pts = [(int(l[0]), float(l[3])) for l in l4 if l[3]]
    ax.semilogy([p[0] for p in pts], [p[1] for p in pts], "o-", color=orange,
                label="module re (retour arrière)")
    ax.semilogy([int(l[0]) for l in l4], [float(l[4]) for l in l4], "^-", color=vert,
                label="simulation de l'AFN")
    ax.semilogy([int(l[0]) for l in l4], [float(l[5]) for l in l4], "s-", color=bleu,
                label="AFD minimal")
    ax.set_xlabel("n"), ax.set_ylabel("temps (ms, échelle log)")
    ax.set_title(r"$(a?)^n a^n$ appliquée au mot $a^n$")
    ax.legend()
    fig.tight_layout()
    fig.savefig(os.path.join(SORTIE, "fig_retour_arriere.pdf"))

    fig, ax = plt.subplots()
    ax.plot([l[0] for l in l5], [float(l[1]) for l in l5], "o-", color=orange, label="simulation AFN")
    ax.plot([l[0] for l in l5], [float(l[2]) for l in l5], "s-", color=bleu, label="AFD minimal")
    ax.set_xlabel("|w|"), ax.set_ylabel("temps (ms)")
    ax.set_title(r"Test d'appartenance, $(a|b)^*a(a|b)^4$")
    ax.legend()
    fig.tight_layout()
    fig.savefig(os.path.join(SORTIE, "fig_longueur_mot.pdf"))
    print("figures écrites dans", SORTIE)


if __name__ == "__main__":
    exp1_exemples()
    l2 = exp2_explosion()
    l3 = exp3_moore_hopcroft()
    l4 = exp4_retour_arriere()
    l5 = exp5_longueur_mot()
    figures(l2, l3, l4, l5)
