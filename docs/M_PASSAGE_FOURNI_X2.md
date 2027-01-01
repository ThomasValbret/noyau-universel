# Front M — Contrôler le passage d’un parcours fourni pour X2/P

**[D] Preuve locale.** Le cadrage [X2](FRONTS_ET_CONVERGENCES.md)
demande un parcours fourni via C04c. La [proposition X2 #100](https://github.com/ThomasValbret/noyau-universel/blob/59fcf4b9060a8bd7a11359271e6252dda9327382/docs/X2_PARCOURS_ET_APPORT.md)
confie les étapes et l’accès à l’hôte et lit la pose effectivement publiée.
La brique existante
`SpatialRouteExecution` de [C04c.4](C04C4_ADMISSION_SPATIALE.md) suffit
pour proposer et contrôler une avance dans un monde déclaré. Ce banc
fixe un seul propriétaire de la pose, le contrôleur interne de cette
composition. L’index d’occupation en reçoit la projection. Le profil
`prescribed-route/block/v1` est choisi explicitement. Les composants de
X2/P restent soumis à leur propre revue d’intégration.

**Exemple conceptuel.** Un chariot suit deux segments fournis dans une
allée. Entre deux obstacles, la largeur libre est d’un mètre. Les mêmes
destinations datées sont proposées pour un chariot de 0,5 m et un autre
de 1,5 m. Le premier peut franchir l’ouverture. Pour le second,
l’avance entière est refusée au contrôle du deuxième segment. La pose
reste au départ. Les deux prévisions de parcours donnent pourtant la
même arrivée à la fin de leur durée théorique. Si le chariot large
adopte le premier segment séparément avant le refus, il conserve cette
dernière pose et sa date atteinte.

## Comparaison des capacités

| Brique | Entrée et résultat | Limites et autorité |
| --- | --- | --- |
| [M5](M5_CHEMIN_C04C2.md), fusion #59 | Centres exacts d’une grille 3D liée à un canal. Appelle `CellTopology.path` et produit une prévision C04c.2. Borne locale de 257 cellules. `None` si deux cases connues ne sont pas reliées, absence de fournisseur signalée par exception. | La source décide des arêtes ouvertes par canal. L’hôte lie la topologie à une révision, un repère et une unité. Le parcours seul laisse le gabarit, les droits et la pose réelle indéterminés. |
| [C04c.2](C04C2_PARCOURS_ET_ATTENTES.md), [C04c.3](C04C3_EXECUTION_ET_INTERRUPTION.md), [C04c.4](C04C4_ADMISSION_SPATIALE.md) | C04c.2 date des destinations et attentes fournies. C04c.3 règle la progression et les commandes. Dans le profil bloquant C04c.4, C02d contrôle chaque portion réellement parcourue par le gabarit projeté. | L’hôte choisit ce profil explicitement dans le banc. L’avance dépend du monde courant et de la révision. L’adoption publie ensemble la pose, la progression et la projection. Un refus ne publie aucun préfixe. Ni ces opérations ni leur résultat ne calculent un autre trajet. |
| [Lot 07, `Navigation.path`](https://github.com/ThomasValbret/noyau-universel/blob/221a6071108b2efb9f3c98cbb3e02f99791878bc/inventaire/f02_espaces/agent_navigation.py#L40-L94) | Recherche en largeur par faces sur `walk_cells − occupied − avoid`, canal `walk`, accès par face, permissions fournies et fermetures explicites. Le résultat est un tuple d’indices. `None` regroupe extrémité exclue et objectif injoignable. | Domaine énuméré, sans plafond d’expansions exposé ni révision portée par le résultat. Centre métrique dans le repère dérivé du `Layout`, pas converti par `Fraction(str(cell_size))`. `timed_route` réutilise C04c.2 avec `SpeedRule`. Cette conversion vérifie les cellules et la continuité topologique. Les permissions, les fermetures et `avoid` relèvent de la requête de recherche. |

Le lot 07 apporte le filtrage de la recherche par accès et évitement.
Son parcours de centres n’apporte pas la preuve volumique recherchée
ici. Le banc fourni utilise les APIs C04c existantes. Il ne distribue
aucun fournisseur de recherche et ne charge pas `embodied_actions`.

## Contrat du passage éprouvé

| Fait | Profil de l’exemple |
| --- | --- |
| Domaine et repère | Monde 3D borné, coordonnées métriques rationnelles dans un repère local d’allée. L’hôte associe le même support aux points du parcours et à l’index. Le gabarit et les obstacles sont des boîtes à bornes dyadiques. Le contrôle considère les obstacles stationnaires pendant la préparation. |
| Itinéraire et temps | Deux destinations `MoveTo` fournies. Règle de deux tics F01 par segment avec une horloge d’une demi-seconde par tic dans la fixture. La prévision d’arrivée au tic 4 est une lecture. L’avance réellement acceptée et adoptée fixe la pose et la date d’arrivée. |
| Obstacles et accès | L’ouverture est décrite par la séparation des deux obstacles. C02d vérifie le passage volumique selon les tolérances de l’index. Le banc suppose l’accès au trajet autorisé par l’hôte. En X2/P, l’hôte vérifie permission, fermeture logique et leur propre validité aux frontières utiles. |
| Budget et échecs | Deux portions et cent tests de paires par demande dans l’exemple. Une limite atteinte donne `portion_budget_exhausted` ou `budget_exhausted`. Un obstacle peut donner `blocked_contact`. Le refus conserve pose et date. Le banc ne relance ni recherche ni exécution non contrôlée. |
| Révision et adoption | `expected_revision` vise la composition spatiale. Un obstacle changé avec `set_world` rend l’ancien plan périmé. Une nouvelle préparation doit consommer le monde courant. Le compteur spatial ne tient pas lieu de révision d’une carte de recherche externe ou des accès. Seule l’adoption par le propriétaire spatial publie la pose. |
| Présence et reprise | Le client peut lire la pose atteinte sur ce propriétaire après adoption. L’affectation du travail, l’autorisation d’usage et la présence à sa date de contrôle restent distinctes. Le banc ne publie aucun effet métier X2/P. La reprise éventuelle suit les contrats C04c.3 et C04c.4 avec monde et ancre cohérents. |

## Provenance et décision de réemploi

**[O]** À la tête de la [PR #43](https://github.com/ThomasValbret/noyau-universel/pull/43)
`221a6071108b2efb9f3c98cbb3e02f99791878bc`, la notice F02 classe
`agent_navigation.py` comme nouvel opérateur du lot 07, composé avec
le noyau et la réserve. Le commit d’introduction est attribué à Quentin
Valbret. Les chemins et blobs examinés sont les suivants.

| Fichier | Provenance |
| --- | --- |
| `inventaire/f02_espaces/agent_navigation.py` | Ajout du lot 07, blob `7ec36af8ed1001a8f24ef2ba4c9281f579e9fd14`. La comparaison couvre `Access` et `Navigation`. Les imports directs comprennent la bibliothèque standard, `noyau.contracts`, `locomotion`, `routes`, `spatial`, `values` et `cell_topology`. |
| `inventaire/f02_espaces/cell_topology.py`, `inventaire/numeric.py` | Opérateur réduit déjà étudié par M5, blob `a66b6b16ef551e0fe9e1edee0b9bd37ee410ae6e`. Aide numérique, blob `f665378d9bd705555db21771f764ce07d17dbd7f`. |
| `inventaire/f13_generation/equipment_layout.py` | Fournisseur de l’objet `Layout` du lot, blob `dfc17b49e2d53ac83fe8cbb249c9e0de42905446`. Dépendances propres de construction, appui et connexions. Toute extraction doit préciser si ce fournisseur est emporté ou remplacé par un domaine déclaré. |
| `inventaire/f09_agents/embodied_actions.py`, `inventaire/f13_generation/profils/lost_humanity_2155/embodied_program.py` | Composition et profil du lot 07, blobs `94ca325e65187189f19ede6cd22c34be678e31aa` et `9eb7e8dcc33fa2398f044aef6363b6b5de656d4e`. Ils restent en dehors du raccord. Le premier publie ses propres adresses atteintes dans `ResourceState`. |
| `chantier/parois.py`, `chantier/spatial3d.py` | Sources historiques du Vaisseau à `9edb7fc67ac38aed5c372ccbd10f91a5c9b2c6fe`, copies F02 aux blobs `2f8faa06a0350e56f6ea04b0b6d050855271f1c4` et `9082aaafc81dc97562453b8e232ddb02eeb3f61a`. Elles sont référencées dans l’index de `cell_topology`, séparément du nouvel opérateur. |

Le [passage de la réserve vers M/X/P](https://github.com/ThomasValbret/noyau-universel/blob/073fca2c412813e44a0b75c844237a8a6677a09a/inventaire/PASSAGE_LOT_07.md)
confirme que le dernier jalon de cellule de `ResourceState` fait foi
dans le profil du lot 07. X2 #100 propose une autre composition, avec
C04c comme autorité physique. Une éventuelle extraction de la recherche
devrait conserver ce propriétaire unique.

L’autorisation explicite des titulaires pour redistribuer le nouvel
opérateur et les dépendances de réserve concernées n’a pas été établie.
La qualification `reserve_not_core` et la visibilité du dépôt suivent
[D12](DECISIONS.md). Les sources historiques demandent un examen distinct
si une extraction les reprend. Les fusions M5 #59 et M8 #72 couvrent
leurs contrats et essais hors paquet, avec les limites consignées dans
leurs reçus.

## Preuve et passage — M vers X2/P, F02, F04 et coordination

L’[exemple autonome](../examples/x2_supplied_passage.py) n’importe que
la bibliothèque standard et les vraies briques du noyau à
`59c2da634af242c1da49e9ddc2114cc45d4bbb61` (0.1.0a34). Les
[tests](../tests/test_x2_supplied_passage.py) distinguent le gabarit,
l’adoption d’une frontière, la révision et les budgets. Le [reçu](../receipts/m-x2-passage-fourni-2027-01-01.json)
épingle aussi les têtes de la réserve et de X2 consultées.

```python
from examples.x2_supplied_passage import ARRIVAL, aisle, point

owner = aisle(0.5)
plan = owner.prepare_advance(ARRIVAL, expected_revision=owner.state.revision,
                             max_portions=2, max_pair_tests=100)
assert owner.state.position == point(1)
assert plan.accepted
owner.commit(plan)
assert owner.state.position == point(7)
assert owner.state.execution.arrived_at == ARRIVAL
```

```sh
python3 -S -m examples.x2_supplied_passage
python3 -S -m unittest discover -s tests -p test_x2_supplied_passage.py -v
python3 -S scripts/check_doc_examples.py docs/M_PASSAGE_FOURNI_X2.md
```

**[R] Passage à X2/P.** Le prochain raccord pourra vérifier le contrôle
de la présence et des accès avant le démarrage du travail, avec les
transitions effectives de X2 #100 et la projection à relire par P. Le
banc couvre la frontière géométrique de ce profil. Une éventuelle
extraction du lot 07 attend à la fois un besoin de recherche explicite
et les droits de réemploi. Aucun nouveau lot M9 n’est ouvert.
