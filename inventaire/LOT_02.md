# Réserve — lot 02 : géométrie, construction, matière, réseaux, rendu, échanges et interactions

Source du Vaisseau épinglée à `9edb7fc67ac38aed5c372ccbd10f91a5c9b2c6fe`. Suite de la tête `349c521aa87e0c0f2489d7fb192b78f1836a3be9`. Les modules sont des adaptations du code consulté, pas des copies octet pour octet ni une admission au noyau. Aucun remplacement du noyau. Les noms et les paramètres ne dépendent d'aucun monde.

| Lot | Module | Usage et frontière |
|---|---|---|
| 1 — Construction | `f02_espaces/cell_topology.py` | Cellules clairsemées, interfaces uniques, chemins et composantes distincts par canal. Pas d'autorité sur les objets ni de simulation de fuite. |
| 1 | `f13_generation/construction_patterns.py` | Boîte, translation, rotation par quart de tour, jointure avec ouverture explicite, proposition d'emprise complète. Pas de dépense ni d'admission physique. |
| 2 — Équipements | `f03_matiere/capability_fields.py` | Champs et unités déclarées, validation, surcharges explicites même nulles. Pas de conversion d'unités ni d'exécution de service. |
| 2 | `f03_matiere/material_geometry.py` | Masse d'une couche homogène à partir de la surface nette, épaisseur, densité et accessoires déclarés. Pas de résistance structurelle. |
| 3 — Réseaux | `f05_reseaux/connection_geometry.py` | Ports typés, tracés de segments, diamètre et enveloppe géométrique indépendants de la tuile. Pas de raccord automatique, collision ou transfert. |
| 4 — Graphisme | `f16_presentation/orthographic.py` | Projection et profondeur moyennes des polygones, rectangles orientés. Pas de GPU requis ; pas de z-buffer. |
| 4 | `f16_presentation/texture_noise.py` | Bruit par coordonnées, sans palette ni backend. Pas de texture matérielle complète. |
| 4 | `f16_presentation/animation.py` | Interpolation d'un segment validé par l'hôte, ou saut visuel explicite ; cadencement de sprites. Pas de simulation supplémentaire. |
| 5 — Échanges | `f05_reseaux/atmosphere.py` | Pressions partielles et mélange isotherme selon volumes, sans espèces ou seuils de respiration implicites. Pas de débit ni fuite. |
| 5 | `f05_reseaux/thermal_exchange.py` | Échange entre deux capacités thermiques isolées, conductance constante, équilibre analytique ; fraction de puissance. Pas de solveur multi-local. |
| 6 — Vivant et relations | `f07_vivant/need_response.py` | Approche bornée d'une cible et résumé pondéré des manques. Paramètres ludiques, pas une loi physiologique. |
| 6 | `f10_relations/observed_reaction.py` | Réaction à un événement observé, termes déclarés, affinité et variation bornée. Pas de connaissance omnisciente ni d'écriture du lien. |

## Exemple commun

`python -S -m inventaire.examples.composed_spaces` exécute la même petite composition dans trois configurations de contenu illustratives (pierre/atelier, alliage/laboratoire, acier/équipement électrique). Elle assemble deux volumes de quatre cellules chacun, réserve une circulation, ouvre une interface et propose un emplacement, un tracé technique et une projection. Les échanges et réactions sont appelés séparément avec leurs entrées explicites : il ne s'agit pas d'une boucle de simulation autonome. Les densités et capacités sont des paramètres d'exemple, pas des mesures de matériaux réels. La demi-tuile est le défaut configurable de ce profil de grille ; un objet ou un conduit plus petit peut avoir sa propre géométrie.

Depuis la racine du dépôt : `python -S -m unittest discover -s inventaire/tests -v`. Le lot local a donné 34 tests réussis, dont 22 nouveaux. La recette de CI importe les nouveaux tests dans `tests/test_inventaire_extractions.py` et vérifie aussi l'index. Le reçu distingue la recette locale de la CI et de toute validation humaine. Pas de changement de licence, pas de mesure de performance, pas de portage de l'intégralité des moteurs historiques.
