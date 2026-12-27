# C05a — Stocks discrets et transferts locaux

**Profil pratique sur CPU, API Python expérimentale.** Cette brique décrit des quantités entières dans des stocks de capacité bornée. Elle prépare un transfert, ou une suite ordonnée de transferts, puis rend un nouvel instantané seulement si toute la demande est admissible. Chaque quantité débitée est créditée ailleurs dans le même registre.

Le module [`noyau.stocks`](../noyau/stocks.py) utilise uniquement la bibliothèque standard. Il fonctionne sans carte, horloge, interface graphique ou simulation physique. Il réalise une première tranche des réserves de [F03](families/F03-matiere.md), fournit une opération locale utile au transport de [F05](families/F05-reseaux.md) et prépare les futurs moyens d'action de [F06](families/F06-processus.md).

[C05c — réservations locales](C05C_RESERVATIONS_LOCALES.md) compose désormais ce registre avec des engagements et une disponibilité contrôlée. C05a reste utilisable seul ; un client qui active les réservations publie les résultats du registre composé, sans écrire directement dans une seconde copie courante de ces stocks.

## 1. Une quantité et un propriétaire explicites

| Valeur | Champs | Sens |
| --- | --- | --- |
| `ResourceKind` | `id`, `unit` | Nature de ressource et nom de son unité entière |
| `StockBin` | `id`, `resource`, `quantity`, `capacity` | Identité du stock, ressource référencée, quantité et capacité |
| `Transfer` | `source`, `target`, `quantity` | Demande de déplacement d'une quantité strictement positive |
| `StockBook` | `kinds`, `bins` | Instantané immuable du registre de ressources et de stocks |
| `StockPlan` | Source, résultat éventuel, demandes et diagnostic | Proposition préparée, liée à son exact instantané source |

`resource` est l'identifiant d'une `ResourceKind` déclarée dans le registre. Il n'est pas le nom d'une classe de réservoir ou d'un équipement. Une même nature peut être répartie entre plusieurs stocks. Les identités sont uniques dans leur registre respectif et ne changent pas pendant un transfert.

La construction de `StockBook` **déclare l'état initial** fourni par l'application. Elle ne prétend pas produire ces quantités à partir d'une recette. L'hôte doit conserver la provenance de cette initialisation lorsque son jeu en a besoin. Les opérations de cette tranche ne créent ensuite aucune quantité et ne proposent aucun retrait sans contrepartie.

Il n'est pas nécessaire de créer un objet individuel par quantum. Dix mille unités peuvent tenir dans un seul `StockBin`. Le stock n'a pas de position ni de tic et ne possède aucune apparence obligatoire.

## 2. Granularité : une unité entière nommée

Le plus petit transfert vaut une unité de la ressource. L'application peut choisir `grain`, `millilitre`, `milligramme` ou une unité abstraite de jeu. Ce choix détermine la finesse du comptage ; il n'oblige pas à représenter les unités par des cellules, objets graphiques ou processus distincts.

Le champ `unit` est un nom. C05a ne convertit pas les millilitres en litres, ne déduit pas une masse d'un volume et ne mélange pas deux ressources ayant le même nom d'unité. Deux `ResourceKind` différentes restent incompatibles pour un transfert direct, même si leurs chaînes `unit` sont identiques.

Une quantité fractionnaire demande de choisir en amont une unité plus fine, ou un autre profil. La fonction ne l'arrondit pas. Les flottants, booléens et chaînes numériques sont refusés à la place des quantités entières.

Une capacité de 100 signifie « au plus 100 unités de cette ressource dans ce stock ». Elle n'atteste aucune taille, masse à vide, pression admissible, isolation ou compatibilité chimique d'un contenant physique. Ces propriétés appartiennent aux composants spécialisés qui pourront référencer le stock.

## 3. Un lot ordonné, admis entièrement ou refusé

`prepare_transfers` reçoit une liste ou un tuple d'au plus 128 demandes. Leur ordre est significatif. Chaque transfert utilise les quantités provisoires obtenues après les demandes précédentes du lot ; la capacité et la disponibilité sont vérifiées à cet instant intermédiaire.

Une quantité reçue au début du lot peut être retransférée plus loin dans le même lot. À l'inverse, un emplacement qui sera libéré plus tard n'est pas considéré libre dès maintenant. Deux stocks pleins ne peuvent donc pas échanger leurs contenus par deux demandes qui dépasseraient d'abord une capacité. Il faudrait une autre opération avec son propre modèle, ou un stock tampon explicitement fourni.

Si une demande échoue, les changements provisoires restent internes à la préparation. **Aucun transfert précédent du lot n'est publié.** `result` vaut `None` et `failed_at` indique le rang de la première demande refusée, en commençant à zéro.

Toutes les demandes doivent d'abord respecter le contrat de structure et de valeurs. Une liste trop longue, une quantité invalide ou un objet d'un mauvais type lèvent une erreur ; le module ne traite pas silencieusement le préfixe valide. Les refus métier d'une liste structurellement valide sont, eux, rendus dans le plan.

| Motif | Signification |
| --- | --- |
| `unknown_source` | Stock source absent |
| `unknown_target` | Stock cible absent |
| `same_bin` | Source et cible identiques |
| `resource_mismatch` | Les deux stocks ne portent pas la même ressource |
| `insufficient_stock` | Quantité source insuffisante à cette étape du lot |
| `capacity_exceeded` | Capacité cible dépassée à cette étape du lot |

## 4. Préparation, inspection et engagement local

| API | Utilité |
| --- | --- |
| `StockBook(kinds, bins)` | Valider une description initiale complète |
| `kind(id)` / `bin(id)` | Lire une définition ou un stock |
| `total(resource_id)` | Lire la somme exacte conservée pour cette ressource |
| `prepare_transfer(source_id, target_id, quantity)` | Préparer une demande unique |
| `prepare_transfers(transfers)` | Préparer le lot dans l'ordre fourni |
| `commit(plan)` | Obtenir le résultat accepté préparé depuis cet exact instantané |

Les vues `kinds` et `bins` sont en lecture seule. Les valeurs sont immuables. Une lecture d'identité inconnue lève `KeyError` ; elle ne fournit pas un stock vide. Une ressource déclarée sans aucun contenu a, elle, un total connu de zéro.

Le plan expose `source`, `result`, `accepted`, `reason`, `transfers`, `changes` et `failed_at`, ainsi que le modèle `integer-stock-transfer/v1`. Chaque `StockChange` décrit le changement net d'un stock avant et après le lot ; ces changements sont triés par identité. Un plan refusé n'en contient aucun. Les demandes conservent leur ordre, y compris les demandes situées après un refus, pour inspecter la proposition complète.

`commit` ne modifie pas l'ancien registre. L'hôte adopte le résultat comme son unique référence courante. Un plan préparé depuis une autre source est périmé, même si les deux sources se ressemblent. Il ne faut pas conserver deux registres courants concurrents pour la même réserve autoritaire.

Un lot vide est accepté sans changer l'instantané. Un lot valide dont le bilan final est identique peut aussi réutiliser sa source et conserver sa révision ; ses étapes intermédiaires ont tout de même été vérifiées. `transfers` reste la description de la demande, pas un journal durable d'exécution ou une preuve de consommation unique.

## 5. Exemple : répartir dix unités

Les quatre blocs Python de ce document sont autonomes et s'exécutent depuis la racine du dépôt.

```python
from noyau.stocks import ResourceKind, StockBin, StockBook, Transfer

book = StockBook(
    (ResourceKind("grains", "grain"),),
    (
        StockBin("reserve", "grains", 10, 10),
        StockBin("destination-a", "grains", 0, 6),
        StockBin("destination-b", "grains", 0, 4),
    ),
)
plan = book.prepare_transfers((
    Transfer("reserve", "destination-a", 6),
    Transfer("reserve", "destination-b", 4),
))
assert plan.accepted
assert book.bin("reserve").quantity == 10
distributed = book.commit(plan)
assert distributed.bin("reserve").quantity == 0
assert distributed.bin("destination-a").quantity == 6
assert distributed.bin("destination-b").quantity == 4
assert book.total("grains") == distributed.total("grains") == 10
```

Le registre ne crée pas de trajet entre ces stocks. Dans une application, l'autorisation de transfert peut dépendre d'un accès, d'un port, d'une conduite ou d'une opération de manutention. Ces préconditions supplémentaires doivent être vérifiées par la composition choisie.

## 6. Exemple : un refus tardif conserve tous les stocks

```python
from noyau.stocks import ResourceKind, StockBin, StockBook, Transfer

book = StockBook(
    (ResourceKind("ressource", "quantum"),),
    (
        StockBin("a", "ressource", 8, 10),
        StockBin("b", "ressource", 0, 3),
        StockBin("c", "ressource", 0, 10),
    ),
)
plan = book.prepare_transfers((Transfer("a", "c", 4), Transfer("a", "b", 4)))
assert not plan.accepted
assert plan.reason == "capacity_exceeded"
assert plan.failed_at == 1 and plan.result is None
assert book.bin("a").quantity == 8
assert book.bin("b").quantity == book.bin("c").quantity == 0
assert book.total("ressource") == 8
```

La première demande aurait été admissible seule. Le lot complet n'a pourtant publié aucun débit. Les quantités initiales restent disponibles pour une nouvelle proposition ; elles n'ont pas été réservées par ce plan refusé.

## 7. Exemple : une unité de même nom ne confond pas les ressources

```python
from noyau.stocks import ResourceKind, StockBin, StockBook

book = StockBook(
    (ResourceKind("lot-rouge", "unite"), ResourceKind("lot-bleu", "unite")),
    (StockBin("a", "lot-rouge", 5, 10), StockBin("b", "lot-bleu", 2, 10)),
)
plan = book.prepare_transfer("a", "b", 1)
assert not plan.accepted and plan.reason == "resource_mismatch"
assert book.total("lot-rouge") == 5
assert book.total("lot-bleu") == 2
```

Une conversion, une transformation ou un mélange exige un contrat supplémentaire. Renommer l'unité ou partager une chaîne de texte ne fournit pas cette loi.

## 8. Exemple : une demande ancienne ne s'engage pas sur un nouvel état

```python
from noyau.stocks import ResourceKind, StockBin, StockBook

book = StockBook(
    (ResourceKind("ressource", "unite"),),
    (
        StockBin("a", "ressource", 6, 6),
        StockBin("b", "ressource", 0, 6),
        StockBin("c", "ressource", 0, 6),
    ),
)
old_plan = book.prepare_transfer("a", "b", 2)
current = book.commit(book.prepare_transfer("a", "c", 1))
try:
    current.commit(old_plan)
except ValueError:
    pass
else:
    raise AssertionError("Une ancienne proposition ne doit pas être engagée ici.")
assert current.bin("a").quantity == 5
assert current.bin("b").quantity == 0
assert current.bin("c").quantity == 1
empty = current.prepare_transfers(())
assert empty.accepted and empty.result is current
```

Le plan doit être recalculé depuis l'état courant. Cette vérification locale ne remplace ni une réservation de longue durée ni un protocole de rejeu après redémarrage.

## 9. Bornes, calcul et portabilité

| Élément | Limite |
| --- | --- |
| Quantité d'un stock et capacité | Entiers entre 0 et `MAX_QUANTITY = 2**63 - 1` |
| Quantité transférée | Entier entre 1 et `MAX_QUANTITY` |
| Ressources distinctes | 128 |
| Stocks dans un registre | `MAX_BINS = 10_000` |
| Demandes dans un lot | 128 |
| Identifiant et unité nommée | Texte imprimable de 1 à 128 caractères, sans espaces aux extrémités |
| Total d'une ressource | Au plus `MAX_TOTAL_QUANTITY = MAX_QUANTITY * MAX_BINS` |

Le total par ressource est exact et peut dépasser la capacité d'un entier signé sur 64 bits. Un portage doit employer un accumulateur exact suffisamment large pour cette borne, tout en conservant les limites de chaque stock et de chaque demande. Il ne doit pas tronquer la somme ou convertir les quantités en flottants.

Les totaux sont calculés à l'initialisation et réutilisés : les transferts admis préservent chaque ressource séparément. Additionner les totaux de ressources différentes ne produit pas une masse ou un volume global sans autre loi.

Les stocks inchangés sont réutilisés. La préparation et la publication de nouveaux instantanés peuvent néanmoins copier des dictionnaires de références. Cette tranche ne promet pas un coût constant par lot ni un débit qualifié sur Chromebook. Elle ne recalcule rien en fonction de l'affichage.

Les [vecteurs de conformité](../tests/fixtures/c05a-vectors.json) et les [tests du module](../tests/test_stocks.py) accompagnent le contrat. Les plans restent des valeurs locales en mémoire : aucun format de sauvegarde, protocole de réseau ou ABI n'est fourni par cette tranche. Un portage conserve les entiers exacts, les capacités intermédiaires, l'ordre du lot, les refus et la vérification de la source ; il peut choisir ses structures de stockage.

## 10. Composer une action sans effet partiel

Un transfert local peut devenir un moyen d'action : une opération déplace une quantité et demande un effet mécanique ou une transformation. Cela exige **un propriétaire de composition** qui prépare tous les résultats, vérifie ensemble leurs sources, puis publie un seul prochain état cohérent. Appeler successivement `stock.commit(...)` puis `mechanics.commit(...)` ne crée pas cette garantie entre deux propriétaires indépendants.

Ce lot ne convertit pas une quantité de ressource en force, durée, énergie ou masse mécanique. Il ne consomme rien : une transformation avec produits, déchets ou frontière externe demande son propre bilan. Un futur fournisseur devra aussi choisir quand les ressources sont disponibles, réservées, déplacées ou effectivement consommées.

Les réservations, débits, délais, connexions, priorités concurrentes, recettes et pertes restent des capacités séparées. Cette frontière permet d'utiliser dès maintenant le registre exact, puis d'ajouter les mécanismes nécessaires à un jeu sans imposer une simulation complète à chaque stock.

## Extension distincte : transformations C05d

[C05d](C05D_TRANSFORMATIONS_ET_EFFETS.md) fournit un plan propre aux conversions. Il conserve les définitions de contenants et actualise les totaux des ressources touchées. `StockPlan` et les transferts C05a conservent toujours leurs totaux ; ils ne sont pas détournés pour représenter une production. Le raccord réservé et la publication d’un effet local sont facultatifs.
