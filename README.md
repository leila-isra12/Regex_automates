# Projet 2 : génération d'automates à partir d'expressions régulières

Module « Langages formels, Décidabilité, Calculabilité » (M1 IIA, Université Paris 8)

Chaîne de traitement, conforme au schéma du cours (TD2, partie D) : **expression → arbre syntaxique → AEFND-ε (Thompson) → élimination des transitions ε → AEFD (méthode des sous-ensembles) → AEFD minimal (méthode de Moore, Hopcroft en complément) → langage reconnu (méthode des équations)**, avec test de mots (pas à pas) et test d'équivalence de deux expressions. Chaque étape est rédigée comme dans le cours et les corrigés de TD (états q0…, S0…, partitions P0, P1…).

## Prérequis

- Python ≥ 3.8 avec Tkinter (inclus sous Windows et macOS ; `sudo apt install python3-tk` sous Debian/Ubuntu)
- Facultatif : Graphviz (`dot`), pour de plus beaux dessins et l'export PNG/PDF. Sans lui, un placement simplifié est utilisé.
- Facultatif : `pytest` (tests) et `matplotlib` (figures des expériences)

## Utilisation

```bash
python main.py                                   # interface graphique
python main.py "(a+b)*ab"                        # interface pré-remplie
python -m regauto "(a+b)*ab" -m ab aab aba --tables   # toutes les étapes rédigées
python -m regauto "(a+b)*ab" --images sortie --format pdf
python -m pytest tests                           # ou : python -m unittest discover tests
python experiences/experiences.py                # mesures du rapport (CSV + figures)
```

## Syntaxe (notation du cours)

| écriture | sens |
|---|---|
| `a`, `0`, … | symbole |
| `ε` | mot vide |
| `∅` | langage vide |
| `r*` | fermeture (étoile de Kleene) |
| `rs` ou `r.s` | concaténation |
| `r+s` | alternative (union), ex. `(a+b)*ab` |
| `r⁺`, `r?` | extensions : au moins une fois (`0⁺1`), optionnel |
| `r\|s` | autre écriture de l'union |
| `\+`, `\*`, `\(`, … | caractère spécial pris comme symbole |

Priorités : `*` `⁺` `?` > concaténation > `+`. Les espaces sont ignorés.
Attention : comme dans le cours, `+` est l'union ; « au moins une fois » s'écrit `⁺` (bouton dans l'interface).

## Contenu

```
regauto/          paquetage (expressions, automates, thompson, determinisation,
                  minimisation, pipeline, export, disposition, gui, __main__)
main.py           lance l'interface graphique
tests/            24 tests unitaires et différentiels (+ resultats_tests.txt)
experiences/      script des mesures et résultats (CSV, figures PDF)
rapport/          rapport LaTeX (rapport.tex, rapport.pdf, figures/)
```

## Démonstration suggérée (≈ 5 min)

1. `(a+b)*ab` (exemple du TD2) : parcourir Arbre → Thompson (AEFND-ε) → Élimination des ε → Déterminisation (S0, S1… et table) → Minimisation (P0, P1… de Moore) → Langage reconnu (équations).
2. Tester `bab` pas à pas : les états actifs s'allument dans les quatre automates.
3. Basculer Moore ↔ Hopcroft : même automate minimal.
4. `(a+b)*a(a+b)(a+b)` : explosion (8 états) ; `(0+1(01*0)*1)*` : multiples de 3.
5. Saisir `a(b+` : erreur localisée.
6. Onglet Équivalence : `(a+b)*` contre `(a*b*)*` (équivalentes), puis contre `a*b*` (contre-exemple `ba`).
