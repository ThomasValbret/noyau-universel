# C05h.1–2 — Travail et taux datés

Première tranche autonome du lot C05h. Le profil C05e à durée fixe reste inchangé.
Le travail est compté en quanta entiers dans une unité nommée par la définition.
Le taux est un entier non négatif de quanta par tic logique ; une unité plus fine
permet de représenter des taux inférieurs à un quantum ancien par tic.
Aucune conversion physique, productivité ou consommation implicite.

Les seuils sont cumulatifs. Le jalon apparaît au premier tic entier qui atteint
son seuil, dans l'ordre des étapes si plusieurs seuils sont franchis ensemble.
Les étapes nulles au début sont réglées au démarrage, même à taux nul.
Le surplus au dernier tic est écarté ; il ne finance pas une autre activité.
Un changement de taux règle d'abord l'intervalle antérieur avec l'ancien taux,
puis applique le nouveau. Une pause conserve le taux configuré mais suspend
l'accumulation. Un taux nul est distinct d'une pause. Aucun calcul par tic,
aucun historique obligatoire. Les propositions restent liées à leur source.

L'hôte choisit le quantum et l'horloge. Les bornes int64 portent sur les valeurs
publiques et la date de fin prévisible, pas les produits intermédiaires Python.
Un refus de budget ne publie ni progression ni jalons.
Le profil ne traite pas de travail fractionnaire sous le quantum choisi.

Limites : C05h.3 (coût/effet aux jalons et ressources) et C05h.4 (groupe mixte,
reprise facultative) restent à réaliser. Ne pas injecter WorkActivity dans
ActivityGroup C05f ni dans son checkpoint C05g. Le taux est fourni par l'hôte ;
aucune règle d'affectation de travailleurs, d'alimentation ou de rendement physique.
Les exemples de jeu sont conservés séparément dans le répertoire d'utilisations.
