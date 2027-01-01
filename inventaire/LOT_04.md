# Lot 04 — équipements constructibles et trois assemblages

## Portée

Le lot 03 a passé la CI 52924370237. Base : `9194b1f6ef55225f1f4153ddf643510cf8f3d757`. Ce lot est additif dans la réserve : les sources historiques des profils 2155 et le paquet noyau ne sont pas modifiés; l'export du lot 03 gagne une section additive habitat_machine_rooms. Le principe est de rendre une fiche installable par composition de briques existantes, pas de réimplémenter le noyau ou d'admettre un moteur concurrent.

| Unité | Contrat |
|---|---|
| F03 `constructible` | Définition d'équipement : dimensions entières en cellules, résolution, matière, volume occupé déclaré, enveloppe, masse, fixations, capacités avec unités, prérequis, ports sur faces exposées. |
| F13 `equipment_layout` | Propositions distinctes : installer, déplacer, retirer, connecter, déconnecter. Refus sans mutation du candidat antérieur. Emprise entière, interfaces, collisions, support déclaré, accès piéton, connaissances, rotation par quarts de tour autour de Z. |
| F16 `equipment_view` | SVG de dessus dérivé du candidat, tracés de raccords projetés et état nominal des services. Pas de rendu 3D complet. |
| F13 profil 2155 | Assemblage de trois pièces, cinq équipements, raccordement nominal. Catalogue historique importé explicitement par l'export du lot 03. |

## Exemple à exécuter

```bash
python -S -m inventaire.examples.constructible_rooms_2155 --svg assemblages_2155.svg
python -m unittest discover -s tests -p test_inventaire_constructible.py -v
```

Trois locaux de 6 × 5 × 3 m, demi-tuile cubique, soit 720 cellules par local. Atelier et générateur, dortoir, banc de laboratoire et archive. Les passages humains sur le niveau bas sont distincts des traversées techniques hautes. Les réseaux ne traversent pas les passages humains déclarés; les traversées techniques ne créent pas de communication d'air. Les ouvertures humaines restent ouvertes dans cette démonstration; aucune logique de sas ou de contrôle d'accès n'est ajoutée.

Les cinq objets sont posés avant les raccordements. Les quatre consommateurs sont reliés explicitement au générateur. Le banc est débranché, déplacé avec rotation, puis reconnecté; l'archive peut être démontée une fois débranchée. L'exemple rend les états nominaux, longueurs, quantités de matière des équipements, et le plan SVG. La connaissance de démonstration prend une alternative par groupe déclaré; un client réel doit fournir la sienne.

## Provenance et arbitrages non historiques

Catalogue source : `9edb7fc67ac38aed5c372ccbd10f91a5c9b2c6fe`.

- Atelier, dortoir, archive, réacteur : nom, volume de matière, volume occupé, énergie, couchages, matériaux et composants issus des tables natives. Densité d'acier en t/m3 convertie en kg/m3. Masse des composants : convention historique de 500 kg par composant, pas une masse réaliste. La recette historique arrondit les tonnes au kg; ces quatre volumes/densité sont compatibles avec ce calcul, sinon l'adaptateur refuse. Les quantités sont des conventions de jeu.
- Banc : nom du banc d'essai scellé de la table native MACHINES (distincte de PIECES), exportée en supplément dans habitat_machine_rooms, sans modification des sources. Le banc reste un équipement fermé, manipulable depuis sa face de contrôle; le poste de recherche est nominal, il ne déclare pas son intérieur habitable. Aucun volume, masse ou port natif de cette table. Déclaration de démonstration : dimensions 1,5 × 1 × 1 m, matière 0,15 m3 d'acier, volume occupé 1,5 m3, aucun composant ajouté, demande électrique 3 unités historiques, un poste de recherche.
- Toutes les dimensions, positions, approches, fixations, limites d'accélération, ports et routes sont des compléments de conception, non des mesures sources. Pour le dortoir, le volume occupé natif de 6 m3 est distinct de son enveloppe de 12 m3. Les nombres de postes atelier, archive, recherche sont des choix de démonstration; les six couchages sont natifs. Aucune conversion automatique de l'énergie historique en kW.
- Les circuits se raccordent uniquement par ports explicites, direction/domaines/unités compatibles; un seul raccord par entrée, somme des demandes ne dépassant pas la capacité nominale déclarée d'une sortie. On ne simule ni tension ni débit ni consommation réelle; une source est une offre déclarée. La capacité nominale d'un consommateur n'est visible que si ses entrées sont raccordées. Pas de propagation globale de disponibilité ni de priorités.
- Déplacement = proposition de repositionnement et rotation, non trajectoire physique. Démontage = retrait géométrique, non restitution à un inventaire de ressources. Les bilans excluent l'enveloppe des locaux, les câbles et la fabrication réelle; pas de solveur de structure, masse d'air ou volume respirable déduit.
- Les emprises sont conservatrices. Une face déclarée est nécessaire à chaque contact d'appui, sans présumer sa résistance. Les seuils de maintien sont configurables. Les routes sont des lignes centrales sur cellules libres d'équipement; pas de collision volumique entre conduites ni étanchéité physique des traversées prouvée. Le domaine de marche est fourni par l'hôte; le banc utilise uniquement le sol. L'approche doit être atteignable et donner sur une face accessible de l'équipement. Le test d'appui latéral vérifie qu'aucune verticale globale n'est imposée. La représentation ne simule pas la marche.
- Le test d'un établi en bois utilise des paramètres de démonstration et la même API sans charger le catalogue 2155; ce n'est pas un nouveau catalogue médiéval.
- Les profils historiques, recettes d'instance, solveurs du noyau et licences restent indépendants. Le paquet noyau et les clients existants ne sont pas modifiés.

## Vérification

Recette dédiée dans `tests/test_inventaire_constructible.py`, également découverte par la CI existante Python 3.12/3.13. Contrôles de refus, prérequis, pose, appui, accès, rotations, ports, capacités nominales, obstruction de réseau, séparation des canaux, conservation du candidat et export SVG. Pas de simulation empirique ni test humain.
