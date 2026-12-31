# M5 — D’un chemin par canal à un parcours daté

**[D] M5/v1, contrat et essais hors paquet. Droits en attente.** Le front M
propose à F02, F04 et à la coordination de relier une seule opération de
la [réserve #43](https://github.com/ThomasValbret/noyau-universel/pull/43),
`CellTopology.path`, au planificateur existant. Le fournisseur reste hors
du noyau. Aucun changement de M1 à M4 ni des interfaces communes.

## Besoin et choix

**Exemple conceptuel, non simulé.** Dans un entrepôt, deux cases voisines
sont séparées par une cloison. Un câble peut emprunter une ouverture.
Le chariot doit contourner la cloison. L’hôte veut connaître sa position
prévue à un instant donné sans raccourcir le détour ni engager le départ.

[F02.F](families/F02-espaces.md) prévoit les requêtes de navigation.
[C02a](C02A_ADRESSES_ET_INTERFACES.md) localise les points et décrit les
interfaces. [F04](families/F04-dynamique.md) sait dater une suite de
destinations avec [C04c.2](C04C2_PARCOURS_ET_ATTENTES.md).
[C04c.4](C04C4_ADMISSION_SPATIALE.md) peut contrôler les portions
effectivement parcourues. Ces contrats ne cherchent aucun itinéraire.
La réserve rend une suite d’indices sans dates. L’[adaptateur](../examples/m5_path.py)
convertit chaque franchissement de face en un `MoveTo` et appelle
`plan_route`. Aucune deuxième recherche de chemin.

## Provenance

- [Index F02](https://github.com/ThomasValbret/noyau-universel/blob/764dade8c404430af7ff4dc1efd3a7284f4fdb1f/inventaire/f02_espaces/index.json)
  et [opérateur de réserve](https://github.com/ThomasValbret/noyau-universel/blob/764dade8c404430af7ff4dc1efd3a7284f4fdb1f/inventaire/f02_espaces/cell_topology.py)
  à `764dade8c404430af7ff4dc1efd3a7284f4fdb1f`, blob
  `a66b6b16ef551e0fe9e1edee0b9bd37ee410ae6e`. Dépendances de la comparaison
  locale, bibliothèque standard et `inventaire.numeric`.
- [Plan3D.libre et chemin](https://github.com/ThomasValbret/Le-vaisseau/blob/9edb7fc67ac38aed5c372ccbd10f91a5c9b2c6fe/chantier/spatial3d.py#L617-L639),
  blob `9082aaafc81dc97562453b8e232ddb02eeb3f61a`, et
  [faces partagées](https://github.com/ThomasValbret/Le-vaisseau/blob/9edb7fc67ac38aed5c372ccbd10f91a5c9b2c6fe/chantier/parois.py#L121-L129),
  blob `2f8faa06a0350e56f6ea04b0b6d050855271f1c4`.
  Blobs amont identiques aux copies historiques F02. Lecture seule.
  L’original contrôle accessibilité et surfaces et lève une erreur si le
  trajet est impossible. Le profil de réserve distingue les canaux et
  retourne `None` si deux cases connues ne sont pas reliées.
- **[O]** Statut `reserve_not_core`. [D12](DECISIONS.md) laisse les droits
  ouverts. Aucun choix de licence, portage du calcul ou remplacement de
  moteur. La comparaison porte sur la réserve, sans équivalence revendiquée
  avec le modèle historique.

## Note de passage — M vers F02, F04 et coordination

**[Déc* — LOGICAL_DELEGATION]** Profil local de proposition soumis à revue.
Les grandeurs de l’exemple sont des fixtures.

| Objet | Contrat M5/v1 |
| --- | --- |
| Support | L’hôte lie une photographie fiable de la topologie à un seul `GridProfile` C02a. La source ne porte ni unité ni repère nommés. L’hôte garantit la correspondance des axes, de l’origine, du support et du canal. Il conserve la révision utilisée. |
| Entrées | Deux `Point` 3D aux centres exacts des cellules, dans le même repère et la même unité de longueur que la grille. Indices entiers signés, y compris négatifs. Aucun arrondi vers une case voisine. |
| Profil numérique | Le pas exact de la grille doit égaler le flottant binaire64 positif `cell_size` exprimé dans cette unité, sans tolérance. Ainsi 1/4 est représentable, 1/10 ne l’est pas. Les centres, dates et interpolations suivent les bornes exactes de C02a et C04c.2. Aucun pas universel. |
| Recherche | Seules les cellules énumérées existent. Entre voisines par face, l’absence d’interface interne laisse passer. La source décide du blocage par canal et de l’ordre des chemins à égalité. M5 vérifie extrémités, cellules, unicité et voisinage, sans recertifier les ouvertures ni l’optimalité. |
| Borne | Au plus 257 cellules avant requête, donc au plus 256 étapes pour un chemin simple, budget par défaut de C04c.2. Refus du support entier au-delà, sans troncature. Aucune borne de durée d’exécution d’un fournisseur arbitraire. |
| Horloge | Date de départ et durée positive par face en tics de la même horloge F01. Uniquement dans cet exemple, le coût de chaque face est identique. Bornes actives [début, fin), étape suivante à la frontière. Le départ sur place donne un plan vide de durée nulle. |
| Autorité et validité | Le propriétaire spatial garde la carte et la pose réelle. Le résultat est une prévision immuable. Lire `sample` ne relance aucune recherche. L’hôte revalide révision, origine, canal et règles avant tout engagement et après changement. Aucun droit, gabarit, réservation, mouvement ou succès réel déduit. |
| Échecs | Fournisseur absent ⇒ `LookupError`. Cases connues sans chemin ⇒ `None`. Entrée incompatible, case inconnue, chemin mal formé ou dépassement ⇒ exception, sans préfixe publié. Les exceptions du fournisseur remontent. |
| Reprise | La définition `noyau.route_plan` v1 est exportable dans les limites C04c.2. Elle ne contient ni carte, ni canal, ni révision, ni position exécutée. L’hôte doit les retrouver séparément et revalider ou recalculer. Aucun historique obligatoire. |
| Compatibilité | F01, C02a et C04c.2 sur `main` à `fcd7def1021615b405c7d2e442eb6583c3ff99ad`, paquet expérimental 0.1.0a34. Réserve épinglée ci-dessus. Aucun besoin de M4 ou d’un moteur graphique. |

## Vérifications

Le jeu de données autonome fournit un chemin à la main. Le vrai plan C04c.2
prévoit le premier coin au tic 12 et la fin au tic 16.

```python
from noyau.temporal import Instant
from examples.m5_path import example

route = example()
assert route.sample(Instant(route.start.clock_id, 12)).position.coordinates == (1, 3, 1)
assert route.finish.ticks == 16
```

[Tests indépendants](../tests/test_m5_path.py) avec doubles de la source
et vrais consommateurs, puis suite de non-régression.

```sh
python3 -S -m examples.m5_path
python3 -S -m unittest discover -s tests -p test_m5_path.py -v
python3 -S scripts/check_doc_examples.py docs/M5_CHEMIN_C04C2.md
python3 -m unittest discover -s tests -v
```

[Comparaison facultative hors CI](../scripts/check_m5_path.py) avec les
quatre fichiers extraits temporairement des objets Git locaux. Une table
écrite à la main donne les arrivées prévues pour les 16 combinaisons
d’ouverture des quatre arêtes d’un carré. Les autres contrôles exercent
deux canaux, le retour, le départ sur place et la révision de carte.

```sh
git fetch origin refs/pull/43/head
git cat-file -e 764dade8c404430af7ff4dc1efd3a7284f4fdb1f^{commit}
python3 -I -S scripts/check_m5_path.py
python3.13 -I -S scripts/check_m5_path.py
```

**[R] Question de revue.** Conserver la restriction aux centres et le refus
d’un support dépassant le budget local ? Aucun blocage pour les autres fronts.
Les droits restent à établir avant admission du fournisseur.
Prochaine vérification proposée, refuser une prévision dont la carte a changé
entre préparation et départ, sans modifier la pose.
