"""La date où la partie commence, écrite ici et nulle part ailleurs.

Tout le reste s'en déduit : le mois où s'arrête l'histoire du monde avant la partie, l'âge des gens, la place des planètes,
le départ de la première nef. Pour commencer un autre jour, il suffit de changer DEPART.
Une partie enregistrée garde sa propre date : elle est écrite dans sa sauvegarde.
"""

ORIGINE = 2145             # l'histoire du monde se compte en mois depuis janvier de cette année-là
DEPART = (2156, 10)        # année, mois : octobre 2156, quand la route de Mars vient de s'ouvrir
AVANT_LES_VRAIES_PLACES = 120   # mois de départ des parties enregistrées avant que la date n'y soit écrite : janvier 2155


def mois(annee, numero=1):
    """Le rang d'un mois dans l'histoire du monde."""
    return (annee - ORIGINE) * 12 + numero - 1


MOIS_DE_DEPART = mois(*DEPART)
ANNEE_DE_DEPART = DEPART[0] + (DEPART[1] - 1) / 12
