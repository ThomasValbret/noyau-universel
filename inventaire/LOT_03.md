# Lot 03 — profils de contenu 2155

## Périmètre

Conserver le code et les données de contenu, sous leurs familles, avec un accès explicite. Ce lot ne change aucun fournisseur du noyau certifié, ni aucun jeu. Source épinglée : ThomasValbret/Le-vaisseau @ `9edb7fc67ac38aed5c372ccbd10f91a5c9b2c6fe`. Base de travail : `aaba340f533ca92b476cc6053e6bfd61e662efc1`. Les profils ne sont pas des axiomes universels.

- **F03** : [objects_materials_2155](f03_matiere/profils/lost_humanity_2155), 35 fichiers. Catalogue d'objets complet, fiches, propriétés physiques et catalogue de matériaux/tuiles. Export natif du sous-ensemble déclaré.
- **F06** : [equipment_processes_2155](f06_processus/profils/lost_humanity_2155), 7 fichiers. Fiches de pièces, consommation/production et procédés. Déclarations lisibles; règles de carrière, machines et recettes d'instance encore couplées.
- **F07** : [living_profile_2155](f07_vivant/profils/lost_humanity_2155), 6 fichiers. Anatomie, alimentation, besoins, psychologie : déclarations initiales exportables. Modèles complets de jeu conservés, non cliniques.
- **F09** : [personality_profile_2155](f09_agents/profils/lost_humanity_2155), 2 fichiers. Traits, attributs, idées et compétences historiques. Tables littérales sélectionnées exportables; génération complète couplée.
- **F10** : [social_profile_2155](f10_relations/profils/lost_humanity_2155), 3 fichiers. Réactions et liens, équité et allégeance. Barèmes littéraux sélectionnés exportables; état et institutions historiques non autonomisés.
- **F13** : [habitat_models_2155](f13_generation/profils/lost_humanity_2155), 8 fichiers. Modèles de véhicules 3D/anciens, types et objectifs d'habitats, pièces et équipements. Export natif du programme; constructeur historique conservé, pas de plan physique admis.
- **F16** : [appearance_profile_2155](f16_presentation/profils/lost_humanity_2155), 6 fichiers. Textures, sprites et mobilier 3D, versions JavaScript et Qt. Palettes exportables sans Qt; rendu complet non testé.

Le [manifeste partagé](f08_information/profils/lost_humanity_2155/manifest_lot03.json) couvre les 67 nouveaux fichiers et les 53 fichiers technologiques déjà présents. Les copies d'une source déjà collectée réutilisent son blob exact : la référence historique reste inchangée. Les familles spécialisées ne chargent aucun profil par défaut.

## Consommer les données

Depuis un checkout du dépôt (stdlib, Python 3.12+ pour la CI du noyau) :

```bash
python -S -m inventaire.f08_information.profils.lost_humanity_2155.export_catalogue > catalogue_2155.json
python -S -m inventaire.examples.catalogue_scene_2155
python -m unittest discover -s tests -p test_inventaire_profiles.py -v
```

`profile_access.entries()` retourne les briques génériques. Pour ajouter les contenus de 2155, préciser `genre="science_fiction_spatiale", universe="lost_humanity_2155"`. Une sélection médiévale ne charge pas de contenu 2155, et aucun catalogue médiéval n'est inventé.

L'export met les 86 fichiers de la fermeture d'import choisie dans un répertoire temporaire après vérification des 120 empreintes. Le sous-processus Python isolé des imports du client calcule les catalogues natifs : objets et propriétés physiques, matériaux, tuiles, déclarations de pièces, programmes de véhicules, types/objectifs d'habitats et pièces/équipements d'habitats. Cette séparation n'est pas un sandbox de sécurité ; ne pas exécuter de source non approuvée. Le reste des fichiers historiques n'est pas importé par cette recette. Les tables initiales d'anatomie, nutrition, psychologie, traits, réactions et palettes sont extraites par AST littérale (sans exécuter les modules). Les mises à jour ultérieures de ces tables ne sont pas simulées.

L'exemple raccorde les propriétés natives du matériau et du dortoir aux briques de géométrie, réseaux et capacités du lot 02. La densité est convertie explicitement de t/m3 en kg/m3. Un prérequis d'objet est lu par l'opérateur AND/OR générique. Ce n'est pas un plan historique converti automatiquement : dimensions, ouvertures et épaisseur de l'exemple sont des choix de démonstration.

## Limites

- Les valeurs des catalogues, des traits et des modèles médicaux sont des conventions de jeu, non des mesures ni des diagnostics.
- La distinction volume de matière et volume occupé est conservée. Les autres unités historiques ne sont pas renommées sans contrat de conversion.
- Les constructeurs 3D complets, les règles de carrière, les clients Qt/JS, les moteurs de santé et les simulations sociales ne sont pas intégrés à ce stade. Les sources sont conservées pour les prochaines extractions.
- Le texte des fiches de pièces est exporté par son parseur natif ; une recette d'instance calculée par le chantier et son exécution matérielle ne sont pas annoncées.
- La licence de réemploi/distribution reste à clarifier. La validation CI de l'export et les preuves de non-régression sont séparées de la conservation des octets.
