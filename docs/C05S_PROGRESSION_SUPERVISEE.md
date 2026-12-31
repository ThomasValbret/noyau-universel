# C05s — Avancer jusqu’aux prochaines frontières utiles

31 décembre 2026. Base KEEP C05r : `4144eadbbe87dd8e592874e9115594f728ff4f34`.
Ce contrat décrit le composant ; les exécutions effectivement obtenues sont consignées dans le [reçu](../receipts/c05s-2026-12-31.json), puis dans la PR pour sa tête exacte et sa fusion.

## Une composition consommatrice, pas un moteur global

`noyau.supervised_progress` utilise les avances natives de `ConditionedAssignments` et la supervision C05r. Il ne possède aucun stock, aucune file de rapports, aucune horloge supplémentaire. Son absence ne change rien aux moteurs historiques.

Une `ProgressRequest` déclare une cible, éventuellement la première frontière extérieure connue de l’hôte, et des budgets. Une `SupervisionPolicy` conserve les règles explicites C05r par occurrence. Le consommateur choisit le premier instant pertinent parmi le prochain jalon de tout le groupe, le prochain changement de validité d’une condition surveillée active, la frontière extérieure et la cible. Il ne balaie pas les micro-tics.

Les échéances de la file d’admission ne sont pas incluses : ce composant ne fait aucun arbitrage, démarrage, reprise ni changement de moyens. L’application doit fournir une frontière extérieure si elle souhaite réexaminer cette file à une date donnée. Aucun événement extérieur n’est deviné.

## Ordre explicite à une même date

Au présent, une frontière extérieure déjà atteinte rend immédiatement la main à l’hôte. Sinon, la supervision du présent précède toute nouvelle avance : une pause nécessaire maintenant n’est pas différée jusqu’à une expiration future.

À une frontière future : les jalons natifs sont réglés d’abord, dans leur ordre historique ; si une frontière extérieure est annoncée à cette date, le composant s’arrête sans superviser cette nouvelle date ; sinon, C05r supervise l’état atteint. Les jalons déjà acquis ne sont jamais antidatés ou effacés. Une fin d’activité au même instant que l’expiration reste une fin, pas une annulation.

Ce profil conserve le règlement inclusif historique des jalons. Il ne fournit pas un ordre alternatif « événement extérieur avant jalon ». Un client qui en a besoin doit définir une autre composition, sans prétendre que ce profil l’assure.

`ExternalBoundary(id, at)` est seulement un rendez-vous avec l’application. Ce n’est ni un rapport reçu, ni un événement exécuté, ni une preuve de connaissance, ni une permission. Après retour, l’hôte traite réellement ses entrées, choisit ses jugements et adopte les changements par leurs chemins existants. Il retire ou remplace ensuite la frontière dans une nouvelle demande. Répéter une demande dont la frontière est au présent rend encore la main : aucun acquittement ni dédoublonnage durable n’est inventé.

## Lire, préparer, adopter et installer

```python
from examples.supervised_work import make_owner
from noyau.activity_supervision import WorkGuard, SupervisionPolicy
from noyau.supervised_progress import (
    ProgressRequest, inspect_progress, prepare_progress, adopt_progress,
)

owner, handle = make_owner()  # tic 1, un premier produit déjà acquis
policy = SupervisionPolicy([WorkGuard(handle, ["g"], "cancel", "pause")])
request = ProgressRequest(owner.conditions.clock.instant(8))
reading = inspect_progress(owner, policy, request)
assert reading.next_at.ticks == 2
plan = prepare_progress(owner, policy, request)
assert plan.accepted and plan.reason == "supervision"
assert plan.reached_at.ticks == 2 and not plan.complete
assert owner.now.ticks == 1  # la préparation n’a rien installé
owner = adopt_progress(owner, plan, policy=policy, request=request)
assert owner.now.ticks == 2
assert owner.group.read(handle).mode == "paused"
```

L’inspection est passive et ne promet pas que les coûts matériels ou les budgets permettront l’avance. La préparation construit un candidat privé. L’adoption retourne ce candidat sans relire les conditions ni rejouer les effets. L’hôte doit sérialiser la vérification des références réellement courantes — état, politique et demande —, l’adoption et l’installation de l’état retourné.

Une nouvelle demande, même de contenu égal, ou une politique reconstruite rendent l’ancien plan non adoptable. Modifier la cible, la prochaine entrée extérieure ou les budgets impose donc une nouvelle préparation. Passer volontairement une ancienne référence comme courante ne protège pas d’un hôte défectueux. Aucune authentification réseau, transaction distribuée ou synchronisation inter-propriétaires n’est fournie.

## Sorties distinctes

| `reason` d’un candidat accepté | Sens |
| --- | --- |
| `target` | Cible atteinte, supervision de cette frontière terminée sans contrôle modifiant ; `complete=True` |
| `supervision` | Une passe C05r de pause/annulation a été préparée ; arrêt pour laisser l’application réagir |
| `external` | Rendez-vous extérieur atteint ; la supervision de cette date attend son traitement par l’hôte |
| `frontier_budget` | Nombre maximal d’avances vers des frontières futures atteint ; candidat partiel à la dernière date complètement supervisée |

`target_reached` indique uniquement l’égalité avec la date cible. Il peut être vrai avec `complete=False`, par exemple lorsque l’événement extérieur tombe exactement à cette date. `supervision_pending` distingue cette remise à l’hôte d’une frontière déjà contrôlée. `reached_at` décrit la date du candidat **après adoption et installation**, pas une avance déjà réalisée pendant la préparation.

Un refus natif de matière, de temps, de contrôle ou de budget d’événements rend **toute la préparation non adoptable** : `result=None`, `frontiers=()`, `reached_at=source.now`. `attempted_at` est la date tentée, pas une date acquise. Une exception native remonte sans publication. Il n’existe aucun préfixe caché que l’hôte pourrait confondre avec un succès. Les états adoptés avant cet appel ne sont pas annulés.

Cette distinction est volontaire : la limite de frontières est un point de rendement propre de la composition ; une opération native refusée n’est pas transformée en réussite partielle. Pour conserver des étapes antérieures face à un refus ultérieur, l’hôte doit les préparer et les adopter dans des appels séparés, explicitement.

## Budgets et effets

`ProgressLimits.max_frontiers` compte les dates futures atteintes, au maximum 1 024, auxquelles s’ajoute un contrôle initial du présent. Zéro interdit toute avance mais permet encore une pause/annulation au présent, dans le budget de supervision. `max_events` est partagé par toutes les avances natives du même appel ; il n’est pas renouvelé à chaque frontière. Plusieurs jalons de même date sont réglés ensemble ou refusés, jamais tronqués pour tenir dans le budget.

Les `SupervisionLimits` bornent chaque vérification C05r. Une seule passe de contrôles modifiants est possible, puisqu’elle interrompt la progression. Les rapports locaux sont bornés et jetables, pas un historique persistant. Les copies, projections de conditions et validations internes des anciens moteurs conservent leurs coûts dépendants de la taille des propriétaires : les budgets ne sont ni un chronomètre ni une preuve de complexité constante.

Les fonctions d’effet natives peuvent être appelées pendant une préparation ultérieurement refusée. Elles doivent respecter leur contrat historique de calcul pur sur candidat ; aucun rollback d’écriture réseau, fichier ou autre effet extérieur n’est promis. Une répétition d’adoption sur la source retourne le même résultat sans réexécution, mais ce mécanisme local ne constitue pas un registre durable de commandes.

## Conservation, reprise et visibilité

Les produits, travaux et engagements sont ceux des propriétaires existants. Une pause suit `hold`/`release` pour les moyens et conserve la matière réservée ; l’annulation libère les reliquats sans rembourser. Aucun travail libéré ne démarre et aucun jugement redevenu vrai ne reprend automatiquement une tâche.

Les sauvegardes C05m existantes conservent l’état réellement atteint. Elles ne conservent ni cette demande d’avance, ni la frontière extérieure, ni la politique C05r. Après chargement, l’hôte reconstruit explicitement sa politique avec les nouveaux handles et choisit une nouvelle demande. Un état restauré n’est pas une preuve que les entrées extérieures ont été reçues ou traitées.

Les diagnostics n’ont pas de propriétaire ni de handle de commande, mais contiennent des noms et des raisons internes. Ce ne sont pas des vues publiques C05o, des reçus réseau ou des permissions ; ne pas les afficher directement au joueur sans divulgation adaptée.

## Exemple technique et limite ludique

Exécuter `python -m examples.bounded_supervision`. Le programme réutilise le petit stock C05r : au tic 1, 8 unités de matière restent présentes et 1 produit est acquis. L’expiration arrête la branche supervisée au tic 2 ; une limite de zéro avance reste au tic 1 ; une frontière extérieure rend la main au tic 2 sans suspendre immédiatement. Dans cette dernière branche, une déclaration nouvelle explicitement adoptée permet ensuite d’atteindre le tic 8 avec 6 unités restantes, 2 produits et aucun engagement. Ce renouvellement est une déclaration de l’hôte, pas une réception C03b simulée par le marqueur.

Les nombres sont des conventions techniques. L’idée U20 « accélérer le temps sans dépasser un moment de décision » reste conceptuelle : dans un atelier, le jeu peut rendre la main au renouvellement d’une inspection ou à un rapport attendu, sans exiger une surveillance tic par tic du joueur. Interface, événements métier et plaisir humain ne sont pas fournis par cette brique.

Livraison source, bibliothèque standard, aucun GPU, aucune nouvelle wheel ni modification de version. Aucun benchmark publié relancé, aucune qualification Chromebook/ARM64 ni essai humain.

Voir le [plan](PLAN_C05S_ET_SUITES.md), le [catalogue](../catalogue/c05s.json), l’[exemple](../examples/bounded_supervision.py), le [contrat C05r](C05R_SUPERVISION_ACTIVITES.md) et le [reçu](../receipts/c05s-2026-12-31.json).
