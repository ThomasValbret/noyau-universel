# C05b — Réseaux à capacité bornée

**API Python expérimentale, modèle `ordered-capacity-network/v1`.** Cette brique répond à une question : avec ces réserves, ces liaisons et ces demandes, combien arrive à chacun ? Elle peut représenter les plafonds de transport d’une canalisation d’eau, d’un tableau électrique, d’une ventilation, d’une route de caravanes ou d’un canal de moulin. Le jeu choisit ce que représentent ces plafonds.

[`noyau.networks`](../noyau/networks.py) n’importe aucune autre brique. [`noyau.network_stocks`](../noyau/network_stocks.py) est un raccord facultatif avec les [stocks C05a](C05A_STOCKS_ET_TRANSFERTS.md). C05b est une première tranche de [F05.1 et F05.2](families/F05-reseaux.md). Il n’impose aucune carte, animation, horloge ou sauvegarde.

## 1. Les valeurs

| Valeur | Champs | Sens |
| --- | --- | --- |
| `Link` | `id`, `a`, `b`, `capacity`, `open`, `one_way` | Limite entre deux ports, en unités entières par répartition |
| `Demand` | `id`, `port`, `quantity` | Quantité voulue à un port |
| `Network` | `resource`, `ports`, `links` | Réseau immuable pour une seule ressource |
| `Allocation` | `delivered`, `drawn`, `through`, `missing`, `link_checks` | Ce qui arrive, ce qui est pris, le flux net signé par liaison, ce qui manque et le travail compté |

Une répartition n’a pas de durée. L’hôte décide si elle représente une minute ou un jour et y rapporte ses capacités. Deux appels successifs n’ont pas de mémoire commune : pour partager une limite dans un même intervalle, il faut réunir les demandes dans un seul appel.

## 2. La règle

1. Le tronçon le plus étroit limite tout son chemin ; les chemins parallèles s’additionnent.
2. Les demandes sont servies dans l’ordre fourni. Une demande reçoit tout ce qui peut passer sans réduire une demande antérieure. Le trajet d’une demande antérieure peut changer.
3. Ce qui est pris est égal à ce qui arrive. Il n’y a ni perte, ni délai, ni contenu dans les liaisons.
4. L’ordre des ports, des liaisons et des réserves ne change pas le résultat.

L’ordre des demandes est la politique de délestage. Il appartient au jeu : respirer avant d’éclairer, ou l’inverse.

Une répartition proportionnelle serait une autre règle nommée. Elle ne modifie pas silencieusement ce profil de priorité. Une liaison bidirectionnelle porte un **flux net signé**, borné entre l’opposé de sa capacité et sa capacité : les flux contraires peuvent s’annuler. Ce modèle ne réserve pas séparément deux files de circulation opposées.

## 3. Exemple : deux usages d’un même câble

```python
from noyau.networks import Demand, Link, Network

power = Network("energy-J", ("generator", "hub", "air", "lamps"), (
    Link("main", "generator", "hub", 5),
    Link("to-air", "hub", "air", 4),
    Link("to-lamps", "hub", "lamps", 4),
))
result = power.allocate({"generator": 20}, (Demand("breathe", "air", 4), Demand("see", "lamps", 4)))
assert dict(result.delivered) == {"breathe": 4, "see": 1}
assert dict(result.missing) == {"see": 3}
```

Ici, l’unité choisie est le joule entier sur l’intervalle déclaré par l’hôte. Un nombre de watts ne doit pas être ajouté à une réserve de joules sans conversion explicite par la durée.

## 4. Exemple : un moulin, avec de vrais stocks

`prepare_delivery` tient aussi compte du contenu des réserves et de la place à l’arrivée. Le registre C05a reste le seul propriétaire des quantités ; rien ne change avant `commit`.

```python
from noyau.network_stocks import Delivery, prepare_delivery
from noyau.networks import Link, Network
from noyau.stocks import ResourceKind, StockBin, StockBook

book = StockBook((ResourceKind("water", "L"),), (
    StockBin("spring", "water", 50, 50),
    StockBin("mill", "water", 0, 100),
    StockBin("trough", "water", 8, 10),
))
canal = Network("water", ("spring", "fork", "mill", "trough"), (
    Link("ditch", "spring", "fork", 7),
    Link("race", "fork", "mill", 20),
    Link("gutter", "fork", "trough", 20),
))
prepared = prepare_delivery(canal, book, {"spring": "spring"},
                            (Delivery("trough", "trough", 9), Delivery("mill", "mill", 40)))
book = book.commit(prepared.plan)
assert [book.bin(name).quantity for name in ("spring", "mill", "trough")] == [43, 5, 10]
```

Le raccord conserve les deux explications d’une livraison incomplète. Les valeurs sont indexées par identité de contenant ; les entrées nulles sont omises :

| Champ du résultat préparé | Sens |
| --- | --- |
| `capacity_missing` | Partie de la demande d’origine qui ne tient pas dans le contenant destinataire |
| `allocation.missing` | Partie qui tient, mais que les réserves et les liaisons ne permettent pas de livrer |
| `missing` | Total non livré par rapport à la demande d’origine : somme des deux précédents |
| `network` | Instantané de topologie utilisé pour le calcul |
| `plan` | Proposition locale de C05a, préparée depuis l’instantané exact des stocks |
| `link_checks` | Budget utilisé par le solveur **et** la décomposition des flux en transferts |

Dans l’exemple, `prepared.capacity_missing` vaut `{"trough": 7}`, `prepared.allocation.missing` vaut `{"mill": 35}` et `prepared.missing` vaut `{"trough": 7, "mill": 35}`. Le manque n’est donc pas effacé quand un contenant est plein.

Un même contenant apparaît une seule fois dans la requête, comme source ou comme destination ; plusieurs ports ne peuvent pas compter deux fois la même réserve. Les transferts suivent les directions du **flux final positif**, après les éventuels changements de trajet. Deux réseaux déconnectés ne produisent pas de transferts croisés entre leurs réserves. Les fragments qui relient la même réserve à la même destination sont regroupés. Si plus de 128 couples source/destination sont nécessaires, l’ensemble est refusé avec `ValueError` avant de préparer un résultat ; aucun préfixe n’est appliqué.

### Limiter explicitement une source

`prepare_delivery(..., source_limits={port: quantité, ...})` peut utiliser une limite inférieure à la quantité présente dans chaque réserve. Les clés doivent correspondre exactement aux ports de `sources`, et chaque quantité doit être un entier entre zéro et le stock correspondant. `None`, valeur par défaut, rend la totalité du stock disponible au calcul.

```python
from noyau.network_stocks import Delivery, prepare_delivery
from noyau.networks import Link, Network
from noyau.stocks import ResourceKind, StockBin, StockBook

book = StockBook((ResourceKind("water", "L"),), (
    StockBin("reserve", "water", 10, 10), StockBin("receiver", "water", 0, 10),
))
network = Network("water", ("s", "t"), (Link("pipe", "s", "t", 10),))
prepared = prepare_delivery(network, book, {"s": "reserve"},
                            (Delivery("receiver", "t", 8),), source_limits={"s": 3})
assert dict(prepared.allocation.delivered) == {"receiver": 3}
assert dict(prepared.missing) == {"receiver": 5}
assert book.bin("reserve").quantity == 10
```

Cette limite est une donnée du client, **pas un droit réservé**. Une composition avec des réservations peut donner les quantités disponibles, puis contrôler les transferts proposés auprès de son propriétaire de réservations avant d’adopter un état commun. Le réseau n’importe pas cette famille et ne conserve pas de copie autoritaire des quantités.

### Dépendances au moment de publier

`StockBook.commit(prepared.plan)` vérifie l’instantané du stock, pas la topologie. L’hôte doit aussi vérifier que `prepared.network` est encore son réseau courant avant d’adopter le résultat. Une fermeture de vanne, un changement de capacité ou une autre réservation peut imposer une nouvelle préparation. Le raccord ne fournit pas de transaction distribuée, de réservation de capacité pour un intervalle, ni de protection contre deux propriétaires concurrents. Deux calculs indépendants ne partagent pas automatiquement les plafonds des liaisons.

## 5. Budget de calcul

`Network.allocate(..., max_link_checks=1_000_000)` et `prepare_delivery(..., max_link_checks=1_000_000)` acceptent un plafond entier explicite, de zéro à `2**63 - 1`. Le défaut est un million d’inspections de liaisons. Une inspection est comptée pour chaque entrée d’adjacence examinée par une recherche, même si le voisin est déjà connu ou la capacité épuisée. Le raccord compte aussi chaque liaison de flux positif copiée dans son index de décomposition et chaque entrée examinée pendant cette décomposition. Toutes les recherches d’un appel partagent le même plafond.

Si une inspection supplémentaire est nécessaire après épuisement, `NetworkBudgetExceeded` est levée. L’exception expose `code = "link_check_budget_exhausted"`, `limit` et `link_checks`, le nombre déjà consommé. Aucun `Allocation`, `NetworkTransfer` ou nouveau stock partiel n’est retourné. Il reste possible de calculer sans liaison, au même port, avec un budget nul. Si les réserves sont vides ou ont été entièrement distribuées, les demandes restantes sont signalées non satisfaites sans parcourir le graphe.

Ce compteur ne couvre pas toute instruction CPU : validation, copie bornée des entrées, opérations sur les ports, tri et construction du résultat restent nécessaires. Il ne garantit aucune durée en millisecondes. `Allocation.link_checks` compte le seul solveur ; `NetworkTransfer.link_checks` inclut son raccord. L’hôte peut choisir un budget adapté, refaire le calcul hors de l’animation, ou sélectionner explicitement un modèle plus simple. Le dépassement ne réduit jamais silencieusement les quantités livrables.

## 6. Domaine et portabilité

- Une liaison est un plafond, pas une loi physique. Il n’y a ni pression, ni tension, ni résistance, ni chaleur. Ces lois relèvent de F05.3.
- Les trajets sont valides, sans promesse d’être les plus courts.
- Les quantités sont entières dans `0..2**63 - 1` ; l’hôte choisit une unité assez fine. Les identifiants sont des textes imprimables de 1 à 128 caractères, sans espaces aux extrémités. Les booléens ne sont pas des quantités.
- Au plus 10 000 ports, 20 000 liaisons, 10 000 sources et 1 000 demandes. Les tailles sont vérifiées avant de matérialiser les entrées admises. Ces bornes ne sont pas une promesse de vitesse.
- Un accumulateur peut atteindre `10_000 * (2**63 - 1)`. La capacité résiduelle d’une liaison bidirectionnelle peut atteindre `2 * (2**63 - 1)` lors d’un changement de direction, même si le flux final tient dans l’intervalle signé initial. Un portage doit conserver ces calculs exacts sans débordement ; il ne suffit pas de tout stocker dans un entier signé sur 64 bits.
- Un futur adaptateur de débit devra préciser la durée, la conversion en unités entières et le traitement des restes fractionnaires. Ce lot ne promet pas qu’arrondir séparément chaque petit intervalle donnera le même résultat qu’un intervalle global.
- Aucun export n’est fourni : l’hôte garde sa définition du réseau et reconstruit la valeur.

## 7. Vérifications

Les [essais de contrat](../tests/test_networks.py) comparent 300 petits réseaux tirés au hasard à un calcul indépendant qui essaie toutes les coupures possibles. Ils vérifient le bilan de chaque port, la priorité de chaque demande et l’indifférence à l’ordre de déclaration. Ils couvrent aussi les sources vides, la limite exacte du budget commun, la décomposition sur des composantes déconnectées, le regroupement des chemins parallèles, les limites de sources et le refus complet au-delà des 128 transferts.

Un [second oracle](../tests/test_networks_oracle.py) énumère **tous** les flux entiers et tous les vecteurs de livraisons de 500 petits cas reproductibles, puis compare le meilleur vecteur lexicographique au résultat du solveur. Il ne réutilise ni la recherche de chemin ni les capacités résiduelles de l’implémentation. Deux cents autres cas vérifient la composition avec les stocks, l’accessibilité de chaque couple source/destination dans le flux positif et les bornes du budget. Ces nombres sont des cas internes aux tests, pas autant de méthodes `unittest`.

Ces vérifications ne constituent pas une qualification de performance sur Chromebook ARM64. Un hôte recalcule quand une demande, une vanne ou une réserve change, pas à chaque image. La génération des objets graphiques, leur déplacement et le calcul des flux restent des opérations distinctes.


## Livraison, provenance et suites

Cette tranche est nommée **C05b** dans le plan transversal. Elle reprend la
[PR #20](https://github.com/ThomasValbret/noyau-universel/pull/20), commit
`76cec991c1414d3afb34438748210cadfb6f654e`, en conservant son origine. La revue
ajoute une décomposition des flux pour les transferts, un budget de travail
partagé, le court-circuit sans source, les manques complets et les limites
facultatives de prélèvement. Le [reçu](../receipts/c05b-2026-12-27.json) distingue
les essais initiaux et ceux de la livraison combinée avec C04c.4.

Les quatre questions de la proposition reçoivent les décisions suivantes :

1. **Place :** C05b est la première tranche de réseau, après C05a. F05.1–2 restent
   partiels : délais, files, réservations et frontières ouvertes ne sont pas livrés.
2. **Priorité :** l'ordre explicite est conservé. Un partage proportionnel aura
   un autre profil nommé, sans modifier silencieusement le résultat existant.
3. **Unités :** le comptage entier reste compatible avec un futur adaptateur
   débit/durée explicite ; il n'est pas lui-même un modèle de flux continu.
4. **Suite :** les réservations locales C05c passent avant la spécialisation des
   équipements. La future fiche F03 demeure autonome et ne prend pas le catalogue
   du Vaisseau pour définition du noyau.

Aucune modification de jeu client ni nouvelle vérification de la comparaison
avec le Vaisseau annoncée dans la PR source n'est revendiquée. Le
[banc CPU](../benchmarks/c05b_networks.py) mesure quelques chaînes et un réseau
sans source ; ce ne sont ni un cas de complexité maximale, ni une qualification
Chromebook. Les stocks, réservations et bilans de transformation restent des
capacités séparées.
