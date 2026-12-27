# C05c — Réservations locales de ressources

**Profil expérimental `local-stock-reservation/v1`, sur CPU.**
[`noyau.reservations`](../noyau/reservations.py) ajoute des engagements locaux
aux [stocks C05a](C05A_STOCKS_ET_TRANSFERTS.md). Un même instantané possède les
quantités et les réservations qui les rendent indisponibles. Le module importe
seulement `noyau.stocks` et la bibliothèque standard. Il ne demande ni réseau,
horloge, position, agent, rendu, base de données ni historique de commandes.

Cette capacité est une première tranche de **F03/F06**, réutilisable pour une
matière, des unités de service ou un compte abstrait. Elle ne modélise pas encore
une recette, un outil réutilisable, un créneau, un droit de propriété, une place
en destination ou une conversion de matière.

## 1. Quantité, disponibilité et engagement

Pour chaque stock :

$$disponible = quantité - \sum réservations\ actives.$$

| Opération | Quantité | Réservations | Disponibilité |
| --- | --- | --- | --- |
| Préparer | Inchangée | Inchangées | Inchangée |
| Engager une réservation | Inchangée | Augmentent | Diminue |
| Transférer avec ticket | Débitée et créditée ailleurs | Allocation utilisée retirée | Recalculée depuis les faits |
| Transférer sans ticket | Débitée et créditée ailleurs | Inchangées | Seule la part libre est utilisable |
| Libérer un reliquat | Inchangée | Diminuent | Augmente |

**Une libération ne rembourse jamais les unités déjà transférées.** La somme de
chaque ressource reste exactement conservée par C05a. Une « consommation »
physique, une conversion, un déchet ou une frontière ouverte exige une loi
distincte avec son bilan ; aucune méthode ne fait disparaître un stock.

Le quantum est celui de `ResourceKind` : une unité entière nommée. Un engagement
de plusieurs millions d'unités reste une allocation, sans objet individuel par
unité. Les ressources d'une réservation peuvent différer ; leurs quantités ne
s'additionnent pas en une grandeur physique commune.

## 2. Contrat et API

| Élément | Rôle |
| --- | --- |
| `Claim(bin, quantity)` | Quantité positive à retenir dans un stock identifié |
| `ReservationTicket` | Ticket local d'une occurrence de réservation, émis par préparation |
| `Reservation` | Ticket et vue immuable des allocations restantes par stock |
| `ReservationBook(stock, max_reservations=1024, max_claims=8192)` | Autorité composée immuable, initialement sans réservation |
| `reserved(bin_id)` / `available(bin_id)` | Lectures passives ; stock absent différent de zéro |
| `prepare_reserve(id, claims)` | Proposition entière, sans réservation partielle implicite |
| `prepare_release(ticket, claims=None)` | Libération de tout le reliquat, ou d'un sous-ensemble exact |
| `prepare_transfers(transfers, reservation=None)` | Lot ordonné C05a contrôlé contre les allocations |
| `commit(plan)` | Renvoie l'instantané complet que l'hôte adopte |

Une réservation contient au plus **128 allocations**, une par stock. Les
répétitions d'un stock dans une demande sont refusées au lieu d'être additionnées
implicitement. `max_claims` limite le nombre total de couples réservation/stock
actifs, et non le nombre d'unités retenues. Les plafonds de l'instance peuvent
être abaissés, jusqu'à zéro. Un lot contient au plus **128 transferts**, comme
C05a. Les quantités positives restent dans `1..2**63-1`.

`ReservationPlan` expose `source`, `result`, `accepted`, `reason`, `operation`,
`ticket`, `claims`, `transfers`, `stock_plan` et `failed_at`. Les allocations sont
normalisées par identité de stock. L'ordre des transferts reste celui de l'hôte.
Un refus ne contient aucun résultat ni `StockPlan` accepté réutilisable.
`failed_at` donne le rang d'un transfert refusé, en commençant à zéro ; il reste
`None` pour les autres opérations.

Les erreurs de structure lèvent `TypeError` ou `ValueError` avant l'évaluation
métier. Booléens, flottants, chaînes numériques, sous-types de valeurs canoniques,
quantités nulles et listes trop grandes ne sont pas convertis silencieusement.

| Motif métier | Signification |
| --- | --- |
| `duplicate_reservation` | Identité déjà active |
| `reservation_limit` / `claim_limit` | Capacité de l'instance atteinte |
| `unknown_bin` | Une allocation nomme un stock absent |
| `insufficient_available` | La part libre ne couvre pas la demande |
| `insufficient_reservation` | Le ticket ne couvre pas la libération ou le débit |
| `foreign_reservation` | Ticket d'une autre autorité locale |
| `unknown_reservation` | Occurrence absente, terminée ou pas encore engagée |
| `stale_reservation` | Même nom, occurrence plus récente |
| Motifs C05a | Source/cible absente, même stock, ressource incompatible, quantité ou place insuffisante |

## 3. Exemple autonome : réserver, utiliser une partie, annuler le reste

```python
from noyau.stocks import ResourceKind, StockBin, StockBook, Transfer
from noyau.reservations import Claim, ReservationBook

stock = StockBook([ResourceKind("r", "unité")], [
    StockBin("réserve", "r", 10, 10),
    StockBin("destination", "r", 0, 10),
])
current = ReservationBook(stock)
proposal = current.prepare_reserve("travail-A", [Claim("réserve", 6)])
assert current.available("réserve") == 10  # préparer ne retient rien
ticket = proposal.ticket
current = current.commit(proposal)
assert current.available("réserve") == 4
assert current.stock is stock              # aucune quantité n'a changé

refused = current.prepare_reserve("travail-B", [Claim("réserve", 5)])
assert not refused.accepted and refused.reason == "insufficient_available"

use = current.prepare_transfers(
    [Transfer("réserve", "destination", 4)], reservation=ticket)
current = current.commit(use)
assert current.stock.bin("réserve").quantity == 6
assert current.reservations[ticket.id].claims["réserve"] == 2
current = current.commit(current.prepare_release(ticket))
assert current.available("réserve") == 6
assert current.stock.bin("destination").quantity == 4  # pas de remboursement
assert current.stock.total("r") == 10
```

Une opération sans ticket peut utiliser les unités reçues plus tôt dans son
lot, dans les limites C05a et en respectant les engagements existants. Une
opération avec ticket ne peut utiliser que ses allocations restantes : recevoir
des unités ne les ajoute pas automatiquement à ce ticket. La préparation
vérifie chaque préfixe. Un aller-retour dont le bilan final est nul ne permet
pas d'emprunter temporairement les unités réservées à autrui.

La première erreur C05a à un rang donné est prioritaire sur le contrôle de
réservation de ce même transfert. Une violation de réservation dans un préfixe
C05a valide est toutefois signalée avant une erreur de stock plus tardive.

## 4. Une seule autorité courante, des plans locaux

L'hôte conserve **une référence courante vers `ReservationBook`**. `current.stock`
est sa vue immuable de quantités. Appeler C05a directement puis publier son
résultat en parallèle contournerait les engagements : cette utilisation n'est
pas une composition valide. Les tickets ne sont pas une barrière contre du code
Python malveillant disposant de la mémoire du processus.

Un plan n'est engageable que sur son exact instantané `source`. Sur cette même
source, répéter `commit(plan)` rend le même résultat, sans nouveau débit. Sur
l'instantané suivant, ce plan est périmé. C'est l'API immuable C05a ; elle ne se
confond pas avec le contrôleur mutable C04c qui adopte son résultat en interne.
Les données équivalentes d'une autre instance ne suffisent pas.

L'hôte sérialise la vérification et le remplacement de sa référence courante.
Conserver un ancien instantané permet volontairement une branche indépendante ;
le module ne synchronise ni threads, ni plusieurs processus, ni plusieurs jeux.
La révision appartient à toute la composition. Un cycle de stock net nul peut
réduire une réservation : le stock est alors partagé, mais la révision composée
augmente. Un lot vide ou une libération vide d'un ticket actif réutilise la même
composition.

Une réservation terminée est retirée. Son nom peut être réutilisé, mais son
ancien ticket ne désigne pas le nouveau travail. Le ticket reste identique lors
d'une utilisation ou d'une libération partielle. Il ne remplace ni une identité
durable de commande, ni les permissions sociales ou économiques de l'application.

## 5. Temps et conservation choisis par le client

Le noyau ne consulte ni l'horloge murale, ni une file, ni la cadence graphique.
Une expiration peut être un événement explicite qui demande
`prepare_release(ticket)` : une lecture ne libère rien. Grâce à l'occurrence du
ticket, une ancienne échéance ne peut annuler une nouvelle réservation du même
nom. Aucun `expires_at` décoratif n'est accepté sans moteur pour le faire agir.

La tranche travaille en mémoire et ne fournit pas de codec de reprise. Les
plans et tickets ne sont pas sérialisables par contrat. Un client peut abandonner
une intention et son reliquat, ou conserver stocks, allocations actives et
activités dans son propre format cohérent, puis reconstruire des tickets locaux.
Il ne doit pas conserver une activité supposée garantie en supprimant ses
engagements. Une construction `ReservationBook(stock)` déclare une nouvelle
autorité **sans réservation** ; ce n'est pas une migration automatique.

Les révisions locales suivent les entiers de C05a, sans plafond filaire nouveau.
Un portage fixe ses bornes et son refus d'épuisement avant d'adopter un format de
reprise. Les quantités ont déjà leurs bornes exactes ; les caches de réservation
ne peuvent dépasser le contenu du stock correspondant.

## 6. Réseaux et autres familles

Le [réseau C05b](F05_1_RESEAUX_A_CAPACITE.md) propose des transports sans posséder
les quantités. Son paramètre `source_limits` peut limiter les prélèvements à
`current.available(bin_id)`, ou aux allocations d'un ticket. Le client prépare
ensuite les transferts proposés **sur `ReservationBook`**, et conserve l'identité
du réseau utilisé. Il ne publie pas directement le `StockPlan` du pont.

```python
from noyau.stocks import ResourceKind, StockBin, StockBook
from noyau.reservations import Claim, ReservationBook
from noyau.networks import Network, Link
from noyau.network_stocks import Delivery, prepare_delivery

current = ReservationBook(StockBook([ResourceKind("r", "unité")], [
    StockBin("s", "r", 10, 10), StockBin("d", "r", 0, 10)]))
current = current.commit(current.prepare_reserve("autre", [Claim("s", 7)]))
network = Network("r", ["a", "b"], [Link("liaison", "a", "b", 10)])
answer = prepare_delivery(network, current.stock, {"a": "s"},
                          [Delivery("d", "b", 6)],
                          source_limits={"a": current.available("s")})
proposal = current.prepare_transfers(answer.plan.transfers)
assert proposal.accepted and answer.missing["d"] == 3
current = current.commit(proposal)
assert current.stock.bin("s").quantity == current.reserved("s") == 7
assert current.stock.bin("d").quantity == 3
```

Le calcul et la publication de cet exemple sont sérialisés par l'hôte. Si la
topologie a changé entre les deux, l’hôte doit refuser et repréparer la proposition
réseau : ce contrôle n’est exécuté automatiquement ni par `StockBook.commit`
ni par `ReservationBook.commit`.
Une nouvelle réservation invalide le plan composé. La réservation source ne retient aucune
capacité de liaison ni place en destination.

Les activités F06 peuvent référencer ce registre sans posséder un deuxième
stock ; F12 peut lui ajouter des droits et règles d'échange ; F07 peut demander
un apport confirmé ; F09 peut proposer une affectation. Aucun de ces raccords
ne s'active implicitement. Une disponibilité réelle et la connaissance qu'un
agent en possède restent deux faits distincts.

## 7. Préparer l'engagement commun du coût et de son effet

La réservation seule n'exécute pas l'action. Pour une dépense comptable et un
effet immuable, l'hôte peut construire entièrement un **instantané composé**,
puis adopter une seule référence. L'exemple suivant est une recette d'intégration
exécutable, pas un moteur universel de transformations ni une transaction entre
deux propriétaires mutables.

```python
from dataclasses import dataclass
from noyau.stocks import ResourceKind, StockBin, StockBook, Transfer
from noyau.reservations import Claim, ReservationBook

@dataclass(frozen=True)
class State:
    resources: ReservationBook
    completed: int

@dataclass(frozen=True)
class Proposal:
    before: State
    after: State

def prepare_action(before, ticket, *, effect_allowed):
    cost = before.resources.prepare_transfers(
        [Transfer("available", "spent", 2)], reservation=ticket)
    if not cost.accepted or not effect_allowed:
        return None
    resources_after = before.resources.commit(cost)  # valeur privée, pas d'écriture
    return Proposal(before, State(resources_after, before.completed + 1))

def commit(current, proposal):
    if proposal.before is not current:
        raise ValueError("stale_plan")
    return proposal.after

resources = ReservationBook(StockBook([ResourceKind("credit", "point")], [
    StockBin("available", "credit", 4, 4), StockBin("spent", "credit", 0, 4)]))
hold = resources.prepare_reserve("action", [Claim("available", 2)])
resources = resources.commit(hold)
current = State(resources, 0)
assert prepare_action(current, hold.ticket, effect_allowed=False) is None
assert current.resources.stock.bin("spent").quantity == 0
proposal = prepare_action(current, hold.ticket, effect_allowed=True)
assert current.completed == 0
current = commit(current, proposal)  # une seule publication par l'hôte
assert current.completed == 1 and current.resources.stock.bin("spent").quantity == 2
assert not current.resources.reservations
```

Tout calcul susceptible d'échouer précède cette publication. Les futurs
adaptateurs devront inclure les dépendances de l'effet dans le même instantané,
et ne pas appeler deux contrôleurs externes mutables successivement. Un callback
pur peut préparer une valeur ; il ne doit pas écrire dans le monde, envoyer un
message ou modifier un fichier pendant cette préparation. Le présent exemple
ne vérifie pas une règle d'effet arbitraire et n'est pas un format de sauvegarde.

`spent` est un compte borné qui reçoit des unités ; ce n'est pas une combustion.
Les bilans de conversion, émissions, produits et déchets restent le prochain
contrat à établir pour les transformations. Une loi détaillée sera facultative :
un jeu peut conserver un coût abstrait explicite.

## 8. Coût et critères de validation

Les lectures utilisent un total réservé par stock, mis à jour sur modification.
Les objets `StockBin` et les réservations non touchés sont partagés. Une écriture
copie encore des dictionnaires de références : stocks pour un transfert,
réservations et totaux concernés pour une modification d'engagement. Le contrôle
des préfixes relit au plus 128 transferts, après préparation C05a ; un candidat
C05a peut donc avoir été construit puis abandonné si une allocation est refusée.
Ce coût est mesuré, sans prétendre que tout est constant.

Les tests ciblent conflits de réservation, refus tardifs, cycles, tickets
anciens, saturation, immutabilité et frontières d'import. Un oracle distinct
recalcule les allocations et disponibilités après des séquences d'opérations.
Les preuves et limites sont dans le [reçu C05c](../receipts/c05c-2026-12-27.json).
Le banc [c05c_reservations.py](../benchmarks/c05c_reservations.py) distingue lecture,
préparation, nombre d'engagements actifs et mémoire après abandon des anciens
instantanés. Il ne certifie pas les performances sur Chromebook ARM64.

## Extension livrée : transformations et effets C05d

Le [guide C05d](C05D_TRANSFORMATIONS_ET_EFFETS.md) fournit maintenant une conversion qui utilise les entrées couvertes par un ticket et conserve son reliquat, ainsi qu’un coordinateur facultatif ressources/effet. Les exemples hôtes de ce guide restent valides. Une transformation ne recrée pas le registre à partir de son stock : cela effacerait les engagements. Activités prolongées, outils, créneaux et reprise restent à développer.
