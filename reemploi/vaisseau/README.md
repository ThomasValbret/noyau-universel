# Pièces détachées du Vaisseau

Copies exactes hors du paquet exécutable. Source ThomasValbret/Le-vaisseau @ 9edb7fc67ac38aed5c372ccbd10f91a5c9b2c6fe. Base cc9f6e0994276c7941548baa1124bdb1a89018fa. Chaque fichier est rangé selon sa responsabilité principale ; les responsabilités transversales sont indiquées. Candidats non admis : imports historiques, dépendances, conventions de jeu et licence à examiner avant intégration ou redistribution. Aucun remplacement des fournisseurs du noyau (KEEP). Les dépendances non copiées restent dans le dépôt source. La grille de 50 cm n'est pas appliquée à ces copies. Les tests historiques ne sont pas rejoués.

## Inventaire

- **F01-temps** — [chantier/horloge.py](F01-temps/sources/chantier/horloge.py) : Échéances et coordination, calendrier carrière à découpler.
- **F02-espaces/Construction et objets en 3 dimensions** — [chantier/spatial3d.py](F02-espaces/Construction%20et%20objets%20en%203%20dimensions/sources/chantier/spatial3d.py) : Cellules, surfaces, objets, passages ; vecteurs et champs également F04.
- **F02-espaces/Construction et objets en 3 dimensions** — [chantier/parois.py](F02-espaces/Construction%20et%20objets%20en%203%20dimensions/sources/chantier/parois.py) : Interfaces uniques, bilans de masse F03.
- **F02-espaces/Construction et objets en 3 dimensions** — [chantier/plan3d.py](F02-espaces/Construction%20et%20objets%20en%203%20dimensions/sources/chantier/plan3d.py) : Conversion historique des plans, adaptateur spécifique.
- **F03-matiere** — [chantier/capacites3d.py](F03-matiere/sources/chantier/capacites3d.py) : Fiches et capacités déclaratives.
- **F03-matiere** — [objets/physique.py](F03-matiere/sources/objets/physique.py) : Propriétés, usure et feu, paramètres de jeu.
- **F03-matiere** — [objets/configurations.py](F03-matiere/sources/objets/configurations.py) : Montages, appuis et régimes.
- **F03-matiere** — [objets/catalogue.py](F03-matiere/sources/objets/catalogue.py) : Lecture de fiches, format à découpler des technologies.
- **F04-dynamique** — [chantier/transferts.py](F04-dynamique/sources/chantier/transferts.py) : Propagation orbitale, référence solaire à paramétrer.
- **F04-dynamique** — [chantier/pesanteur.py](F04-dynamique/sources/chantier/pesanteur.py) : Rotation et appuis, règles historiques.
- **F04-dynamique** — [chantier/gravite.py](F04-dynamique/sources/chantier/gravite.py) : Appuis, marche et pression, ancien modèle.
- **F04-dynamique** — [chantier/registre_spatial.py](F04-dynamique/sources/chantier/registre_spatial.py) : Référentiels et projections, couplés à la carrière.
- **F05-reseaux** — [chantier/reseaux.py](F05-reseaux/sources/chantier/reseaux.py) : Ports et conduites ; référence historique, KEEP réseau du noyau.
- **F05-reseaux** — [chantier/conduites.py](F05-reseaux/sources/chantier/conduites.py) : Projection du réseau depuis les parois.
- **F05-reseaux** — [chantier/climat.py](F05-reseaux/sources/chantier/climat.py) : Bilan thermique et circuit.
- **F06-processus** — [chantier/simulation3d.py](F06-processus/sources/chantier/simulation3d.py) : Boucle mixte services, air, travail, agents et vol ; à décomposer.
- **F07-vivant** — [chantier/besoins.py](F07-vivant/sources/chantier/besoins.py) : Besoins agrégés, conventions de jeu.
- **F07-vivant** — [chantier/sante.py](F07-vivant/sources/chantier/sante.py) : Anatomie et lésions, paramètres non cliniques.
- **F10-relations** — [chantier/relations.py](F10-relations/sources/chantier/relations.py) : Réactions et témoins, liens historiques.
- **F10-relations** — [chantier/equite.py](F10-relations/sources/chantier/equite.py) : Comparaison des parts, règles du bord.
- **F13-generation/Construction et objets en 3 dimensions** — [chantier/constructeur3d.py](F13-generation/Construction%20et%20objets%20en%203%20dimensions/sources/chantier/constructeur3d.py) : Composition de patrons, catalogue à découpler.
- **F13-generation/Construction et objets en 3 dimensions** — [chantier/amenagement.py](F13-generation/Construction%20et%20objets%20en%203%20dimensions/sources/chantier/amenagement.py) : Placement et aménagement.
- **F16-presentation** — [vaisseau/desktop_3d.py](F16-presentation/sources/vaisseau/desktop_3d.py) : Projection et sélection Qt, client fortement couplé.
- **F16-presentation** — [vaisseau/desktop_textures3d.py](F16-presentation/sources/vaisseau/desktop_textures3d.py) : Textures et projection Qt.
- **F16-presentation** — [vaisseau/desktop_sprites3d.py](F16-presentation/sources/vaisseau/desktop_sprites3d.py) : Sprites procéduraux Qt.
- **F17-validation** — [tests/test_spatial3d.py](F17-validation/sources/tests/test_spatial3d.py) : Cas historiques espace et dynamique.
- **F17-validation** — [tests/test_construction.py](F17-validation/sources/tests/test_construction.py) : Cas historiques construction.
- **F17-validation** — [tests/test_physique.py](F17-validation/sources/tests/test_physique.py) : Cas historiques matière.
- **F17-validation** — [tests/test_desktop_3d.py](F17-validation/sources/tests/test_desktop_3d.py) : Cas historiques rendu.

La prochaine admission doit isoler les symboles utiles et vérifier leur contrat générique, sans importer le jeu d'origine.
