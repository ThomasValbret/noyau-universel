# Lot 06 — exploitation, habitabilité et maintenance

Base : `f6e302add7c3ab969d1f7d1c0a84b1778055e86b`. Lot 05 éprouvé par CI 52959137480. KEEP : le paquet noyau et les 120 fichiers de profils historiques sont préservés. Ce lot est une réserve de compositions utilisables, non une nouvelle autorité admise.

| Unité | Contrat |
|---|---|
| F05 service_distribution | Une source finie, demande explicite par fenêtre, priorités et connexions effectives ; Network/prepare_delivery puis réadmission dans ReservationBook. Les quantités livrées sont débitées dans le compte dépensé ; pas de stock fantôme. |
| F07 habitat_environment | Un domaine de gaz connecté, volumes libres conservateurs, grammes exacts et recettes de transformation, lecture des pressions via l'opérateur du lot 02 ; échange thermique de deux capacités et chauffage borné ; seuils fournis par le client. |
| F06 habitat_operation | Une fenêtre de durée exactement un tick du Clock fourni. Candidats privés de consommation et d'environnement, puis avancement de l'ExclusiveActivityGroup ; un refus n'adopte aucun préfixe. La date de dernière fenêtre est un reçu, pas une horloge parallèle. |
| F13 habitable_program_2155 | Deux équipements et deux liaisons supplémentaires, construits par le lot 05 ; profil de quatre résidents, panne, réparations, choix de délestage. |

## Règles d'exploitation

- Le bâtiment doit avoir reçu la réception technique du lot 05. L'arrivée nécessite une lecture de fenêtre saine selon les seuils de jeu, une capacité de couchage accessible, une capacité d'eau suffisante et une prévision favorable de la première fenêtre occupée. La prévision ne consomme rien ni n'avance l'horloge adoptée. Ce n'est pas une garantie au-delà d'une fenêtre.
- La distribution par réseau utilise les ports physiques des placements effectivement achevés. Les consommateurs sont ordonnés explicitement. Les liens isolés et les équipements dégradés ou tenus par une activité exclusive de réparation sont indisponibles. Un appareil partiellement fourni consomme les unités reçues mais ne rend pas son service entier. L'interrupteur d'un consommateur change sa demande, pas sa géométrie.
- L'air utilise un seul domaine connecté : on exclut les enveloppes d'équipement entières de la grille de gaz. Les domaines multiples et les frontières extérieures non déclarées ou ouvertes au gaz sont refusés (pas de mélange fictif ni d'étanchéité inventée). Le modèle de démonstration consomme 32 g d'oxygène et 12 g de porteur carboné pour 44 g de CO2 par batch ; le recycleur alimenté propose la transformation inverse en oxygène et carbone capturé. Le porteur est fini et distinct du carbone capturé : aucun renouvellement implicite de nourriture. C'est un bilan de masse simplifié, pas la physiologie humaine ou le fonctionnement réel d'un recycleur.
- Température en mK quantifiés, échange pairwise avec un réservoir thermique de frontière fini, chauffage borné par une enveloppe en J déclarée et conditionné par l'alimentation entière du recycleur. Pas de conversion de l'unité d'énergie historique en J ou kW : l'enveloppe thermique est une autre hypothèse de jeu. Les bilans thermiques sont approximatifs (quantification), les masses sont exactes.
- L'eau est transférée depuis une réserve finie via un réseau distinct. Le stock est exprimé dans l'unité comptée, le débit est un maximum par fenêtre, pas l'unité du stock. Les circuits doivent correspondre à la géométrie cible. L'ordre d'arrivée donne la priorité de ration en cas de pénurie ; chaque résident reçoit un relevé individuel eau/respiration et ses blocages. L'exposition est un nombre de fenêtres dont le relevé de fin et/ou la livraison sont dégradés, pas un diagnostic ni une garantie sur tout instant intermédiaire. Le groupe de personnes est nommé et situé dans la zone, sans déplacement physique ni ordonnancement de leurs actions.
- La condition d'équipement est quantifiée à 10000 points ; la loi d'usure réduite du lot 01 est appliquée par fenêtre active. Aucun tirage aléatoire ni statistique empirique. Une réparation acquiert le robot et le moyen de chantier de l'équipement, réserve une pièce, interrompt son service ; au jalon de fin, elle consomme la pièce (transfert vers un compte utilisé) et rétablit la condition. Le jalon à la frontière ne rend pas rétroactivement sain l'intervalle écoulé. Une réparation saine est refusée. Les mêmes règles et empreinte permettent une reprise de checkpoint. La masse de la pièce remplacée n'est pas modélisée.
- L'état (stock, activités, dates, pièces) appartient au noyau. Aucun nouvel ordonnanceur ni second livre. Le client adopte un candidat complet ; le contrôle de source empêche de réappliquer une proposition sur un état changé. Sauter directement l'horloge après l'attachement est refusé au prochain calcul d'exploitation. La composition est locale, pas une transaction distribuée ni une validation de sauvegardes non fiables.

## Scénario de démonstration

```bash
python -S -m inventaire.examples.habitable_2155 --svg habitat_lot06.svg --report habitat_lot06.json
python -m unittest discover -s tests -p test_inventaire_habitat_operation.py -v
```

Le recycleur et la réserve d'eau reprennent noms, volumes déclarés, matériaux, composants et heures de travail de `TUILES`/fiches historiques (source `9edb7fc67ac38aed5c372ccbd10f91a5c9b2c6fe`). La disposition, les ports, les pénétrations et la fonction chauffage du recycleur sont de nouvelles conventions de démonstration. La réserve est passive dans ce profil. Les valeurs natives air/eau ne sont pas assimilées à des débits SI. Les travaux de construction se déroulent réellement avec deux robots et le noyau ; coque initiale déjà construite, affectations scénarisées comme au lot 05.

Hypothèses ludiques : un tick = une heure, source de puissance en réserve de 150 unités de service ; eau 4000 mL sur place + 3000 mL au dépôt, ration 250 mL par résident par fenêtre ; quatre résidents nommés, seuils et paramètres déclarés dans `habitable_program.py`. Le profil accélère volontairement la panne (2500 points d'usure du générateur par fenêtre active), pour mettre en évidence le coût d'une réparation de deux heures et une pièce de rechange. Les seuils de pression/température et coefficients ne sont ni des seuils de sécurité réels ni des mesures.

La recette compare deux branches depuis la même frontière après panne et réparation : demande complète, ou arrêt de l'atelier et de l'archive pour préserver recycleur, dortoir et banc de recherche. Le rapport expose les lectures par fenêtre, consommations, blocages, exposition des individus, réparations et conservation des stocks. La comparaison est une épreuve de modèle et de décision, pas une preuve de plaisir de jeu ni de réalisme.

## Limites

Ce lot ne valide pas la survie réelle, la nutrition, les sas, la fuite au vide, la circulation individuelle, les trajectoires, la sécurité incendie, le contrôle d'accès fin ni les flux continus de physique. Une zone et un circuit direct par service seulement. Les réserves d'énergie sont comptées dans un modèle de distribution, sans combustible ni rendement physique ; l'approvisionnement n'est pas infini. Les fenêtres horaires de cet exemple ne fixent pas la granularité du moteur commun. Entretien = pièce consommée, travail et rétablissement de condition ; pas de démontage/salvage, usure multi-composants ou diagnostic médical. Aucun test humain ni changement de licence. Pas de fusion/admission implicite du lot.

21 méthodes de test dédiées, dont cas génériques hors 2155 et scénario natif ; exécution et non-régression attestées séparément dans la CI.

## Correction de réemploi du lot 05

La première CI du lot 06 a révélé que plusieurs occurrences de fabrication partageaient un manifeste mais recréaient des objets méthode liés distincts. Le checkpoint du noyau refuse correctement cette ambiguïté. Les adaptateurs BuildProgram, Commissioning et OperatingHabitat conservent désormais une implémentation unique par manifeste et par instance de configuration ; aucune règle du noyau n'est assouplie. La reprise teste le groupe complet après construction et durant la réparation. L'empreinte de configuration et la signification des règles restent inchangées.
