# C05f — Coordonner des activités sur des ressources communes

28 décembre 2026 · API expérimentale `0.1.0a24` · `noyau.activity_group`.

Ce composant prolonge [C05e](C05E_ACTIVITES_DANS_LE_TEMPS.md) : plusieurs activités ont des identités d’occurrence distinctes, mais partagent **un seul état de stocks, réservations et données d’effet**. Il ne contient ni agent, ni scène, ni politique de priorité métier, ni sauvegarde obligatoire. Le [reçu](../receipts/c05f-2026-12-28.json) et la [PR nº 27](https://github.com/ThomasValbret/noyau-universel/pull/27) délimitent les vérifications réellement exécutées.

## Contrat et usages

`ActivityGroup(clock, state, now=None, max_activities=1024)` reçoit un `ResourceState` C05d. Une occurrence est ajoutée par `prepare_add(id, definition, actions, claims=(), reservation_id=None)`. Le plan accepté fournit son `handle` : adopter d’abord `group = group.commit(plan)`, puis utiliser ce handle pour les commandes.

| Opération | Résultat et frontière |
| --- | --- |
| `prepare_add` | Ajoute une intention prête ; ne réserve rien. Le rang d’admission est explicite et croissant. |
| `prepare_start(handle)` | Démarre à la date courante ; acquiert les réservations et traite les étapes initiales de durée nulle ensemble. |
| `prepare_advance(at, max_events=256)` | Prépare tous les jalons dus jusqu’à cette date, par date puis rang puis ordre des étapes. |
| `prepare_next(max_events=256)` | Prépare la prochaine date pertinente, avec tous ses jalons simultanés. Sans échéance, ne change rien. |
| `prepare_pause`, `prepare_resume` | Suspend/reprend le temps actif de cette occurrence à la frontière courante. Une pause conserve ses réservations. |
| `prepare_cancel(handle)` | Abandonne la suite et libère seulement le reliquat de cette occurrence. Ne rembourse pas les transformations acquises. |
| `prepare_forget(handle)` | Retire explicitement une intention prête, terminée ou annulée. Refuse les activités actives ou en pause ; ne supprime aucun produit. |
| `prepare_state(resource_action_plan)` | Adopte un changement de ressources ou de données à la frontière courante, en préservant exactement les allocations actives du groupe. |
| `read(handle)` | Lit le progrès actuel sans publier de changement ni exécuter d’effet. |

Chaque méthode `prepare_*` retourne un plan. Lire `accepted`, `reason`, puis adopter son `result` par `commit` seulement en cas d’acceptation. Le plan refusé n’a ni résultat, ni liste d’effets acceptés. `handle` et `failed_event` identifient la tâche et le jalon en défaut lorsqu’ils existent. Un plan issu d’un autre état est périmé, même si les valeurs visibles sont égales.

Les types de temps sont ceux de F01. Les activités d’un même groupe partagent la définition complète de l’horloge, mais pas nécessairement leurs durées, leurs nombres d’étapes ou leurs conventions de travail. Le groupe ne fixe aucun taux de rafraîchissement graphique.

## Un état de ressources, pas une copie par tâche

Les entrées du registre conservent une `Activity`, ses actions, ses engagements et son ticket éventuel. Elles ne conservent pas un `ResourceState` autonome par tâche. Les quantités courantes n’ont donc qu’une autorité dans le groupe.

L’implémentation réutilise la validation de configuration de C05e, son calcul temporel, les transformations C05d et les réservations C05c. L’orchestration est propre au groupe afin de ne pas conserver des propriétaires de ressources devenus obsolètes dans chaque occurrence. Les modules précédents ne sont pas modifiés. Les sources et plans immuables antérieurs peuvent volontairement servir à explorer une branche ; l’hôte reste responsable d’adopter une seule référence courante, dans un ordre sérialisé.

Le ticket est propre à une occurrence. La réutilisation d’un nom après `prepare_forget` ne rend pas l’ancien handle valide : elle crée une nouvelle occurrence et un nouveau rang. Le handle n’est ni une autorisation de sécurité, ni un identifiant persistant de commande. Aucune déduplication après redémarrage n’est promise.

## Exemple 1 — Deux fabrications, une annulation sans remboursement

Les quantités et durées ci-dessous sont une configuration de démonstration, pas des mesures industrielles.

```python
from noyau.activities import ActivityDefinition, Stage
from noyau.activity_group import ActivityGroup
from noyau.contracts import StableId
from noyau.reservations import Claim, ReservationBook
from noyau.resource_actions import ResourceState
from noyau.resource_activities import StageAction
from noyau.stocks import ResourceKind, StockBin, StockBook
from noyau.temporal import Clock
from noyau.transformations import BalanceLaw, Recipe, ResourcePort

clock = Clock(StableId("example", "clock"), StableId("example", "epoch"))
stock = StockBook([ResourceKind("raw", "u"), ResourceKind("piece", "piece")],
                  [StockBin("raw", "raw", 20, 20), StockBin("out", "piece", 0, 20)])
group = ActivityGroup(clock, ResourceState(ReservationBook(stock), None))
recipe = Recipe("make", 1, [ResourcePort("in", "raw", 5)],
                [ResourcePort("out", "piece", 1)],
                balances=[BalanceLaw("declared-mass", "u", {"raw": 1, "piece": 5})])
action = StageAction(recipe, {"in": "raw", "out": "out"}, funding="reserved")
handles = []
for identity, durations, amount in [("A", (3, 7), 10), ("B", (6,), 5)]:
    definition = ActivityDefinition(identity, clock,
        [Stage(f"s{i}", clock.duration(t)) for i, t in enumerate(durations)])
    plan = group.prepare_add(identity, definition,
        {s.id: action for s in definition.stages}, claims=[Claim("raw", amount)])
    assert plan.accepted
    group = group.commit(plan)
    handles.append(plan.handle)
    plan = group.prepare_start(plan.handle)
    assert plan.accepted
    group = group.commit(plan)
assert group.state.resources.reserved("raw") == 15
plan = group.prepare_next()
assert plan.accepted
assert [(e.handle.id, e.milestone.at.ticks) for e in plan.events] == [("A", 3)]
group = group.commit(plan)
plan = group.prepare_cancel(handles[0])
assert plan.accepted
group = group.commit(plan)
assert group.state.resources.reserved("raw") == 5
assert group.state.resources.stock.bin("out").quantity == 1
plan = group.prepare_advance(clock.instant(100))
assert plan.accepted
group = group.commit(plan)
assert group.read(handles[1]).finished_at.ticks == 6
assert group.state.resources.stock.bin("raw").quantity == 10
assert group.state.resources.stock.bin("out").quantity == 2
assert not group.state.resources.reservations
```

Les produits déjà livrés restent utilisables. Une récupération, un démontage ou une compensation doivent être décrits comme une autre opération, pas comme l’effacement d’une consommation passée.

## Refus, simultanéité et responsabilités de l’hôte

**Le groupe publie toute la requête ou rien.** Une insuffisance au dernier jalon annule les candidats de cette avance entière ; les jalons engagés par une avance précédente restent acquis. L’horloge du groupe ne bouge pas en cas de refus.

À une même date, le rang d’admission fournit un ordre explicite, et les étapes de durée nulle d’une occurrence gardent leur ordre. Cet ordre n’est **pas une politique automatique de sélection du gagnant**. Si deux tâches non réservées réclament les mêmes dernières unités et que la seconde échoue, l’avance commune est refusée : la première ne gagne pas silencieusement. L’hôte choisit de corriger les moyens, de suspendre ou d’annuler l’occurrence signalée à la frontière inchangée, puis soumet une nouvelle avance. Il peut aussi réserver au démarrage pour expliciter l’attribution des unités.

Une avance réussie règle tous les jalons dus jusqu’à `group.now`. Les commandes et changements d’environnement à cette date viennent **après** ces jalons. Pour une panne censée précéder un jalon, l’hôte doit s’arrêter à une frontière antérieure, appliquer la panne et suspendre les tâches concernées. C05f n’invente pas de panne omise, de priorité universelle entre événements extérieurs ou de productivité variable. Une interruption à une date future se réalise en deux commandes explicites : avance admise, puis contrôle à la date courante.

Le callback d’effet doit être pur. Il reçoit des données détachées et une charge contenant `activity` (définition), `occurrence`, `occurrence_rank` (chaîne décimale), `stage`, `index`, `at` et `input`. Il retourne `Accept` ou `Reject` de C05d. Aucune écriture réseau, fichier ou modification d’un autre propriétaire pendant la préparation n’est protégée par ce protocole. Les propositions d’effets des rapports ne sont pas à republier indépendamment.

## Exemple 2 — Granularités temporelles et visibles différentes

**Consigne de Quentin du 28 décembre 2026 : le niveau de granularité d’un jeu n’a pas à être homogène, y compris pour les éléments visibles.** La visibilité n’impose donc ni subdivision fine, ni cadence commune, ni représentation de toutes les parties internes.

Un même jeu peut afficher un caisson entier, une conduite fine et un assemblage à plusieurs volumes. Il peut suivre le caisson par une opération globale et la conduite par plusieurs étapes. Détail graphique, emprise de placement, collision, objets matériels, comptabilité, progression et conservation sont des choix distincts. Les adaptateurs doivent préserver les identités, unités et effets échangés, pas égaliser toutes les résolutions.

```python
from noyau.activities import ActivityDefinition, Stage
from noyau.activity_group import ActivityGroup
from noyau.contracts import StableId
from noyau.graphics import Catalogue, Scene, box_brick
from noyau.resource_actions import ResourceState
from noyau.temporal import Clock

clock = Clock(StableId("mixed", "clock"), StableId("mixed", "epoch"))
group = ActivityGroup(clock, ResourceState(None, None))
handles = []
for identity, durations in [("whole", (12,)), ("fine", (2, 2, 2, 2, 2, 2))]:
    definition = ActivityDefinition(identity, clock,
        [Stage(f"s{i}", clock.duration(t)) for i, t in enumerate(durations)])
    plan = group.prepare_add(identity, definition)
    assert plan.accepted
    group = group.commit(plan)
    handles.append(plan.handle)
    group = group.commit(group.prepare_start(plan.handle))

catalogue = Catalogue()
catalogue.define(box_brick("caisson", (6, 3, 2)))
catalogue.define(box_brick("conduite", (.04, 2, .04)))
scene = Scene(catalogue)
scene.place("caisson", id="caisson", entity_id="whole")
scene.place("conduite", at=(7.13, .21, .03), id="conduite", entity_id="fine")
assert all(item.visible for item in scene.instances())
assert len(scene.world_boxes("caisson")) == 1
assert scene.measure("caisson").cell_count == 72  # emprise, pas 72 objets
plan = group.prepare_advance(clock.instant(6))
assert plan.accepted
group = group.commit(plan)
assert (group.read(handles[0]).cursor, group.read(handles[1]).cursor) == (0, 3)
assert len(scene.instances()) == 2
assert scene.get("conduite").at == (7.13, .21, .03)
```

Ce raccord illustre des représentations coexistantes ; il ne rend pas les graphiques propriétaires de la progression. Une vue supplémentaire du même objet ne doit pas compter sa masse une seconde fois. C05f ne fournit pas encore de conversion automatique d’un objet agrégé en sous-objets, ni de migration de recette en cours. Raffiner une représentation n’autorise pas à recréer matière ou produits ; simplifier n’autorise pas à perdre des engagements conservés. Une recette plus détaillée peut changer les résultats intermédiaires : aucune équivalence universelle n’est annoncée entre deux découpages différents.

## Exemple 3 — Alimenter le groupe par un réseau facultatif

Le réseau propose des transferts ; le registre de réservations reste l’autorité. Les limites de source décrivent seulement ce qui est disponible pour cet appel, pas un débit physique permanent.

```python
from noyau.activity_group import ActivityGroup
from noyau.contracts import StableId
from noyau.networks import Link, Network
from noyau.network_stocks import Delivery, prepare_delivery
from noyau.reservations import Claim, ReservationBook
from noyau.resource_actions import ResourceState
from noyau.stocks import ResourceKind, StockBin, StockBook
from noyau.temporal import Clock

clock = Clock(StableId("supply", "clock"), StableId("supply", "epoch"))
book = ReservationBook(StockBook([ResourceKind("r", "u")],
    [StockBin("source", "r", 10, 10), StockBin("target", "r", 0, 10)]))
book = book.commit(book.prepare_reserve("other", [Claim("source", 7)]))
group = ActivityGroup(clock, ResourceState(book, None))
network = Network("r", ["a", "b"], [Link("link", "a", "b", 8)])
answer = prepare_delivery(network, book.stock, {"a": "source"},
    [Delivery("target", "b", 6)], source_limits={"a": book.available("source")})
assert answer.missing == {"target": 3}
transfers = book.prepare_transfers(answer.plan.transfers)
plan = group.prepare_state(group.state.prepare(transfers))
assert plan.accepted
group = group.commit(plan)
assert group.state.resources.stock.bin("target").quantity == 3
assert group.state.resources.reserved("source") == 7
```

Une proposition périmée est refusée. Une écriture extérieure qui libère ou consomme un ticket appartenant à une activité du groupe est également refusée. Pour abandonner son allocation, annuler cette activité ; pour la consommer, franchir le jalon prévu. Le raccord aux déplacements C04c reste distinct : C05f ne crée pas une deuxième position et ne prétend pas coordonner un contrôleur de mouvement externe.

## Coût, limites et conservation

Le tas conserve une échéance par activité en cours ; les tâches prêtes, en pause ou terminées n’y figurent pas. Une lecture courante et la consultation de la prochaine échéance ne parcourent pas les autres activités. Entre deux jalons, une avance partage le registre, le tas et les ressources sans recalculer les tâches. Les checkpoints individuels ont donc des dates anciennes : utiliser `group.read(handle)` pour le progrès à la frontière commune plutôt que lire directement `entry.activity.elapsed`.

Quand des jalons sont dus, seuls leurs calculs d’activité et leurs effets sont exécutés. Les copies des dictionnaires de références et du tas ont néanmoins un coût lié au nombre d’entrées actives/conservées. Un contrôle reconstruit le tas sans échéances obsolètes ; pas de croissance cachée d’entrées périmées après des pauses répétées. La prévalidation compte analytiquement les jalons dus avant de lancer un callback : budget insuffisant signifie refus intégral, pas avance tronquée. Le budget n’est ni un chronomètre ni une preuve de performance sur Chromebook. Les règles hôtes doivent borner elles-mêmes leur calcul.

Plafonds d’implémentation déclarés : 4 096 occurrences conservées par groupe, 4 096 étapes par définition C05e, 65 536 jalons par requête ; valeurs par défaut de 1 024 occurrences et 256 jalons. Les limites des stocks, réservations, documents et entiers restent celles de leurs composants. Il ne s’agit pas de capacités matérielles mesurées. Le groupe ne protège pas contre un appelant qui lancerait indéfiniment de nouvelles activités instantanées : la boucle hôte doit avoir son propre budget.

Les rapports d’une opération conservent ses seuls événements et effets ; le groupe ne les ajoute pas à un journal. Les abandonner après utilisation est possible. Les occurrences terminales restent inspectables jusqu’à un retrait explicite, qui récupère une place sans effacer leurs produits.

**Aucun codec de sauvegarde du groupe n’est livré ici.** Sauvegarder seulement une chronologie C05e ne restaure ni ces ressources partagées ni les tickets. La reprise durable cohérente, l’abandon d’intention au chargement avec libération des engagements, les changements de définition et la synchronisation avec des propriétaires extérieurs restent des travaux distincts. Aucun abandon silencieux de matière ou de réservation n’est valide.

## Vérification et suite

Les [tests de contrat](../tests/test_activity_group.py), [compositions](../tests/test_activity_group_compositions.py) et [oracle indépendant](../tests/test_activity_group_oracle.py) confrontent l’ordonnanceur à un modèle scalaire qui parcourt tous les petits tics de référence. Les paramètres de ces cas sont des fixtures. Le [test documentaire](../tests/test_activity_group_docs.py) exécute les trois exemples de ce guide.

C05f couvre le registre, les échéances, les contrôles individuels et un raccord réseau explicite. Restent proposés, sans validation anticipée : une reprise facultative commune des activités et ressources ; les moyens exclusifs et taux de travail variables ; le raccord à un déplacement dont l’arrivée est effectivement admise. La [mise à jour du plan](PLAN_C05E_ET_SUITES.md) conserve les frontières entre ces capacités. Aucun moteur d’agents ni constituant d’un jeu particulier n’est nécessaire à cette tranche.
