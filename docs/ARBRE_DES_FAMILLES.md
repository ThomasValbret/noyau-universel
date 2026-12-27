# Arbre des familles de briques

**Version documentaire 0.14 — 27 décembre 2026.** Cet arbre couvre les familles retenues pour le cadrage initial. Il reste extensible ; « complet » signifie ici que chaque responsabilité du périmètre a une place, une primitive et une fiche, sans prétendre inventorier toutes les sciences ou tous les genres de jeu.

## Comment lire l’arbre

Une famille regroupe des responsabilités. Une sous-famille peut devenir plusieurs fonctions ou modules ; son existence dans le plan n’impose aucune dépendance au démarrage. F00 définit les données d’échange. F01 fournit les contrats temporels et un ordonnanceur possible. F02–F13 portent les mécanismes de domaine ; F14 gère leurs représentations ; F15–F17 servent l’intégration et la preuve.

La structure ci-dessous et le [catalogue JSON](../catalogue/familles.json) désignent les mêmes 18 fiches. Les liens conduisent aux caractéristiques obligatoires/optionnelles, interfaces, interactions, limites et lots détaillés.

La tranche [C04a](C04A_MECANIQUE_ELEMENTAIRE.md) fournit maintenant une partie de F04 : état de masse/vitesse, forces, impulsions et accélérations uniformes, intégration bornée. [C04b](C04B_APPUI_ET_DEPLACEMENT.md) y ajoute un appui horizontal infini explicitement déclaré et le raccord au déplacement contrôlé, avec adaptateur graphique facultatif. Contacts généraux, appuis finis et rotations restent des capacités distinctes ; la présence de leurs noms ne vaut pas implémentation.

[C05a](C05A_STOCKS_ET_TRANSFERTS.md) ajoute les réserves à capacité et les transferts locaux exacts, au croisement de F03 et du transport discret F05. [C05b](F05_1_RESEAUX_A_CAPACITE.md) ajoute séparément les réseaux à capacité bornée et leur pont de transfert. [C05c](C05C_RESERVATIONS_LOCALES.md) ajoute les réservations locales de quantités et leur libération, sans horloge obligatoire. [C05d](C05D_TRANSFORMATIONS_ET_EFFETS.md) livre les transformations instantanées de F03/F06 : recettes réutilisables, bilans sélectionnés, frontières nommées et publication facultative d’un coût avec son effet local. Les activités/progressions de C05e sont proposées et non livrées ; réservations d’emplacements, outils et créneaux restent des capacités distinctes.

Le chantier **C04c — Déplacements prescrits dans le temps** suit C03b : [C04c.1](C04C1_DEPLACEMENTS_DATES.md) fournit le segment daté, [C04c.2](C04C2_PARCOURS_ET_ATTENTES.md) les parcours avec attentes et [C04c.3](C04C3_EXECUTION_ET_INTERRUPTION.md) leur exécution interruptible. Ces capacités appartiennent à la cinématique F04 et au temps F01. Le contrôleur facultatif possède une position, une date et un temps de parcours consommé ; pause et reprise réutilisent le même parcours. [C04c.4](C04C4_ADMISSION_SPATIALE.md) raccorde les portions parcourues au contrôle continu, avec projection de l’objet entier et refus atomique. F02/C02d et les demandeurs F06/F09 se raccordent selon le profil. La conservation est choisie par le jeu : exécution en mémoire, seule position conservée ou export de reprise local ; aucun journal imposé et caches reconstruits.

## Arbre détaillé

### Socle commun

- **[F00 — Contrats, identités et quantités](families/F00-contrats.md)**

  - Identités et références.

  - Quantités, unités et conversions.

  - Schémas, versions et capacités.

  - Commandes, effets et événements.

  - Politiques numériques et erreurs.

  - Aléatoire reproductible de simulation.



- **[F01 — Temps, événements et exécution](families/F01-temps.md)**

  - Horloges, instants et durées.

  - Calendriers et conversions.

  - Échéances, annulations et réveils.

  - Causalité et simultanéité.

  - Intégration et horizons de validité.

  - Budget CPU, pause et avance.

  - Reprise temporelle.



### Milieux matériels

- **[F02 — Espaces et topologies](families/F02-espaces.md)**

  - Coordonnées et repères.

  - Grilles et stockage parcimonieux.

  - Interfaces orientées et frontières.

  - Occupations et emprises.

  - Graphes de lieux et connectivité.

  - Requêtes spatiales, chemins et accessibilité.



- **[F03 — Matière, objets et assemblages](families/F03-matiere.md)**

  - Propriétés et matériaux.

  - Lots, stocks et contenants.

  - Objets, composants et capacités.

  - Surfaces et parties fonctionnelles.

  - Assemblages, montages et préfabriqués.

  - Usure, état, réparation et cycle de vie.



- **[F04 — Dynamique, champs et contacts](families/F04-dynamique.md)**

  - Cinématique et pose.

  - Translations prescrites et rencontres continues C02d.

  - Segments, parcours, exécution et admission C04c.1–4 livrés : durée ou vitesse maximale, étapes fournies, attentes et interruptions ; position unique, reprise facultative et contrôle bloquant des portions.

  - Champs et gravitation.

  - Référentiels accélérés et rotation.

  - Forces, couples et intégration.

  - Corps, formes et contacts.

  - Appuis et contraintes.

  - Extensions orbitales et relativistes facultatives.



- **[F05 — Réseaux, flux et transport](families/F05-reseaux.md)**

  - Nœuds, ports et arêtes.

  - Réserves, capacités et quantités en transit.

  - Lois de transport et allocation.

  - Fluides et atmosphères simplifiés.

  - Énergie, chaleur et signaux.

  - Transport de biens et latences.

  - Pannes, pertes et changements de topologie.



### Activités et vivant

- **[F06 — Processus, travail et transformation](families/F06-processus.md)**

  - Actions et capacités.

  - Recettes et préconditions.

  - Travail, machines et exécutants.

  - Réservations et ressources.

  - Étapes, assemblage et production.

  - Interruption, reprise et récupération.

  - Plans de processus.



- **[F07 — Vivant et écologie](families/F07-vivant.md)**

  - Besoins et réserves.

  - Fonctions et compartiments.

  - Expositions et effets.

  - Cycles de vie et reproduction.

  - Populations biologiques et cohortes.

  - Interactions écologiques.

  - Paramètres et domaines des modèles.



### Information et décision

- **[F08 — Information, perception et mémoire](families/F08-information.md)**

  - Faits observables et capteurs.

  - Messages, canaux et propagation.

  - Assertions, provenance et corroboration.

  - Croyances et incertitude.

  - Mémoire et oubli.

  - Savoirs, apprentissage et transmission.

  - Vues locales et visibilité.



- **[F09 — Agents et décisions](families/F09-agents.md)**

  - Objectifs et préférences.

  - Politiques et sélection.

  - Intentions et commandes.

  - Plans et coordination.

  - Rôles, allocation et coopération.

  - Apprentissage de politiques optionnel.

  - Contrôleurs humains ou automatiques.



### Relations et collectifs

- **[F10 — Relations et interactions](families/F10-relations.md)**

  - Acteurs et liens.

  - Dimensions de relation.

  - Interactions et attribution.

  - Engagements interpersonnels.

  - Évolution, seuils et mémoire relationnelle.

  - Structure de groupes de relations.

  - Projection et explication des liens.



- **[F11 — Société, institutions et démographie](families/F11-societe.md)**

  - Groupes et appartenances.

  - Rôles, positions et mandats.

  - Normes, droits et obligations.

  - Décisions et institutions.

  - Pratiques, culture et transmission.

  - Cohortes et démographie.

  - Événements collectifs et histoire.



- **[F12 — Économie et échanges](families/F12-economie.md)**

  - Ressources, propriété et garde.

  - Disponibilité et réservation économique.

  - Échanges, troc et transferts.

  - Comptes, monnaies et dettes.

  - Contrats et obligations économiques.

  - Prix, allocation et marchés optionnels.

  - Livraison et logistique économique.



### Composition et échelles

- **[F13 — Génération et construction procédurale](families/F13-generation.md)**

  - Paramétrage et choix reproductibles.

  - Patrons et assemblages.

  - Opérateurs et transformations.

  - Contraintes dures et objectifs souples.

  - Recherche et budgets.

  - Réalisation et chantier.

  - Provenance et génération différée.



- **[F14 — Échelles et niveaux de résolution](families/F14-resolution.md)**

  - Partitions et niveaux.

  - Agrégation et projections.

  - Raffinement et matérialisation.

  - Conservation, identité et engagements.

  - Politiques de détail.

  - Erreurs et pertes de représentation.



### Intégration et outillage

- **[F15 — Persistance et évolution des formats](families/F15-persistance.md)**

  - Profils de conservation choisis par le jeu ; états temporaires et données reconstruisibles.

  - Exports de données et schémas.

  - Snapshots et journal.

  - Cohérence et reprise.

  - Migrations et compatibilité.

  - Historique et provenance.

  - Adaptateurs de stockage.



- **[F16 — Présentation et adaptateurs](families/F16-presentation.md)**

  - Définitions et catalogues graphiques.

  - Instances, poses et liaisons métier facultatives.

  - Vues, projections spatiales et lectures du monde.

  - Console et inspection.

  - Rendu logiciel et animation.

  - Interactions et commandes.

  - Adaptateurs natifs et clients web.

  - Accessibilité et dégradation visuelle.



- **[F17 — Validation et observabilité](families/F17-validation.md)**

  - Contrats et invariants.

  - Cas analytiques et scènes.

  - Rejeu et comparaison.

  - Conformité multilangage.

  - Mesures CPU, mémoire et coût.

  - Diagnostics et traces causales.

  - Qualité et statut des preuves.



## Plus petite unité : trois granularités différentes

| Granularité | Ce qu’elle fixe | Exemple |
| --- | --- | --- |
| Sémantique | Ce qui peut être distingué/modifié dans le modèle | Un lien A vers B ; une portion de stock ; une échéance |
| Spatiale ou temporelle | Comment l’état est adressé et calculé | Grille configurable ; dates entières ; sous-pas d’intégration |
| Informatique | Comment l’état est stocké ou traité en lots | Tableau, graphe parcimonieux, chunk, événement agrégé |

Ces granularités ne doivent pas être confondues. Un bloc de 6 × 3 × 2 m peut rester une seule pièce et une seule instance graphique, avec une emprise de 72 cellules calculée sans les matérialiser. Un tuyau de faible diamètre peut traverser une cellule de 0,5 m sans voxelisation centimétrique. Un événement social peut avoir une date précise sans recalculer la société à chaque tic. Un million de personnes d’une cohorte ne nécessite pas automatiquement un million d’objets en mémoire.

## Frontières qui évitent les doublons

| Sujet rencontré dans plusieurs familles | Répartition retenue |
| --- | --- |
| Graphe | Structure de données possible partout ; un graphe spatial, un réseau de flux et un lien social gardent leurs lois et schémas propres |
| Corps | F03 décrit sa matière ; F04 sa pose dynamique ; F07 ses fonctions vivantes éventuelles ; F09 ses décisions éventuelles |
| Porte | F02 possède la connectivité ; F03 la construction ; F04 les contraintes ; F11 les droits si le profil les active |
| Forme et placement | F16 porte l’apparence ; F02 interroge des volumes d’occupation explicitement fournis ; le profil choisit quels recouvrements bloquent ; les droits et ressources restent chez leurs propriétaires |
| Mouvement et interaction | F04 vérifie le trajet prescrit ; F03/F06 configurent les effets provoqués ou acceptés ; C02d prépare déplacement coordonné, remplacement ou pénétration sans imposer de loi matérielle |
| Déplacement daté | F04 calcule une trajectoire selon une règle et F01 fournit les dates ; F02 contrôle l’espace si activé ; F06 suit l’activité et F09 choisit éventuellement la destination ; une seule autorité publie la pose |
| Transformation et identité | Le remplacement C02d exige des substituts et une provenance ; F03, F06 et les autres propriétaires doivent fournir séparément matière, contenance, dommage ou ressources concernés |
| Travail | F09 choisit une intention ; F06 exécute le procédé ; le propriétaire de stock réserve et consomme |
| Relation et connaissance | F10 détient le lien du modèle ; F08 détient ce qu’un acteur en sait ou en croit |
| Population | F07 propose les transitions biologiques ; F11 gère la composition démographique du profil social ; une seule autorité engage les effectifs |
| Contrat | F10 peut représenter un engagement relationnel ; F11 une obligation normative ; F12 une créance économique ; les références les relient sans les confondre |
| Technique | F08 détient le savoir ; F06 la recette ; F11 un droit d’usage éventuel ; F03/F05 les moyens matériels |
| Histoire | Les familles produisent des événements ; F15 conserve ; F08 représente leur connaissance ; la narration les présente côté application |
| Réserve | Le profil nomme son propriétaire F03, F05 ou hôte ; les autres familles utilisent des ports, jamais un second compteur indépendant |

## Périmètres volontairement laissés aux applications

Les univers, styles graphiques, noms, catalogues d’objets, arbres technologiques d’époque, scénarios, équilibrage, conditions de victoire et dialogues appartiennent aux jeux. Ils configurent les briques. La narration, les règles de combat particulières et les interfaces d’édition peuvent employer plusieurs familles sans devenir des dépendances du noyau.

Une simulation de météorologie avancée, de chimie détaillée, de médecine ou de navigation spécialisée peut fournir une nouvelle capacité dans une famille existante ou justifier une extension distincte. La présente taxonomie ne promet pas leur implémentation. L’examen d’une nouvelle famille exige une responsabilité autonome, au moins deux contextes utiles et des interfaces dont les limites sont testables.

L’exécution distribuée, le multijoueur et le rendu GPU restent des extensions possibles. Le premier chemin utile est local, CPU, importable et inspectable sans navigateur.

## Information reçue et influence explicite — C03b

[C03b](C03B_AVIS_DIFFERES.md) implémente une tranche de F08.1–2 : assertions attribuées, avis adressés, réception datée et reprise. Son adaptateur relationnel implémente une tranche de F10.2. La file F01 et le propriétaire C01 sont réutilisés ; un avis n’est pas une commande dont la révision serait anticipée. La réception construit cette commande à l’arrivée, puis publie les états concernés ensemble. F08 reste utilisable sans F10, espace, mécanique, agent ou interface. Perception, croyance, réputation, oubli et institutions restent des capacités distinctes.
