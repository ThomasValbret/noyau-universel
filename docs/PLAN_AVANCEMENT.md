# Plan d’avancement et critères de passage

**Version documentaire 0.23 — 27 décembre 2026.** Ce plan organise des livraisons vérifiables. Il ne contient pas de calendrier imposé ni d’estimations de performance présentées comme mesurées. La [revue indépendante de C01c](https://github.com/ThomasValbret/noyau-universel/blob/52cee380d58269473045c601b6d29dbdc03fc411/analyses/c01/README.md) motive le lot correctif C01d, l’optimisation C01e et la réduction des premières tranches de C02/C03.

## Point après C05s et la PR 44

Au 31 décembre 2026, lire le [tableau de passage](FRONTS_ET_CONVERGENCES.md#passages) et le [reçu C05s](../receipts/c05s-2026-12-31.json) pour situer les premières tranches F07.1 et F09.1 par rapport aux activités déjà livrées. Le tableau du 27 décembre ci-dessous conserve son état historique.

## État présent

| Livrable | État |
| --- | --- |
| README, arbre de 18 familles, contrats et guides | Rédigés dans ce lot documentaire |
| Plans de chaque famille, couplages et critères | Décrits ; à éprouver par les premières implémentations |
| Fondations Python C01a | Prototype `0.1.0a1` : valeurs, dates, file et reprise ; voir [périmètre exact](C01A_FONDATIONS.md) |
| Commandes et propriétaire C01b | Prototype `0.1.0a2` : protocole, refus, résultats acceptés et reprise chez un propriétaire ; voir [périmètre exact](C01B_COMMANDES.md) |
| Composition file/propriétaire C01c | Prototype `0.1.0a3` : traitement, résultat conservé, acquittement et reprise commune ; voir [périmètre exact](C01C_LIVRAISON_ET_REPRISE.md) |
| Correction et inspection C01d | Prototype `0.1.0a4` vérifié : valeurs canoniques, bornes de révision à l’import et lecture de progression ; [contrat et preuves](C01D_CORRECTIONS_ET_INSPECTION.md) |
| Exécution et budgets C01e | Prototype `0.1.0a5` vérifié : copies privées par partage immuable, index de reçus, budgets composés exacts et comparaison à C01d ; [preuves et compromis mémoire](C01E_EXECUTION_ET_BUDGETS.md) |
| Socle C01 | Périmètre minimal de référence couvert par C01a–e ; API expérimentale, sans coordination de plusieurs propriétaires métier |
| Adresses et interfaces C02a | Prototype `0.1.0a7` : lieux/cellules, repères orthogonaux exacts, grille facultative et vues d’interface ; [contrat et exemples](C02A_ADRESSES_ET_INTERFACES.md) |
| Nomenclature statique C02b | Prototype `0.1.0a8` : instances, composition exclusive, vues multiples et bilan exact/incomplet ; [contrat et exemple](C02B_NOMENCLATURE_STATIQUE.md) |
| Liens contextualisés C03a | Prototype `0.1.0a6` : multigraphe immuable, dimensions rationnelles et quatre états ; [contrat et exemple autonome](C03A_LIENS_CONTEXTUALISES.md) |
| Profil graphique C10a | Prototype `0.1.0a9` : catalogue, instances, mesures, projection CPU conservée et atelier natif ; [convention et usage](C10A_BRIQUES_GRAPHIQUES.md) |
| Occupation et placement C02c | Prototype `0.1.0a10` : formes entières, index partagé, recouvrements bornés, domaine connu et contrôle de l’atelier ; [contrat et usage](C02C_OCCUPATION_SPATIALE.md) |
| Interactions et mouvement C02d | Prototype `0.1.0a11` : trajet linéaire, capacités par objet, règle commune et effets préparés ensemble ; [contrat et usage](C02D_INTERACTIONS_ET_MOUVEMENT.md) |
| Mécanique élémentaire C04a | Prototype `0.1.0a12` : masse, vitesse, forces, impulsions, accélérations uniformes et intégrateur borné ; [contrat et exemples](C04A_MECANIQUE_ELEMENTAIRE.md) |
| Appui et déplacement mécanique C04b | Prototype `0.1.0a13` : appui plan explicite, segments contrôlés, réaction normale, repos/réveil et adaptateur graphique ; [contrat et exemples](C04B_APPUI_ET_DEPLACEMENT.md) |
| Déplacement daté C04c.1 | Segment analytique exact, durée imposée ou vitesse maximale ; [contrat et exemples](C04C1_DEPLACEMENTS_DATES.md) |
| Parcours et attentes C04c.2 | Prototype `0.1.0a17` : destinations et attentes fournies, règle commune ou par étape, consultation directe et export facultatif ; [contrat et exemples](C04C2_PARCOURS_ET_ATTENTES.md) |
| Exécution et interruptions C04c.3 | Prototype `0.1.0a18` : position et progression publiées ensemble, pause/reprise, arrêt, consigne remplacée et préparations locales ; reprise facultative séparée ; [contrat et exemples](C04C3_EXECUTION_ET_INTERRUPTION.md). Admission facultative livrée dans [C04c.4](C04C4_ADMISSION_SPATIALE.md) |
| Avis différé C03b | Prototype `0.1.0a15` : assertions attribuées, transit, réception et effet facultatif publiés ensemble ; [contrat et exemples](C03B_AVIS_DIFFERES.md) |
| Stocks et transferts C05a | Prototype `0.1.0a14` : réserves entières, capacités, transferts ordonnés et conservation par ressource ; [contrat et exemples](C05A_STOCKS_ET_TRANSFERTS.md) |
| Réseaux à capacité C05b | Prototype `0.1.0a20` : graphe autonome, ordre de service, budget partagé et transferts suivant les flux ; [contrat](F05_1_RESEAUX_A_CAPACITE.md) |
| Réservations locales C05c | Prototype `0.1.0a21` : quantité/disponibilité, allocations bornées, tickets locaux et transferts contrôlés ; [contrat](C05C_RESERVATIONS_LOCALES.md) |
| Transformations et effets C05d | Prototype `0.1.0a22` : recettes, bilans sélectionnés, entrées brutes, frontières nommées et publication locale coût/effet ; [contrat](C05D_TRANSFORMATIONS_ET_EFFETS.md) |
| Moteurs de domaine et API stables | Tranches F02/F03/F08/F10, cinématique/actions C02d, mécanique/appui C04a–b, segments/parcours/exécution/admission C04c.1–4 et ressources locales C05a–d ; contacts généraux, processus durables, réseaux complets et API stables restent à développer |
| Tests de conformité exécutables | Preuves historiques conservées ; C05d contrôle les entrées brutes, les bilans sélectionnés, les engagements et la publication commune. Voir le [reçu C05d](../receipts/c05d-2026-12-27.json), les [cas fixes de portage](../tests/fixtures/c05d-vectors.json) et les contrôles du commit de PR ; recette native dans le job CI `graphics-native` |
| Mesures CPU | Banc comparatif C01d/C01e, historique 0/8/32/128 sur hôte Linux x86-64 partagé ; temps, appels et allocations séparés ; aucune qualification ARM64 |
| Conformité multilangage | Non réalisée |
| Mesure sur le Chromebook de Quentin | Non réalisée |
| Migration du Germe ou du Vaisseau | Non réalisée ; versions existantes préservées |
| Visibilité et licence de réutilisation | Dépôt rendu public par Quentin ; licence non encore choisie |

Le dépôt conserve les décisions de conception. Les statuts d’implémentation seront accompagnés d’une version, de scénarios et de preuves lors de chaque livraison ; la présence d’une fiche ne signifie pas que son module existe.

## 1. Une convention utilisable avant de nouvelles extensions abstraites

La correction de Quentin après C02b fixe la priorité : conserver les définitions, préciser leurs rôles et livrer des conventions qui permettent de construire et jouer. C10a passe donc avant une nouvelle extension abstraite ; la numérotation des lots ne fixe pas leur priorité.

La convention donne un catalogue, des poses en mètres, une grille de placement de 0,5 m, une vue CPU et des outils. Un objet plus grand reste une instance ; les outils calculent ses dimensions et son emprise. Les valeurs dérivées sont conservées et invalidées selon les changements utiles. Le choix d’un profil visuel tolérant ne modifie pas les invariants de stocks, de quantités ou de reprise des autres familles.

La demande suivante de Quentin priorise C02d : les interactions doivent pouvoir déplacer, remplacer ou pénétrer un objet, avec activation individuelle et formule commune remplaçable. Ce protocole doit recevoir des lois différentes ; les exemples de rocher, porte, matière ou cellule ne deviennent pas des cas particuliers codés dans le noyau. C03b conserve sa place comme chantier indépendant.

La demande suivante de Quentin fixe désormais l’ordre **C03b, puis C04c — Déplacements prescrits dans le temps**. C04c.1 livre les règles de segment, C04c.2 les parcours avec attentes et C04c.3 leur exécution interruptible, pour un individu ou tout autre mobile ; le contrôle spatial facultatif est livré dans C04c.4. Il relève de la cinématique F04 et du contrat temporel F01 ; sa place après C03b est une priorité de développement, pas une dépendance au moteur d’information. Le périmètre et les étapes encore à développer sont détaillés ci-dessous.

Quentin précise ensuite que beaucoup d’éléments d’un jeu peuvent être simplifiés ou ne pas être sauvegardés. Chaque lot choisit le plus petit modèle utile et distingue données nécessaires, calculs reconstruisibles et conservation facultative. C04c.2 applique ce choix : pas de journal ni d’export global automatique ; une définition temporaire peut être abandonnée. C04c.3 fonctionne avec un état courant en mémoire ; un adaptateur séparé permet de le reprendre, et conserver seulement la position permet d’abandonner l’intention. La reprise reste cohérente avec les conséquences et engagements que l’application décide de conserver.

Le premier objectif est une brique utilisable avec un exemple autonome et des limites claires. On n’attend pas la définition complète de tous les mondes avant de livrer une cellule, un stock ou un lien.

Deux chemins permettront ensuite d’éprouver la généralité : **espace/objet** et **relations sans espace**. Leur démarrage dépendra de la maturité des contrats utiles ; ils ne sont pas imposés au premier incrément. Les cas abstraits vérifient d’abord les responsabilités communes sans importer les conventions d’un jeu. Le temps et les données de base constituent la frontière des futures familles, sans imposer le même ordonnanceur interne.

L’implémentation de référence proposée est Python avec bibliothèque standard. Chaque lot laisse une sortie utilisable : données, contrat, exemple, essais pertinents et documentation d’emploi. Les optimisations et le deuxième langage arrivent sur des capacités délimitées, après mesure.

## 2. Livraisons transversales

Les numéros C désignent des objectifs de convergence. Les numéros Fxx.n des fiches désignent les travaux concrets. Un objectif peut commencer avant que toutes les extensions des familles concernées soient achevées.

| Lot | Résultat concret | Entrées minimales | Critère de passage |
| --- | --- | --- | --- |
| **C00 — Cadrage** | Documents, arbre et règles de contribution | Mandat actuel | Navigation cohérente, toutes les familles ont un plan, limites et états explicites |
| **C01a — Premières fondations** | Identités, origines déclarées, quantités exactes, dates, file d’échéances et reprise de cette file | Tranches de F00.1, F01.1–2, F15.1 et F17.1 | Cas abstraits, lectures sans effet, livraisons bornées, refus sans mutation, annulations et ordre conservés à la reprise |
| **C01b — Commande chez un propriétaire** | Commandes, capacités, refus et reçus acceptés ; publication de l’état et de son reçu ; reprise isolée | C01a : contrats et codec seulement ; tranches F00.2/F15.1/F17.1 | Répétition exacte prioritaire, refus sans mutation, exception isolée, état/révision/reçu cohérents, saturation explicite |
| **C01c — Livraison et reprise commune** | Une file, un propriétaire, un résultat en cours et une politique d’acquittement explicite | C01a + C01b ; tranche partielle F15.2/F17.2 | Reprise après acceptation ou refus, avant acquittement ; invariants croisés ; aucun progrès temporel fictif |
| **C01d — Corrections et inspection** | Admission de valeurs canoniques, bornes de révision des reprises et vue de progression sans exécuter de règle métier | C01a–c ; contre-exemples de la revue | Identité locale/filaire cohérente ; révisions hors bornes refusées ; prochaine entrée et blocage observables ; lecture sans effet |
| **C01 — Socle exécutable réduit** | Identités, quantités, commande validée, horloge et reprise d’un processus simple | F00.1–2, F01.1–2, tranche minimale F15.1/F17.1 | Lancer sans fenêtre ni réseau ; rejouer sans double effet ; refus sans mutation |
| **C01e — Exécution et budgets** | Valeurs réutilisées, copies privées, fragments immuables et budgets exacts | C01d figé comme témoin ; aucun domaine supplémentaire | Résultats/erreurs/sauvegardes comparés ; ancien contenu non reconverti au profil constant ; import exhaustif ; compromis CPU/mémoire mesuré |
| **C02a — Adresses et interfaces** | Adresse dans un espace, changement de repère, deux vues orientées d’une interface unique | Types F00 ; tranches statiques F02.1–2 | Deux vues retrouvent la même frontière ; transformation aller-retour ; espace inconnu distinct de l’extérieur |
| **C02b — Nomenclature statique** | Références de pièces uniques, composition et bilan pur | F03.1 et tranche statique F03.3 ; liaison F02 seulement si placement demandé | Une pièce référencée depuis deux faces n’est pas comptée deux fois ; cycle de composition refusé ; bilan sans stock ni ordonnanceur |
| **C10a — Briques graphiques utilisables** | Catalogue par défaut, grand objet unique, mesures, vue oblique CPU et manipulations | Présentation autonome ; lien métier facultatif | Choisir, placer, sélectionner, déplacer, tourner et retirer ; état inchangé sans recalcul/dessin ; modification locale ciblée ; vraie recette native |
| **C02c — Occupation bornée** | Formes entières, requêtes de recouvrement, règles de coexistence et contrôle de placement | Coordonnées normalisées en mètres dans un repère ; C02a seulement pour les conversions nécessaires ; C10a pour l’adaptateur fourni | Oracle exhaustif ; ouverture préservée ; grands objets sans allocation dense ; inconnu/budget distincts de libre ; refus sans mutation ; aucun droit de construction implicite |
| **C02d — Interactions et mouvement** | Translation continue, capacités par objet, formule commune, déplacement coordonné, remplacement et pénétration | C02c ; tranche cinématique F04 et actions F06 ; présentation facultative | Paroi traversée détectée, pas de faux contact diagonal, capacités acteur/cible, substitutions explicites, refus sans effet partiel, état périmé refusé, budget global |
| **C03a — Lien autonome** | Lien dirigé, type et contexte ; dimension inconnue distincte de zéro | Types F00 et F10.1 | Exemple sans horloge, file, espace, matière ni UI ; A vers B distinct de B vers A ; lecture sans effet |
| **C03b — Avis différé** | Émission, réception et effet relationnel explicitement séparés | C01 file/propriétaire et dates ; C03a seulement pour l’effet relationnel facultatif ; tranches F08.1–2/F10.2/F15 | Réception différée, répétition et reprise en transit ; aucune révélation avant réception |
| **C04a — Mécanique élémentaire** | Masse, vitesse, forces/impulsions nommées, accélération uniforme explicite, segment par pas numérique borné | Données SI dans un repère déclaré ; bibliothèque standard seule | Accélération selon la masse, inertie, gravité explicite, convergence, valeurs non finies refusées ; aucune pose ou énergie inventée |
| **C04b — Appui et déplacement mécanique** | Raccord C04a/C02d ; appui plan explicite et publication commune du mouvement | C04a et C02d ; tranche F04.F | Chute puis appui, réveil, trajectoire entière contrôlée, budget commun et refus sans effet partiel ; livré avec adaptateur graphique facultatif |
| **C04c — Déplacements prescrits dans le temps (C04c.1–4 livrés après C03b)** | Règles de trajet daté, progression analytique et cycle de déplacement | Tranche F04.A et dates/durées F01 ; C02d seulement pour le contrôle spatial activé ; F06/F09 facultatifs | Position et instant cohérents, arrivée sans dépassement, attente/pause/reprise sans saut, même trajet sans rendu ; publication par une seule autorité |
| **C04 — Dynamique locale** | Champ, repère, appui et mouvement borné | F04.1–3 et tranche d’appui F04.4, fournisseurs de forme/masse ; tranches C02 utiles comme scène | Corps soutenu, chute libre, poussée et rotation distingués ; domaine et erreur annoncés |
| **C05a — Stocks et transferts locaux** | Réserves typées, capacités et lot de transferts exacts chez un propriétaire | Unités indivisibles nommées ; bibliothèque standard seule | Conservation par ressource, refus tardif sans effets, bornes exactes, instantanés périmés et partage des contenants inchangés |
| **C05b — Réseaux à capacité bornée** | Ports, liaisons, demandes ordonnées et transport local | Autonome ; C05a seulement pour le pont de stocks | Bilans, optimum lexicographique sur petits cas, provenance par chemin, budget sans résultat partiel et limites de destination explicites |
| **C05c — Réservations locales** | Quantité retenue, disponibilité, utilisation exacte et libération | C05a uniquement ; réseau et temps facultatifs | Rivalité, refus sans préfixe, ancien ticket inactif, annulation sans remboursement et lecture passive ; recette hôte coût/effet |
| **C05d — Transformations et effets coordonnés** | Recettes instantanées, bilans choisis, frontières explicites et coût/effet dans un instantané | Stocks C05a ; raccord C05c et effet F00 facultatifs, sans temps ni réseau requis | Entrées brutes agrégées, capacité finale, tickets préservés, préconditions courantes et refus sans effet partiel |
| **C05e — Activités et progression (proposé)** | Exécution prolongée, étapes utiles, pauses et interruptions | Transformations C05d ; dates F01 selon le profil, réseaux et agents facultatifs | Progrès explicite, moments de prélèvement/production déclarés, interruption et reprise cohérentes sans tic global obligatoire |
| **C05 — Travail et ressources** | Stocks, réseaux, réservations et transformations locales C05a–d ; travail interrompable à construire en C05e | F03, F05.1–3, F06.1–4 et protocoles choisis selon le profil | Engagement unique, bilans explicitement activés, interruption et reprise sans création implicite de matière |
| **C06 — Compositions sociales et vivantes** | Agent simple, groupe/institution, besoin et échange abstrait | Sous-ensembles F07–F12, C03 ; C05 seulement si logistique matérielle active | Société sans carte ; droits distincts des opinions ; effectifs et comptes uniques |
| **C07 — Génération réalisable** | Patron matériel et patron social validés puis réalisés | F13.1–3, capacités cibles disponibles | Candidat distinct de réalisation ; coût borné ; impossible distinct d’inexploré |
| **C08 — Résolutions contrôlées** | Agrégation/raffinement dans un domaine borné | F14, F15 ; au moins deux modèles établis du domaine | Bilans, identités protégées, engagements et erreurs vérifiés ; caméra neutre |
| **C09 — Intégration et portage progressifs** | Un contrat repris dans un jeu client, puis un calcul porté si justifié | Contrat concerné validé, F15/F17 ; mesure avant optimisation | Comparaison, migration, retour documenté ; conformité du second langage |

### C04c — Segments, parcours et exécution livrés après C03b

**C04c.1–4 sont livrés dans le périmètre du profil bloquant facultatif.** Après C03b, le segment daté est composé en parcours fourni avec attentes, puis exécuté par un contrôleur facultatif. Ces tranches ne requièrent ni forces C04a, ni appuis C04b, ni agent F09, ni moteur graphique. Le calcul pur reste utilisable seul. Le raccord facultatif au contrôle C02d est livré dans C04c.4 ; le contrôleur autonome ne vérifie toujours pas les obstacles.

La première convention représente un segment entier dans un repère identifié, avec départ daté et destination. Deux règles fixent le calcul : une durée imposée, ou une vitesse euclidienne maximale. Le second profil arrondit l’arrivée au premier tic permettant de respecter cette limite ; il demande une conversion temporelle explicite en secondes. Les coordonnées 2D/3D rationnelles conservent les mêmes repère et unité. Une durée positive sur un segment nul représente une attente ; un segment non nul ne peut avoir une durée nulle. Aucune vitesse n’est déduite d’un nom comme « humain », et le pas de placement de 0,5 m reste indépendant des positions intermédiaires.

| Étape | Capacité utile | Preuves attendues |
| --- | --- | --- |
| **C04c.1 — Segment daté, livré** | Durée imposée ou vitesse maximale ; calcul exact depuis une origine datée ; attente sur segment nul ; [guide](C04C1_DEPLACEMENTS_DATES.md) | Fin sans dépassement ; arrivée arrondie sans vitesse excessive ; unités et horloges incompatibles refusées ; même position à une même date dans le domaine numérique déclaré |
| **C04c.2 — Parcours et attente, livré** | Suite bornée de destinations et attentes ; règle commune ou par étape ; [guide](C04C2_PARCOURS_ET_ATTENTES.md) | Coin conservé, attente immobile, étapes nulles franchies aux bornes ; budget refusé sans préfixe ; export facultatif des seules entrées ; aucune recherche de chemin implicite |
| **C04c.3 — Exécution et interruptions, livré** | État courant minimal, démarrage, pause, reprise, arrêt et changement de consigne ; préparation locale et export de reprise séparé ; [guide](C04C3_EXECUTION_ET_INTERRUPTION.md) | Pause sans consommation du parcours, y compris d’une attente ; reprise sans reconstruction ; position et progression engagées ensemble ; refus périmé/étranger sans effet ; réengagement du même plan sans effet tant que son résultat est courant |
| **C04c.4 — Contrôle du trajet choisi, livré** | [Adaptateur facultatif](C04C4_ADMISSION_SPATIALE.md) vers le noyau continu C02d pour chaque portion parcourue ; dépendances et invalidations explicites | Obstacle intermédiaire détecté ; domaine inconnu et budget signalés ; temps réellement atteint associé à la pose ; aucun préfixe publié si le profil refuse tout le pas |

C04c.2 prépare les segments et leurs dates de fin une fois, puis trouve directement l’étape à consulter. Les bornes, échantillons et segments dérivés ne sont pas sauvegardés. L’export complet reste une opération explicite ; dépasser son budget JSON ne rend pas inutilisable un parcours accepté en mémoire. Un fichier importé utilise le budget d’étapes choisi par l’hôte.

Une définition de trajet peut fournir sa position par une formule entre deux changements pertinents. Lire cette formule ne fait pas avancer l’état autoritaire. C04c.3 traite maintenant les changements de consigne, les interruptions et l’arrivée. Son état distingue date courante, temps de parcours consommé et date réelle de fin ; une grande avance n’efface pas la date d’arrivée. La lecture reste passive et le parcours est libéré à l’arrêt ou à l’arrivée. Les événements intermédiaires d’autres ports, les ressources et l’admission spatiale demandent encore leurs raccords explicites.

Une commande datée prépare l’avance et sa transition avant de publier un seul état. Un refus ne publie aucune partie ; un plan appartient à une instance et à son état source. La révision attendue est facultative, et les appels sont sérialisés par l’hôte. Aucun journal, propriétaire complet C01 ou déduplication réseau n’est imposé. L’export facultatif restaure seulement cette exécution ; une autre politique peut garder position et date et créer un contrôleur sans consigne. Il ne faut pas placer deux propriétaires concurrents de la même position dans le jeu.

F04 fournit le calcul du mouvement ; F01 porte les dates et durées ; F02 fournit repères, occupation ou connectivité lorsque le profil les utilise. F06 peut suivre « aller à cette destination » comme activité et F09 peut la demander ; ni l’un ni l’autre ne tient une seconde position. Un joueur ou un script utilise le même contrat. Le choix de l’itinéraire, les permissions de passage, les réservations entre mobiles, l’évitement de foule et les effets de fatigue viennent ensuite par ports explicites, sans bloquer le premier segment daté.

Chaque étape reste une capacité bornée à valider avant la suivante. Les API C04c.1–3 sont décrites dans leurs guides ; l’interface d’admission est décrite dans [C04c.4](C04C4_ADMISSION_SPATIALE.md). Une position publiée sans fournisseur spatial ne constitue pas une preuve de passage libre. Les performances Chromebook, l’intégration graphique de ce contrôleur et la conformité d’un second langage restent à établir.

### Branches par microprojet

Une branche et une PR portent une capacité vérifiable, ses tests, son contrat et son reçu. Chaque lot part d’un `main` identifié ; les fusions autorisées se font après relecture et CI Python 3.12/3.13 réussie. Des commits successifs dans Git n’imposent pas de dépendance entre modules.

| Microprojet | Branche | État de cette livraison |
| --- | --- | --- |
| C04c.3 — Exécution et interruptions | `codex/c04c3-execution-et-interruptions` | État autoritaire unique, commandes préparées, interruptions et export de reprise facultatif |
| C04c.2 — Parcours et attentes | `codex/c04c2-parcours-et-attentes` | Étapes fournies, règle commune, index temporel reconstruit et export facultatif |
| C04c.1 — Déplacements datés | `codex/c04c1-deplacements-dates` | Durée ou vitesse maximale, segment analytique et position consultable sans effet |
| C03b — Avis différés | `codex/c03b-avis-differes` | Assertion/avis, réception bornée, reprise et effet relationnel facultatif ; commande construite à l’arrivée |
| C03a — Liens contextualisés | `codex/c03a-liens-contextualises` | Code, contrat et 27 tests livrés ; types F00 seulement |
| C02a — Adresses et interfaces | `codex/c02a-adresses-interfaces` | Code, contrat et 32 tests livrés ; types F00 seulement |
| C02b — Nomenclature statique | `codex/c02b-nomenclature-statique` | Code, contrat et 30 tests livrés ; types F00 seulement |
| C10a — Convention graphique | `codex/c10a-convention-graphique` | Profil pratique, modèle de présentation, cache de vue et atelier CPU natif |
| C02c — Occupation spatiale | `codex/c02c-occupation-spatiale` | Index autonome et adaptateur de placement contrôlé ; préservation des grands objets et des vides |
| C02d — Interactions par objet | `codex/c02d-interactions-objets` | Trajet linéaire, profils, règles remplaçables et publication multiobjet préparée |
| C04a — Mécanique élémentaire | `codex/c04a-mecanique-elementaire` | Calcul autonome en SI, références analytiques, vecteurs et domaine numérique explicite |
| C04b — Appui et déplacement | `codex/c04b-appui-et-deplacement` | Appui plan, deux segments contrôlés, réaction et publication commune avec la présentation facultative |
| C05a — Stocks et transferts locaux | `codex/c05a-stocks-et-transferts` | Unités exactes, capacités, conservation et préparation de transferts ordonnés |
| C05b — Réseaux à capacité bornée | `codex/c05b-reseaux-bornes` | Graphe autonome, provenance des transferts et budgets partagés |
| C05c — Réservations locales | `codex/c05c-reservations-locales` | Disponibilité, tickets par occurrence, utilisation et libération sans remboursement |
| C05d — Transformations et effets coordonnés | `codex/c05d-transformations-et-effets` | Recettes réutilisables, bilans, respect des réservations et publication composée locale ; API expérimentale |

**C02 et C03 restent techniquement parallélisables ; C03b puis C04c.1–4 ont suivi l’ordre demandé.** Leurs sous-tranches sont des livraisons distinctes : le lien statique de C03a n’attend pas C03b ; l’adresse de C02a n’attend pas la construction. Le profil graphique C10a devient une capacité disponible par défaut pour les usages spatiaux. Les autres familles restent utilisables sans interface ; le graphique ne doit pas attendre une horloge ou un moteur relationnel. C09 est un chantier progressif : migrer un service de géométrie n’attend pas une économie ou une écologie complète. C08 n’est pas requis pour faire fonctionner un petit monde à résolution fixe.

### Portée exacte des tranches de C01

C01a est la première tranche de C01, pas son achèvement. Il ne livre ni commande métier transactionnelle, ni moteur de processus, ni coordinateur multi-propriétaires. Confirmer une livraison dans la file n’atteste pas l’exécution de son effet ailleurs. Les jeux clients ne sont pas modifiés.

C01b ajoute un protocole chez un seul propriétaire abstrait : révision attendue, proposition, refus sans mutation, mémorisation du résultat accepté, répétition exacte et conflit d’identifiant, puis reprise de cet ensemble. Le propriétaire de référence est facultatif et sa logique de transition vient du domaine. Les refus ne sont pas mémorisés dans ce premier profil ; les reçus acceptés restent conservés sous plafond.

**C01c fournit la convergence minimale.** Une composition facultative possède les états privés d’une file et d’un propriétaire. Elle fige chaque commande dès la planification, traite une seule échéance puis conserve le résultat avant son acquittement. Le refus métier est un résultat terminal de cette livraison ; une erreur de contrat ou de transition ne l’est pas. Un point de reprise commun peut conserver l’effet accepté et la livraison non encore acquittée. Ses contrôles croisent les identités, résultats, statuts et révisions.

La lecture distingue la frontière acquittée de la livraison en cours. L’acquittement s’arrête à la date de l’échéance ; une avance sans événement exige l’absence d’échéance antérieure ou égale à la cible. Les plafonds du document composé et de son état après acquittement sont vérifiés avant publication de l’effet. Une réserve couvre aussi la croissance des statuts et compteurs de la file : une saturation ne doit pas rendre impossible l’annulation par le seul allongement de son encodage. Voir [le contrat C01c](C01C_LIVRAISON_ET_REPRISE.md).

Ce périmètre couvre le socle de référence C01, sans stabiliser son API ni achever les familles. La coordination transactionnelle de plusieurs propriétaires métier, le compactage de l’historique et la persistance résistante aux interruptions du stockage sont des travaux distincts, à engager selon un besoin concret. Ils ne sont pas des garanties de C01c.

**C01d traite les défauts révélés par la revue.** Les contrôles d’identité doivent empêcher qu’une valeur Python admise perde sa signification après export/import. Les révisions importées doivent rester dans les bornes nécessaires d’un historique complet. Une vue de progression doit montrer la prochaine échéance et les obstacles déjà connus sans exécuter la transition. Ces corrections ne constituent ni un solveur de domaine ni une optimisation du chemin d’écriture complet.

### Passage de la référence à un usage fréquent

La [mesure indépendante de C01c](https://github.com/ThomasValbret/noyau-universel/blob/52cee380d58269473045c601b6d29dbdc03fc411/analyses/c01/COUT.md) trouve des reconstructions et encodages répétés du passé, y compris avec une seule échéance active. Ce coût doit être traité avant de présenter la composition comme utilisable dans une boucle fréquente. Une fonction pure de C02a ou C03a peut être développée indépendamment ; elle n’est pas tenue de passer par cette composition.

[C01e](C01E_EXECUTION_ET_BUDGETS.md) réalise la première séparation de l’exécution et de la sauvegarde. Les critères suivants restent ceux de ses évolutions :

1. Conserver un témoin au comportement identifié et comparer résultats, erreurs et instantanés canoniques après chaque opération, y compris les reprises avant acquittement.
2. Séparer représentation d’exécution et format de sauvegarde. Réutiliser les valeurs immuables et valider les liens modifiés ; garder la validation intégrale à l’import et dans les comparaisons. Une commande supplémentaire ne devrait plus reconvertir chaque reçu ancien.
3. Vérifier tout calcul incrémental de budget contre le codec réel : octets UTF-8, nœuds, profondeur, taille des conteneurs, chiffres des compteurs, changement de statut et résultat en attente. L’admission doit encore garantir l’acquittement sous les mêmes plafonds.
4. Mesurer séparément historique terminé, échéances actives, annulations et taille des contenus avant de choisir un index temporel. Un index de tri seul ne résout pas la reconstruction du passé.

Les trois premiers critères sont exercés par C01e : références figées, comparaisons de parcours et bornes de budgets. Le quatrième reste à élargir : le banc publié fait varier l’historique terminé avec une seule commande active et des contenus simples. Les reconversions historiques sont supprimées sur le chemin courant, mais les copies et agrégations de références restent proportionnelles à l’historique ; les caches augmentent la mémoire retenue. Les seuils de latence acceptables seront fixés par le profil client et mesurés sur la cible. Le compactage reste une évolution distincte : il devra définir le sort d’un ancien identifiant et de son reçu ; effacer le passé pour accélérer une mesure ne vaut pas conservation du contrat de rejeu.

### Limites des premières preuves spatiales et relationnelles

C02b calcule la composition d’objets déclarés. Il ne fabrique rien et ne prélève aucun stock. C05a fournit le magasin local qui réunit sous une même autorité les emplacements dont le transfert doit être indivisible. Construire, réserver ou transférer entre plusieurs propriétaires exige ensuite une preuve propre d’engagement et de reprise ; deux appels successifs à un propriétaire ne forment pas une transaction commune.

C02d vérifie les rencontres d'une translation et ses effets géométriques explicitement déclarés. L'effort est un score, pas un stock consommé. La pénétration garde les deux identités ; un remplacement exige des substituts, avec provenance, mais ne migre pas les états des autres propriétaires. Rotation continue, dégâts, contenance, cascades, forces, stocks et reprise durable nécessitent leurs preuves propres. L'extension d'un phénomène reprend le protocole de préparation et publication sans imposer une loi universelle.

C03a ne fait circuler aucune information. [C03b](C03B_AVIS_DIFFERES.md) livre l’avis différé avec dates du fait rapporté, de l’émission et de la réception, reprise en transit et publication commune avec l’effet facultatif. Réputation, institutions, mémoire détaillée et décisions d’agents restent des extensions conditionnelles. La présence d’un lien ne prouve ni que ses participants le connaissent, ni qu’ils ont un droit d’action.

Les adaptations au Vaisseau et au village médiéval de gestion sont des épreuves ultérieures. Une responsabilité ne devient pas prioritaire simplement parce qu’elle facilite une démonstration de l’un de ces jeux.

## 3. Plan de chaque famille

Chaque lien conduit au tableau de lots, avec livrable, dépendances et critères. Les priorités suivantes portent sur la première tranche utile, pas sur l’achèvement de toute la famille.

| Famille | Première tranche utile | Extension suivante | Point de convergence |
| --- | --- | --- | --- |
| [F00](families/F00-contrats.md) | Identités, quantités, erreurs, capacités | Formats, flux de simulation et second langage | Tous les ports ; dépendance de contrat limitée |
| [F01](families/F01-temps.md) | Dates, événements et annulation | Horizons, horloges multiples, budget | Tous les mécanismes temporalisés |
| [F02](families/F02-espaces.md) | Position, cellule, interface | Index, occupation, parcours et repères | Matière, dynamique, réseaux et rendu |
| [F03](families/F03-matiere.md) | Définition, quantité, nomenclature statique | Stock local, engagement puis cycle de vie | Réseaux, travail, économie |
| [F04](families/F04-dynamique.md) | Champs, repères et appuis | Intégration, contacts, extensions spécialisées | Espace, matière et événement temporel |
| [F05](families/F05-reseaux.md) | Ports, connexions, transfert | Lois spécialisées, incidents et allocation | Stocks, travail, exposition |
| [F06](families/F06-processus.md) | Étape, réservations, progression | Processus composés, interruption et récupération | Décisions, matières et engagements |
| [F07](families/F07-vivant.md) | Besoin, réserve et apport confirmé | Expositions, cycle de vie et écologie | Ressources, agents et démographie |
| [F08](families/F08-information.md) | Assertion, provenance et vue filtrée | Message daté, réception, puis croyances et mémoire | Relations, décisions et institutions |
| [F09](families/F09-agents.md) | Politique simple et intention | Plans, coopération et apprentissage optionnel | Information et exécution d’actions |
| [F10](families/F10-relations.md) | Lien dirigé/contextuel sans horloge obligatoire | Interaction, évolution, engagements et structures | Information, agents et collectifs |
| [F11](families/F11-societe.md) | Groupe, rôle, règle et appartenance | Institutions, culture et cohortes | Relations, ressources et décision collective |
| [F12](families/F12-economie.md) | Droit sur ressource et échange | Comptes, obligations, prix et logistique | Matière, institutions et travail |
| [F13](families/F13-generation.md) | Opérateurs et candidats | Patrons, réalisation et détail différé | Plusieurs familles, sans dépendance d’univers |
| [F14](families/F14-resolution.md) | Contrat de représentation | Agrégation puis raffinement limité | Domaines de conservation de chaque moteur |
| [F15](families/F15-persistance.md) | Export/import et reprise cohérente | Journal, migrations et stockage | Toutes les briques avec état qui participent à une reprise |
| [F16](families/F16-presentation.md) | Console et projections de lecture | Rendu logiciel, animation, autres clients | Commandes et instantanés ; aucune autorité métier |
| [F17](families/F17-validation.md) | Invariants et cas de conformité | Rejeu, mesure, comparaison multilangage | Admission de chaque capacité |

Les tableaux détaillés sont la référence des lots F. Si une dépendance n’exige qu’un contrat ou une tranche minimale, il faut la nommer, plutôt qu’attendre toute une famille.

## 4. Correspondance avec l’ancien plan spatial N01–N09

L’élargissement du projet conserve l’objectif des étapes proposées précédemment tout en séparant les responsabilités.

| Étape antérieure | Répartition dans le nouveau plan |
| --- | --- |
| N01 — Cellules, coordonnées, surfaces, repères | F02, types F00, description des surfaces F03 |
| N02 — Horloges, ordonnanceur, événements | F01 et protocoles de commande F00 |
| N03 — Objets, matériaux, volumes, assemblages | F03 ; volumes/occupation F02 |
| N04 — Gravité, forces, appuis, mouvements | F04 ; accès et navigation F02 |
| N05 — Réseaux, fluides, énergie, chaleur | F05 avec stocks F03 et modèles de transformation F06 |
| N06 — Construction procédurale et transformation | F13 pour proposer ; F06 pour réaliser ; F03 pour posséder le résultat |
| N07 — Agents et interactions physiques | F09, F06, F07, F02/F04 selon les capacités activées |
| N08 — Rendu et animation génériques | F16, clients séparés |
| N09 — Migration progressive | F15, F17 et guide d’intégration |

Les relations, institutions, savoirs et échanges obtiennent leurs propres filières. Ils ne deviennent pas des sous-options d’un moteur spatial.

## 5. Recette d’un lot

Un lot est prêt lorsqu’un autre développeur peut comprendre et utiliser sa capacité sans lire toute l’implémentation. Il comporte : contrat et exemple autonome ; unités et limites ; entrées invalides et erreurs ; tests correspondant à un risque réel ; sauvegarde/reprise si état durable ; preuve d’absence d’import de familles inutiles ; version des données et sources reprises.

Pour une fonction pure sans effets, il est inutile de construire une transaction ou une infrastructure de sauvegarde. Pour une transaction de stock, un simple exemple qui ne manque jamais de ressources ne suffit pas. L’effort de validation doit suivre les risques du contrat.

Les performances sont comparées à une base identifiée, sur une machine identifiée. Aucun lot n’est déclaré « Chromebook validé » depuis un serveur distant. Les résultats incluent la fidélité réellement utilisée, la mémoire et les latences, pas seulement une moyenne favorable.

## 6. Priorités et décisions encore ouvertes

**Choix expérimentaux de C01a :** Python 3.12 minimum, identités à espace de noms, entiers bornés sur 64 bits, quantités rationnelles exactes, horloge logique dont la conversion en secondes est facultative, JSON strict versionné. Ils sont détaillés dans [la fiche C01a](C01A_FONDATIONS.md) ; l’environnement Chromebook reste à vérifier. La licence est à décider avant distribution.

**À traiter après les premières mesures :** taille des chunks, pertinence du placement par défaut de 0,5 m selon le profil, budgets et cadences, représentation dense ou parcimonieuse par domaine, besoin réel de Nim, NumPy ou d’un solveur spécialisé. Tk est le premier adaptateur natif facultatif ; son remplacement reste possible.

**À différer tant qu’aucun besoin concret ne le demande :** serveur distribué, ABI exhaustive, moteur graphique GPU, éditeur universel, portage de toutes les familles, modélisation détaillée de tous les domaines scientifiques.

C01e est vérifié dans son périmètre et traite les reconversions historiques. La prochaine mesure du socle doit couvrir la mémoire, les échéances actives et les contenus du profil client, puis la cible ARM64 ; elle ne bloque pas une fonction autonome sans ordonnanceur. **C02a, C02b et C03a sont disponibles** : adresses et interfaces, nomenclature statique, puis liens contextualisés sans carte. C10a donne la convention graphique, C02c le placement et C02d les interactions par objet sur trajet linéaire. C04a fournit désormais les forces, impulsions et accélérations explicites. C04b raccorde ces résultats au trajet contrôlé et à un appui plan déclaré, avec publication commune de la pose et de la vitesse. Les suites utiles sont les appuis finis avec sortie de bord, les réponses aux obstacles et les réserves explicites alimentant une action. Chaque suite devra fixer sa propre loi, ses invariants et son coût ; rotation, frottement, corps multiples et stocks conservent leurs preuves propres. Les mesures sur cible restent nécessaires. L’avis différé C03b, les segments C04c.1, les parcours avec attentes C04c.2 et leur exécution interruptible C04c.3 sont livrés ; le contrôle facultatif de trajet C04c.4 est livré. C05c livre les réservations de quantités locales et C05d leurs transformations instantanées avec bilans sélectionnés et effets coordonnés. C05e doit établir les activités, leur progression et leurs interruptions. Contenance, dommages et lois matérielles spécialisées se développent selon leurs contrats propres.

## Ordre retenu et autres capacités délimitées

| Capacité | Résultat attendu | Condition de passage |
| --- | --- | --- |
| **C03b livré — Avis différés** | Fait rapporté, émission, réception différée et effet relationnel facultatif | [Contrat livré](C03B_AVIS_DIFFERES.md) ; indépendant de la mécanique, reprise et absence de révélation anticipée vérifiées |
| **C04c.1 livré — Segment daté** | Durée imposée ou vitesse euclidienne maximale ; position analytique à la date demandée | [Contrat livré](C04C1_DEPLACEMENTS_DATES.md) ; calcul pur, sans propriétaire de pose ni contrôle d’obstacle |
| **C04c.2 livré — Parcours et attentes** | Destinations et attentes fournies, règle commune, lecture directe et export facultatif | [Contrat livré](C04C2_PARCOURS_ET_ATTENTES.md) ; aucun journal, propriétaire de pose ou choix de chemin imposé |
| **C04c.3 livré — Exécution et interruptions** | Démarrage, pause/reprise, arrêt, consigne remplacée et export de reprise facultatif | [Contrat livré](C04C3_EXECUTION_ET_INTERRUPTION.md) ; une position autoritaire, plans locaux périmés refusés, aucun journal imposé |
| **Admission C04c.4 livrée** | Contrôle spatial des portions parcourues, raccordé à l’exécution | Une seule position ; obstacle intermédiaire détecté ; inconnu et budget explicites ; aucun effet partiel si tout le pas est refusé |
| Appuis finis | Dessus d’un volume ou surface bornée, sortie de bord et perte d’appui | Ne pas transformer un plan infini en plateforme finie par son seul affichage ; passage de bord testé et nouvelle chute cohérente |
| Réponse aux obstacles | Arrêt à l’impact, puis éventuel glissement ou rebond selon un modèle nommé | Temps réellement atteint, normale et réponse déclarés ; jamais conserver une vitesse incohérente avec une pose refusée |
| Ressources C05a–d livrées ; activités C05e proposées | Réserves, transferts, réseaux facultatifs, engagements et transformations instantanées disponibles ; progression à développer | Bilans déclarés et publication locale coût/effet ; une activité prolongée doit fixer ses moments de consommation et production |
| Qualification client | Mesures du petit monde réellement utilisé sur ARM64 | Environnement identifié, temps CPU et mémoire distincts de l’affichage ; portage seulement après mesure |

L’ordre C03b puis C04c est conservé ; les autres lignes restent des suites possibles sans passer devant C04c. Ces travaux restent des microprojets séparés. Le plan ne revendique pas un moteur de corps rigides achevé et ne nécessite aucun constituant spécifique au Vaisseau ou au village.

### Point de passage après C04c.4

Le profil bloquant est disponible. **C05b reprend et complète la proposition PR #20 de Claude** : réseaux à capacité bornée, priorité ordonnée et pont conservatif vers C05a. La reprise préserve le commit original et corrige l’attribution des transferts par décomposition des flux, borne le travail, explicite les manques et prévoit des limites de prélèvement fournies par le client.

**C05c — réservations locales est livré** : quantité disponible, ticket d’occurrence, libération et transferts contrôlés sous une autorité unique, sans réseau ni temps obligatoires. **C05d — transformations et effets coordonnés est livré en profil expérimental** : recettes réutilisables, entrées/sorties brutes, produits ou déchets, frontières nommées, bilans explicitement choisis et publication locale des ressources avec un effet sur des données détachées. Le [guide C05d](C05D_TRANSFORMATIONS_ET_EFFETS.md) délimite les garanties, la pureté nécessaire des règles et les préconditions de coût/effet ; aucune transaction entre propriétaires mutables indépendants ni loi physique générale n'est implicite.


### Prochaine tranche proposée : C05e — activités, progression et interruptions

C05e n'est pas encore implémenté. Il devra ajouter un état d'activité explicite
aux transitions instantanées de C05d : progression utile, échéances ou demandes
d'avance, pause, reprise, arrêt et résultat. Le profil annoncera quand les
entrées sont engagées, prélevées ou transformées et quand les sorties deviennent
disponibles. Une interruption libérera seulement le reliquat admissible ; elle
ne recréera pas les quantités déjà transformées.

Le temps d'activité sera distinct de la cadence d'animation et de l'échelle
narrative. Le modèle devra permettre un calcul à l'échéance ou au changement
d'une dépendance, sans parcourir tous les tics intermédiaires lorsqu'ils ne
portent aucun changement. Conservation et reprise resteront des choix explicites
avec leurs invariants. Les équipements F03, outils/créneaux, appuis finis,
réponses mécaniques, partage proportionnel de réseau et lois continues restent
des microprojets distincts ; les clients Vaisseau et village n'imposent pas de
spécialisation préalable du noyau.
