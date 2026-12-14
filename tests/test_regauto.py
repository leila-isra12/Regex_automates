"""Jeux de tests du projet (exécution : python -m pytest tests/  ou  python -m unittest discover tests).

Trois familles de tests :
  1. tests unitaires de chaque étape (analyse, Thompson, déterminisation, minimisation) ;
  2. exemples classiques dont on connaît le nombre d'états de l'AFD minimal ;
  3. tests différentiels aléatoires : pour des centaines d'expressions générées au
     hasard, les automates doivent donner la même réponse que deux oracles
     indépendants (sémantique directe sur l'arbre et module `re` de Python)
     sur tous les mots de longueur ≤ 6.
"""
import itertools
import os
import random
import re
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from regauto import ErreurSyntaxe, analyser, construire, equivalents  # noqa: E402
from regauto.automates import EPS  # noqa: E402
from regauto.expressions import (Concat, Epsilon, Etoile, Option, Plus,  # noqa: E402
                                 Symbole, Union, Vide, reconnait_directement,
                                 vers_regex_python)
from regauto.minimisation import _preparer, partition_hopcroft, partition_moore  # noqa: E402
from regauto.thompson import thompson  # noqa: E402


def mots(alphabet, n):
    for k in range(n + 1):
        for t in itertools.product(sorted(alphabet), repeat=k):
            yield "".join(t)


# ---------------------------------------------------------------------------
class TestAnalyseSyntaxique(unittest.TestCase):
    def test_priorites(self):
        # l'étoile lie plus fort que la concaténation, qui lie plus fort que l'union
        self.assertEqual(analyser("ab*|c"),
                         Union(Concat(Symbole("a"), Etoile(Symbole("b"))), Symbole("c")))

    def test_concatenation_explicite(self):
        self.assertEqual(analyser("a.b"), analyser("ab"))

    def test_parentheses_et_postfixes(self):
        self.assertEqual(analyser("(ab)⁺?"), Option(Plus(Concat(Symbole("a"), Symbole("b")))))

    def test_notation_du_cours(self):
        # dans le cours, + note l'alternative (union) : (a+b)*ab
        self.assertEqual(analyser("a+b"), analyser("a|b"))
        self.assertEqual(analyser("(a+b)*ab"), analyser("(a|b)*ab"))
        self.assertEqual(analyser("ab*+c"),
                         Union(Concat(Symbole("a"), Etoile(Symbole("b"))), Symbole("c")))
        self.assertEqual(analyser("0⁺1"), Concat(Plus(Symbole("0")), Symbole("1")))
        self.assertEqual(analyser("a|b").texte(), "a+b")

    def test_epsilon_vide(self):
        self.assertEqual(analyser("ε"), Epsilon())
        self.assertEqual(analyser(""), Epsilon())
        self.assertEqual(analyser("a|"), Union(Symbole("a"), Epsilon()))
        self.assertEqual(analyser("∅"), Vide())

    def test_echappement(self):
        self.assertEqual(analyser(r"\*\|"), Concat(Symbole("*"), Symbole("|")))

    def test_espaces_ignores(self):
        self.assertEqual(analyser(" ( a | b ) * "), analyser("(a|b)*"))

    def test_affichage_reanalysable(self):
        for s in ["(a|b)*abb", "a(b|c)*d?", "((ab)*|c⁺)?", "a|b|c", r"\(a\)", "ε|a", "∅*",
                  "(a+b)*ab", r"a\+b", "ε+01(01)*"]:
            r = analyser(s)
            self.assertEqual(analyser(r.texte()), r, s)

    def test_erreurs(self):
        cas = {"(a|b": 0, "a)": 1, "*a": 0, "a|*": 2, "a.": 2, "\\": 0, ".a": 0,
               "a+": 1, "+a": 0, "(a+)": 2, "a+*": 2}
        for s, pos in cas.items():
            with self.assertRaises(ErreurSyntaxe, msg=s) as ctx:
                analyser(s)
            self.assertEqual(ctx.exception.position, pos, s)


# ---------------------------------------------------------------------------
class TestThompson(unittest.TestCase):
    def verifier_proprietes(self, source):
        r = analyser(source)
        afn = thompson(r)
        # au plus 2|r| états (exactement 2 par nœud hors concaténation)
        self.assertLessEqual(len(afn.etats), 2 * r.taille())
        self.assertEqual(len(afn.finals), 1)
        f = next(iter(afn.finals))
        # aucune transition sortante de l'état final, aucune entrante sur l'initial
        self.assertFalse(any(p == f for p, _, _ in afn.transitions()))
        self.assertFalse(any(q == afn.initial for _, _, q in afn.transitions()))
        # au plus deux transitions sortantes ; une transition sur un symbole est seule
        for q in afn.etats:
            sortantes = [(a, s) for p, a, s in afn.transitions() if p == q]
            self.assertLessEqual(len(sortantes), 2)
            if any(a is not EPS for a, _ in sortantes):
                self.assertEqual(len(sortantes), 1)

    def test_proprietes_structurelles(self):
        for s in ["a", "ε", "∅", "ab", "a|b", "a*", "a⁺", "a?", "(a|b)*abb", "((a|ε)b*)⁺c?|∅"]:
            self.verifier_proprietes(s)

    def test_cas_de_base(self):
        afn = thompson(analyser("a"))
        self.assertEqual(len(afn.etats), 2)
        self.assertTrue(afn.accepte("a"))
        self.assertFalse(afn.accepte(""))
        self.assertFalse(afn.accepte("aa"))

    def test_etoile_accepte_vide(self):
        self.assertTrue(thompson(analyser("(ab)*")).accepte(""))
        self.assertFalse(thompson(analyser("(ab)⁺")).accepte(""))

    def test_exemple_du_td2(self):
        # TD2 : R = (a+b)*ab, mots acceptés ab, aab, bab, bbab ; refusés a, b, aba, abb
        res = construire("(a+b)*ab")
        for w in ["ab", "aab", "bab", "bbab"]:
            self.assertTrue(all(res.tester(w).values()), w)
        for w in ["a", "b", "aba", "abb"]:
            self.assertFalse(any(res.tester(w).values()), w)


class TestEliminationEpsilon(unittest.TestCase):
    def test_aucune_epsilon_transition(self):
        for s in ["(a+b)*abb", "ε", "(a+ε)b⁺", "((a+b)(a+b))*", "∅"]:
            res = construire(s)
            self.assertEqual(res.afn_sans_eps.nb_eps_transitions(), 0, s)
            self.assertLessEqual(len(res.afn_sans_eps.etats), len(res.afn.etats), s)
            for w in mots("ab", 5):
                self.assertEqual(res.afn_sans_eps.accepte(w), res.afn.accepte(w), (s, w))


class TestMooreDuCours(unittest.TestCase):
    def test_automate_du_cours(self):
        # automate des diapositives « Minimisation par la méthode de Moore » :
        # A..H = 0..7, finaux {C, G}, résultat : 5 états {A,E},{B,H},{D,F},{C},{G}
        from regauto.automates import AFD
        t = {"A": "BF", "B": "GC", "C": "AC", "D": "CG", "E": "HF", "F": "CG", "G": "GE", "H": "GC"}
        num = {c: i for i, c in enumerate("ABCDEFGH")}
        delta = {(num[q], s): num[t[q][k]] for q in t for k, s in enumerate("01")}
        a = AFD(range(8), "01", delta, num["A"], {num["C"], num["G"]})
        journal = []
        partition = partition_moore(a, journal)
        attendu = [{"A", "E"}, {"B", "H"}, {"D", "F"}, {"C"}, {"G"}]
        self.assertEqual(sorted(sorted(b) for b in partition),
                         sorted(sorted(num[c] for c in b) for b in attendu))
        self.assertEqual([len(p) for p in journal], [2, 4, 5])  # P0, P1, P2 = P3


class TestLangageReconnu(unittest.TestCase):
    def test_equations_redonnent_le_langage(self):
        from regauto.langage import langage_reconnu
        for s in ["(a+b)*abb", "a*b*", "(ab+ba)*", "(0+1(01*0)*1)*", "ε", "∅", "a(b+c)*d?"]:
            m = construire(s).afd_min
            r, etapes = langage_reconnu(m)
            texte = r.texte() if r is not None else "∅"
            ok, contre = equivalents(construire(texte).afd_min, m)
            self.assertTrue(ok, (s, texte, contre))


# ---------------------------------------------------------------------------
class TestDeterminisationMinimisation(unittest.TestCase):
    # (expression, nombre d'états de l'AFD minimal complet)
    CLASSIQUES = [
        ("(a|b)*abb", 4),          # exemple du « Dragon book »
        ("a*", 1),                  # a* sur {a} : un seul état, final
        ("∅", 1),
        ("ε", 1),                  # alphabet vide
        ("(a|b)*", 1),
        ("a*b*", 3),               # avec puits
        ("(aa)*", 2),
        ("(a|b)*a(a|b)(a|b)", 8),  # 3e lettre avant la fin = a : 2^3 états
        ("(0|1(01*0)*1)*", 3),     # multiples de 3 en binaire
        ("(ab|ba)*", 4),
    ]

    def test_nombre_etats_minimaux(self):
        for source, attendu in self.CLASSIQUES:
            for methode in ("moore", "hopcroft"):
                res = construire(source, methode)
                self.assertEqual(len(res.afd_min.etats), attendu, f"{source} ({methode})")
                self.assertTrue(res.afd_min.est_complet())

    def test_multiples_de_trois(self):
        res = construire("(0|1(01*0)*1)*")
        for n in range(200):
            self.assertEqual(res.afd_min.accepte(bin(n)[2:]), n % 3 == 0, n)

    def test_moore_et_hopcroft_meme_partition(self):
        rng = random.Random(1)
        for _ in range(150):
            r = expression_aleatoire(rng, 6)
            res = construire(r.texte())
            a = _preparer(res.afd)
            self.assertEqual(sorted(map(sorted, partition_moore(a))),
                             sorted(map(sorted, partition_hopcroft(a))), r.texte())

    def test_minimal_est_minimal(self):
        # minimiser un automate minimal ne change rien (idempotence)
        from regauto import minimiser
        for source, _ in self.CLASSIQUES:
            m = construire(source).afd_min
            self.assertEqual(minimiser(m).signature(), m.signature(), source)

    def test_explosion_exponentielle(self):
        # L_n = (a|b)*a(a|b)^{n-1} : l'AFD minimal a exactement 2^n états
        for n in range(1, 8):
            res = construire("(a|b)*a" + "(a|b)" * (n - 1))
            self.assertEqual(len(res.afd_min.etats), 2 ** n)
            self.assertGreaterEqual(len(res.afd.etats), 2 ** n)

    def test_equivalence_expressions(self):
        paires_equiv = [("(a|b)*", "(a*b*)*"), ("a(ba)*", "(ab)*a"), ("(a*b)*a*", "(a|b)*"),
                        ("a⁺", "aa*"), ("a?", "ε|a"), ("∅*", "ε"), ("a|∅", "a"),
                        ("(a+b)*", "(a*b*)*"), ("0(0+1)*+00(0+1)*", "0(0+1)*")]
        for g, d in paires_equiv:
            ok, contre = equivalents(construire(g).afd_min, construire(d).afd_min)
            self.assertTrue(ok, (g, d, contre))
            self.assertEqual(construire(g).afd_min.signature(),
                             construire(d).afd_min.signature(), (g, d))
        ok, contre = equivalents(construire("(ab)*").afd_min, construire("a*b*").afd_min)
        self.assertFalse(ok)
        self.assertEqual(contre, "a")  # plus court mot de la différence symétrique

    def test_mots_acceptes(self):
        m = construire("a(b|c)?").afd_min
        self.assertEqual(m.mots_acceptes(3), ["a", "ab", "ac"])


# ---------------------------------------------------------------------------
def expression_aleatoire(rng, profondeur, alphabet="ab"):
    if profondeur == 0 or rng.random() < 0.25:
        x = rng.random()
        if x < 0.06:
            return Epsilon()
        if x < 0.09:
            return Vide()
        return Symbole(rng.choice(alphabet))
    op = rng.choice(["cat", "cat", "union", "etoile", "plus", "option"])
    if op == "cat":
        return Concat(expression_aleatoire(rng, profondeur - 1, alphabet),
                      expression_aleatoire(rng, profondeur - 1, alphabet))
    if op == "union":
        return Union(expression_aleatoire(rng, profondeur - 1, alphabet),
                     expression_aleatoire(rng, profondeur - 1, alphabet))
    cls = {"etoile": Etoile, "plus": Plus, "option": Option}[op]
    return cls(expression_aleatoire(rng, profondeur - 1, alphabet))


class TestDifferentiel(unittest.TestCase):
    N_EXPRESSIONS = 300
    LONGUEUR_MAX = 6
    LONGUEUR_MAX_RE = 4

    def test_aleatoire_contre_oracles(self):
        rng = random.Random(2026)
        for _ in range(self.N_EXPRESSIONS):
            r = expression_aleatoire(rng, 5, rng.choice(["ab", "abc"]))
            source = r.texte()
            res = construire(source, rng.choice(["moore", "hopcroft"]))
            motif = re.compile(vers_regex_python(r))
            for w in mots("abc" if "c" in source else "ab", self.LONGUEUR_MAX):
                attendu = reconnait_directement(r, w)
                # le moteur à retour arrière de `re` peut être exponentiel sur des
                # étoiles imbriquées : on ne l'interroge que sur les mots courts
                if len(w) <= self.LONGUEUR_MAX_RE:
                    self.assertEqual(attendu, motif.fullmatch(w) is not None, (source, w))
                obtenu = res.tester(w)
                self.assertEqual(obtenu, {k: attendu for k in obtenu}, (source, w))


if __name__ == "__main__":
    unittest.main(verbosity=2)
