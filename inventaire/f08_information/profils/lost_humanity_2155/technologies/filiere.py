"""La filière de propulsion : chaque mode dérive d'un autre, des fusées qui volent aux moteurs que l'on n'a fait que calculer.

L'arbre (donnees/02_propulsion.txt) dit ce qu'il faut savoir avant. Ici, on dit de quel moteur vient chaque moteur, à quelle vitesse
part son jet et ce que l'on en a vraiment vu. Rien de tout cela n'accélère le vaisseau : seuls comptent la pièce montée et son poids.
"""
from dataclasses import dataclass
from functools import lru_cache

from .catalogue import DONNEES, FILIERES, TECHNOS

ETATS = {"vole": "a déjà volé", "essaye": "essayé au sol", "etudie": "projet chiffré", "papier": "calcul seul"}
LUMIERE = 299792.458   # km/s


@dataclass(frozen=True)
class Mode:
    id: str
    famille: str
    parents: tuple      # chaque élément est un tuple d'alternatives, comme les prérequis de l'arbre
    jet: tuple | None   # km/s, (au moins, au plus)
    etat: str
    source: str


def _lire():
    modes, famille = {}, ""
    for ligne in (DONNEES / "filiere_propulsion.cfg").read_text(encoding="utf-8").splitlines():
        if ligne.startswith("["):
            famille = ligne.strip("[] ")
        elif ligne.strip() and not ligne.startswith("#"):
            id_, parents, jet, etat, source = (x.strip() for x in ligne.split("|"))
            if id_ in modes or id_ not in TECHNOS or etat not in ETATS:
                raise ValueError(f"filiere_propulsion.cfg, ligne illisible : {ligne}")
            bornes = None if jet == "-" else tuple(float(x) for x in jet.split("-"))
            modes[id_] = Mode(id_, famille, () if parents == "-" else tuple(tuple(x.strip().split("/")) for x in parents.split(",")), bornes and (bornes[0], bornes[-1]), etat, source)
    return modes


MODES = _lire()


@lru_cache(maxsize=None)
def amont(id_):
    """Tout ce qui peut précéder une technologie, quelle que soit la partie."""
    return frozenset(x for g in TECHNOS[id_].requis for a in g for x in (a, *amont(a)))


def ancetres(id_):
    """Les modes dont celui-ci descend, quelle que soit la partie."""
    r = set()
    for x in (x for g in MODES[id_].parents for x in g):
        r |= {x} | ancetres(x)
    return r


@lru_cache(maxsize=1)
def liees():
    """Ce qui touche à la propulsion, de près ou de loin : les modes, ce qui y mène, ce qui améliore leurs pièces, et tout ce qui allège."""
    from .generiques import MOTEURS
    mene = {x for m in MODES for x in amont(m)}
    ameliore = {t.id for t in TECHNOS.values() if any(k.partition(".")[0] in MOTEURS or k == "autonomie_ergols" and t.domaine in FILIERES["energie"][1] for k in t.vaisseau)}
    return frozenset({*MODES} | mene | ameliore | allegent())


@lru_cache(maxsize=1)
def allegent():
    """Les technologies qui retirent du poids à une pièce, ou à tout le vaisseau."""
    return frozenset(t.id for t in TECHNOS.values() if any(v < 0 and (k == "masse" or k.endswith((".masse", ".densite"))) for k, v in t.vaisseau.items()))


def dire_jet(mode):
    if not mode.jet:
        return ""
    ecrire = lambda v: f"{v:,.0f}".replace(",", " ") if v >= 100 or v == int(v) else f"{v:g}".replace(".", ",")
    a, b = mode.jet
    if b > LUMIERE / 10:
        return f"{b / LUMIERE:.0%} de la lumière" if a == b else f"de {a / LUMIERE:.0%} à {b / LUMIERE:.0%} de la lumière"
    return (ecrire(a) if a == b else f"de {ecrire(a)} à {ecrire(b)}") + " km/s"


def ecran(arbre=None, connues=()):
    """La filière, famille par famille. arbre : la partie, pour dire quelle voie elle a retenue. connues : ce que le monde sait déjà faire."""
    lignes, famille = [], None
    for m in MODES.values():
        if m.famille != famille:
            famille = m.famille
            lignes.append(famille.upper())
        requis = arbre.ancetres(m.id) if arbre else ()
        parents = [next((x for x in g if x in requis), g[0]) if arbre else "/".join(g) for g in m.parents]
        noms = " et ".join(" ou ".join(TECHNOS[x].nom for x in p.split("/")) for p in parents)
        su = "connu" if m.id in connues else "fermé dans cette partie" if arbre and m.id in arbre.fermees else "à découvrir"
        lignes.append(f"  {TECHNOS[m.id].nom} : {', '.join(x for x in (f'vient de {noms}' if noms else '', dire_jet(m), ETATS[m.etat], su if arbre else '') if x)}.")
    return "\n".join(lignes)
