# Lot 05 — fabrication, travaux, alimentation et remise technique

## Frontière et délégation

Base : `764dade8c404430af7ff4dc1efd3a7284f4fdb1f`. Lot 04 éprouvé par CI 52928707305. Le noyau et les 120 fichiers de profils historiques sont préservés (KEEP). Trois entrées nouvelles dans la réserve : F06 `construction_work`, F05 `commissioning`, F13 `construction_program_2155`.

`BuildProgram` fixe un objectif de géométrie issu du lot 04, jamais un second état physique. Les placements et liens réellement achevés sont projetés depuis les faits de jalon du `ResourceState`, et confrontés aux quantités de produits dans le livre de stock. Le programme possède une empreinte de configuration explicite. Les propriétaires du noyau sont utilisés directement :

| Responsabilité | Fournisseur |
|---|---|
| Quantités, capacités et dépôts | StockBook |
| Ressources réservées | ReservationBook |
| Recettes et bilans exacts | Recipe, BalanceLaw |
| Coût et effet indivisibles | StageAction, EffectRule, ResourceState |
| Temps et avancement | Clock, WorkDefinition, ActivityGroup |
| Robots et chantiers non duplicables | ExclusiveBook, ExclusiveActivityGroup |
| Reprise | export/restore_exclusive_activity_group et règles fournies par le client |
| Distribution de quantités | Network, prepare_delivery, puis réadmission ReservationBook |

L'admission d'une occurrence ne réserve rien. Son démarrage acquiert les moyens et les matières, avec une étape de contrôle de durée nulle ; le jalon de fin transforme les ressources et publie le fait de pose ou de câble dans le même candidat. Une annulation avant le jalon libère les matières intactes : aucun produit intermédiaire n'est représenté. La pause de ce profil conserve les moyens et les réservations. Les activités variables réutilisent les taux et temps exacts du noyau. Deux tentatives d'un même chantier ne peuvent tenir son moyen exclusif ensemble ; un chantier terminé ne peut être commencé par une ancienne intention prête.

## Modèle de matières

- Pour chaque équipement, le volume de matière et la densité déclarés sont convertis en grammes comptés, sans utiliser le volume occupé ni l'enveloppe. Les quantités non représentables exactement sont refusées. Le profil 2155 conserve le composant natif de 500 kg comme convention de masse (pas un composant réel de masse fixe). Une recette fait passer les grammes de matière et le compte de composants dans un produit identifié, avec bilan en grammes.
- Chaque câble possède sa propre recette en millimètres entiers de tracé, arrondi supérieur déclaré, et sa propre durée. Le bilan en longueur ne prétend pas mesurer sa masse. Les ports et chemins sont ceux de la cible validée du lot 04. Les extrémités doivent être posées avant d'admettre un travail de câble.
- Les stocks de départ et les dépôts sont des entrées finies de scénario. Un apport passe par un transfert explicite depuis le dépôt, pas une génération implicite de matière.
- La coque, les cloisons, les sols, les passages et les traversées techniques de l'exemple sont supposés déjà construits. Ils ne sont pas gratuits dans une économie complète : ils sont hors périmètre de cette recette.

## Démonstration 2155

```bash
python -S -m inventaire.examples.construction_2155 --svg chantier_lot05.svg --report chantier_lot05.json
python -m unittest discover -s tests -p test_inventaire_construction_work.py -v
```

Deux robots R1/R2 reçoivent des travaux par un ordre explicite de scénario. Il ne s'agit pas encore d'une IA de choix de tâches ni d'un déplacement spatial simulé. Le générateur, l'atelier, le dortoir et l'archive reprennent les heures natives des tuiles. Banc d'essai : 12 heures-personne déclarées ; pose de câble : 2 par liaison ; inspection : 2. Un tick de la démonstration vaut 3600 s et un taux de 1 représente une heure-personne de travail par tick. Ce n'est pas le plus petit pas du moteur.

Le scénario provoque une réservation concurrente de composants, apporte des composants du dépôt, interrompt R1 pendant cinq ticks et termine les câbles. Les tests comparent les dates, le bilan et les refus attendus. Les quantités et dates calculées dans les assertions ne sont pas des mesures empiriques.

## Mise en service et remise

Le générateur et les consommateurs sont des équipements installés. Les ports sont projetés dans le réseau de capacité du noyau. Les unités d'énergie natives ne sont pas converties en kW ou en joules : pour cette recette, chaque débit nominal entier devient une quantité maximale par **fenêtre de test déclarée**. Le stock de test est explicitement fourni, fini, distinct d'une simulation de carburant. La prévision d'une pénurie ou d'un câble absent n'a aucun débit publié. Un essai complet réadmet le plan de transferts dans les réservations et crédite les tampons des consommateurs en une fois. Le registre conserve le test daté. Un travail d'inspection exclusif doit ensuite s'achever ; la remise technique consomme une fois les unités du test dans un compte de dépense explicite. Une preuve qui n'est plus adossée aux quantités dans les tampons est refusée.

L'essai porte sur une seule source directe et un seul domaine ; pas de stockage/réseau électrique réel, perte de puissance, génération à partir de combustible, commutation temporelle, débit continu, récupération après panne, maintenance physique ou validation humaine. La sortie ne signifie pas que six colons peuvent déjà survivre (pas de contrôle d'air, eau, chaleur, vie sociale). Le profil ne simule ni livraison des matériaux par des agents, ni construction de la coque ni transport des objets. Le temps de déplacement, la fabrication intermédiaire et la main-d'œuvre réelle restent des lots distincts. L'empreinte de configuration permet une reprise avec les mêmes règles fournies, pas une preuve d'authenticité d'une sauvegarde non approuvée.

## Vérification

20 méthodes de test dédiées dans `tests/test_inventaire_construction_work.py`, découvertes par la CI existante Python 3.12/3.13 : pureté des propositions, réservations, exclusivité, annulation, pause/reprise et changement de taux, sauvegarde et refus d'une autre configuration, coût de câble, pénurie et reprise de l'essai, inspection, remise et conservation. Le banc générique en bois et réseau d'eau est une convention de test sans catalogue 2155. Les tests natifs importent le vrai export du lot 03 et exécutent le scénario complet. Les statuts d'exécution figurent séparément dans le reçu.

Aucune modification de licence, admission au noyau ou certification humaine annoncée. Les profils 2155 restent explicitement sélectionnés.
