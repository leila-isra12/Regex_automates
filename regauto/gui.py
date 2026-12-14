"""Interface graphique (Tkinter) : saisie d'une expression régulière,
visualisation de l'arbre syntaxique, de l'AFN de Thompson, de l'AFD obtenu par
la construction des sous-ensembles et de l'AFD minimal, test de mots pas à pas,
et test d'équivalence de deux expressions.

Lancement :  python main.py   ou   python -m regauto --gui
"""
from __future__ import annotations

import math
import sys
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from tkinter.scrolledtext import ScrolledText
from typing import Dict, Iterable, Optional

from .automates import equivalents
from .determinisation import explication as explication_determinisation
from .disposition import Disposition, Graphe, disposer, graphe_arbre, graphe_automate
from .epsilon import nom_etats
from .export import arbre_vers_dot, graphviz_disponible, rendre, vers_dot
from .expressions import ErreurSyntaxe
from .langage import langage_reconnu
from .minimisation import explication_moore
from .pipeline import Resultat, construire

# exemples en notation du cours (+ = union), tirés du cours et des TD
EXEMPLES = [
    "(a+b)*ab",            # exemple de Thompson du TD2
    "(a+b)*abb",
    "a(a+b⁺a)+b⁺a",        # langage reconnu (cours)
    "ε+01(01)*",           # TD1, exercice 3
    "(1*01*0)*",           # TD1, exercice 3
    "0(0+1)*",             # TD1, exercice 3
    "a*(abba)b⁺",          # TD1, exercice 4
    "(aa)*",
    "a*ba*",
    "c*abc*",
    "(ab)*",
    "(0+1(01*0)*1)*",      # multiples de 3 en binaire
    "(a+b)*a(a+b)(a+b)",
]

# -- thème ----------------------------------------------------------------------
POLICE = "Segoe UI"
MONO = "Consolas"

FOND_APP = "#f1f4f9"
SURFACE = "#ffffff"
BORDURE = "#e2e8f0"
TEXTE = "#1e293b"
TEXTE_DOUX = "#64748b"
PRIMAIRE = "#4f46e5"
PRIMAIRE_FONCE = "#4338ca"
PRIMAIRE_PALE = "#eef2ff"
ENTETE = "#1e1b4b"
ENTETE_SOUS = "#c7d2fe"
CHAMP = "#f8fafc"

COULEUR_FOND = "#ffffff"
COULEUR_GRILLE = "#e8ecf3"
COULEUR_NOEUD = "#eef2ff"
COULEUR_FINAL = "#e0e7ff"
COULEUR_TRAIT = "#4f46e5"
COULEUR_ARETE = "#64748b"
COULEUR_ETIQUETTE = "#4338ca"
COULEUR_OMBRE = "#e2e8f0"
COULEUR_FEUILLE = "#fef3c7"
COULEUR_FEUILLE_TRAIT = "#d97706"
COULEUR_ACTIF = "#fde68a"
COULEUR_ACCEPTE = "#bbf7d0"
COULEUR_REJETE = "#fecaca"
COULEUR_PUITS = "#f1f5f9"
SUCCES_FOND, SUCCES_TEXTE = "#dcfce7", "#166534"
ECHEC_FOND, ECHEC_TEXTE = "#fee2e2", "#991b1b"
ERREUR = "#dc2626"
PPP = 72  # pixels par pouce (unités de Graphviz)


def _activer_dpi():
    """Rendu net sur les écrans haute résolution (Windows)."""
    if sys.platform.startswith("win"):
        try:
            import ctypes
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except Exception:  # noqa: BLE001
            pass


def _appliquer_theme(racine: tk.Tk):
    s = ttk.Style(racine)
    try:
        s.theme_use("clam")
    except tk.TclError:
        pass
    racine.configure(background=FOND_APP)
    racine.option_add("*Font", (POLICE, 10))
    racine.option_add("*TCombobox*Listbox.font", (POLICE, 10))
    racine.option_add("*TCombobox*Listbox.selectBackground", PRIMAIRE)

    s.configure(".", background=FOND_APP, foreground=TEXTE, font=(POLICE, 10),
                bordercolor=BORDURE, lightcolor=BORDURE, darkcolor=BORDURE,
                troughcolor=FOND_APP, focuscolor=PRIMAIRE)
    s.configure("TFrame", background=FOND_APP)
    s.configure("Carte.TFrame", background=SURFACE)
    s.configure("TLabel", background=FOND_APP, foreground=TEXTE)
    s.configure("Carte.TLabel", background=SURFACE, foreground=TEXTE)
    s.configure("Doux.TLabel", background=SURFACE, foreground=TEXTE_DOUX)
    s.configure("Titre.TLabel", background=SURFACE, foreground=TEXTE, font=(POLICE, 11, "bold"))

    # boutons
    s.configure("TButton", background=SURFACE, foreground=TEXTE, padding=(12, 6),
                bordercolor=BORDURE, lightcolor=SURFACE, darkcolor=SURFACE, relief="flat")
    s.map("TButton",
          background=[("pressed", "#e0e7ff"), ("active", PRIMAIRE_PALE)],
          bordercolor=[("active", "#a5b4fc"), ("focus", "#a5b4fc")],
          lightcolor=[("active", PRIMAIRE_PALE)], darkcolor=[("active", PRIMAIRE_PALE)])
    s.configure("Accent.TButton", background=PRIMAIRE, foreground="#ffffff",
                bordercolor=PRIMAIRE, lightcolor=PRIMAIRE, darkcolor=PRIMAIRE,
                font=(POLICE, 10, "bold"), padding=(18, 7))
    s.map("Accent.TButton",
          background=[("pressed", "#3730a3"), ("active", PRIMAIRE_FONCE)],
          bordercolor=[("active", PRIMAIRE_FONCE)],
          lightcolor=[("active", PRIMAIRE_FONCE)], darkcolor=[("active", PRIMAIRE_FONCE)])
    s.configure("Symbole.TButton", font=(MONO, 12, "bold"), padding=(4, 4), foreground=PRIMAIRE)
    s.configure("Outil.TButton", padding=(8, 3), font=(POLICE, 9))

    # champs
    for w in ("TEntry", "TCombobox"):
        s.configure(w, fieldbackground=CHAMP, foreground=TEXTE, padding=(8, 6),
                    bordercolor=BORDURE, lightcolor=CHAMP, darkcolor=CHAMP,
                    insertcolor=PRIMAIRE, arrowcolor=TEXTE_DOUX, background=SURFACE)
        s.map(w, bordercolor=[("focus", PRIMAIRE)], lightcolor=[("focus", PRIMAIRE_PALE)])
    s.map("TCombobox", fieldbackground=[("readonly", CHAMP)],
          selectbackground=[("readonly", CHAMP)], selectforeground=[("readonly", TEXTE)])

    for w in ("Carte.TRadiobutton", "Carte.TCheckbutton"):
        s.configure(w, background=SURFACE, foreground=TEXTE, indicatorbackground=SURFACE,
                    indicatorforeground="#ffffff", upperbordercolor="#94a3b8",
                    lowerbordercolor="#94a3b8", padding=(4, 2))
        s.map(w, background=[("active", SURFACE)],
              indicatorbackground=[("selected", PRIMAIRE), ("active", PRIMAIRE_PALE)],
              upperbordercolor=[("selected", PRIMAIRE)], lowerbordercolor=[("selected", PRIMAIRE)])

    # onglets
    s.configure("TNotebook", background=FOND_APP, borderwidth=0, tabmargins=(0, 0, 0, 0))
    s.configure("TNotebook.Tab", background="#e2e8f0", foreground=TEXTE_DOUX,
                padding=(18, 9), font=(POLICE, 10, "bold"), borderwidth=0,
                bordercolor=FOND_APP, lightcolor="#e2e8f0")
    s.map("TNotebook.Tab",
          background=[("selected", SURFACE), ("active", PRIMAIRE_PALE)],
          foreground=[("selected", PRIMAIRE), ("active", PRIMAIRE_FONCE)],
          lightcolor=[("selected", PRIMAIRE)],
          expand=[("selected", (0, 2, 0, 0))])

    # barres de défilement et séparateurs
    s.configure("TScrollbar", background="#cbd5e1", troughcolor=SURFACE, bordercolor=SURFACE,
                lightcolor="#cbd5e1", darkcolor="#cbd5e1", arrowcolor=TEXTE_DOUX, gripcount=0,
                arrowsize=12)
    s.map("TScrollbar", background=[("active", "#94a3b8")])
    s.configure("TPanedwindow", background=BORDURE)
    s.configure("Sash", sashthickness=5)
    s.configure("TSeparator", background=BORDURE)


def _carte(parent, **pack) -> tk.Frame:
    """Panneau blanc à bordure fine."""
    f = tk.Frame(parent, bg=SURFACE, highlightbackground=BORDURE, highlightthickness=1)
    if pack:
        f.pack(**pack)
    return f


class VueGraphe(ttk.Frame):
    """Canevas défilant et zoomable qui dessine un graphe déjà disposé."""

    def __init__(self, parent, barre_etat: Optional[tk.StringVar] = None):
        super().__init__(parent, style="Carte.TFrame")
        outils = ttk.Frame(self, style="Carte.TFrame", padding=(8, 6))
        outils.grid(row=0, column=0, columnspan=2, sticky="ew")
        ttk.Button(outils, text="＋ Zoom", style="Outil.TButton",
                   command=lambda: self.zoomer(1.2)).pack(side="left", padx=(0, 4))
        ttk.Button(outils, text="－ Zoom", style="Outil.TButton",
                   command=lambda: self.zoomer(1 / 1.2)).pack(side="left", padx=4)
        ttk.Button(outils, text="⤢ Ajuster", style="Outil.TButton",
                   command=self.ajuster).pack(side="left", padx=4)
        ttk.Label(outils, style="Doux.TLabel", font=(POLICE, 9),
                  text="glisser pour déplacer · Ctrl + molette pour zoomer").pack(side="right")
        self.canvas = tk.Canvas(self, background=COULEUR_FOND, highlightthickness=0)
        sx = ttk.Scrollbar(self, orient="horizontal", command=self.canvas.xview)
        sy = ttk.Scrollbar(self, orient="vertical", command=self.canvas.yview)
        self.canvas.configure(xscrollcommand=sx.set, yscrollcommand=sy.set)
        self.canvas.grid(row=1, column=0, sticky="nsew")
        sy.grid(row=1, column=1, sticky="ns")
        sx.grid(row=2, column=0, sticky="ew")
        self.rowconfigure(1, weight=1)
        self.columnconfigure(0, weight=1)
        self.f = max(1.0, self.winfo_fpixels("1i") / 96)  # facteur d'échelle de l'écran
        self.echelle = 1.0
        self.graphe: Optional[Graphe] = None
        self.disp: Optional[Disposition] = None
        self.actifs: set = set()
        self.couleur_actifs = COULEUR_ACTIF
        self.barre_etat = barre_etat
        self.auto = True  # recadrage automatique tant que l'utilisateur n'a pas zoomé
        self.canvas.bind("<Configure>", lambda e: self.ajuster() if self.auto else self.dessiner())
        self.canvas.bind("<MouseWheel>", self._molette)
        self.canvas.bind("<Button-4>", lambda e: self.canvas.yview_scroll(-2, "units"))
        self.canvas.bind("<Button-5>", lambda e: self.canvas.yview_scroll(2, "units"))
        self.canvas.bind("<ButtonPress-1>", lambda e: self.canvas.scan_mark(e.x, e.y))
        self.canvas.bind("<B1-Motion>", lambda e: self.canvas.scan_dragto(e.x, e.y, gain=1))

    def _molette(self, e):
        if e.state & 0x4:  # Ctrl + molette : zoom
            self.zoomer(1.1 if e.delta > 0 else 1 / 1.1)
        else:
            self.canvas.yview_scroll(-1 if e.delta > 0 else 1, "units")

    def afficher(self, graphe: Graphe, ajuster: bool = True):
        self.graphe = graphe
        self.disp = disposer(graphe)
        self.actifs = set()
        self.auto = ajuster
        if ajuster:
            self.ajuster()
        else:
            self.dessiner()

    def vider(self):
        self.graphe = self.disp = None
        self.canvas.delete("all")

    def ajuster(self):
        if not self.disp:
            return
        self.auto = True
        l = self.canvas.winfo_width()
        h = self.canvas.winfo_height()
        if l < 50 or h < 50:  # canevas pas encore affiché : on attend <Configure>
            self.dessiner()
            return
        u = PPP * self.f
        e = min(l / ((self.disp.largeur + 0.6) * u), h / ((self.disp.hauteur + 0.6) * u))
        self.echelle = max(0.3, min(e, 1.6))
        self.dessiner()

    def zoomer(self, facteur: float):
        self.auto = False
        self.echelle = max(0.2, min(self.echelle * facteur, 4.0))
        self.dessiner()

    def surligner(self, actifs: Iterable[str], couleur: str = COULEUR_ACTIF):
        self.actifs = set(actifs)
        self.couleur_actifs = couleur
        self.dessiner()

    # -- dessin --------------------------------------------------------------
    def _grille(self, largeur, hauteur):
        pas = 22 * self.f
        nx, ny = int(largeur // pas) + 1, int(hauteur // pas) + 1
        if nx * ny > 8000:
            return
        for i in range(nx):
            for j in range(ny):
                x, y = i * pas + 6, j * pas + 6
                self.canvas.create_rectangle(x, y, x + 1.5, y + 1.5, fill=COULEUR_GRILLE, outline="")

    def dessiner(self):
        c = self.canvas
        c.delete("all")
        if not self.disp:
            return
        E = self.echelle * self.f  # zoom × facteur d'échelle de l'écran
        k = E * PPP
        l_tot = self.disp.largeur * k
        h_tot = self.disp.hauteur * k
        cl, ch = max(c.winfo_width(), 1), max(c.winfo_height(), 1)
        # centrage du dessin dans le canevas
        mx = max(0.3 * PPP * E, (cl - l_tot) / 2)
        my = max(0.3 * PPP * E, (ch - h_tot) / 2)
        self._grille(max(cl, l_tot + 2 * mx), max(ch, h_tot + 2 * my))
        # tailles en pixels (négatives), proportionnelles au dessin
        police_arete = (MONO, -max(9, int(15 * E)), "bold")
        ep = max(1.2, 1.7 * E)

        def P(x, y):
            return x * k + mx, y * k + my

        rayons = {}
        for i, (x, y, l, h) in self.disp.noeuds.items():
            rayons[i] = (l * k / 2, h * k / 2)

        # arcs
        for p, q, pts, lab, pos in self.disp.aretes:
            pix = [P(x, y) for x, y in pts]
            for extremite, debut in ((p, True), (q, False)):
                nx, ny = self.disp.noeuds[extremite][:2]
                cercle = self.graphe.noeuds.get(extremite, {}).get("forme") in ("cercle", "double")
                pix = self._rogner(pix, P(nx, ny), rayons[extremite], cercle, debut)
            if len(pix) < 2:
                continue
            plat = [v for pt in pix for v in pt]
            c.create_line(*plat, fill=COULEUR_ARETE, width=ep,
                          arrow="last" if self.graphe.sens == "LR" else "none",
                          arrowshape=(11 * E, 13 * E, 5 * E),
                          capstyle="round", joinstyle="round", smooth=False)
            if lab and pos:
                x, y = P(*pos)
                t = c.create_text(x, y, text=lab, font=police_arete, fill=COULEUR_ETIQUETTE)
                bb = c.bbox(t)
                fond = c.create_rectangle(bb[0] - 3, bb[1] - 1, bb[2] + 3, bb[3] + 1,
                                          fill=SURFACE, outline="")
                c.tag_lower(fond, t)

        # nœuds
        ombre = 3 * E
        for i, (x, y, l, h) in self.disp.noeuds.items():
            if i == "__debut":
                continue
            n = self.graphe.noeuds[i]
            cx, cy = P(x, y)
            rx, ry = rayons[i]
            forme = n["forme"]
            remplissage = COULEUR_FINAL if forme == "double" else COULEUR_NOEUD
            trait = COULEUR_TRAIT
            if "puits" in n.get("info", ""):
                remplissage, trait = COULEUR_PUITS, "#94a3b8"
            if i in self.actifs:
                remplissage = self.couleur_actifs
            tag = f"noeud_{i}"
            if forme in ("cercle", "double"):
                r = min(rx, ry)
                c.create_oval(cx - r + ombre, cy - r + ombre, cx + r + ombre, cy + r + ombre,
                              fill=COULEUR_OMBRE, outline="", tags=tag)
                c.create_oval(cx - r, cy - r, cx + r, cy + r, fill=remplissage, outline=trait,
                              width=ep, tags=tag)
                if forme == "double":
                    r2 = r - 4.5 * E
                    c.create_oval(cx - r2, cy - r2, cx + r2, cy + r2, outline=trait,
                                  width=ep, tags=tag)
            elif forme == "boite":
                c.create_rectangle(cx - rx + ombre, cy - ry + ombre, cx + rx + ombre, cy + ry + ombre,
                                   fill=COULEUR_OMBRE, outline="", tags=tag)
                c.create_rectangle(cx - rx, cy - ry, cx + rx, cy + ry, fill=COULEUR_FEUILLE,
                                   outline=COULEUR_FEUILLE_TRAIT, width=ep, tags=tag)
            else:
                c.create_oval(cx - rx + ombre, cy - ry + ombre, cx + rx + ombre, cy + ry + ombre,
                              fill=COULEUR_OMBRE, outline="", tags=tag)
                c.create_oval(cx - rx, cy - ry, cx + rx, cy + ry, fill=COULEUR_NOEUD,
                              outline=COULEUR_TRAIT, width=ep, tags=tag)
            taille = 16 * E * min(1.0, 2.4 / max(1, len(n["label"])))
            c.create_text(cx, cy, text=n["label"], font=(POLICE, -max(8, int(taille)), "bold"),
                          fill=TEXTE, tags=tag)
            if n.get("info") and self.barre_etat is not None:
                c.tag_bind(tag, "<Enter>", lambda e, t=n["info"], i=i: self.barre_etat.set(
                    f"{'État' if self.graphe.sens == 'LR' else 'Nœud'} {self.graphe.noeuds[i]['label']} : {t}"))
                c.tag_bind(tag, "<Leave>", lambda e: self.barre_etat.set(""))

        c.configure(scrollregion=(0, 0, max(cl, l_tot + 2 * mx), max(ch, h_tot + 2 * my)))

    @staticmethod
    def _rogner(pix, centre, rayon, cercle: bool, debut: bool):
        """Coupe le tracé au bord du nœud (cercle ou ellipse) pour que la flèche le touche."""
        rx, ry = rayon
        if rx < 3 or len(pix) < 2:  # point de départ invisible
            return pix
        if cercle:
            rx = ry = min(rx, ry)
        cx, cy = centre

        def mesure(pt):
            return ((pt[0] - cx) / rx) ** 2 + ((pt[1] - cy) / ry) ** 2

        pts = list(reversed(pix)) if debut else list(pix)
        while len(pts) >= 2 and mesure(pts[-1]) < 1 and mesure(pts[-2]) < 1:
            pts.pop()
        if len(pts) >= 2 and mesure(pts[-1]) < 1:
            (x1, y1), (x2, y2) = pts[-2], pts[-1]
            a, b = 0.0, 1.0
            for _ in range(25):  # dichotomie sur le segment
                t = (a + b) / 2
                if mesure((x1 + t * (x2 - x1), y1 + t * (y2 - y1))) < 1:
                    b = t
                else:
                    a = t
            pts[-1] = (x1 + a * (x2 - x1), y1 + a * (y2 - y1))
        elif pts:
            x, y = pts[-1]
            m = mesure(pts[-1])
            if m > 1:
                s = 1 / math.sqrt(m)
                bord = (cx + (x - cx) * s, cy + (y - cy) * s)
                if math.hypot(bord[0] - x, bord[1] - y) > 1:
                    pts.append(bord)
        return list(reversed(pts)) if debut else pts

    def postscript(self, chemin: str):
        self.canvas.postscript(file=chemin, colormode="color")


class Application(tk.Tk):
    def __init__(self, expression: str = ""):
        _activer_dpi()
        super().__init__()
        self.title("Expressions régulières → Automates finis")
        self.f = max(1.0, self.winfo_fpixels("1i") / 96)  # facteur d'échelle de l'écran
        sw, sh = self.winfo_screenwidth(), self.winfo_screenheight()
        w, h = min(int(1360 * self.f), int(sw * 0.94)), min(int(880 * self.f), int(sh * 0.88))
        self.geometry(f"{w}x{h}+{(sw - w) // 2}+{max(0, (sh - h) // 3)}")
        self.minsize(min(int(1000 * self.f), w), min(int(640 * self.f), h))
        _appliquer_theme(self)
        self.res: Optional[Resultat] = None
        self.var_expr = tk.StringVar(value=expression or EXEMPLES[0])
        self.var_methode = tk.StringVar(value="moore")
        self.var_puits = tk.BooleanVar(value=False)
        self.var_mot = tk.StringVar()
        self.var_etat = tk.StringVar()
        self.position = 0
        self._menus()
        self._entete()
        self._haut()
        barre = tk.Frame(self, bg=SURFACE, highlightbackground=BORDURE, highlightthickness=1)
        barre.pack(fill="x", side="bottom")
        tk.Label(barre, textvariable=self.var_etat, anchor="w", bg=SURFACE, fg=TEXTE_DOUX,
                 font=(POLICE, 9), padx=12, pady=4).pack(fill="x")
        self._bas()
        self._onglets()
        self.bind("<Return>", lambda e: self.construire() if self.focus_get() == self.entree else None)
        self.after(100, self.construire)

    # -- construction de l'interface -----------------------------------------
    def _menus(self):
        barre = tk.Menu(self)
        f = tk.Menu(barre, tearoff=False)
        f.add_command(label="Exporter l'onglet courant…", command=self.exporter)
        f.add_separator()
        f.add_command(label="Quitter", command=self.destroy)
        barre.add_cascade(label="Fichier", menu=f)
        a = tk.Menu(barre, tearoff=False)
        a.add_command(label="Syntaxe des expressions", command=self.aide_syntaxe)
        a.add_command(label="À propos", command=lambda: messagebox.showinfo(
            "À propos", "Projet 2 — Génération d'automates à partir d'expressions régulières\n"
                        "Thompson · sous-ensembles · Moore / Hopcroft\n"
                        f"Graphviz : {'détecté' if graphviz_disponible() else 'absent (disposition simplifiée)'}"))
        barre.add_cascade(label="Aide", menu=a)
        self.config(menu=barre)

    def _entete(self):
        h = tk.Frame(self, bg=ENTETE)
        h.pack(fill="x")
        logo = tk.Canvas(h, width=64, height=44, bg=ENTETE, highlightthickness=0)
        logo.pack(side="left", padx=(18, 6), pady=12)
        logo.create_line(2, 22, 12, 22, fill=ENTETE_SOUS, width=2, arrow="last", arrowshape=(6, 7, 3))
        logo.create_oval(13, 13, 31, 31, outline="#a5b4fc", width=2)
        logo.create_line(31, 22, 41, 22, fill=ENTETE_SOUS, width=2, arrow="last", arrowshape=(6, 7, 3))
        logo.create_oval(42, 13, 60, 31, outline="#a5b4fc", width=2)
        logo.create_oval(45, 16, 57, 28, outline="#a5b4fc", width=2)
        logo.scale("all", 0, 0, self.f, self.f)
        logo.configure(width=64 * self.f, height=44 * self.f)
        for item in logo.find_all():
            logo.itemconfigure(item, width=2 * self.f)
            if logo.type(item) == "line":
                logo.itemconfigure(item, arrowshape=(6 * self.f, 7 * self.f, 3 * self.f))
        textes = tk.Frame(h, bg=ENTETE)
        textes.pack(side="left", pady=10)
        tk.Label(textes, text="Expressions régulières → Automates finis", bg=ENTETE, fg="#ffffff",
                 font=(POLICE, 17, "bold")).pack(anchor="w")
        tk.Label(textes, text="Thompson  ·  Élimination des ε  ·  Déterminisation  ·  Minimisation de Moore"
                              "  ·  Langage reconnu  ·  Test de mots",
                 bg=ENTETE, fg=ENTETE_SOUS, font=(POLICE, 10)).pack(anchor="w")
        tk.Label(h, text="Projet 2 · M1 IIA", bg="#312e81", fg=ENTETE_SOUS, font=(POLICE, 9, "bold"),
                 padx=12, pady=4).pack(side="right", padx=18)

    def _haut(self):
        carte = _carte(self, fill="x", padx=14, pady=(14, 8))
        ligne = ttk.Frame(carte, style="Carte.TFrame", padding=(14, 12, 14, 4))
        ligne.pack(fill="x")
        ttk.Label(ligne, text="Expression régulière", style="Titre.TLabel").pack(side="left", padx=(0, 10))
        self.entree = ttk.Entry(ligne, textvariable=self.var_expr, font=(MONO, 16), width=30)
        self.entree.pack(side="left", padx=(0, 8), fill="x", expand=True, ipady=2)
        for sym in ("ε", "∅", "+", "*", "⁺", "?", "(", ")"):
            ttk.Button(ligne, text=sym, width=2, style="Symbole.TButton",
                       command=lambda s=sym: self._inserer(s)).pack(side="left", padx=1)
        ttk.Button(ligne, text="▶  Construire", style="Accent.TButton",
                   command=self.construire).pack(side="left", padx=(10, 8))
        self.combo = ttk.Combobox(ligne, values=EXEMPLES, width=18, state="readonly")
        self.combo.set("Exemples…")
        self.combo.bind("<<ComboboxSelected>>", lambda e: (self.var_expr.set(self.combo.get()), self.construire()))
        self.combo.pack(side="left")

        options = ttk.Frame(carte, style="Carte.TFrame", padding=(14, 4, 14, 10))
        options.pack(fill="x")
        ttk.Label(options, text="Notation du cours :  + union   * fermeture   ⁺ au moins une fois   "
                                "ε mot vide", style="Doux.TLabel").pack(side="left")
        ttk.Separator(options, orient="vertical").pack(side="left", fill="y", padx=12)
        ttk.Label(options, text="Minimisation :", style="Doux.TLabel").pack(side="left")
        for m, t in (("moore", "Moore (cours)"), ("hopcroft", "Hopcroft")):
            ttk.Radiobutton(options, text=t, value=m, variable=self.var_methode, style="Carte.TRadiobutton",
                            command=self.construire).pack(side="left", padx=4)
        ttk.Separator(options, orient="vertical").pack(side="left", fill="y", padx=12)
        ttk.Checkbutton(options, text="Afficher l'état puits", variable=self.var_puits,
                        style="Carte.TCheckbutton", command=self._redessiner_puits).pack(side="left")
        self.lbl_erreur = tk.Label(carte, text="", fg=ERREUR, bg=ECHEC_FOND, font=(MONO, 11), justify="left",
                                   padx=10, pady=4)

    def _onglets(self):
        self.nb = ttk.Notebook(self)
        self.nb.pack(fill="both", expand=True, padx=14, pady=(4, 8))
        self.vues: Dict[str, VueGraphe] = {}
        self.infos: Dict[str, ScrolledText] = {}
        for cle, titre in (("arbre", "①  Arbre"), ("afn", "②  Thompson (AEFND-ε)"),
                           ("sans_eps", "③  Élimination des ε"), ("afd", "④  Déterminisation (AEFD)"),
                           ("min", "⑤  Minimisation")):
            p = ttk.PanedWindow(self.nb, orient="horizontal")
            vue = VueGraphe(p, self.var_etat)
            panneau = tk.Frame(p, bg=SURFACE)
            tk.Label(panneau, text="DÉTAILS", bg=SURFACE, fg=TEXTE_DOUX, font=(POLICE, 9, "bold"),
                     anchor="w", padx=14, pady=8).pack(fill="x")
            info = ScrolledText(panneau, width=46, height=10, font=(MONO, 10), wrap="none",
                                bg=CHAMP, fg=TEXTE, relief="flat", borderwidth=0, padx=12, pady=10,
                                highlightthickness=0, selectbackground="#c7d2fe")
            info.pack(fill="both", expand=True)
            p.add(vue, weight=1)
            p.add(panneau, weight=1)
            self.nb.add(p, text=titre)
            self.vues[cle] = vue
            self.infos[cle] = info
        self._onglet_langage()
        self._onglet_equivalence()

    def _onglet_langage(self):
        page = tk.Frame(self.nb, bg=SURFACE)
        self.nb.add(page, text="⑥  Langage reconnu")
        tk.Label(page, text="Langage reconnu par l'automate minimal — méthode des équations (cours)",
                 bg=SURFACE, fg=TEXTE, font=(POLICE, 13, "bold"), anchor="w", padx=18, pady=10).pack(fill="x")
        self.lbl_langage = tk.Label(page, text="", bg=PRIMAIRE_PALE, fg=PRIMAIRE_FONCE, font=(MONO, 15, "bold"),
                                    anchor="w", padx=18, pady=10, justify="left")
        self.lbl_langage.pack(fill="x", padx=18)
        info = ScrolledText(page, font=(MONO, 11), wrap="none", bg=CHAMP, fg=TEXTE, relief="flat",
                            borderwidth=0, padx=16, pady=12, highlightthickness=0, selectbackground="#c7d2fe")
        info.pack(fill="both", expand=True, padx=18, pady=12)
        self.infos["langage"] = info

    def _onglet_equivalence(self):
        page = ttk.Frame(self.nb, style="Carte.TFrame", padding=28)
        self.nb.add(page, text="⑦  Équivalence")
        f = ttk.Frame(page, style="Carte.TFrame")
        f.pack(anchor="nw")
        ttk.Label(f, text="Deux expressions définissent-elles le même langage ?", style="Carte.TLabel",
                  font=(POLICE, 15, "bold")).grid(row=0, column=0, columnspan=2, sticky="w", pady=(0, 16))
        self.var_e1 = tk.StringVar(value="(a+b)*")
        self.var_e2 = tk.StringVar(value="(a*b*)*")
        for i, (t, v) in enumerate((("Expression 1", self.var_e1), ("Expression 2", self.var_e2))):
            ttk.Label(f, text=t, style="Doux.TLabel").grid(row=1 + i, column=0, sticky="w", padx=(0, 14))
            ttk.Entry(f, textvariable=v, font=(MONO, 15), width=40).grid(row=1 + i, column=1, sticky="w", pady=5)
        ttk.Button(f, text="⇄  Comparer", style="Accent.TButton", command=self.comparer).grid(
            row=3, column=1, sticky="w", pady=14)
        self.lbl_equiv = tk.Label(f, text="", font=(POLICE, 13), justify="left", bg=SURFACE,
                                  padx=14, pady=10)
        self.lbl_equiv.grid(row=4, column=0, columnspan=2, sticky="w")
        ttk.Label(f, style="Doux.TLabel", text=(
            "Méthode : on construit l'AFD minimal de chaque expression puis on parcourt l'automate\n"
            "produit en largeur ; le premier couple (p, q) avec p final et q non final (ou l'inverse)\n"
            "fournit le plus court mot qui distingue les deux langages.")).grid(
            row=5, column=0, columnspan=2, sticky="w", pady=16)

    def _bas(self):
        carte = _carte(self, fill="x", padx=14, pady=(0, 12), side="bottom")
        cadre = ttk.Frame(carte, style="Carte.TFrame", padding=(14, 10))
        cadre.pack(fill="x")
        ttk.Label(cadre, text="Tester un mot", style="Titre.TLabel").pack(side="left", padx=(0, 12))
        e = ttk.Entry(cadre, textvariable=self.var_mot, font=(MONO, 15), width=20)
        e.pack(side="left", padx=(0, 8), ipady=1)
        e.bind("<Return>", lambda ev: self.tester())
        ttk.Button(cadre, text="✓  Tester", style="Accent.TButton", command=self.tester).pack(side="left")
        ttk.Separator(cadre, orient="vertical").pack(side="left", fill="y", padx=14)
        ttk.Label(cadre, text="Pas à pas", style="Doux.TLabel").pack(side="left", padx=(0, 6))
        for t, d in (("⏮", "debut"), ("◀", -1), ("▶", 1), ("⏭", "fin")):
            ttk.Button(cadre, text=t, width=3, style="Outil.TButton",
                       command=lambda d=d: self.pas(d)).pack(side="left", padx=1)
        self.txt_mot = tk.Text(cadre, height=1, width=20, font=(MONO, 16, "bold"), relief="flat",
                               background=SURFACE, foreground=TEXTE, highlightthickness=0, borderwidth=0)
        self.txt_mot.pack(side="left", padx=12)
        self.txt_mot.tag_configure("lu", foreground="#cbd5e1")
        self.txt_mot.tag_configure("courant", background=COULEUR_ACTIF, foreground=TEXTE)
        self.lbl_resultat = tk.Label(cadre, text="vide = mot ε", font=(POLICE, 11, "bold"), justify="left",
                                     bg=SURFACE, fg=TEXTE_DOUX, padx=14, pady=5)
        self.lbl_resultat.pack(side="left", padx=4)

    def _resultat_neutre(self, texte=""):
        self.lbl_resultat.config(text=texte, bg=SURFACE, fg=TEXTE_DOUX)

    # -- actions -------------------------------------------------------------
    def _inserer(self, s):
        self.entree.insert("insert", s)
        self.entree.focus_set()

    def construire(self):
        source = self.var_expr.get()
        try:
            self.res = construire(source, self.var_methode.get())
        except ErreurSyntaxe as e:
            self.lbl_erreur.config(text=f"⚠ {e.message}\n{e.illustration()}")
            self.lbl_erreur.pack(anchor="w", padx=14, pady=(0, 10))
            self.entree.icursor(e.position)
            self.entree.focus_set()
            return
        self.lbl_erreur.config(text="")
        self.lbl_erreur.pack_forget()
        r = self.res
        self.vues["arbre"].afficher(graphe_arbre(r.ast))
        self.vues["afn"].afficher(graphe_automate(r.afn, prefixe="q"))
        self.vues["sans_eps"].afficher(graphe_automate(r.afn_sans_eps, prefixe="q"))
        self._redessiner_puits()
        self._remplir_infos()
        self.position = 0
        self._resultat_neutre("vide = mot ε")
        self.txt_mot.configure(state="normal")
        self.txt_mot.delete("1.0", "end")
        d = sum(r.durees.values()) * 1000
        self.var_etat.set(f"✓ Construit en {d:.1f} ms   —   " + "  ·  ".join(
            f"{k} : {v}" for k, v in list(r.statistiques().items())[2:]))

    def _redessiner_puits(self):
        """L'AEFD et l'AEFD minimal, avec ou sans l'état puits ∅."""
        if not self.res:
            return
        avec = self.var_puits.get()
        afd = self.res.afd_complet if avec else self.res.afd
        self.vues["afd"].afficher(graphe_automate(afd, prefixe="S"))
        self.vues["min"].afficher(graphe_automate(self.res.afd_min, cacher_puits=not avec))

    _redessiner_min = _redessiner_puits

    def _ecrire(self, cle, texte):
        t = self.infos[cle]
        t.configure(state="normal")
        t.delete("1.0", "end")
        t.insert("1.0", texte)
        t.configure(state="disabled")

    @staticmethod
    def _quintuplet(etats, alphabet, initial, finals, prefixe):
        def ens(xs):
            return "{" + ", ".join(f"{prefixe}{q}" for q in sorted(xs)) + "}"
        return [f"  A = {{{', '.join(sorted(alphabet))}}}", f"  Q = {ens(etats)}",
                f"  I = {ens([initial])}", f"  F = {ens(finals)}"]

    def _remplir_infos(self):
        r = self.res
        sym = sorted(r.afn.alphabet)
        stats = "\n".join(f"{k} :\n    {v}" for k, v in r.statistiques().items())
        self._ecrire("arbre", f"Expression analysée (notation du cours) :\n    {r.ast.texte()}\n\n{stats}\n\n"
                              "Priorités : * ⁺ ?  >  concaténation  >  + (union)\n\n"
                              "Survolez un nœud pour voir sa sous-expression.")

        # Thompson : AEFND-ε
        L = ["Algorithme de Thompson → AEFND avec transitions vides (AFN-ε)", "",
             "Règles (TD2) :",
             "  1. symbole a   : i --a--> f",
             "  2. union R+S   : i --ε--> iR, i --ε--> iS, fR --ε--> f, fS --ε--> f",
             "  3. concat. RS  : fR --ε--> iS",
             "  4. étoile R*   : i --ε--> iR, i --ε--> f, fR --ε--> iR, fR --ε--> f",
             "", "Construction (sous-expressions, de l'intérieur vers l'extérieur) :"]
        L += [f"  {e}" for e in r.journal_thompson]
        L += ["", f"Automate (Q, A, E, I, F) — {len(r.afn.etats)} états :"]
        L += self._quintuplet(r.afn.etats, r.afn.alphabet, r.afn.initial, r.afn.finals, "q")
        L += ["  E :"] + [f"    q{p:<3} --{'ε' if a is None else a}--> q{q}" for p, a, q in r.afn.transitions()]
        self._ecrire("afn", "\n".join(L))

        # élimination des ε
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
        L += self._quintuplet(s.etats, s.alphabet, s.initial, s.finals, "q")
        self._ecrire("sans_eps", "\n".join(L))

        # déterminisation
        self._ecrire("afd", "\n".join(explication_determinisation(r.afd, r.table, s)))

        # minimisation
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
        self._ecrire("min", "\n".join(L))

        # langage reconnu
        expr, etapes = langage_reconnu(m)
        texte = expr.texte() if expr is not None else "∅"
        try:
            ok, _ = equivalents(construire(texte).afd_min, m)
        except ErreurSyntaxe:
            ok = False
        self.lbl_langage.config(text=f"L = {texte}\n" + (
            "✔ vérifié : même langage que l'expression de départ " + r.ast.texte() if ok
            else "⚠ vérification impossible"))
        self._ecrire("langage", "\n".join(etapes))

    def tester(self):
        if not self.res:
            return
        self.position = len(self.var_mot.get())
        self._montrer_pas()

    def pas(self, d):
        if not self.res:
            return
        n = len(self.var_mot.get())
        if d == "debut":
            self.position = 0
        elif d == "fin":
            self.position = n
        else:
            self.position = max(0, min(n, self.position + d))
        self._montrer_pas()

    def _montrer_pas(self):
        r, mot, i = self.res, self.var_mot.get(), self.position
        inconnus = set(mot) - r.afn.alphabet
        prefixe = mot[:i]
        ens_afn = r.afn.trace(prefixe)[-1]
        ens_se = r.afn_sans_eps.trace(prefixe)[-1]
        q_afd = r.afd.trace(prefixe)[-1]
        q_min = r.afd_min.trace(prefixe)[-1]
        fini = i == len(mot)
        couleur = COULEUR_ACTIF
        if fini:
            couleur = COULEUR_ACCEPTE if r.afd_min.accepte(mot) else COULEUR_REJETE
        cacher = not self.var_puits.get()
        self.vues["afn"].surligner({str(q) for q in ens_afn}, couleur)
        self.vues["sans_eps"].surligner({str(q) for q in ens_se}, couleur)
        puits_afd = r.afd_complet.puits
        if q_afd is None:
            actif_afd = set() if cacher or puits_afd is None else {str(puits_afd)}
        else:
            actif_afd = {str(q_afd)}
        self.vues["afd"].surligner(actif_afd, couleur)
        self.vues["min"].surligner(set() if q_min is None or (cacher and q_min == r.afd_min.puits)
                                   else {str(q_min)}, couleur)
        # affichage du mot avec la position de lecture
        self.txt_mot.configure(state="normal")
        self.txt_mot.delete("1.0", "end")
        self.txt_mot.insert("1.0", mot if mot else "ε")
        if mot and not fini:
            self.txt_mot.tag_add("lu", "1.0", f"1.{i}")
            if i < len(mot):
                self.txt_mot.tag_add("courant", f"1.{i}", f"1.{i + 1}")
        self.txt_mot.configure(state="disabled")
        etat_afd = f"S{puits_afd} = ∅ (puits)" if q_afd is None else f"S{q_afd}"
        etat_min = str(q_min) + (" (puits)" if q_min == r.afd_min.puits else "")
        detail = (f"lu : {prefixe or 'ε'}   |   AEFND-ε : {nom_etats(ens_afn)}   "
                  f"|   AEFND : {nom_etats(ens_se)}   |   AEFD : {etat_afd}   |   minimal : {etat_min}")
        if fini:
            verdicts = r.tester(mot)
            ok = verdicts["AFD minimal"]
            accord = "" if len(set(verdicts.values())) == 1 else "  (désaccord !)"
            texte = ("✔  ACCEPTÉ" if ok else "✘  REJETÉ") + accord
            if inconnus:
                texte += f"  — hors alphabet : {', '.join(sorted(inconnus))}"
            self.lbl_resultat.config(text=texte, bg=SUCCES_FOND if ok else ECHEC_FOND,
                                     fg=SUCCES_TEXTE if ok else ECHEC_TEXTE)
        else:
            self.lbl_resultat.config(text=f"pas {i} / {len(mot)}", bg="#fef9c3", fg="#854d0e")
        self.var_etat.set(detail)

    def comparer(self):
        try:
            r1 = construire(self.var_e1.get())
            r2 = construire(self.var_e2.get())
        except ErreurSyntaxe as e:
            self.lbl_equiv.config(text=f"⚠ Erreur de syntaxe : {e.message}\n{e.illustration()}",
                                  fg=ECHEC_TEXTE, bg=ECHEC_FOND, font=(MONO, 12))
            return
        ok, contre = equivalents(r1.afd_min, r2.afd_min)
        if ok:
            self.lbl_equiv.config(fg=SUCCES_TEXTE, bg=SUCCES_FOND, font=(POLICE, 13, "bold"),
                                  text=f"✔  Équivalentes : même AEFD minimal ({len(r1.afd_min.etats)} états).")
        else:
            dans = "la 1re" if r1.afd_min.accepte(contre) else "la 2e"
            self.lbl_equiv.config(fg=ECHEC_TEXTE, bg=ECHEC_FOND, font=(POLICE, 13, "bold"),
                                  text=f"✘  Non équivalentes. Plus court mot distinguant : "
                                       f"« {contre or 'ε'} » (reconnu seulement par {dans}).")

    def exporter(self):
        if not self.res:
            return
        idx = self.nb.index("current")
        cles = ["arbre", "afn", "sans_eps", "afd", "min"]
        if idx >= len(cles):
            return
        cle = cles[idx]
        types = [("PostScript", "*.ps"), ("DOT (Graphviz)", "*.dot")]
        if graphviz_disponible():
            types = [("PNG", "*.png"), ("PDF", "*.pdf"), ("SVG", "*.svg")] + types
        chemin = filedialog.asksaveasfilename(title="Exporter", filetypes=types,
                                              defaultextension=types[0][1][1:], initialfile=cle)
        if not chemin:
            return
        r = self.res
        dot = {"arbre": lambda: arbre_vers_dot(r.ast),
               "afn": lambda: vers_dot(r.afn, "AEFND-ε (Thompson)", prefixe="q"),
               "sans_eps": lambda: vers_dot(r.afn_sans_eps, "AEFND sans transitions vides", prefixe="q"),
               "afd": lambda: vers_dot(r.afd_complet if self.var_puits.get() else r.afd, "AEFD",
                                       afficher_noms=True, prefixe="S"),
               "min": lambda: vers_dot(r.afd_min, "AEFD minimal", afficher_noms=True,
                                       cacher_puits=not self.var_puits.get())}[cle]()
        ext = chemin.rsplit(".", 1)[-1].lower()
        try:
            if ext == "ps":
                self.vues[cle].postscript(chemin)
            elif ext == "dot":
                with open(chemin, "w", encoding="utf-8") as f:
                    f.write(dot)
            else:
                rendre(dot, chemin, ext)
            self.var_etat.set(f"Exporté : {chemin}")
        except Exception as e:  # noqa: BLE001
            messagebox.showerror("Export impossible", str(e))

    def aide_syntaxe(self):
        messagebox.showinfo("Syntaxe (notation du cours)", (
            "a, b, 0, 1…   symbole\n"
            "ε              mot vide\n"
            "∅              langage vide\n"
            "r*             fermeture (étoile de Kleene)\n"
            "rs  ou  r.s    concaténation\n"
            "r+s            alternative (union), ex. (a+b)*ab\n\n"
            "Extensions :\n"
            "r⁺             au moins une fois (= rr*), ex. 0⁺1\n"
            "r?             optionnel (= r+ε)\n"
            "r|s            autre écriture de l'union\n"
            "\\+  \\*  \\(     caractère spécial pris comme symbole\n\n"
            "Priorités : * ⁺ ?  >  concaténation  >  +\n"
            "Les espaces sont ignorés."))


def lancer(expression: str = ""):
    Application(expression).mainloop()


if __name__ == "__main__":
    lancer()
