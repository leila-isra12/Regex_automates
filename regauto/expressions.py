"""Expressions régulières : arbre syntaxique abstrait (AST) et analyseur syntaxique.

Syntaxe acceptée — notation du cours (par ordre de priorité décroissante) :

    a, b, 0, ...   symbole de l'alphabet (tout caractère non spécial)
    \\c             le caractère spécial c pris comme symbole (ex. \\*, \\(, \\+)
    ε              le mot vide
    ∅              le langage vide
    ( r )          parenthèses
    r*             fermeture (étoile de Kleene)
    r⁺  r?         extensions : « au moins une fois » (= rr*), « optionnel » (= r+ε)
    r s  ou  r.s   concaténation (implicite, ou explicite avec un point)
    r + s          alternative (union), comme dans le cours : (a+b)*
    r | s          autre écriture de l'union (on peut y laisser une alternative vide : (a|) = a+ε)

Grammaire LL(1) utilisée par l'analyseur à descente récursive :

    union   ::= concat ( ('+' | '|') concat )*
    concat  ::= postfix ( '.'? postfix )*     |  (vide → ε, seulement après '|')
    postfix ::= atome ( '*' | '⁺' | '?' )*
    atome   ::= SYMBOLE | 'ε' | '∅' | '(' union ')'
"""
from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from typing import FrozenSet, List, Tuple

EPSILON = "ε"
VIDE = "∅"
PLUS_SUP = "⁺"  # « au moins une fois », noté en exposant comme dans le cours (0⁺1)
SPECIAUX = set("|.*+?()\\") | {EPSILON, VIDE, PLUS_SUP}


# ---------------------------------------------------------------------------
# Arbre syntaxique
# ---------------------------------------------------------------------------
class Regex:
    """Classe de base des nœuds de l'arbre syntaxique."""

    prio = 4  # priorité pour l'affichage (4 = atome)

    def enfants(self) -> Tuple["Regex", ...]:
        return ()

    def taille(self) -> int:
        """Nombre de nœuds de l'arbre (|r|)."""
        return 1 + sum(e.taille() for e in self.enfants())

    def alphabet(self) -> FrozenSet[str]:
        s: set = set()
        for e in self.enfants():
            s |= e.alphabet()
        return frozenset(s)

    def etiquette(self) -> str:
        """Texte du nœud dans le dessin de l'arbre."""
        raise NotImplementedError

    def __str__(self) -> str:
        return self.texte()

    def texte(self) -> str:
        raise NotImplementedError

    def _par(self, e: "Regex", p: int) -> str:
        t = e.texte()
        return "(" + t + ")" if e.prio < p else t


@dataclass(frozen=True)
class Vide(Regex):
    def etiquette(self):
        return VIDE

    def texte(self):
        return VIDE


@dataclass(frozen=True)
class Epsilon(Regex):
    def etiquette(self):
        return EPSILON

    def texte(self):
        return EPSILON


@dataclass(frozen=True)
class Symbole(Regex):
    c: str

    def alphabet(self):
        return frozenset({self.c})

    def etiquette(self):
        return self.c

    def texte(self):
        return "\\" + self.c if self.c in SPECIAUX else self.c


@dataclass(frozen=True)
class Concat(Regex):
    g: Regex
    d: Regex
    prio = 2

    def enfants(self):
        return (self.g, self.d)

    def etiquette(self):
        return "·"

    def texte(self):
        # la concaténation est associative : on ne parenthèse pas à gauche
        return self._par(self.g, 2) + self._par(self.d, 3)


@dataclass(frozen=True)
class Union(Regex):
    g: Regex
    d: Regex
    prio = 1

    def enfants(self):
        return (self.g, self.d)

    def etiquette(self):
        return "+"

    def texte(self):
        return self._par(self.g, 1) + "+" + self._par(self.d, 2)


@dataclass(frozen=True)
class Etoile(Regex):
    e: Regex
    prio = 3

    def enfants(self):
        return (self.e,)

    def etiquette(self):
        return "*"

    def texte(self):
        return self._par(self.e, 4) + "*"


@dataclass(frozen=True)
class Plus(Regex):
    e: Regex
    prio = 3

    def enfants(self):
        return (self.e,)

    def etiquette(self):
        return PLUS_SUP

    def texte(self):
        return self._par(self.e, 4) + PLUS_SUP


@dataclass(frozen=True)
class Option(Regex):
    e: Regex
    prio = 3

    def enfants(self):
        return (self.e,)

    def etiquette(self):
        return "?"

    def texte(self):
        return self._par(self.e, 4) + "?"


# ---------------------------------------------------------------------------
# Analyse lexicale et syntaxique
# ---------------------------------------------------------------------------
class ErreurSyntaxe(ValueError):
    """Erreur de syntaxe dans une expression régulière, avec sa position."""

    def __init__(self, message: str, position: int, source: str):
        self.message = message
        self.position = position
        self.source = source
        super().__init__(f"{message} (position {position + 1})")

    def illustration(self) -> str:
        """Expression suivie d'un curseur ^ sous la position fautive."""
        return self.source + "\n" + " " * self.position + "^"


@dataclass
class Jeton:
    genre: str  # 'SYM', 'EPS', 'VIDE', 'UNION', '.', '*', 'PLUS', '?', '(', ')', 'FIN'
    valeur: str
    pos: int


def lexer(source: str) -> List[Jeton]:
    jetons: List[Jeton] = []
    i = 0
    while i < len(source):
        c = source[i]
        if c.isspace():
            i += 1
            continue
        if c == "\\":
            if i + 1 >= len(source):
                raise ErreurSyntaxe("caractère attendu après '\\'", i, source)
            jetons.append(Jeton("SYM", source[i + 1], i))
            i += 2
            continue
        if c in "|+":
            jetons.append(Jeton("UNION", c, i))
        elif c == PLUS_SUP:
            jetons.append(Jeton("PLUS", c, i))
        elif c in ".*?()":
            jetons.append(Jeton(c, c, i))
        elif c == EPSILON:
            jetons.append(Jeton("EPS", c, i))
        elif c == VIDE:
            jetons.append(Jeton("VIDE", c, i))
        else:
            jetons.append(Jeton("SYM", c, i))
        i += 1
    jetons.append(Jeton("FIN", "", len(source)))
    return jetons


DEBUT_ATOME = {"SYM", "EPS", "VIDE", "("}


class Analyseur:
    """Analyseur syntaxique LL(1) par descente récursive."""

    def __init__(self, source: str):
        self.source = source
        self.jetons = lexer(source)
        self.i = 0

    @property
    def courant(self) -> Jeton:
        return self.jetons[self.i]

    def avancer(self) -> Jeton:
        j = self.jetons[self.i]
        self.i += 1
        return j

    def erreur(self, message: str):
        raise ErreurSyntaxe(message, self.courant.pos, self.source)

    def analyser(self) -> Regex:
        r = self.union()
        if self.courant.genre != "FIN":
            if self.courant.genre == ")":
                self.erreur("parenthèse fermante sans parenthèse ouvrante")
            self.erreur(f"symbole inattendu '{self.courant.valeur}'")
        return r

    def union(self) -> Regex:
        r = self.concat()
        while self.courant.genre == "UNION":
            op = self.avancer()
            if op.valeur == "+" and self.courant.genre not in DEBUT_ATOME:
                if self.courant.genre in ("*", "PLUS", "?"):
                    self.erreur(f"opérateur '{self.courant.valeur}' sans opérande")
                raise ErreurSyntaxe("opérande manquant après '+' (union). "
                                    "Pour « au moins une fois », écrire ⁺", op.pos, self.source)
            r = Union(r, self.concat())
        return r

    def concat(self) -> Regex:
        if self.courant.genre not in DEBUT_ATOME:
            if self.courant.genre in ("*", "PLUS", "?"):
                self.erreur(f"opérateur '{self.courant.valeur}' sans opérande")
            if self.courant.genre == "UNION" and self.courant.valeur == "+":
                self.erreur("opérande manquant avant '+' (union)")
            if self.courant.genre == ".":
                self.erreur("opérande manquant avant '.'")
            return Epsilon()  # alternative vide : ε
        r = self.postfix()
        while True:
            if self.courant.genre == ".":
                self.avancer()
                if self.courant.genre not in DEBUT_ATOME:
                    self.erreur("opérande manquant après '.'")
                r = Concat(r, self.postfix())
            elif self.courant.genre in DEBUT_ATOME:
                r = Concat(r, self.postfix())
            else:
                return r

    def postfix(self) -> Regex:
        r = self.atome()
        while self.courant.genre in ("*", "PLUS", "?"):
            op = self.avancer().genre
            r = {"*": Etoile, "PLUS": Plus, "?": Option}[op](r)
        return r

    def atome(self) -> Regex:
        j = self.courant
        if j.genre == "SYM":
            self.avancer()
            return Symbole(j.valeur)
        if j.genre == "EPS":
            self.avancer()
            return Epsilon()
        if j.genre == "VIDE":
            self.avancer()
            return Vide()
        if j.genre == "(":
            self.avancer()
            r = self.union()
            if self.courant.genre != ")":
                raise ErreurSyntaxe("parenthèse ouvrante non fermée", j.pos, self.source)
            self.avancer()
            return r
        self.erreur("expression attendue")  # pragma: no cover


def analyser(source: str) -> Regex:
    """Transforme une chaîne en arbre syntaxique (lève ErreurSyntaxe)."""
    return Analyseur(source).analyser()


# ---------------------------------------------------------------------------
# Sémantique de référence (indépendante des automates) — sert d'oracle de test
# ---------------------------------------------------------------------------
def reconnait_directement(r: Regex, w: str) -> bool:
    """Décide w ∈ L(r) directement sur l'arbre, par programmation dynamique
    sur les facteurs w[i:j]. Complexité O(|r|·|w|³). Utilisé uniquement
    comme oracle pour vérifier les automates construits."""

    @lru_cache(maxsize=None)
    def m(n: Regex, i: int, j: int) -> bool:
        if isinstance(n, Vide):
            return False
        if isinstance(n, Epsilon):
            return i == j
        if isinstance(n, Symbole):
            return j == i + 1 and w[i] == n.c
        if isinstance(n, Union):
            return m(n.g, i, j) or m(n.d, i, j)
        if isinstance(n, Concat):
            return any(m(n.g, i, k) and m(n.d, k, j) for k in range(i, j + 1))
        if isinstance(n, Option):
            return i == j or m(n.e, i, j)
        if isinstance(n, (Etoile, Plus)):
            if i == j and isinstance(n, Etoile):
                return True
            # un premier bloc non vide w[i:k] dans L(e), puis le reste dans L(e*)
            if i == j:
                return m(n.e, i, j)
            return any(m(n.e, i, k) and m(Etoile(n.e), k, j) for k in range(i + 1, j + 1))
        raise TypeError(n)

    return m(r, 0, len(w))


def vers_regex_python(r: Regex) -> str:
    """Traduit l'expression dans la syntaxe du module `re` de Python
    (deuxième oracle de test)."""
    import re as _re

    if isinstance(r, Vide):
        return "(?!)"
    if isinstance(r, Epsilon):
        return "(?:)"
    if isinstance(r, Symbole):
        return _re.escape(r.c)
    if isinstance(r, Union):
        return f"(?:{vers_regex_python(r.g)}|{vers_regex_python(r.d)})"
    if isinstance(r, Concat):
        return f"(?:{vers_regex_python(r.g)}{vers_regex_python(r.d)})"
    suffixe = {Etoile: "*", Plus: "+", Option: "?"}[type(r)]
    return f"(?:{vers_regex_python(r.e)}){suffixe}"
