# C05j — Reprise commune des moyens et activités

29 décembre 2026. Profil expérimental ; preuves et limites dans le [reçu](../receipts/c05j-2026-12-29.json) et la [PR nº 33](https://github.com/ThomasValbret/noyau-universel/pull/33). Base C05i : `d691915cb50d77f940112ec1065cf5327aaa8281`.

## Fonction utile

Conserver une activité exclusive exige de conserver ses moyens avec elle. Charger seulement les activités laisserait croire que leur outil est libre ; charger seulement les outils ne dirait pas à quelle occurrence les rattacher. Ce lot ajoute deux adaptateurs optionnels, sans modifier les moteurs C05e–i ni leurs formats précédents.

| Adaptateur | Contrat | Frontière |
| --- | --- | --- |
| `noyau.exclusive_state` | Catalogue, disponibilité déclarée, lots détenus et nouveaux tickets locaux | Autonome ; l'hôte rattache tous les détenteurs extérieurs |
| `noyau.exclusive_activity_state` | Groupe fixe ou mixte, matière, effets acquis, exigences, pauses et moyens restaurés ensemble | Groupe local fermé : chaque engagement conservé possède une occurrence incluse |

Aucun enregistrement, journal ou export ne devient obligatoire. Un jeu peut n'utiliser que C05i, abandonner les anciennes intentions ou retenir leur reprise. La granularité sauvegardée ne commande ni la géométrie visible, ni la subdivision matérielle, ni la fréquence d'affichage.

## 1. Registre autonome : faits persistants, tickets locaux

```python
from noyau.contracts import StableId
from noyau.exclusive import ExclusiveBook, ReusableMeans
from noyau.exclusive_state import export_exclusive_book, restore_exclusive_book

means = StableId("demo", "means")
book = ExclusiveBook([ReusableMeans(means)])
p = book.prepare_acquire("task", [means])
book = book.commit(p)
loaded = restore_exclusive_book(export_exclusive_book(book))
assert loaded.book.prepare_release(p.ticket).reason == "foreign_lease"
ticket = loaded.tickets[p.ticket.serial]
assert ticket is not p.ticket
assert not loaded.book.read(means).available
book2 = loaded.book.commit(loaded.book.prepare_release(ticket))
assert book2.read(means).available
assert not book.read(means).available
```

Les identités de moyens et les numéros de référence des prises restent dans les données. Les capacités locales, lignées et sceaux sont recréés. Le numéro conservé ne donne aucun pouvoir : seul le nouveau ticket local peut libérer sa prise. Deux chargements produisent deux autorités indépendantes, pas deux clients d'un verrou distribué.

L'index de détention est reconstruit en un passage sur les lots validés, sans rejouer une acquisition pour chaque ligne. Les moyens inconnus, désactivés ou détenus deux fois sont refusés. Les lots restent ordonnés comme à leur déclaration pour préserver les diagnostics futurs. Le catalogue est ordonné par espace de noms puis valeur d'identité ; les prises par numéro croissant. Le même détenteur peut posséder plusieurs lots dans le registre autonome.

## 2. Reprise commune et politique de pause

```python
from noyau.activities import ActivityDefinition, Stage
from noyau.activity_group import ActivityGroup
from noyau.contracts import StableId
from noyau.exclusive import ExclusiveBook, ReusableMeans
from noyau.exclusive_activities import ExclusiveActivityGroup
from noyau.exclusive_activity_state import export_exclusive_activity_group, restore_exclusive_activity_group
from noyau.resource_actions import ResourceState
from noyau.temporal import Clock
from noyau.work import WorkDefinition, WorkStage

clock = Clock(StableId("demo", "clock"), StableId("demo", "epoch"))
means = StableId("demo", "means")
g = ExclusiveActivityGroup(ActivityGroup(clock, ResourceState(None, {})),
                           ExclusiveBook([ReusableMeans(means)]))
def use(op, *args, **kwargs):
    global g
    p = getattr(g, "prepare_" + op)(*args, **kwargs)
    assert p.accepted, p.reason
    g = g.commit(p)
    return p
fixed = ActivityDefinition("fixed", clock, [Stage("done", clock.duration(10))])
work = WorkDefinition("variable", clock, "work", [WorkStage("done", 4)])
a = use("add", "A", fixed, means=[means], pause_policy="release").handle
b = use("add", "B", work, means=[means], rate=2).handle
use("start", a)
use("advance", clock.instant(3))
use("pause", a)
use("start", b)
loaded = restore_exclusive_activity_group(export_exclusive_activity_group(g))
g = loaded.group
a, b = loaded.handles["A"], loaded.handles["B"]
assert g.prepare_resume(a).reason == "busy_means"
use("next")
assert g.read(b).finished_at.ticks == 5
use("resume", a)
use("next")
assert g.read(a).finished_at.ticks == 12
assert g.means.read(means).available
```

Chaque occurrence, même prête ou terminale, possède exactement un enregistrement d'exigences. Chaque prise exclusive vivante possède exactement un propriétaire inclus. Son détenteur et son lot doivent correspondre à cette occurrence. Une activité sans moyen requis ne peut détenir de prise.

| Mode conservé | Exigence de détention |
| --- | --- |
| Prête, terminée ou annulée | Aucune prise |
| En cours, y compris taux nul | Lot complet détenu si non vide |
| En pause, politique `hold` | Lot complet conservé si non vide |
| En pause, politique `release` | Aucune prise ; réacquisition à la commande de reprise |

Une exigence peut encore nommer un moyen retiré pendant qu'il était libre. Le chargement ne le recrée pas : la prochaine reprise conserve le refus `unknown_means`. Une désactivation reste également déclarée. Le format contrôle la cohérence actuelle, pas la possibilité de réussir toutes les actions futures.

Les stocks et effets acquis ne sont ni recalculés ni remboursés. Les définitions partagées, seuils, taux entiers exacts, dates et réservations restent contrôlés par les adaptateurs C05g/h. C05j n'étend pas le profil de travail aux taux fractionnaires. Les fonctions d'effet sont fournies par le registre `rules` de l'hôte avec leur manifeste exact ; aucun code ou chemin d'import n'est chargé depuis les données. Un manifeste ne prouve pas l'authenticité de son implémentation.

## 3. Abandonner l'intention, conserver ses acquis

```python
from noyau.activities import ActivityDefinition, Stage
from noyau.activity_group import ActivityGroup
from noyau.contracts import StableId
from noyau.exclusive import ExclusiveBook, ReusableMeans
from noyau.exclusive_activities import ExclusiveActivityGroup
from noyau.exclusive_activity_state import (export_exclusive_activity_group,
    restore_exclusive_activity_group, prepare_abandon_exclusive_activity_group)
from noyau.reservations import ReservationBook, Claim
from noyau.resource_actions import ResourceState
from noyau.resource_activities import StageAction
from noyau.stocks import StockBook, StockBin, ResourceKind
from noyau.temporal import Clock
from noyau.transformations import Recipe, ResourcePort

clock = Clock(StableId("demo", "clock"), StableId("demo", "epoch"))
means = StableId("demo", "means")
stock = StockBook([ResourceKind("raw", "u"), ResourceKind("piece", "u")],
                  [StockBin("source", "raw", 10, 10), StockBin("products", "piece", 0, 10)])
g = ExclusiveActivityGroup(ActivityGroup(clock, ResourceState(ReservationBook(stock), {})),
                           ExclusiveBook([ReusableMeans(means)]))
recipe = Recipe("make", 1, [ResourcePort("in", "raw", 2)], [ResourcePort("out", "piece", 1)])
action = StageAction(recipe, {"in": "source", "out": "products"}, funding="reserved")
definition = ActivityDefinition("work", clock, [Stage("first", clock.duration(2)), Stage("last", clock.duration(3))])
p = g.prepare_add("task", definition, {"first": action, "last": action}, claims=[Claim("source", 4)], means=[means])
g = g.commit(p)
g = g.commit(g.prepare_start(p.handle))
g = g.commit(g.prepare_advance(clock.instant(2)))
saved = export_exclusive_activity_group(g, keep_intentions=False)
loaded = restore_exclusive_activity_group(saved).group
assert not loaded.group.entries and loaded.means.read(means).available
assert loaded.state.resources.stock.bin("source").quantity == 8
assert loaded.state.resources.stock.bin("products").quantity == 1
assert loaded.state.resources.reserved("source") == 0
assert g.state.resources.reserved("source") == 2
assert not g.means.read(means).available
proposal = prepare_abandon_exclusive_activity_group(g)
g = g.commit(proposal)  # Abandon de la partie vivante : adoption explicitement choisie.
assert not g.group.entries and g.means.read(means).available
```

`keep_intentions=False` ne touche que la branche exportée. La préparation d'abandon peut aussi être adoptée sans exporter ni importer de checkpoint ; elle supprime toutes les intentions, libère leur matière restante et leurs prises, sans avancer le temps ni rappeler une règle. Le contrôle existant du payload d'effet absent (`None`) reste présent dans `ResourceState` ; il ne sérialise pas les états conservés. Le catalogue et ses désactivations restent présents. Les produits et données acquis sont gardés. Une libération collective change une fois la révision du registre exclusif ; ce compteur n'est pas un nombre d'effets métier.

L'abandon vivant préserve d'éventuelles réservations matérielles extérieures au groupe ; l'export fermé refuse leur présence. Les prises exclusives extérieures sont incompatibles avec la composition fermée et ne sont jamais effacées pour faire passer l'export. Pour une sélection partielle, utiliser les commandes explicites sur une branche cohérente, puis exporter celle-ci.

## Formats, budgets et limites

L'enveloppe `noyau.exclusive-activity-group`, version 1, contient `revision`, `group`, `means` et `requirements`, avec un modèle déclaré. Le groupe intérieur conserve son format fixe v1 ou mixte v2. Le registre `noyau.exclusive-book`, version 1, conserve catalogue, prises, révision et prochain numéro. Les deux formats rejettent les champs inconnus, mauvais types et références incohérentes. Aucun format ancien n'est interprété comme une composition exclusive ; pas de migration silencieuse.

`ExclusiveCheckpointLimits` limite moyens et prises. `ExclusiveGroupCheckpointLimits` ajoute les limites C05g/h et un budget total de références d'exigences, y compris pour les tâches en attente. L'hôte choisit ces plafonds ; le fichier ne les choisit pas. La limite du codec s'applique à l'enveloppe complète, pas seulement à chaque morceau. Un état valide en mémoire peut dépasser le profil d'export : l'échec laisse la partie et ses propositions intactes.

Le chargement est une préparation isolée : le résultat complet et ses handles sont retournés ensemble ou une exception est levée. L'hôte doit adopter cette nouvelle autorité, remplacer ses anciennes références et sérialiser ses écritures. Il ne doit pas charger chaque composant séparément puis continuer à utiliser les anciens tickets. Les outils ne constituent pas une barrière contre un programme Python malveillant.

L'export/import parcourt les données retenues et les contrôles des formats imbriqués ; il n'est pas gratuit ni incrémental. La reconstruction des prises évite une boucle de copies croissantes. L'abandon réutilise le chemin des réservations matérielles existant, dont les copies de références restent dépendantes de la taille des tables. Les plafonds du codec peuvent être plus petits que les plafonds de fonctionnement.

Pas de durabilité disque, de transaction entre propriétaires extérieurs, de déduplication persistante des commandes, de journal authentifié, d'affectation automatique, de file d'attente, de créneaux futurs ou de couplage spatial. Aucun benchmark CPU/ARM64/Chromebook, portage natif ou essai humain n'est annoncé. La recette graphique reste une non-régression de l'atelier existant.

## Suite proposée

C05k : politique facultative d'affectation et d'attente explicites, bornée et inspectable, au-dessus des contrats actuels. Ne pas modifier le résultat d'une lecture, ne pas introduire de priorité universelle, ne pas démarrer rétroactivement après un saut temporel. Les déplacements, compétences, droits et capacités partagées restent distincts.

Références : [C05i](C05I_MOYENS_EXCLUSIFS.md), [C05g](C05G_REPRISE_RESSOURCES_ACTIVITES.md), [C05h](C05H_TRAVAIL_VARIABLE.md), [plan](PLAN_C05E_ET_SUITES.md), [catalogue](../catalogue/c05j.json). Les utilisations de jeu restent des fiches conceptuelles séparées dans Notion.
