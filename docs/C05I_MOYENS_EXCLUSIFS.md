# C05i — Moyens exclusifs réutilisables

Statut : implémentation expérimentale, validation consignée dans le [reçu](../receipts/c05i-2026-12-28.json). Référence de départ : `e1b89d5e565ef23f7fbf067e081730a5b9705ccb` (C05h.4). Profil discret exact ; Python et bibliothèque standard ; aucun GPU.

## Convention utile

Une identité représente un moyen que l'on peut mobiliser temporairement, sans le consommer. Un moyen possède **une place d'utilisation exclusive**, pas une quantité de matière. L'identité peut référencer un objet entier, un ensemble déclaré ou un rôle abstrait ; dimensions, graphisme et subdivisions ne sont pas imposés. Deux activités ne peuvent pas détenir simultanément le même moyen dans l'état courant d'une même autorité.

`ExclusiveBook` est autonome : il importe seulement F00 et la bibliothèque standard. `ExclusiveActivityGroup` raccorde facultativement ce registre au groupe mixte C05h.4. Il publie ensemble activités, stocks, réservations, données d'effet et prises exclusives. La cadence, les aptitudes, le rendement et le lieu d'utilisation ne sont pas déduits de la possession du moyen.

## 1. Registre autonome

`ReusableMeans(id, enabled=True)` conserve une identité stable et l'admission activée ou désactivée. `prepare_acquire(holder, means)` prépare la prise d'un lot **tout ou rien**. Si un élément manque, est désactivé ou déjà détenu, les autres restent libres. L'ordre des diagnostics est inconnu, désactivé, occupé, plafond de tickets.

Le ticket retourné identifie cette occurrence locale de prise. Il ne constitue ni une identité persistante ni une autorisation de sécurité. `prepare_release(ticket)` libère exactement le lot ; un ticket étranger, périmé, ou simplement de même numéro venant d'une autre branche d'état ne libère rien. Le nom du détenteur n'est pas unique : le ticket distingue ses prises successives ou simultanées.

```python
from noyau.contracts import StableId
from noyau.exclusive import ReusableMeans, ExclusiveBook

first, second = StableId("means", "A"), StableId("means", "B")
book = ExclusiveBook([ReusableMeans(first), ReusableMeans(second)])
acquire = book.prepare_acquire("operation-A", [first, second])
assert acquire.accepted
old = book
book = book.commit(acquire)
assert not book.read(first).available
assert old.read(first).available
refused = book.prepare_acquire("operation-B", [second])
assert refused.reason == "busy_means" and refused.result is None
book = book.commit(book.prepare_release(acquire.ticket))
assert book.read(first).available and len(book.means) == 2
assert book.prepare_release(acquire.ticket).reason == "stale_lease"
```

Enregistrer un moyen n'en garantit pas l'existence physique, l'accessibilité, le consentement, le droit d'usage, la compétence ni l'unicité dans toute l'application. Ces faits appartiennent à leurs composants. Il faut une seule autorité sur son exclusivité : deux registres indépendants ne s'excluent pas mutuellement. Un moyen libre peut être désactivé ou retiré. Un moyen détenu ne peut pas l'être silencieusement : résoudre d'abord l'activité concernée.

## 2. Activités : politique de pause explicite

Attacher le raccord avant d'admettre des activités et sans prises déjà actives. Les besoins sont déclarés à l'admission, mais ne sont acquis qu'au démarrage. La matière consommable reste gérée par C05c–h.

| Transition | Moyens réutilisables | Consommables |
| --- | --- | --- |
| Admission | Aucune prise | Aucune nouvelle réservation |
| Démarrage accepté | Lot complet pris | Réservations/jalons C05h adoptés ensemble |
| Démarrage refusé | Rien de retenu | Rien de nouvellement réservé ou consommé |
| Pause `hold` (défaut) | Prise conservée | Réservations conservées |
| Pause `release` | Lot entier libéré | Réservations conservées |
| Reprise après libération | Réacquisition complète obligatoire | Aucun paiement ou jalon anticipé |
| Rendement nul | Prise conservée | Pas de travail nouveau ; engagements conservés |
| Achèvement ou annulation | Prise libérée | Acquis préservés, reliquat libéré selon C05h |

Une reprise indisponible laisse l'activité en pause, sans nouvelle prise partielle. L'arrêt avec restitution des consommables est une annulation, pas une simple pause. Les besoins sont fixes pour une occurrence dans ce premier profil. Un démarrage de durée nulle exige lui aussi ses moyens, puis les libère dans la même proposition.

```python
from noyau.activities import ActivityDefinition, Stage
from noyau.activity_group import ActivityGroup
from noyau.contracts import StableId
from noyau.exclusive import ExclusiveBook, ReusableMeans
from noyau.exclusive_activities import ExclusiveActivityGroup
from noyau.resource_actions import ResourceState
from noyau.temporal import Clock
from noyau.work import WorkDefinition, WorkStage

clock = Clock(StableId("demo", "clock"), StableId("demo", "epoch"))
means = StableId("demo", "means")
g = ExclusiveActivityGroup(ActivityGroup(clock, ResourceState(None, {})),
                           ExclusiveBook([ReusableMeans(means)]))
def use(operation, *args, **kwargs):
    global g
    p = getattr(g, "prepare_" + operation)(*args, **kwargs)
    assert p.accepted, p.reason
    g = g.commit(p)
    return p
fixed = ActivityDefinition("fixed", clock, [Stage("done", clock.duration(10))])
variable = WorkDefinition("work", clock, "work-unit", [WorkStage("done", 4)])
a = use("add", "A", fixed, means=[means], pause_policy="release").handle
b = use("add", "B", variable, means=[means], rate=2).handle
use("start", a)
use("advance", clock.instant(3))
use("pause", a)
use("start", b)
assert g.prepare_resume(a).reason == "busy_means"
use("next")
assert g.now.ticks == 5 and g.read(b).mode == "completed"
use("resume", a)
use("next")
assert g.read(a).finished_at.ticks == 12
assert g.means.read(means).available
```

La progression antérieure reste acquise. Aucune attente automatique, file FIFO, préemption ou sélection d'un autre moyen n'est introduite. Un refus est un résultat à présenter au jeu. Les tâches prêtes ne démarrent pas quand un moyen se libère. Pour décider à sa date exacte de libération, l'hôte avance jusqu'à la prochaine échéance pertinente ; après un saut au tic 100, une nouvelle commande s'applique au tic 100, pas rétroactivement.

## 3. Refus commun, pas de coût partiel

Les opérations héritent de la frontière temporelle déjà réglée du groupe. Une avance prépare les jalons par date, rang et étape. Si un jalon tardif refuse, aucune production, consommation, progression ni libération de cette requête n'est adoptée. Les acquis d'une opération antérieure restent intacts. Le jeu peut avancer à la prochaine échéance, corriger ou annuler explicitement.

```python
from noyau.activities import ActivityDefinition, Stage
from noyau.activity_group import ActivityGroup
from noyau.contracts import StableId
from noyau.exclusive import ExclusiveBook, ReusableMeans
from noyau.exclusive_activities import ExclusiveActivityGroup
from noyau.reservations import ReservationBook, Claim
from noyau.resource_actions import ResourceState
from noyau.stocks import StockBook, StockBin, ResourceKind
from noyau.temporal import Clock

clock = Clock(StableId("example", "clock"), StableId("example", "epoch"))
identity = StableId("example", "means")
stock = StockBook([ResourceKind("raw", "u")], [StockBin("source", "raw", 2, 10)])
g = ExclusiveActivityGroup(ActivityGroup(clock, ResourceState(ReservationBook(stock), {})),
                           ExclusiveBook([ReusableMeans(identity)]))
d = ActivityDefinition("D", clock, [Stage("end", clock.duration(5))])
p = g.prepare_add("A", d, means=[identity], claims=[Claim("source", 3)])
g = g.commit(p)
refused = g.prepare_start(p.handle)
assert not refused.accepted
assert g.means.read(identity).available
assert g.state.resources.reserved("source") == 0
assert g.read(p.handle).mode == "ready"
```

Les règles d'effet restent pures. Une exception ne modifie pas l'état courant. `commit` retourne une valeur immuable ; **l'hôte adopte une seule référence courante et sérialise les écritures**. Il ne doit pas adopter indépendamment les sous-plans ou muter le groupe contenu en contournant le raccord. Les attributs restent inspectables, mais aucune protection contre un programme Python malveillant n'est revendiquée.

## Coût et granularité

La lecture d'un moyen consulte un index, sans parcourir les activités. Le calcul du groupe reste événementiel. Une avance sans jalon et une lecture ne reprennent ni ne libèrent les moyens ; les registres inchangés sont partagés. Une prise/libération copie des tables de références : ce coût augmente avec leur taille. Les limites de moyens, de prises et de taille d'un lot sont explicites, distinctes de toute taille graphique. Aucun benchmark CPU/ARM/Chromebook n'est annoncé par ce guide. Les tests observent le partage et interdisent les acquisitions/libérations sur le chemin au repos.

## Reprise et portage : limites volontaires

Aucun checkpoint exclusif n'est livré ici. Les formats C05g/C05h restent inchangés mais n'enregistrent pas ce raccord : exporter seulement `group` perdrait les moyens et n'est pas une sauvegarde commune valide. Le jeu peut ne pas sauvegarder les intentions, à condition de les abandonner et de libérer leurs engagements de manière cohérente. Reprendre des activités exclusives actives exigera un futur adaptateur dédié, des identités persistantes et de nouveaux tickets locaux, sans rejeu des effets.

L'API n'ajoute pas d'algorithme d'affectation, aptitude, fatigue, rendement automatique, cheminement, horaires futurs, capacité fractionnaire ou partage multi-utilisateur. Les références locales utilisent l'identité d'occurrence, à transposer en jetons générationnels dans un autre langage. Les tests de transitions constituent une première référence de comportement ; aucun portage natif n'est qualifié.

## Décision de lot et suite

[Déc* / LOGICAL_DELEGATION] Une place exclusive par moyen nommé, lot tout ou rien, politique `hold` par défaut, `release` facultatif, sans effet de pause sur les consommables. Les deux profils C05h restent inchangés. Pas de nouvel élément d'univers ni de règle canonique.

[O] La prochaine tranche utile est la **reprise commune facultative des moyens et de leurs activités**, puis une politique explicite d'affectation/attente si un client en a besoin. Les réservations de capacités simultanées et les créneaux futurs resteront des profils distincts, plutôt que des conséquences implicites de cette API.

Voir [C05h](C05H_TRAVAIL_VARIABLE.md), [plan C05e et suites](PLAN_C05E_ET_SUITES.md) et [réservations de consommables](C05C_RESERVATIONS_LOCALES.md). Les exemples de jeu sont conservés dans le répertoire d'utilisations Notion, séparément des tests abstraits de la bibliothèque.
