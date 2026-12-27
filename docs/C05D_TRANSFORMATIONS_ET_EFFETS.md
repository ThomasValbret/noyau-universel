# C05d — Transformations locales et effets coordonnés

**Version expérimentale `0.1.0a22`, sur CPU.** Ce lot ajoute une conversion
instantanée explicite aux [stocks C05a](C05A_STOCKS_ET_TRANSFERTS.md), un raccord
facultatif aux [réservations C05c](C05C_RESERVATIONS_LOCALES.md), puis une autorité
locale qui publie ensemble les ressources et un effet sur des données détachées.
Une recette est réutilisable indépendamment de l'emplacement de ses stocks.

La tranche travaille sur des comptes de ressources. Elle ne crée pas une
instance géométrique de produit et ne déduit aucune masse, énergie ou propriété
de son nom. Une construction située, une procédure sociale ou une loi physique
peut utiliser ses résultats avec un adaptateur explicitement choisi.

## 1. Trois capacités séparées

| Module | Capacité | Dépendances d'exécution internes |
| --- | --- | --- |
| [`noyau.transformations`](../noyau/transformations.py) | Recette, bilans sélectionnés, préparation et engagement d'une conversion | Stocks seulement |
| [`noyau.reserved_transformations`](../noyau/reserved_transformations.py) | Conversion utilisant les quantités libres ou un ticket | Transformations et réservations |
| [`noyau.resource_actions`](../noyau/resource_actions.py) | Publication commune d'un candidat de ressources et d'un effet | Stocks/réservations, `Accept`/`Reject`, codec ; conversions chargées quand nécessaires |

Aucune horloge, file d'activités, carte, interface graphique ou base de données
n'est requise. L'import du coordinateur ne construit pas de `CommandOwner` et
ne crée aucun historique. `ResourceState(None, data)` permet un effet sans stock.
Le calcul s'exécute à la demande ; il ne parcourt pas le monde à chaque image.

## 2. Définir une recette et sélectionner ses bilans

| Valeur | Définition |
| --- | --- |
| `ResourcePort(id, resource, quantity)` | Quantité brute positive d'une ressource pour un lot de recette |
| `BalanceLaw(id, unit, weights, version=1)` | Contribution entière non négative de chaque unité de ressource à une grandeur nommée |
| `Recipe(id, version, inputs, outputs, *, imports=(), exports=(), balances=())` | Définition immuable des entrées, sorties, ports extérieurs et bilans activés |
| `BalanceResult` | Identité/version/unité du bilan, contributions entrantes et sortantes exactes |
| `BoundaryExchange` | Port, frontière nommée, ressource, quantité et direction `import` ou `export` |

Les quatre groupes de ports utilisent les mêmes `ResourcePort`. `inputs` et
`outputs` désignent des comptes locaux ; `imports` et `exports` traversent une
frontière du modèle. Chaque identité de port est unique dans toute la recette.
Les séquences sont copiées et normalisées ; modifier leur liste d'origine ne
modifie pas la définition. Une recette possède une entrée ou un import, ainsi
qu'une sortie ou un export : aucun côté du changement n'est laissé implicite.

Les quantités de types différents ne forment pas automatiquement une grandeur
commune. Pour une loi nommée, le contrôle est :

$$
\sum_{entrées\ et\ imports} q_r w_r
=
\sum_{sorties\ et\ exports} q_r w_r.
$$

Par exemple, une unité de produit peut contribuer quatre unités de masse
comptable, tandis qu'une unité de matière en contribue une. La même recette
peut activer plusieurs bilans indépendants. Les contributions manquantes sont
refusées ; **une contribution absente n'est pas zéro**. Un zéro explicitement
déclaré est accepté. Une loi peut contenir des ressources inutilisées par une
recette pour être réemployée dans d'autres définitions.

Le constructeur vérifie chaque loi sur un lot. Un déséquilibre est une erreur
de définition, levée avant la préparation. Sans loi, `balances=()` annonce une
convention de conversion sans conservation physique vérifiée. Un bilan exact
certifie l'égalité des contributions déclarées ; il ne certifie pas la justesse
physique des coefficients. Le profil de jeu choisit leur sens et leur unité.

## 3. Préparer une conversion dans des stocks existants

`prepare_transformation(stock, recipe, bindings, *, batches=1, boundaries=None)`
renvoie un `TransformationPlan`. `batches` est un multiplicateur entier positif,
pas une durée, un débit ni une progression. Il multiplie les quantités de ports
sans créer un objet ou une étape de simulation par unité.

Le multiplicateur décrit **un lot simultané**, pas une boucle séquentielle :
les sorties du premier passage ne peuvent pas financer le passage suivant.
Toutes les entrées brutes du lot multiplié sont exigées au départ.

`bindings` associe exactement chaque port interne à un identifiant de stock.
`boundaries` associe exactement chaque port extérieur à une frontière nommée.
Les ressources doivent toutes être déclarées dans `StockBook.kinds`, y compris
celles qui apparaissent uniquement dans les échanges extérieurs. Le contenant
local doit exister et garder le type attendu ; aucune création ni modification
de type n'est implicite. Plusieurs ports peuvent désigner le même contenant.

L'admission suit cette convention :

1. Valider la structure entière de la demande et les associations de ports.
2. Vérifier les ressources, contenants, types et quantités multipliées.
3. Additionner les entrées par contenant et exiger leur **quantité brute dans
   l'état initial**, avant tout crédit de sortie.
4. Calculer les quantités finales simultanées et vérifier les capacités.
5. Préparer un nouvel instantané et les résultats de bilan, sans publication.

Une entrée et une sortie peuvent employer le même contenant de même type. La
place libérée par l'entrée compte pour la capacité finale, mais la sortie ne
finance jamais l'entrée. Un bilan net nul ne suffit donc pas à rendre l'action
admissible. Cette convention simultanée est distincte du lot **ordonné** de
transferts C05a, qui contrôle la capacité après chaque transfert.

### Exemple 1 — Une recette commune, deux lots, produit et résidu explicites

Les valeurs sont un profil comptable de démonstration. La recette ne dépend
pas des noms `source`, `produits` ou `résidus` utilisés par cette installation.

```python
from noyau.stocks import ResourceKind, StockBin, StockBook
from noyau.transformations import (
    ResourcePort, BalanceLaw, Recipe,
    prepare_transformation, commit_transformation,
)

stock = StockBook([
    ResourceKind("matière", "unité"),
    ResourceKind("produit", "pièce"),
    ResourceKind("résidu", "unité"),
], [
    StockBin("source", "matière", 18, 18),
    StockBin("produits", "produit", 0, 3),
    StockBin("résidus", "résidu", 0, 6),
])
mass = BalanceLaw("masse-comptable", "unité-masse", {
    "matière": 1, "produit": 4, "résidu": 1,
})
recipe = Recipe("mise-en-forme", 1,
    [ResourcePort("entrée", "matière", 6)],
    [ResourcePort("pièce", "produit", 1), ResourcePort("reste", "résidu", 2)],
    balances=[mass])
plan = prepare_transformation(stock, recipe, {
    "entrée": "source", "pièce": "produits", "reste": "résidus",
}, batches=2)
assert plan.accepted
assert stock.bin("source").quantity == 18  # préparer ne publie rien
assert plan.balances[0].incoming == plan.balances[0].outgoing == 12
current = commit_transformation(stock, plan)
assert (current.total("matière"), current.total("produit"),
        current.total("résidu")) == (6, 2, 4)
assert current.kind("matière") is stock.kind("matière")
assert commit_transformation(stock, plan) is current
```

Le plan expose `source`, `result`, `accepted`, `reason`, `recipe`, `batches`,
`bindings`, `boundaries`, `debits`, `credits`, `changes`, `balances`, `exchanges`,
`failed_port`, `failed_bin` et `model`. Les débits/crédits sont agrégés par stock ;
`changes` décrit uniquement les différences nettes. Un refus ne contient aucun
résultat ni changement publié. Un stock est engagé avec
`commit_transformation(stock, plan)`, et non avec `StockBook.commit`, réservé
aux plans de transferts C05a. Les totaux des ressources touchées sont mis à jour.

## 4. Déclarer ce qui traverse la frontière du modèle

Une frontière nomme une hypothèse explicite sur ce qui reste hors du registre.
Un apport extérieur peut représenter un réservoir ambiant déclaré par le jeu ;
un export peut représenter un rejet que le profil ne conserve pas en contenant.
Le plan décrit chaque quantité et sa frontière. Il ne prélève rien chez un
propriétaire extérieur et ne prouve pas sa disponibilité.

### Exemple 2 — Un apport et un rejet nommés

```python
from noyau.stocks import ResourceKind, StockBin, StockBook
from noyau.transformations import (
    ResourcePort, BalanceLaw, Recipe,
    prepare_transformation, commit_transformation,
)

stock = StockBook([
    ResourceKind("apport", "unité"), ResourceKind("produit", "unité"),
    ResourceKind("rejet", "unité"),
], [StockBin("réserve", "apport", 4, 4), StockBin("sortie", "produit", 0, 8)])
recipe = Recipe("conversion-ouverte", 1,
    [ResourcePort("entrée", "apport", 2)],
    [ResourcePort("sortie", "produit", 2)],
    imports=[ResourcePort("complément", "apport", 1)],
    exports=[ResourcePort("évacuation", "rejet", 1)],
    balances=[BalanceLaw("contribution", "unité-commune", {
        "apport": 1, "produit": 1, "rejet": 1,
    })])
plan = prepare_transformation(stock, recipe,
    {"entrée": "réserve", "sortie": "sortie"},
    boundaries={"complément": "source-extérieure/v1", "évacuation": "exutoire/v1"})
assert plan.accepted
assert [(e.direction, e.boundary, e.quantity) for e in plan.exchanges] == [
    ("import", "source-extérieure/v1", 1), ("export", "exutoire/v1", 1),
]
current = commit_transformation(stock, plan)
assert current.total("apport") == 2 and current.total("produit") == 2
assert current.total("rejet") == 0  # rejet décrit hors du registre
assert plan.balances[0].incoming == plan.balances[0].outgoing == 3
```

Un jeu qui conserve effectivement un stock extérieur doit coordonner cette
autre autorité ; un nom dans `boundaries` ne remplace pas son engagement. Si les
quantités locales restent identiques, le stock et sa révision sont réutilisés,
même si le plan décrit des échanges extérieurs. Ces descriptions ne sont pas
des reçus d'exécution extérieure et ne déclenchent aucun envoi à l'engagement.

## 5. Conserver et utiliser les réservations existantes

`prepare_reserved_transformation(book, recipe, bindings, *, batches=1,
boundaries=None, reservation=None)` travaille sur un `ReservationBook` existant.
Sans ticket, chaque entrée brute doit tenir dans la quantité libre. Avec un
ticket, elle doit tenir dans son allocation restante ; aucune quantité libre
supplémentaire n'est ajoutée automatiquement. Les sorties ne réalimentent pas
le ticket, même si elles reviennent dans le stock d'entrée.

`ReservedTransformationPlan` expose `source`, `result`, `accepted`, `reason`,
`recipe`, `batches`, `reservation`, `transformation`, `failed_port`, `failed_bin`
et `model`. En succès, `transformation` est le plan de conversion sous-jacent.
En refus, `result` et `transformation` sont `None`. L'engagement direct utilise
`commit_reserved_transformation(book, plan)` et renvoie le registre complet.

Les tickets non touchés, la lignée, les plafonds et les allocations restantes
sont conservés. Une conversion aux quantités nettes identiques peut réduire
une allocation et faire évoluer la révision du registre réservé. Recréer
`ReservationBook(stock_after)` supprimerait les engagements : son constructeur
déclare une nouvelle autorité, sans réservations, et ne sert pas à cette reprise.

## 6. Publier le coût et son effet ensemble

| API | Rôle |
| --- | --- |
| `ResourceState(resources, data)` | Instantané composé ; ressources exactes `StockBook`, `ReservationBook` ou `None`, données détachées |
| `EffectRule(id, version, transition, *, parameters=None)` | Fonction pure nommée/versionnée et paramètres descriptifs détachés |
| `current.prepare(resource_plan=None, *, rule=None, payload=None)` | Proposition entière de ressources et d'effet |
| `current.commit(plan)` | Renvoie l'instantané complet à adopter |
| `Accept(data_after, result)` / `Reject(code, details=None)` | Réponse exacte de la fonction d'effet, importée de `noyau.commands` |

La fonction est appelée comme `transition(data_copy, payload_copy, resource_plan)`.
Elle reçoit des copies des données et de la demande, plus le plan de ressources
accepté immuable, ou `None` pour un effet pur. Le plan peut être un `StockPlan`,
un `ReservationPlan`, un `TransformationPlan` ou un `ReservedTransformationPlan`.
Son type et son instantané doivent correspondre à `current.resources`.

Les arguments de règle et de demande sont validés même si le coût refuse.
Un refus de ressources n'appelle pas la fonction d'effet. Si l'effet refuse,
aucune quantité, allocation ou donnée candidate n'est adoptée. Une mutation
des copies d'arguments suivie d'un refus ou d'une exception ne touche pas la
source. Une absence de règle exige `payload=None`.

### Exemple 3 — Réserver, refuser un effet, puis publier ressources et résultat

```python
from noyau.stocks import ResourceKind, StockBin, StockBook
from noyau.reservations import Claim, ReservationBook
from noyau.transformations import ResourcePort, BalanceLaw, Recipe
from noyau.reserved_transformations import prepare_reserved_transformation
from noyau.resource_actions import ResourceState, EffectRule
from noyau.commands import Accept, Reject

recipe = Recipe("assemblage", 1, [ResourcePort("in", "matière", 2)],
    [ResourcePort("out", "produit", 1)],
    balances=[BalanceLaw("masse", "unité", {"matière": 1, "produit": 2})])
book = ReservationBook(StockBook([
    ResourceKind("matière", "unité"), ResourceKind("produit", "pièce"),
], [StockBin("réserve", "matière", 8, 8), StockBin("produits", "produit", 0, 4)]))
held = book.prepare_reserve("travail", [Claim("réserve", 4)])
book, ticket = book.commit(held), held.ticket
current = ResourceState(book, {
    "prêt": False, "terminés": 0, "recette": "assemblage", "version": 1,
})

def finish(data, payload, cost):
    if (cost.recipe.id, cost.recipe.version) != (data["recette"], data["version"]):
        return Reject("recipe_mismatch")
    if not data["prêt"]:
        return Reject("not_ready")
    data["terminés"] += cost.transformation.credits["produits"]
    return Accept(data, {"terminés": data["terminés"]})

rule = EffectRule("terminer", 1, finish)
bindings = {"in": "réserve", "out": "produits"}
cost = prepare_reserved_transformation(current.resources, recipe, bindings, reservation=ticket)
denied = current.prepare(cost, rule=rule)
assert not denied.accepted and denied.failed_stage == "effect"
assert denied.result is None and denied.resource_plan is None
assert current.resources.reserved("réserve") == 4
assert current.resources.stock.total("produit") == 0

def enable(data, payload, cost):
    data["prêt"] = True
    return Accept(data, None)

current = current.commit(current.prepare(rule=EffectRule("activer", 1, enable)))
cost = prepare_reserved_transformation(current.resources, recipe, bindings, reservation=ticket)
action = current.prepare(cost, rule=rule)
current = current.commit(action)  # une seule référence courante est adoptée
assert current.data["terminés"] == current.resources.stock.total("produit") == 1
assert dict(current.resources.reservations["travail"].claims) == {"réserve": 2}
release = current.resources.prepare_release(ticket)
current = current.commit(current.prepare(release))
assert current.resources.available("réserve") == 6  # aucun remboursement
```

**Les préconditions nécessaires à l'effet appartiennent à l'instantané.** Cela
comprend la disponibilité d'un poste, une autorisation activée ou le choix de
recette si ces données décident l'action. Un plan de ressources peut rester
valide après un changement des seules données ; la règle doit alors revérifier
sa compatibilité avec ces données courantes, comme l'identité/version de recette
dans l'exemple. Une fermeture qui lirait un contrôleur mutable extérieur ne
bénéficierait pas de cette garantie.

La fonction doit être pure et utiliser des définitions immuables cohérentes.
Lui donner une version n'en prouve ni la pureté ni le temps d'exécution. Écrire
dans un fichier, appeler un service ou engager un autre propriétaire depuis la
fonction sort du contrat : le coordinateur ne peut pas annuler ces effets.
La fonction ne doit pas non plus publier ou conserver son candidat dans un
propriétaire extérieur. `parameters` décrit une configuration ; il n'est pas
injecté à la fonction et ne la reconstruit pas. La cohérence métier entre coût
et effet reste à vérifier par la règle, au-delà de leur publication commune.

## 7. Effet pur et grands entiers explicitement encodés

Les données, paramètres, demandes et résultats suivent le codec exact existant :
objets/listes JSON ordinaires, chaînes, booléens, `None` et entiers compris entre
`-(2**53-1)` et `2**53-1`. Les flottants et objets Python arbitraires sont refusés.
Les comptes des ressources peuvent atteindre `2**63-1` : lorsqu'ils traversent
cette interface de données, leur représentation décimale doit être explicite.
Le coordinateur ne convertit pas silencieusement les nombres.

### Exemple 4 — Un effet sans ressources, avec un entier canonique en chaîne

```python
from noyau.commands import Accept
from noyau.contracts import parse_integer, checked_int
from noyau.resource_actions import ResourceState, EffectRule

def add(data, payload, resource_plan):
    before = parse_integer(data["compte"], "compte", 0)
    delta = parse_integer(payload["ajout"], "ajout", 0)
    data["compte"] = str(checked_int(before + delta, "nouveau compte", 0))
    return Accept(data, {"compte": data["compte"]})

initial = ResourceState(None, {"compte": "0"})
rule = EffectRule("compteur-exact", 1, add, parameters={"unité": "événement"})
plan = initial.prepare(rule=rule, payload={"ajout": str(2**63 - 1)})
current = initial.commit(plan)
assert current.resources is None
assert initial.data == {"compte": "0"}
assert current.data == plan.effect_result == {"compte": str(2**63 - 1)}
read = current.data
read["compte"] = "0"
assert current.data["compte"] == str(2**63 - 1)
```

## 8. Diagnostics et répétitions locales

| Diagnostic | Portée |
| --- | --- |
| `unknown_resource`, `unknown_bin`, `resource_mismatch` | Association absente ou incompatible dans la conversion |
| `quantity_out_of_range` | Une quantité de port multipliée dépasse l'int64 positif |
| `insufficient_stock`, `capacity_exceeded` | Entrées brutes indisponibles ou quantité finale dépassant la capacité |
| `foreign_reservation`, `unknown_reservation`, `stale_reservation` | Ticket d'une autre lignée, inactif ou ancienne occurrence |
| `insufficient_available`, `insufficient_reservation` | Quantité libre ou allocation propre insuffisante |
| `ResourceActionPlan.failed_stage` | `resources` ou `effect` en refus ; `None` en succès |
| `ResourceActionPlan.reason` | Motif du coût ou code de `Reject` ; `allowed` en succès |
| `ContractError` | Donnée hors contrat ou résultat autre que les types exacts `Accept`/`Reject` |
| `TransitionError`, code `effect_failed` | Exception inattendue de la fonction d'effet, cause originale conservée |

Les erreurs de structure des recettes et associations lèvent `TypeError` ou
`ValueError`. Les booléens, flottants, sous-types et chaînes numériques ne sont
pas convertis en quantités. Le raccord réservé valide d'abord la structure,
puis le ticket, l'admission des stocks et enfin les disponibilités. Le plan de
conversion renseigne `failed_port` ou `failed_bin` lorsque pertinent.

Un plan composé expose aussi `source`, `result`, `resource_plan`, `rule`, `model`,
`payload`, `effect_result` et `details`. Ces trois dernières données sont lues
par copies. Un refus ne contient aucun résultat composé ni candidat de ressources
accepté. Une erreur de provenance est une exception, même si le coût était refusé.

Les engagements vérifient l'identité exacte de la source et son sceau local.
Des données égales dans une autre instance ne suffisent pas. Une modification
des seules données de `ResourceState` périme ses anciens plans composés. Réengager
un plan sur sa même ancienne source retourne son même candidat ; le callback
n'est pas rappelé. Préparer une nouvelle demande peut exécuter une nouvelle fois.

Avec les mêmes ressources et des données canoniques identiques, le coordinateur
réutilise l'état et sa révision. Le résultat descriptif reste dans le plan, sans
historique dans l'état. L'hôte sérialise la vérification et l'adoption de sa
référence courante. L'immuabilité ne remplace pas cette synchronisation.

## 9. Bornes, travail réellement effectué et portage

Une recette contient au plus **128 ports au total**, **16 lois de bilan** et
**128 coefficients par loi**. Quantités de base, multiplicateur et versions
sont des entiers positifs au plus égaux à `2**63-1` ; les poids peuvent être nuls.
Les poids sont eux-mêmes bornés par `2**63-1`.
Chaque quantité de port multipliée doit encore tenir dans cette borne. Les
sommes brutes et contributions pondérées sont exactes et peuvent la dépasser ;
un total de bilan est borné par `128 * (2**63-1)**2` dans ce profil.

La définition valide ses bilans une fois. La préparation parcourt les ports,
agrège les stocks touchés et partage les valeurs de contenants inchangées.
Les tables de références et, si nécessaire, les totaux de ressources sont
copiés. Le raccord réservé peut également copier ses tables d'engagements.
Il n'y a donc pas de promesse de mise à jour entière en temps constant.

Le coordinateur partage son document si aucun effet ne le consulte. Une règle
reçoit des copies et son résultat est validé. Chaque document est borné par le
codec : actuellement 1 Mio, profondeur 32, 16 384 entrées par conteneur,
65 536 nœuds et 65 536 octets par chaîne. Ces plafonds s'appliquent séparément
aux données, paramètres, demandes, résultats et détails, pas à une archive
mondiale commune. **Le temps du callback n'est pas borné par ces plafonds.**
La mémoire de travail que ce callback alloue ne l'est pas davantage.

Le portage conserve les entiers intermédiaires exacts, la distinction entre
absence et zéro, les refus et les règles d'adoption. Les révisions locales
utilisent les entiers Python et n'ajoutent pas de plafond filaire. Un second
langage devra déclarer ses bornes et son refus d'épuisement. Les fonctions Python,
plans locaux et tickets ne constituent pas un format de reprise portable livré.

## 10. Intégrer progressivement et choisir ce que l'on conserve

Choisir d'abord l'autorité qui possède les quantités. Un consommateur autonome
emploie le stock ; un consommateur engagé emploie le registre réservé ; un coût
lié à un effet emploie l'état composé. Le registre inclus est une vue de cette
autorité : publier séparément son candidat et l'effet contournerait le contrat.
Les bilans et plans peuvent d'abord être comparés au comportement d'un jeu,
puis remplacer son fournisseur à un point où l'état courant est cohérent.

La tranche n'impose ni journal, ni reçu permanent, ni sauvegarde automatique.
Le jeu peut abandonner un plan non engagé. S'il conserve un résultat, des stocks,
une activité ou ses engagements, leur reprise doit rester cohérente. Supprimer
une réservation conservée ailleurs ne rend pas ses unités réellement libres.
Conserver d'anciens instantanés crée volontairement des branches et retient
leur mémoire ; ce n'est pas une déduplication permanente d'actions.

**C05e — activités, progression et interruptions est proposé, non livré ici.**
Cette suite devra choisir les moments de prélèvement et de production, suivre
un progrès utile, définir les pauses, annulations, reliquats et résultats
intermédiaires, puis préciser la conservation choisie. Une durée de fabrication
n'est pas une cadence d'animation. Les recettes instantanées de C05d restent
utilisables seules ; elles ne supposent aucun moteur temporel actif.
