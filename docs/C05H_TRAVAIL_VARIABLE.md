# C05h — Travail, taux datés, ressources et groupe mixte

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

Le groupe mixte et sa reprise facultative sont décrits ci-dessous. Le taux est fourni par l'hôte ;
aucune règle d'affectation de travailleurs, d'alimentation ou de rendement physique.
Les exemples de jeu sont conservés séparément dans le répertoire d'utilisations.

## Raccord facultatif C05h.3

`ResourceActivity` accepte désormais un `Activity` à durée fixe ou un
`WorkActivity` prêt, avec la même définition des actions `StageAction`.
L'état de ressources reste unique, les tickets et transformations suivent
exactement C05e. Le nouveau `prepare_rate(rate, at=...)` prépare d'abord
les jalons dus sous l'ancien taux, puis le nouveau taux. Un refus, même au
dernier jalon, ne fournit aucun résultat à adopter, ni date, ni taux, ni
débit, ni effet. Les acquis d'une opération antérieure restent intacts.
Les propositions sont liées à leur source ; la lecture ne les adopte pas.

Un taux nul conserve les engagements comme une pause, mais ne change pas
le mode running. Une annulation libère seulement les allocations restantes.
Les actions à date égale suivent l'ordre des étapes ; le taux n'est pas
recalculé à l'intérieur d'un même tic. Si le résultat d'un jalon modifie
les conditions du taux, l'hôte avance jusqu'à la prochaine échéance et
propose un nouveau taux sur cette frontière réglée. Un appel plus large
suppose les conditions valables pour toute sa durée. Les règles d'effet
doivent rester pures. Ni débit proportionnel au taux, ni allocation de
personnes, ni alimentation physique ne sont déduits.

L'ancien profil ne reçoit pas de taux : `prepare_rate` le refuse avec
`fixed_duration`. Les deux profils sont utilisables séparément ou dans le groupe mixte ;
ne pas créer deux propriétaires indépendants des mêmes ressources. Les [tests de composition](../tests/test_work_resources.py)
exercent les modifications de taux, les refus tardifs, les engagements,
les budgets et l'équivalence avec le profil à durée fixe au taux un.

## C05h.4 — Groupe mixte et conservation

`ActivityGroup.prepare_add` accepte une définition fixe ou une WorkDefinition,
avec un taux initial optionnel (défaut 1 pour le travail). Un taux explicite
sur une définition fixe est refusé. `prepare_rate(handle, rate)` règle la
progression sous l'ancien taux jusqu'à la frontière courante, déjà réglée par
le groupe, puis modifie la prochaine échéance. Le taux nul conserve la tâche
et son ticket sans échéance ; la pause est distincte.

`read(handle)` expose elapsed pour le profil fixe et acquired/rate pour le
profil de travail (elapsed=None). Le progrès est une fraction sans unité ;
les quantités de travail ne sont jamais présentées comme du temps. Les deux
profils utilisent la même horloge, une seule autorité de ressources et un tas
d'échéances. Aucun travail par tic ; prévalidation du budget total et ordre
date/rang/étape inchangés. Le jeu doit présenter les changements de conditions
à leur date, en avançant d'abord jusqu'à la frontière correspondante. Aucun
ajustement automatique du taux par les effets.

La sauvegarde C05g v1 reste identique pour les groupes sans travail variable.
Si un travail variable est retenu, le format de groupe v2 porte un modèle
distinct et un schéma de chronologie noyau.work-activity v1, avec définition
d'unité, seuils, quantité acquise, taux, curseur, dates et mode. Les profils
sont contrôlés conjointement avec les références et les tickets, sans
rejouer les jalons. Les budgets du receveur restent applicables. Les anciens
handles et plans sont étrangers à la nouvelle lignée. Abandonner les
intentions dans la copie libère les reliquats sans toucher aux acquis ;
une copie vide est de nouveau v1. Aucun historique de taux n'est requis :
la validation contrôle la cohérence actuelle, pas la provenance historique
du taux ou des travaux. Un ancien lecteur refuse v2 ; aucune migration
silencieuse. Pas de sauvegarde mondiale ou stockage résistant aux pannes.
Les limites entières du profil C05h et les coûts de copies C05f/g demeurent.
