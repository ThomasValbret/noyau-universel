# C05g — Reprise facultative des ressources et activités

**Profil expérimental `0.1.0a25` — 28 décembre 2026.** Ce lot prolonge [C05f](C05F_COORDINATION_ACTIVITES.md) sans modifier ses règles d’exécution. Il fournit un instantané de données cohérent, pas un service de stockage ni une sauvegarde obligatoire du monde entier. Les [ressources](C05C_RESERVATIONS_LOCALES.md), [transformations](C05D_TRANSFORMATIONS_ET_EFFETS.md) et [activités autonomes](C05E_ACTIVITES_DANS_LE_TEMPS.md) restent utilisables séparément.

## 1. Choisir ce que le jeu conserve

| Choix | Opération | Résultat |
| --- | --- | --- |
| Ne rien conserver | Aucun appel à ces adaptateurs | Le fonctionnement courant est inchangé |
| Conserver les ressources seules | `export_resource_state` puis `restore_resource_state` | Quantités, capacités, données et allocations ; l’hôte rattache tous leurs propriétaires aux nouveaux tickets |
| Reprendre le groupe | `export_activity_group` puis `restore_activity_group` | Ressources, engagements, occurrences, règles déclarées et progression cohérents à une même frontière |
| Abandonner les intentions dans la sauvegarde | `export_activity_group(..., keep_intentions=False)` | Produits et données acquis conservés ; engagements du groupe libérés dans la copie ; aucune activité future sauvegardée |
| Abandonner dans la partie courante | Préparer puis adopter `prepare_abandon_activity_group` | Même abandon explicite, sans avancer le temps, remboursement ou compensation implicite |

**La granularité peut rester hétérogène, même à l’écran.** Un travail par lots et un travail détaillé peuvent partager les mêmes ressources. Aucune sauvegarde de la caméra, des formes graphiques ou de leurs caches n’est imposée ici. La [fiche F14](families/F14-resolution.md) reste la référence pour distinguer coexistence et transformation des représentations.

Une sauvegarde qui conserve une intention garde les engagements nécessaires à cette intention. Abandonner une intention ne restitue pas une matière déjà transformée. Un objet « travail en cours » reste un stock s’il a été produit explicitement ; une simple jauge abandonnée ne crée pas cet objet à sa place.

## 2. Deux adaptateurs indépendants de l’exécution courante

`noyau.resource_checkpoint` exporte un `ResourceState`, dont les ressources peuvent être `None`, un `StockBook` ou un `ReservationBook`. Il restaure les comptes avec leurs constructeurs validés, puis émet de nouveaux tickets locaux pour les allocations. Le résultat `RestoredResources` contient l’état et la correspondance des tickets par identifiant.

`noyau.activity_group_state` ajoute le propriétaire des allocations : un `ActivityGroup` et toutes ses occurrences retenues. Le résultat `RestoredActivityGroup` contient le groupe et les nouveaux handles par identifiant d’occurrence. Le tas d’échéances et les liens entre propriétaires et tickets sont reconstruits.

Le format du groupe est **local et fermé** : chaque réservation active doit appartenir à exactement une occurrence incluse. Si le registre contient un engagement détenu par un autre système, l’export et la reprise de groupe refusent explicitement ce périmètre incomplet. Le format de ressources seul peut le représenter, mais l’hôte doit alors restaurer les autres propriétaires dans sa propre composition. Aucun engagement extérieur n’est effacé pour rendre le fichier acceptable.

## 3. Ce qui est retenu et ce qui est reconstruit

Sont retenus les types de ressources et unités, contenants, quantités, capacités, allocations restantes, données d’effet, horloge, frontière courante, rangs d’admission, progression, dates acquises et définitions nécessaires. Les demandes de réservation initiales sont conservées pour contrôler leur reliquat.

Les définitions temporelles, recettes, actions et manifestes de règles sont regroupés en tables partagées. Une recette décrit ses ports, coefficients de bilan et frontières, pas ses résultats dérivés. Les totaux, disponibilités, index, tas d’échéances et identités locales sont reconstruits. Les anciennes commandes, propositions préparées, rapports intermédiaires et historiques de positions ne sont pas inclus.

Les quantités et dates utilisent des chaînes décimales canoniques ; elles ne passent pas par un flottant. Les révisions techniques du format sont également des entiers non négatifs sur 64 bits. Une révision d’exécution Python dépassant ce profil peut continuer à fonctionner en mémoire, mais cet export la refuse plutôt que la tronquer.

## 4. Aucune fonction chargée depuis le fichier

Une règle d’effet est représentée uniquement par son identifiant, sa version et ses paramètres déclarés. La reprise exige que l’hôte fournisse les `EffectRule` correspondantes. Aucun `pickle`, nom de module à importer, fonction ou script ne vient du fichier.

Les manifestes sont comparés selon le codec exact du noyau : `true` et `1` ne sont pas interchangeables. Un identifiant ou une version absent produit `missing_rule` ; des paramètres différents produisent `rule_mismatch`. Un manifeste fourni plusieurs fois est ambigu. À l’export, deux callbacks distincts associés au même manifeste sont refusés.

**Un manifeste ne prouve pas l’identité du code.** Le jeu doit conserver la signification de ses règles ou effectuer une migration explicite. La bibliothèque n’authentifie pas les fichiers et ne déduit pas la validité historique d’un ensemble de valeurs qui paraît cohérent.

Même les occurrences terminées conservent leurs définitions tant que le jeu choisit de les retenir. Pour ne plus devoir fournir leurs règles au chargement, l’hôte peut oublier ces intentions terminales avant export, ou exporter sans aucune intention. Les acquis restent dans les ressources et données, pas dans leur ancien callback.

## 5. Contrôles de reprise

Le chargement vérifie le document complet avant de retourner une autorité utilisable. Les champs inconnus, identifiants dupliqués, index de tables invalides, tables inutilisées, horloges incompatibles et valeurs non canoniques sont refusés.

La frontière du groupe doit être déjà réglée : aucune activité ne peut venir du futur ni conserver un jalon dû à cette frontière. L’ordre date/rang/étape reste celui de C05f. Les modes, temps actifs, curseurs et dates de fin sont revalidés par le contrat temporel existant, sans exécuter les jalons.

Pour chaque occurrence active, l’import compare sa réservation restante aux demandes initiales diminuées des **entrées brutes réservées des étapes déjà acquises**. Les sorties ne rechargent pas le ticket. Les coûts peuvent être regroupés sur un même contenant et multipliés par un nombre de lots. Une disparition, un remplissage artificiel ou un partage du même ticket entre deux propriétaires sont refusés.

Ce contrôle comptable n’exécute pas la règle d’effet et ne prouve pas tous les événements passés. Les préconditions d’une étape future ne sont pas supposées vraies : une action dont le contenant futur est absent peut rester une intention valide, puis être refusée normalement lorsqu’elle est demandée.

Une erreur tardive ne remplace aucune partie de l’état vivant. La reprise retourne un nouveau groupe complet ; **l’hôte adopte ensemble ce groupe et ses handles**, puis retire l’ancien propriétaire de son exécution courante. Garder volontairement deux copies constitue deux branches de simulation, pas une transaction distribuée qui empêcherait leur double utilisation.

## 6. Exemple : ressources et nouveau ticket

```python
from noyau import codec
from noyau.reservations import Claim, ReservationBook
from noyau.resource_actions import ResourceState
from noyau.resource_checkpoint import export_resource_state, restore_resource_state
from noyau.stocks import ResourceKind, StockBin, StockBook, Transfer

stock = StockBook([ResourceKind("matiere", "unite")], [
    StockBin("source", "matiere", 10, 10),
    StockBin("destination", "matiere", 0, 10),
])
book = ReservationBook(stock)
hold = book.prepare_reserve("transport", [Claim("source", 6)])
book = book.commit(hold)
book = book.commit(book.prepare_transfers(
    [Transfer("source", "destination", 4)], reservation=hold.ticket))
state = ResourceState(book, {"livraison_acquise": True})

text = codec.dumps(export_resource_state(state))
restored = restore_resource_state(codec.loads(text))
new_book = restored.state.resources
assert new_book.stock.bin("source").quantity == 6
assert new_book.reserved("source") == 2
assert new_book.available("source") == 4
assert new_book.prepare_release(hold.ticket).reason == "foreign_reservation"
new_ticket = restored.tickets["transport"]
released = new_book.commit(new_book.prepare_release(new_ticket))
assert released.available("source") == 6
assert released.stock.bin("destination").quantity == 4
```

L’hôte rattache explicitement le propriétaire du transport au nouveau ticket ; conserver le même nom ne valide pas l’ancien objet Python. Pour une activité en cours, utiliser l’export composé suivant plutôt qu’une reprise indépendante des stocks.

## 7. Exemple : reprendre un travail partiel sans repayer le passé

```python
from noyau import codec
from noyau.activities import ActivityDefinition, Stage
from noyau.activity_group import ActivityGroup
from noyau.activity_group_state import export_activity_group, restore_activity_group
from noyau.commands import Accept
from noyau.contracts import StableId
from noyau.reservations import Claim, ReservationBook
from noyau.resource_actions import EffectRule, ResourceState
from noyau.resource_activities import StageAction
from noyau.stocks import ResourceKind, StockBin, StockBook
from noyau.temporal import Clock
from noyau.transformations import BalanceLaw, Recipe, ResourcePort

clock = Clock(StableId("demo", "time"), StableId("demo", "epoch"))
stock = StockBook([ResourceKind("raw", "u"), ResourceKind("piece", "piece")], [
    StockBin("source", "raw", 8, 8), StockBin("products", "piece", 0, 4),
])
def count(data, payload, plan):
    return Accept({"pieces": data["pieces"] + 1}, None)
rule = EffectRule("count-piece", 1, count)
recipe = Recipe("make", 1, [ResourcePort("in", "raw", 2)],
                [ResourcePort("out", "piece", 1)],
                balances=[BalanceLaw("declared-count", "u", {"raw": 1, "piece": 2})])
action = StageAction(recipe, {"in": "source", "out": "products"},
                     funding="reserved", rule=rule)
definition = ActivityDefinition("two-pieces", clock, [
    Stage("first", clock.duration(3)), Stage("last", clock.duration(7)),
])
group = ActivityGroup(clock, ResourceState(ReservationBook(stock), {"pieces": 0}))
plan = group.prepare_add("job", definition, {"first": action, "last": action},
                         claims=[Claim("source", 4)])
group = group.commit(plan)
handle = plan.handle
group = group.commit(group.prepare_start(handle))
group = group.commit(group.prepare_advance(clock.instant(4)))
group = group.commit(group.prepare_pause(handle))
assert group.state.data == {"pieces": 1}

text = codec.dumps(export_activity_group(group))
restored = restore_activity_group(codec.loads(text), rules=[rule])
current, handle = restored.group, restored.handles["job"]
assert current.state.data == {"pieces": 1}
assert current.state.resources.reserved("source") == 2
current = current.commit(current.prepare_advance(clock.instant(20)))
current = current.commit(current.prepare_resume(handle))
current = current.commit(current.prepare_advance(clock.instant(100)))
assert current.read(handle).finished_at.ticks == 26
assert current.state.resources.stock.bin("source").quantity == 4
assert current.state.resources.stock.bin("products").quantity == 2
assert current.state.data == {"pieces": 2}
```

Les durées et coefficients de cet exemple sont des conventions de démonstration. La pause de quatre à vingt ne produit aucun travail. La reprise n’exécute pas à nouveau le premier jalon. L’exemple utilise du JSON en mémoire ; écrire ces octets sur disque relève du stockage choisi par l’application.

## 8. Exemple : ne garder que les acquis

```python
from noyau.activities import ActivityDefinition, Stage
from noyau.activity_group import ActivityGroup
from noyau.activity_group_state import (
    export_activity_group, restore_activity_group, prepare_abandon_activity_group,
)
from noyau.commands import Accept
from noyau.contracts import StableId
from noyau.reservations import Claim, ReservationBook
from noyau.resource_actions import EffectRule, ResourceState
from noyau.resource_activities import StageAction
from noyau.stocks import ResourceKind, StockBin, StockBook
from noyau.temporal import Clock

clock = Clock(StableId("abandon", "time"), StableId("abandon", "epoch"))
book = ReservationBook(StockBook([ResourceKind("r", "u")], [StockBin("bin", "r", 6, 6)]))
rule = EffectRule("mark", 1, lambda data, payload, plan: Accept({"acquired": True}, None))
definition = ActivityDefinition("work", clock, [
    Stage("mark", clock.duration(1)), Stage("finish", clock.duration(9)),
])
group = ActivityGroup(clock, ResourceState(book, {"acquired": False}))
plan = group.prepare_add("job", definition, {"mark": StageAction(rule=rule)},
                         claims=[Claim("bin", 4)])
group = group.commit(plan)
group = group.commit(group.prepare_start(plan.handle))
group = group.commit(group.prepare_advance(clock.instant(2)))

saved = export_activity_group(group, keep_intentions=False)
restored = restore_activity_group(saved)  # Aucun callback futur à fournir.
assert restored.group.entries == {}
assert restored.group.state.data == {"acquired": True}
assert restored.group.state.resources.available("bin") == 6
assert group.state.resources.reserved("bin") == 4  # Partie vivante inchangée.

abandon = prepare_abandon_activity_group(group)
current = group.commit(abandon)  # Choix explicite d’abandonner aussi dans cette partie.
assert current.now == group.now
assert current.state.data == group.state.data
assert current.state.resources.stock is group.state.resources.stock
assert current.state.resources.reservations == {}
```

Le choix global conserve toutes les intentions ou aucune. Pour une sélection plus fine, le jeu peut préparer une branche où les occurrences choisies sont annulées puis oubliées avant l’export. Une opération avec compensation demanderait une recette différente : elle n’est pas assimilée à la libération d’une réservation.

## 9. Budgets, coût et portabilité

`ResourceLimits` et `GroupCheckpointLimits` appartiennent à l’hôte receveur. Le fichier ne peut pas augmenter ses limites de contenants, allocations, occurrences ou tables. Le codec borne aussi taille, profondeur, chaînes et nœuds du document complet. Un export trop volumineux peut échouer sans empêcher le groupe de continuer ni invalider ses propositions courantes.

Ces opérations ne font pas partie de chaque tic : elles parcourent les données retenues lorsqu’elles sont explicitement demandées. Les tables évitent de sauvegarder plusieurs fois une définition identique. Les contrôles de reliquats parcourent les étapes acquises, sans rejouer leurs effets. La reconstruction des allocations par l’API publique copie des dictionnaires ; son coût peut être quadratique dans leur nombre. Aucun débit de chargement, consommation mémoire ou performance Chromebook n’est annoncé par ce lot.

Le format de données est fermé et versionné, fondé sur le codec exact existant. Les références aux tables sont des index décimaux locaux ; elles ne sont pas des identités d’univers ni des pointeurs mémoire. Les anciens handles, tickets et plans sont périmés après reprise. Une future implémentation dans un autre langage devra reproduire les invariants et fournir les règles d’effet côté hôte. Aucun port secondaire n’est prétendu livré.

## 10. Vérifications et limites

Les [tests de contrat](../tests/test_activity_group_checkpoint.py), [limites comptables](../tests/test_group_checkpoint_boundaries.py) et [chronologies avec reprises](../tests/test_activity_group_checkpoint_oracle.py) couvrent profils, corruptions, ordres, refus, non-rejeu et abandon. Les [tests de distribution](../tests/test_group_checkpoint_docs.py) exécutent les trois exemples et une copie des sources hors dépôt dans des interpréteurs isolés, sans construction de wheel. Voir le [reçu](../receipts/c05g-2026-12-28.json) et la [PR nº 28](https://github.com/ThomasValbret/noyau-universel/pull/28) pour les résultats effectivement exécutés.

Ce lot ne fournit ni transaction entre plusieurs propriétaires extérieurs, ni synchronisation de threads, ni déduplication persistante de commandes, ni écriture de fichier résistante à un arrêt brutal, ni chiffrement, ni authentification de sauvegarde, ni migration automatique. Les validations établissent la cohérence du modèle déclaré, pas la vérité physique de ses coefficients ni l’authenticité d’un passé non enregistré. Les autres familles restent facultatives.
