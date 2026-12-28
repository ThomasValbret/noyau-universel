# C05e — Activités dans le temps

Profil expérimental `0.1.0a23`. Ce lot relie les dates à des opérations utiles sans imposer un agent, un moteur graphique, un lieu ou une sauvegarde. Il ne fait pas tourner chaque objet à chaque tic : une définition prépare ses bornes et une avance ne visite que les jalons franchis.

## Convention livrée

Une `ActivityDefinition` contient une horloge, une identité de définition, une version et des `Stage(id, duration)` ordonnés. La durée d'une étape est du **temps actif supplémentaire** ; ce n'est pas une date absolue. Chaque étape terminée émet un `Milestone(index, stage, at)` à sa date réelle. Les étapes de durée nulle sont explicites, notamment pour payer ou produire au démarrage. Plusieurs jalons à la même date gardent l'ordre fourni.

`Activity` représente une occurrence locale : modes `ready`, `running`, `paused`, `completed`, `cancelled`, date courante, tics actifs consommés, prochain indice, dates de début et de fin. Les définitions et index sont partagés ; aucun journal de commandes ni historique de positions n'est conservé. Une durée peut être une convention ludique. Le noyau n'invente aucune correspondance avec du travail humain, une énergie ou une vitesse de machine.

Les méthodes `prepare_start`, `prepare_advance`, `prepare_pause`, `prepare_resume`, `prepare_cancel` retournent des propositions locales. L'hôte sérialise l'adoption : `activity = activity.commit(plan)`. Une lecture ne fait pas avancer le monde. `next_event_at` donne la prochaine échéance pendant l'exécution ; le moteur hôte peut s'y arrêter, sans installer l'ordonnanceur C01. Les modes inactifs n'ont pas d'échéance.

```python
from noyau.activities import Activity, ActivityDefinition, Stage
from noyau.contracts import StableId
from noyau.temporal import Clock

clock = Clock(StableId("demo", "time"), StableId("demo", "epoch"))
spec = ActivityDefinition("two-steps", clock, [
    Stage("first", clock.duration(3)), Stage("finished", clock.duration(7)),
])
work = Activity(spec)
work = work.commit(work.prepare_start())
work = work.commit(work.prepare_pause(at=clock.instant(4)))
assert work.elapsed == 4 and work.cursor == 1
work = work.commit(work.prepare_resume(at=clock.instant(20)))
assert work.next_event_at == clock.instant(26)
plan = work.prepare_advance(clock.instant(100))
assert [(e.stage, e.at.ticks) for e in plan.events] == [("finished", 26)]
work = work.commit(plan)
assert work.finished_at == clock.instant(26) and work.now == clock.instant(100)
```

Une commande datée traite d'abord les jalons dus, puis la pause ou l'annulation. La fin à la même date prime sur une annulation. Une annulation future peut donc produire des résultats intermédiaires ; pour abandonner sans avancer, annuler à la date courante déjà validée. Une pause fige le temps actif et garde les engagements. Une reprise conserve les étapes calculées, sans refaire le passé. Les dates, sommes de durées et révisions restent dans le domaine entier déclaré par F00/F01.

## Ressources : réserver, consommer, produire

`ResourceActivity` est l'adaptateur facultatif de [C05d](C05D_TRANSFORMATIONS_ET_EFFETS.md). Il prend une `Activity` encore `ready`, un `ResourceState`, et des `StageAction` indexées par étape. Il possède ensuite le **seul état courant composé** ; ses sous-états ne sont pas des écrivains indépendants.

Une action contient une recette déjà définie, ses liaisons et frontières, son nombre de lots et, facultativement, une `EffectRule` pure. La règle reçoit un payload composé de `activity`, `stage`, `index`, `at` (date portable) et `input` (paramètre déclaré). Elle retourne les mêmes `Accept`/`Reject` que C05d. Aucune lecture du temps réel ni écriture extérieure n'est organisée par cet adaptateur.

Deux financements explicites : `available` prélève uniquement les unités libres au jalon ; `reserved` utilise uniquement le ticket de cette activité, sans jamais se rabattre sur les unités libres. Les `claims` facultatives sont réservées ensemble au démarrage. Cela n'est ni un prélèvement ni une réservation de capacité de destination. Les opérations sans entrée matérielle n'ont pas besoin d'un ticket vivant.

```python
from noyau.activities import Activity, ActivityDefinition, Stage
from noyau.commands import Accept
from noyau.contracts import StableId
from noyau.reservations import Claim, ReservationBook
from noyau.resource_actions import EffectRule, ResourceState
from noyau.resource_activities import ResourceActivity, StageAction
from noyau.stocks import ResourceKind, StockBin, StockBook
from noyau.temporal import Clock
from noyau.transformations import BalanceLaw, Recipe, ResourcePort

clock = Clock(StableId("demo", "time"), StableId("demo", "epoch"))
spec = ActivityDefinition("production", clock, [
    Stage("piece-1", clock.duration(5)), Stage("piece-2", clock.duration(5)),
])
stock = StockBook([ResourceKind("raw", "unit"), ResourceKind("piece", "unit")], [
    StockBin("source", "raw", 12, 100), StockBin("output", "piece", 0, 100),
])
recipe = Recipe("one-piece", 1, [ResourcePort("in", "raw", 5)],
                [ResourcePort("out", "piece", 1)],
                balances=[BalanceLaw("declared-mass", "u", {"raw": 1, "piece": 5})])
def effect(data, payload, resource_plan):
    data["finished"] += 1
    return Accept(data, {"at": payload["at"]})
action = StageAction(recipe, {"in": "source", "out": "output"}, funding="reserved",
                     rule=EffectRule("count-completed", 1, effect))
job = ResourceActivity(Activity(spec), ResourceState(ReservationBook(stock), {"finished": 0}),
                       {"piece-1": action, "piece-2": action},
                       claims=[Claim("source", 10)], reservation_id="task")
job = job.commit(job.prepare_start())
assert job.state.resources.available("source") == 2
job = job.commit(job.prepare_advance(clock.instant(5)))
assert job.state.resources.stock.bin("source").quantity == 7
assert job.state.resources.reserved("source") == 5
job = job.commit(job.prepare_cancel(at=clock.instant(7)))
assert job.state.resources.stock.bin("output").quantity == 1
assert job.state.resources.available("source") == 7
assert job.state.data["finished"] == 1 and job.ticket is None
```

L'annulation libère le reliquat sans rembourser ce qui a été réellement consommé ou supprimer un produit déjà engagé. La fin libère aussi un éventuel surplus de réservation. Payer au début se décrit par une première étape de durée nulle ; payer à la fin par une action sur le dernier jalon. Un travail en cours matériel doit être une ressource déclarée (entrée d'une recette suivante), pas une matière inventée par la jauge de progression. Une action peut consommer une matière réservée, une suivante utiliser un produit intermédiaire disponible ; le choix de financement est propre à chaque `StageAction`.

Une activité sans ressources peut utiliser `ResourceState(None, data)` et des actions à règle seulement. Une activité sans effet peut utiliser le module temporel seul. L'activité n'impose ni représentation physique, ni coordonnées, ni réseaux, ni individus.

## Refus et synchronisation

Chaque avance prépare tous les jalons franchis dans leur ordre. Le temps, les stocks, les allocations et les effets sont publiés ensemble. Un refus tardif ne publie **aucun préfixe de cette avance**. Il ne défait pas les avances antérieurement engagées. Le plan refusé expose une raison et le jalon fautif, pas les candidats de ressources acceptés en préparation. Une erreur de règle conserve également l'état précédent ; la cause est préservée par C05d. Les callbacks doivent être purs, car une mutation extérieure ne pourrait pas être annulée.

Le plafond `max_events` borne le nombre de jalons traités par opération (256 par défaut, au plus 4096 dans ce profil). Le dépassement est détecté avant la réservation ou le premier effet. Un saut d'un milliard de tics vers un seul jalon traite un événement, pas un milliard de transitions. L'hôte peut scinder une avance aux échéances données par `next_event_at`. Ce sont des limites de profil, pas des performances mesurées.

Si une destination se remplit, le travail peut être refusé à son jalon : la place n'a pas été réservée à l'avance. L'hôte peut modifier les unités libres ou les données d'effet **à la frontière courante** via `with_state`, puis repréparer. Cet appel refuse la disparition, la recréation ou la réduction du ticket propre à l'activité. Toute modification invalide les anciennes propositions. Les préparations ne sont pas des reçus réseau ni des permissions de sécurité. Retenir volontairement un ancien instantané permet de créer une autre branche ; l'hôte doit adopter une seule référence courante.

Les autres systèmes doivent être synchronisés par l'application : un réseau coupé au milieu d'un intervalle impose de s'arrêter à cette frontière avant de poursuivre. C05e ne reconstitue pas rétroactivement les conditions que l'hôte n'a pas fournies. Durées, conditions et effets changent par décisions explicites du jeu ; ce premier profil ne modifie pas une vitesse de travail en cours.

## Conservation choisie

Les trois couches sont séparées : [temps actif](../noyau/activities.py), [raccord ressources/effets](../noyau/resource_activities.py), [checkpoint temporel facultatif](../noyau/activity_state.py). Le checkpoint autonome conserve définition et faits courants ; les index sont reconstruits et aucun jalon passé n'est rejoué.

```python
from noyau.activities import Activity, ActivityDefinition, Stage
from noyau.activity_state import export_activity, restore_activity
from noyau.contracts import StableId
from noyau.temporal import Clock

clock = Clock(StableId("demo", "time"), StableId("demo", "epoch"))
a = Activity(ActivityDefinition("wait", clock, [Stage("done", clock.duration(10))]))
a = a.commit(a.prepare_start())
a = a.commit(a.prepare_pause(at=clock.instant(4)))
b = restore_activity(export_activity(a))
b = b.commit(b.prepare_resume(at=clock.instant(20)))
assert b.next_event_at == clock.instant(26)
assert b.elapsed == 4
```

**Ce checkpoint temporel seul ne restaure pas une ResourceActivity.** Les tickets de C05c sont des capacités locales ; aucun format durable combiné n'est ajouté dans ce lot. Pour un jeu qui abandonne l'intention au chargement, libérer explicitement les réservations dans l'état conservé, garder les résultats déjà produits, puis redémarrer sans activité. Pour une reprise durable complète, la migration doit traiter stocks, engagements, données d'effet, programme versionné et progression ensemble : chantier suivant distinct. Ne pas restaurer une chronologie « prête » avec des coûts déjà appliqués.

## Coût, validation et limites

La définition calcule une seule fois les bornes des étapes. Une lecture de progression est directe ; la recherche de la frontière active utilise un index trié. Une avance alloue seulement les événements franchis et un nouvel état courant ; les événements du plan peuvent être abandonnés. Une avance sans jalon ne rappelle ni la recette ni l'effet. Les transformations et réservations conservent leurs copies de tables documentées dans C05c–d ; ce lot ne promet pas un coût constant des écritures de ressources. Les définitions finies sont conservées dans les états tant que l'hôte les garde.

Tests : [temps et checkpoints](../tests/test_activities.py), [ressources et effets](../tests/test_resource_activities.py), [exemples](../tests/test_activity_docs.py). Des oracles scalaires indépendants comparent des chronologies et des bilans en séquences. Les résultats effectivement exécutés sont dans le [reçu](../receipts/c05e-2026-12-28.json) et la CI du SHA. Aucune qualification Chromebook, multilangage, temps CPU ou aptitude physique de travail n'est déduite d'un nombre de tests.

Pas de simulateur de métiers, ordonnanceur multi-activités, réservation d'outil ou d'acteur, taux de travail variable, compensation automatique d'effets irréversibles, solveur énergétique ou sauvegarde durable composée. Ces capacités peuvent se raccorder selon leurs propres contrats, sans rendre obligatoire toute la bibliothèque.
