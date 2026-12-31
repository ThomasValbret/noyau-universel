# Super-inventaire — réserve de composants et profils

Cette réserve n'est pas le paquet certifié `noyau`. Un jeu peut sélectionner un opérateur de réserve sans adopter l'ensemble de la simulation historique. Aucun remplacement ni modification du noyau existant (KEEP). Les imports se font depuis le checkout, le paquet distribué actuel n'est pas modifié.

Chaque entrée a une famille propriétaire, un identifiant, un chemin, un statut, des dépendances et une étiquette de genre de monde. Les références transversales ne dupliquent pas les autorités.

- `world_genres: ["all"]` : opérateur générique, paramètres fournis par le client ; ne promet pas une validité universelle.
- `world_genres: ["science_fiction_spatiale"]` + `universe: "lost_humanity_2155"` : contenu ou code historique du profil 2155. Pas de sélection implicite pour un monde médiéval.
- `executable_local_tests` : opérateur exécutable testé dans la réserve, pas une admission au noyau.
- `preserved_not_standalone` : fichier source de référence, pas une brique autonome.
- `original_package_preserved` : ensemble historique récupéré à l'identique, recette fonctionnelle distincte.

L'index [index.json](index.json) pointe sur les index des familles. Les 29 sources historiques restent à leur emplacement [reemploi/vaisseau](../reemploi/vaisseau), sans copie concurrente. Le profil technologique est [conservé séparément](f08_information/profils/lost_humanity_2155/README.md).

## Modules génériques disponibles

- **numeric** (F00) — [code](numeric.py), dépendances : stdlib seule ; Contrat partagé des scalaires finis; ajout de généralisation.
- **vector3** (F02) — [code](f02_espaces/vector3.py), dépendances : numeric ; Vecteurs flottants finis, pas de repère ni d'unité implicite.
- **rotation3** (F02) — [code](f02_espaces/rotation3.py), dépendances : vector3 ; Quaternion unitaire scalaire en premier, composition et pas à vitesse locale constante.
- **degradation** (F03) — [code](f03_matiere/degradation.py), dépendances : numeric ; Perte de condition paramétrable; pas de seuil ni matériau imposé.
- **gravity_fields** (F04) — [code](f04_dynamique/gravity_fields.py), dépendances : vector3 ; Champ sphérique newtonien faible; rayon d'exclusion et limite de compacité explicites.
- **moving_frames** (F04) — [code](f04_dynamique/moving_frames.py), dépendances : vector3, rotation3 ; Accélération apparente classique, termes séparés; marée et adaptateur optionnel vers noyau.mechanics.
- **surface_support** (F04) — [code](f04_dynamique/surface_support.py), dépendances : vector3 ; Appui normal et latéral; seuils fournis, pas de solveur de contact.
- **prerequisites** (F08) — [code](f08_information/prerequisites.py), dépendances : stdlib seule ; Prérequis AND/OR, exclusions et ordre des dépendances possibles; aucun arbre présélectionné.

### Exemple minimal

```python
from inventaire.f04_dynamique.moving_frames import apparent_acceleration
from inventaire.f04_dynamique.surface_support import supports
from inventaire.f08_information.prerequisites import Requirement

# Hypothèses ludiques déclarées, pas des mesures.
g = apparent_acceleration((3, 0, 0), reference_acceleration=(0, 0, 0),
                          angular_velocity=(0, 0, 2))
assert supports(g, (-1, 0, 0), closed=True,
                minimum_normal=1, maximum_lateral=0.1)
# Exemple d'un autre monde, sans charger l'arbre de 2155.
forge = Requirement((("charbon", "charbon_de_bois"), ("metallurgie",)))
assert forge.satisfied({"charbon_de_bois", "metallurgie"})
```

`mechanical_load` est le seul raccord optionnel vers le noyau : il construit une UniformAcceleration dans le repère explicitement donné. Aucune pose, masse ou horloge concurrente. Le modèle flottant n'écrase pas les coordonnées exactes du noyau. Aucun intégrateur global, modèle orbital complet, contact, chaîne de production ou équivalence numérique bit à bit n'est revendiqué.

## Vérification

Depuis la racine : `python -S -m unittest discover -s inventaire/tests -v`. Le lot local a exécuté 12 tests sur Python 3.13.5, dont des cas d'appui dans trois contextes. Les copies historiques sont vérifiées par empreintes Git, pas par exécution. La CI du dépôt dispose également d'une recette distincte de réserve. Le droit de réemploi/distribution demeure à clarifier avant admission ou distribution indépendante. Les fichiers sources restent attachés au commit 9edb7fc67ac38aed5c372ccbd10f91a5c9b2c6fe.

## Programme initial des extractions (historique)

Patrons de construction, ports de réseaux, propriétés d'équipement, projection et textures. Ne pas copier des règles métier dans le parent commun ni remplacer les composants déjà éprouvés. Le catalogue des objets de 2155 et les modèles complets de constructions restent des collections spécialisées à compléter.

## Lot 02 — six chantiers enchaînés

[Documentation, limites et exemple commun](LOT_02.md). Douze modules supplémentaires sont indexés dans F02, F03, F05, F07, F10, F13, F16. Les tests de réserve comprennent désormais 34 tests locaux réussis (22 nouveaux) au moment du reçu. Le noyau n'est pas modifié. Les tests historiques et les profils 2155 restent conservés. Les briques représentent des propositions ou calculs limités, pas de nouveaux propriétaires concurrents de l'état.

## Lot 03 — profils de contenu 2155

[Documentation](LOT_03.md). Sept packs spécialisés sont distribués en F03, F06, F07, F09, F10, F13, F16. F08 fournit une sélection explicite et un export de catalogue. Les modèles et fichiers sources restent étiquetés 2155. Les 53 fichiers technologiques préexistants et les 67 copies du lot 03 sont vérifiés dans un manifeste unique. Les statuts d'exécution de ce lot sont suivis dans les reçus, et non déduits de la seule présence des fichiers.

## Lot 04 — équipements et assemblages constructibles

[Contrats, choix, exemple et limites](LOT_04.md). Trois opérateurs génériques de réserve (`constructible`, `equipment_layout`, `equipment_view`) et un adaptateur de trois pièces 2155. Les poses, raccordements et démontages sont des propositions locales; aucun stock ni cycle de production n'est adopté implicitement. Les dimensions et ports sont des compléments de conception explicites. Le statut des tests de ce lot est consigné séparément.

## Lot 05 — fabrication et mise en service

[Contrats, démonstration et limites](LOT_05.md). Deux adaptateurs génériques de réserve délèguent aux propriétaires du noyau (stocks, réservations, recettes, temps, travail, moyens exclusifs, réseaux), et un programme spécialisé 2155 compose les trois locaux. Aucun nouveau registre de stock ni horloge parallèle. La remise est un essai technique fini avec inspection, pas une preuve d'habitabilité ou de fonctionnement permanent. Les résultats d'exécution sont consignés dans les reçus de qualification.

## Lot 06 — services récurrents, habitabilité et entretien

[Contrats, exemple et limites](LOT_06.md). Trois opérateurs de réserve composent les stocks, réseaux, temps et travail du noyau ; le profil spécialisé étend les locaux par deux fixtures natives. Admission de résidents, pénuries par fenêtre, usure et réparation avec une pièce comptée. Le contrôle est un modèle ludique réduit, pas une certification de survie. Les preuves d'exécution restent séparées du reçu de publication.

## Lot 07 — agents situés et activités incarnées

[Contrats, exemple et limites](LOT_07.md). Navigation avec accès, durée exacte des segments, déplacement et transport par jalons, utilisation située et exclusive, choix explicite de tâches, pause en cas de perte du service, reprise de checkpoint. Le profil 2155 emploie la même horloge pour les actions fines et les fenêtres horaires d'exploitation, sans créer de seconde horloge. Les résultats d'exécution sont consignés séparément.
