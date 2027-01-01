# Noyau Universel Indépendant

**Une bibliothèque de composants autonomes et composables pour construire des jeux et des simulations cohérents, utilisable sur CPU et indépendante de leur univers, de leur interface et de leur langage d’implémentation.**

Une *brique* peut être une cellule d’espace, un matériau, un événement, une relation, une règle de décision ou un processus de fabrication. Elle expose une fonction, des données et des limites explicites. Le projet cherche des composants simples à configurer et à spécialiser, sans prétendre reproduire intégralement le monde réel.

**État au 31 décembre 2026 après la PR 44.** [C05s](docs/C05S_PROGRESSION_SUPERVISEE.md) permet une progression supervisée bornée et un retour explicite à l’hôte. Les [fronts V, D, M et X](docs/FRONTS_ET_CONVERGENCES.md#passages) distinguent les capacités fusionnées, les essais sur branche et les raccords à éprouver. La consultation située et la migration d’un jeu restent facultatives.

Le [guide C05o](docs/C05O_PRESENTATION_SITUEE.md) définit les informations explicitement communicables à un destinataire : occurrence, champ, alternative, alias de détenteur ou source. La projection est fermée par défaut ; le rendu reçoit seulement les données divulguées, sans diagnostic complet caché derrière l'interface. L'hôte établit connaissances et autorisations ; un nom de rôle ne les fournit pas. Les diagnostics [C05n](docs/C05N_INSPECTION_CAUSALE.md) et les moteurs restent indépendants de ce filtre facultatif. L’API `0.1.0a34` reste expérimentale, sans dépendance d’exécution externe ni GPU. Le [point C05o et ses suites](docs/PLAN_C05O_ET_SUITES.md) complète les points [C05n](docs/PLAN_C05N_ET_SUITES.md), [C05m](docs/PLAN_C05M_ET_SUITES.md), [C05l](docs/PLAN_C05L_ET_SUITES.md), [C05k](docs/PLAN_C05K_ET_SUITES.md) et [C05e–j](docs/PLAN_C05E_ET_SUITES.md). Les performances Chromebook, la durabilité du stockage et le plaisir humain restent à qualifier.

## Finalité

Le même composant doit pouvoir servir à plusieurs applications : un habitat spatial en 2155, un atelier médiéval, une simulation de relations sans carte, une économie abstraite ou une société composée de groupes. Chaque application choisit ses modèles, ses paramètres, ses conventions de jeu et ses composants actifs.

Le noyau est indépendant du Vaisseau et du Germe. Il doit, à terme, **remplacer progressivement leurs composants concernés**, en conservant les propriétés utiles et vérifiées. Ces jeux sont des clients et des terrains d’épreuve. Ils ne définissent pas l’architecture générale. Leurs mécanismes existants pourront être réemployés après examen des frontières, des tests et des droits de réutilisation ; leurs catalogues et règles d’univers restent chez eux.

**La bibliothèque progresse selon ses propres responsabilités.** Le Vaisseau et un futur village médiéval de gestion éprouveront les composants au fur et à mesure de leur maturité. Leurs composants spécialisés ne font pas partie du premier incrément. Les premières vérifications portent sur des cas abstraits, sans carte, population ni technologie d’époque.

Ce dépôt construit les composants. Un éditeur de monde, un jeu complet, une collection de contenus d’époque, une interface unique ou un nouveau bac à sable « génération procédurale et jeu » ne sont pas des prérequis. La génération procédurale est elle-même une famille de composants qui produit des propositions validées par les autres familles.

## Contraintes de départ

- **GPU non requis.** La simulation, les tests et au moins un parcours de consultation doivent fonctionner sans accélération graphique. Le Chromebook, avec Linux ARM64 comme première cible de développement envisagée, guide les budgets ; ses capacités exactes restent à mesurer.
- **Usage hors navigateur.** Une bibliothèque importable et une exécution sans interface sont prioritaires. Terminal, application native et client web sont des adaptateurs possibles.
- **Fonctionnement local et hors ligne.** Aucun service distant, compte, serveur, LLM ou inférence payante n’est nécessaire au noyau.
- **Composition facultative.** Un moteur relationnel fonctionne sans physique ; une physique fonctionne sans institutions ; un modèle de société peut manipuler des cohortes sans instancier chaque habitant.
- **Détail et conservation choisis par le jeu.** Une règle simple, un état temporaire ou une reconstruction peuvent suffire. Les caches et résultats dérivés ne deviennent pas des sauvegardes obligatoires ; les effets et engagements que le jeu conserve gardent une reprise cohérente.
- **Granularités hétérogènes, même visibles.** Un objet entier, un assemblage détaillé et un élément fin peuvent coexister à l’écran. La visibilité n’impose ni subdivision, ni cadence de calcul, ni niveau de sauvegarde commun. Les interfaces préservent les faits et bilans utiles sans uniformiser toutes les représentations.
- **Temps explicite.** Une durée, une date logique, un calendrier, une fréquence de calcul et une fréquence d’affichage sont des notions distinctes.
- **Une autorité par fait.** Les masses, stocks, droits, relations, positions et événements ont des propriétaires identifiés. Les autres composants soumettent des commandes ou lisent des projections.
- **Des influences explicites.** Chaque effet provient d’un état, d’une règle ou d’une entrée déclarée, même lorsqu’il est masqué dans l’interface. Les frontières du modèle et ses invariants déterminent le détail nécessaire.
- **Coût borné et mesurable.** Structures parcimonieuses, échéances, zones actives, calculs par lots et limites déclarées précèdent les optimisations matérielles.
- **Portabilité par contrats.** Les données, unités, erreurs et profils de reproductibilité sont spécifiés indépendamment des classes Python ou Nim.

## Utiliser les briques graphiques

Depuis le dépôt, avec Python 3.12 ou ultérieur et Tk disponible pour la fenêtre :

```bash
python3 -m noyau.graphics_tk
```

L’atelier permet de créer une boîte à ses dimensions, choisir une brique, la placer, la sélectionner, la déplacer, la tourner et la retirer. Il affiche les dimensions, le volume d’encombrement et l’emprise calculée. Un volume de **6 × 3 × 2 m reste une seule instance** : ses 72 cellules d’emprise ne sont pas 72 objets à simuler. Les représentations sont génériques ; leurs propriétés métier et leurs règles appartiennent à l’application. L’atelier vérifie le placement dans sa zone connue : un recouvrement bloquant affiche le motif et laisse l’objet à sa pose précédente. L’option « Recouvrements à la pose » change la règle des créations et rotations ; elle ne confère pas une capacité de pénétration et une zone inconnue reste refusée.

La vue utilise des formes conservées et se met à jour sur modification. Elle ne contient pas une boucle qui redessine en permanence une scène immobile. Caméra, zoom et coupe restent des paramètres de présentation.

L'onglet **Interactions** permet de configurer les capacités de l'objet sélectionné, le mode de déplacement et l'effort. Les translations contrôlées examinent tout le trajet, avec refus sans effet si une cible ou un obstacle secondaire bloque. Le remplacement par des instances explicitement fournies est disponible dans la façade Python. La rotation et le changement d'échelle restent des modifications de pose finale C02c ; aucun trajet de rotation n'est promis.

Un export sans fenêtre est également disponible :

```bash
python3 -m noyau.graphics_tk --svg scene.svg
```

![Vue CPU du catalogue générique : grand bloc unique et formes fines](docs/assets/c10a-apercu.png)

*Aperçu produit par le plan de dessin fourni, également exportable en [SVG](docs/assets/c10a-apercu.svg) ; ce n’est pas une capture de la fenêtre native.*

Le [guide C10a](docs/C10A_BRIQUES_GRAPHIQUES.md) présente la façade Python et la correspondance entre **définition graphique**, **instance affichée**, **adressage spatial** et **objet métier**. La [méthode d’intégration](docs/INTEGRATION_PROGRESSIVE.md) explique comment brancher ensuite les règles du jeu.

## Lire les documents

| Besoin | Document |
| --- | --- |
| Définir les informations qu'un destinataire peut voir sans transmettre le diagnostic interne | [C05o : présentation située](docs/C05O_PRESENTATION_SITUEE.md) |
| Inspecter les attentes et décisions sans réexécuter le moteur ni inventer de causes | [C05n : inspection causale](docs/C05N_INSPECTION_CAUSALE.md) |
| Justifier une admission par des conditions datées sans confondre information et fait matériel | [C05m : conditions datées](docs/C05M_CONDITIONS_DATEES.md) |
| Choisir entre plusieurs ensembles compatibles sans acquisition partielle | [C05l : affectations alternatives](docs/C05L_AFFECTATIONS_ALTERNATIVES.md) |
| Arbitrer des attentes et des priorités, inspecter les blocages et éprouver des choix de scénario | [C05k : affectation et attente](docs/C05K_AFFECTATION_ET_ATTENTE.md) |
| Reprendre ensemble les moyens, activités et ressources, ou abandonner leurs engagements | [C05j : reprise commune facultative](docs/C05J_REPRISE_MOYENS_ACTIVITES.md) |
| Mobiliser un moyen réutilisable sans le consommer ni le prêter deux fois | [C05i : moyens exclusifs](docs/C05I_MOYENS_EXCLUSIFS.md) |
| Prendre une brique graphique, la placer et la manipuler | [C10a : convention et outils graphiques](docs/C10A_BRIQUES_GRAPHIQUES.md) |
| Reprendre ressources et activités, ou ne garder que leurs acquis | [C05g : reprise facultative](docs/C05G_REPRISE_RESSOURCES_ACTIVITES.md) |
| Coordonner plusieurs activités et conserver des granularités différentes | [C05f : coordination locale](docs/C05F_COORDINATION_ACTIVITES.md) |
| Organiser un travail en étapes, l’interrompre et coordonner ses ressources | [C05e : activités dans le temps](docs/C05E_ACTIVITES_DANS_LE_TEMPS.md) |
| Transformer des ressources et publier leur coût avec un effet local | [C05d : transformations et effets](docs/C05D_TRANSFORMATIONS_ET_EFFETS.md) |
| Réserver, transférer et libérer des ressources sans double utilisation | [C05c : réservations locales](docs/C05C_RESERVATIONS_LOCALES.md) |
| Situer des astres et chiffrer un trajet, sans problème à N corps | [F04.H : orbites et trajets](docs/F04H_ORBITES_ET_TRAJETS.md) |
| Répartir une ressource sur des connexions de capacité limitée | [C05b : réseaux et transferts](docs/F05_1_RESEAUX_A_CAPACITE.md) |
| Comprendre toutes les familles et leurs sous-familles | [Arbre des familles](docs/ARBRE_DES_FAMILLES.md) |
| Comprendre ce qu’est une brique et comment elle expose ses services | [Architecture et contrats](docs/ARCHITECTURE_ET_CONTRATS.md) |
| Utiliser les premières fondations et connaître leurs limites exactes | [API C01a](docs/C01A_FONDATIONS.md) |
| Exécuter une commande sans double effet chez un propriétaire d’état | [API C01b](docs/C01B_COMMANDES.md) |
| Relier échéance, résultat et acquittement avec une reprise commune | [API C01c](docs/C01C_LIVRAISON_ET_REPRISE.md) |
| Comprendre les corrections de la critique et inspecter le prochain travail | [C01d : corrections, inspection et suite](docs/C01D_CORRECTIONS_ET_INSPECTION.md) |
| Comprendre le coût d’exécution, les budgets exacts et le compromis mémoire | [C01e : exécution et budgets](docs/C01E_EXECUTION_ET_BUDGETS.md) |
| Adresser un lieu, convertir des coordonnées et orienter une interface | [C02a : adresses et interfaces](docs/C02A_ADRESSES_ET_INTERFACES.md) |
| Décrire des assemblages et calculer un bilan sans double compte | [C02b : nomenclature statique](docs/C02B_NOMENCLATURE_STATIQUE.md) |
| Vérifier une occupation et accepter ou refuser un placement | [C02c : occupation spatiale](docs/C02C_OCCUPATION_SPATIALE.md) |
| Configurer déplacement, remplacement et pénétration par objet | [C02d : interactions et mouvement](docs/C02D_INTERACTIONS_ET_MOUVEMENT.md) |
| Calculer les effets de forces, impulsions et gravité explicite | [C04a : mécanique élémentaire](docs/C04A_MECANIQUE_ELEMENTAIRE.md) |
| Faire tomber, soutenir et déplacer un objet avec publication commune | [C04b : appui et déplacement mécanique](docs/C04B_APPUI_ET_DEPLACEMENT.md) |
| Répartir des réserves sans créer de quantité ou laisser un transfert partiel | [C05a : stocks et transferts locaux](docs/C05A_STOCKS_ET_TRANSFERTS.md) |
| Décrire et consulter des liens sans carte ni horloge | [C03a : liens contextualisés](docs/C03A_LIENS_CONTEXTUALISES.md) |
| Recevoir une information à sa date, reprendre le transit et appliquer un effet explicite | [C03b : avis différés](docs/C03B_AVIS_DIFFERES.md) |
| Donner une durée ou une vitesse maximale à un segment et lire sa position datée | [C04c.1 : déplacements datés](docs/C04C1_DEPLACEMENTS_DATES.md) |
| Fournir un itinéraire avec attentes, règle commune et export facultatif | [C04c.2 : parcours et attentes](docs/C04C2_PARCOURS_ET_ATTENTES.md) |
| Exécuter un parcours, l’interrompre et choisir sa reprise | [C04c.3 : exécution et interruption](docs/C04C3_EXECUTION_ET_INTERRUPTION.md) |
| Vérifier le trajet réellement parcouru, sans couper les coins ni publier un préfixe refusé | [C04c.4 : admission spatiale](docs/C04C4_ADMISSION_SPATIALE.md) |
| Distinguer origines, effets, frontières du modèle et historique | [Causalité et provenance](docs/CAUSALITE_ET_PROVENANCE.md) |
| Relier plusieurs rythmes et avancer sans sauter les conséquences | [Temps et causalité](docs/TEMPS_ET_CAUSALITE.md) |
| Choisir les composants et les conditions de leurs échanges | [Couplages et profils](docs/COUPLAGES_ET_PROFILS.md) |
| Construire dès maintenant un jeu qui recevra les futurs moteurs | [Intégration progressive](docs/INTEGRATION_PROGRESSIVE.md) |
| Préparer Python, Nim, les autres langages et les dépendances | [Portabilité et dépendances](docs/PORTABILITE_ET_DEPENDANCES.md) |
| Savoir quoi développer et dans quel ordre | [Plan d’avancement](docs/PLAN_AVANCEMENT.md), [point C05e–j](docs/PLAN_C05E_ET_SUITES.md), [point C05k](docs/PLAN_C05K_ET_SUITES.md), [point C05l](docs/PLAN_C05L_ET_SUITES.md), [point C05m](docs/PLAN_C05M_ET_SUITES.md), [point C05n](docs/PLAN_C05N_ET_SUITES.md) et [point C05o](docs/PLAN_C05O_ET_SUITES.md) |
| Mesurer la justesse, l’autonomie et le coût sur CPU | [Validation et performance](docs/VALIDATION_ET_PERFORMANCE.md) |
| Reprendre le Vaisseau et le Germe sans imposer leur architecture | [Réemploi et migration](docs/REEMPLOI_ET_MIGRATION.md) |
| Ajouter concrètement une nouvelle brique | [Marche à suivre](docs/CONTRIBUER_UNE_BRIQUE.md) et [fiche type](docs/templates/FICHE_BRIQUE.md) |
| Distinguer décisions, hypothèses et points ouverts | [Décisions](docs/DECISIONS.md) et [sources](docs/SOURCES.md) |

Le [catalogue JSON](catalogue/familles.json) inventorie les mêmes familles pour les outils. Il décrit le plan documentaire ; ce n’est pas encore un manifeste exécutable de plugins. Le [complément C05e](catalogue/c05e.json) précise l’avancement de F01/F05/F06/F15/F17 ; le [complément C05f](catalogue/c05f.json) ajoute la coordination locale et le [complément C05g](catalogue/c05g.json) sa reprise facultative, sans changer la taxonomie. Le [complément C05i](catalogue/c05i.json) décrit les moyens exclusifs et leur raccord optionnel aux activités ; le [complément C05j](catalogue/c05j.json) ajoute leur reprise commune facultative. Le [complément C05k](catalogue/c05k.json) ajoute l'arbitrage explicite et sa file d'attente, sans les rendre obligatoires. Le [complément C05l](catalogue/c05l.json) ajoute les ensembles alternatifs, leur choix borné et leur reprise facultative. Le [complément C05m](catalogue/c05m.json) relie les conditions datées, les informations reçues et l'admission sans confondre leurs autorités. Le [complément C05n](catalogue/c05n.json) décrit l'inspection facultative des demandes et décisions, avec données ou texte sans interface imposée. Le [complément C05o](catalogue/c05o.json) ajoute la divulgation explicite par destinataire avant la présentation.

## Essayer les fondations

Depuis la racine du dépôt, avec **Python 3.12 ou ultérieur**, les tests s’exécutent directement sans installation ni dépendance externe :

```bash
python3 -m unittest discover -s tests -v
```

Les fondations s’importent séparément : `noyau.contracts`, `noyau.values`, `noyau.temporal`, `noyau.codec`, `noyau.commands`, `noyau.delivery`, `noyau.spatial`, `noyau.assemblies`, `noyau.occupancy`, `noyau.motion`, `noyau.interactions`, `noyau.mechanics`, `noyau.mechanics_motion`, `noyau.stocks`, `noyau.relations`, `noyau.information`, `noyau.information_delivery`, `noyau.information_relations` et `noyau.locomotion`. Ils utilisent la bibliothèque standard, sans fenêtre, navigateur, GPU, base de données ou service distant. Les instructions d’installation facultative, les formats et les limites sont décrites dans [C01a](docs/C01A_FONDATIONS.md), [C01b](docs/C01B_COMMANDES.md) et [C01c](docs/C01C_LIVRAISON_ET_REPRISE.md).

C05e ajoute `noyau.activities` pour le temps actif, `noyau.resource_activities` pour le raccord aux ressources et effets, et `noyau.activity_state` pour le checkpoint temporel facultatif. Ces capacités n’importent ni scène, ni agent, ni interface. Le checkpoint temporel seul ne restaure pas l’état composé des stocks, tickets et effets.

C05f ajoute `noyau.activity_group` pour partager ces ressources entre occurrences, ordonner leurs jalons et contrôler chacune à la frontière courante. Les lectures projettent le progrès sans exécuter d’effet ; les changements n’imposent pas de réévaluer les tâches sans échéance. Le [guide](docs/C05F_COORDINATION_ACTIVITES.md) précise l’atomicité, le coût des copies de références et la conservation facultative.

C05g ajoute `noyau.resource_checkpoint` et `noyau.activity_group_state` comme adaptateurs explicitement importés. Ils conservent les faits choisis, vérifient les correspondances et reconstruisent les données dérivées, sans callback au chargement. L’export peut abandonner les intentions dans sa copie sans annuler la partie vivante. Les anciens tickets et plans ne sont pas réutilisés ; le [guide](docs/C05G_REPRISE_RESSOURCES_ACTIVITES.md) précise l’adoption de la nouvelle autorité et les limites du format local fermé.

C05i ajoute `noyau.exclusive`, autonome sans horloge ni stock, et `noyau.exclusive_activities`, composition optionnelle qui publie moyens, ressources et travail ensemble. La pause peut conserver ou libérer les moyens ; la reprise réacquiert alors l’ensemble avant de progresser. Il n’y a ni acquisition partielle ni affectation automatique. Le [guide](docs/C05I_MOYENS_EXCLUSIFS.md) décrit l’état vivant ; sa reprise commune est fournie séparément par C05j.

C05j ajoute `noyau.exclusive_state` pour le registre seul et `noyau.exclusive_activity_state` pour la composition fermée. Le chargement vérifie les détenteurs et les politiques de pause, reconstruit les index et réémet les références sans exécuter de règle. Le choix de ne garder que les acquis libère matière et moyens sans remboursement. Le [guide](docs/C05J_REPRISE_MOYENS_ACTIVITES.md) précise les budgets hôtes et l’adoption unique du résultat.

C05k ajoute `noyau.activity_dispatch` et son checkpoint optionnel `noyau.activity_dispatch_state`. La priorité, les attentes, fenêtres et prérequis sont explicites ; les conflits indiquent le détenteur du moyen. Une demande expirée ou retirée n'annule pas l'activité sous-jacente. Le [guide](docs/C05K_AFFECTATION_ET_ATTENTE.md) distingue l'inspection passive, l'éligibilité partielle, l'arbitrage et l'adoption commune. Le même mécanisme sert aux trois profils de démonstration :

```bash
python -m examples.c05k_scenarios --case all --restart
```

C05l ajoute `noyau.assignments` pour la sélection passive sans horloge, `noyau.assignment_dispatch` pour son adoption avec le groupe existant et `noyau.assignment_state` pour sa reprise facultative. Le [guide](docs/C05L_AFFECTATIONS_ALTERNATIVES.md) contient deux exemples autonomes et distingue liste épuisée, recherche incomplète et démarrage réellement accepté. Les ensembles sont déclarés compatibles par l'hôte ; le premier admissible local n'est pas un optimum global.

C05m ajoute `noyau.conditions` pour les jugements courants datés et `noyau.condition_dispatch` pour leur adoption avec la file. Le raccord `noyau.condition_notices` consulte uniquement les avis effectivement reçus. `noyau.condition_state` et `noyau.condition_dispatch_state` restent des adaptateurs de reprise facultatifs. Le [guide](docs/C05M_CONDITIONS_DATEES.md) distingue observation, disponibilité, validité et enregistrement ; une lecture ou un chargement ne déclenche aucun nouveau travail.

C05n ajoute `noyau.admission_inspection` pour les lectures indépendantes et les passes déjà calculées, puis `noyau.admission_presentation` pour leur export ou leur affichage texte. Le [guide](docs/C05N_INSPECTION_CAUSALE.md) fournit deux exemples autonomes. Les limites de recherche, les alternatives non examinées et la fraîcheur des vues restent explicites ; aucun rapport n'est transformé en commande et aucun effet n'est relancé pour expliquer une décision.

C05o ajoute `noyau.admission_visibility` pour la projection par destinataire et `noyau.situated_presentation` pour les données publiques ou le texte. Le [guide](docs/C05O_PRESENTATION_SITUEE.md) fournit deux exemples autonomes. Statut, cause, détenteur, âge et source sont des divulgations distinctes ; les listes restent partielles. Les permissions ne sont pas une authentification, une nouvelle connaissance ou une autorisation d'agir. Les conséquences expressément divulguées peuvent permettre des déductions ; les autres canaux et le temps CPU restent hors garantie.

La file temporelle prépare et confirme des **livraisons d’échéances**. Elle n’exécute aucun callback et ne garantit pas encore l’engagement atomique d’effets chez plusieurs propriétaires. Cette frontière évite de confondre une date distribuée avec une action réellement accomplie.

Le propriétaire de référence facultatif de C01b publie ensemble son état, sa révision et le reçu d’une commande acceptée. Une répétition exacte retrouve le résultat initial. Ses transitions et invariants sont fournis par le domaine : le noyau n’invente aucune règle métier et n’impose aucune horloge à cette capacité.

C01c ajoute une composition qui possède ses copies de la file et du propriétaire. Elle conserve au plus une livraison traitée en attente d’acquittement, avec son acceptation ou son refus. Une reprise retrouve ce résultat sans réexécuter la transition. La date de la livraison en cours et la frontière déjà acquittée restent distinctes dans les lectures ; une avance sans échéance est explicite. Ce protocole ne constitue ni une transaction entre plusieurs propriétaires métier ni un stockage résistant à un arrêt brutal.

C01d fournit `query_progress(target=None)` pour lire la prochaine identité, sa date, sa phase, son rang et un éventuel blocage de protocole, sans exécuter de règle métier. Les types de valeurs canoniques sont exigés aux frontières : une sous-classe Python ne crée pas implicitement une nouvelle identité portable. Le [compte rendu de la critique](docs/C01D_CORRECTIONS_ET_INSPECTION.md) précise les corrections, les limites conservées et le banc de coût reproductible.

C01e conserve en mémoire les commandes et reçus validés, avec des fragments immuables pour contrôler les budgets sans reconvertir le passé. Les exports publics restent des copies fraîches et les imports gardent leur validation complète. Les schémas restent en version 1. Cette optimisation réduit le travail CPU au prix de mémoire supplémentaire ; les parcours et copies de références restent liés à la taille de l’historique. Le [rapport C01e](docs/C01E_EXECUTION_ET_BUDGETS.md) fournit le protocole, les mesures et leurs limites.

C02a sépare adresse, position, déplacement et interface. Une grille de pas configurable, par exemple 0,5 m, calcule des adresses sans allouer un monde. Les repères statiques autorisent des permutations signées d’axes et translations exactes, avec unités explicites. Deux vues d’une interface partagent son identité déclarée ; région inconnue et extérieur restent distincts. La [fiche C02a](docs/C02A_ADRESSES_ET_INTERFACES.md) détaille les transformations admises et les limites ; l’occupation est fournie séparément par [C02c](docs/C02C_OCCUPATION_SPATIALE.md), et la mécanique élémentaire est disponible séparément dans [C04a](docs/C04A_MECANIQUE_ELEMENTAIRE.md).

C02b décrit des instances déclarées, leurs contributions propres et leur composition. Un bilan parcourt l’union des pièces sélectionnées : plusieurs vues, une sélection répétée ou un parent sélectionné avec son enfant ne doublent aucune contribution. Une quantité manquante reste inconnue ; un total complet n’est disponible que lorsque toutes les contributions demandées sont déclarées. La [fiche C02b](docs/C02B_NOMENCLATURE_STATIQUE.md) précise les propriétés additives, les unités et les garanties du rapport. Décrire un assemblage ne constitue ni une réservation de stock ni sa fabrication.

C02c fournit un index immuable de formes d’occupation en mètres, dans un repère commun et une zone connue. Une forme peut être une boîte entière ou une union de quelques boîtes qui conserve les passages vides. Les blocs de recherche sont indépendants du pas de placement ; les grands objets disposent d’un stockage compact. Une requête incomplète ou hors domaine ne peut pas valider un placement. L’adaptateur graphique prépare l’occupation et la géométrie candidates avant publication ; une modification extérieure exige une synchronisation explicite. Le [guide C02c](docs/C02C_OCCUPATION_SPATIALE.md) précise les règles, tolérances, budgets et limites.

C02d distingue les effets qu'un objet peut provoquer et ceux qu'il accepte. Une translation linéaire rencontre les obstacles de son trajet, même si sa position d'arrivée est libre. Les effets préparés sont publiés ensemble ; un second obstacle, une capacité désactivée, une résistance trop forte ou un état périmé ne laisse aucun premier effet partiel. La pénétration conserve les identités ; le remplacement exige des substituts fournis. Le score d'effort n'est pas une énergie consommée et aucune blessure, absorption ou masse n'est déduite. Le [guide C02d](docs/C02D_INTERACTIONS_ET_MOUVEMENT.md) détaille les règles, leur extension et les limites.

C04a fournit une masse et une vitesse sans créer une seconde position. Forces en newtons, impulsions en newtons-secondes et accélérations en mètres par seconde carrée portent une source et un repère. La gravité est une entrée explicite, sans valeur terrestre imposée. L’intégrateur choisi propose un segment linéaire par pas ; l’hôte décide de son admission géométrique et publie ensemble les états concernés. Il ne prélève aucun carburant et ne transforme pas le score d’effort C02d en force. Le [guide C04a](docs/C04A_MECANIQUE_ELEMENTAIRE.md) donne les exemples et les limites numériques.

C04b associe explicitement un état mécanique et une occupation. Un plan horizontal infini peut servir de condition d’appui ; il n’est pas déduit d’une plateforme finie. Le pas est partagé entre arrivée au contact et mouvement tangentiel, tous deux contrôlés. Un refus ne publie ni la première translation ni la prochaine vitesse. Le repos validé réutilise sa preuve géométrique tant que son instantané reste inchangé. `GraphicMechanics` fournit le même raccord aux instances de la scène ; les exemples du [guide C04b](docs/C04B_APPUI_ET_DEPLACEMENT.md) sont directement utilisables en Python. Un corps est avancé par opération, les autres servant d’obstacles fixes ; frottement, rebond, rotation et résolution simultanée restent des capacités futures.

C05a possède des réserves locales dans des contenants identifiés, chacun avec une ressource, une quantité entière et une capacité. Une unité indivisible nommée peut représenter un objet, un millilitre ou tout autre quantum choisi par le profil. Le transfert conserve exactement le total de chaque ressource et ne convertit pas deux ressources ayant le même libellé d’unité. Plusieurs transferts sont vérifiés dans l’ordre puis publiés ensemble ; une insuffisance ou un dépassement tardif conserve toutes les réserves précédentes. Le [guide C05a](docs/C05A_STOCKS_ET_TRANSFERTS.md) délimite les transferts conservatifs ; réseaux, réservations et conversions disposent désormais de leurs contrats C05b–d.

C03a fournit un index immuable de liens dirigés, typés et contextualisés. Les dimensions utilisent des échelles rationnelles définies par l’application ; lien absent, dimension non déclarée, valeur inconnue et valeur connue zéro restent distincts. Plusieurs liens identifiés peuvent relier les mêmes participants. Aucun lien inverse, avis reçu, droit ou changement temporel n’est inventé. Le [contrat et l’exemple autonome C03a](docs/C03A_LIENS_CONTEXTUALISES.md) précisent les formats, limites et ports d’intégration futurs.

C03b distingue une assertion de sa livraison à un destinataire. Une affirmation reçue ne devient pas automatiquement un fait du monde. `NoticeDelivery` conserve les avis en transit puis construit une commande de réception à l’arrivée : leur révision n’est pas devinée à l’émission. Réception, effet éventuel, reçu et acquittement sont publiés ensemble. Un refus métier de l’effet conserve l’information reçue ; une exception ne publie aucune partie du changement. L’extension relationnelle ajoute un delta exact à une dimension connue d’un lien explicitement choisi, sans création, réciprocité ou saturation implicite. Le [guide C03b](docs/C03B_AVIS_DIFFERES.md) précise les frontières de lecture, les limites et la reprise.

C04c.1 ajoute une proposition cinématique analytique : un départ, une destination, une date et une règle suffisent. La règle de durée utilise des tics logiques ; la règle de vitesse demande une conversion explicite en secondes et respecte une vitesse euclidienne maximale. Lire une position ne déplace aucun objet du jeu. L’hôte garde l’autorité de pose ; la grille de construction, les forces, la recherche de chemin et les collisions ne sont pas imposées par ce calcul. Le [guide C04c.1](docs/C04C1_DEPLACEMENTS_DATES.md) donne quatre exemples autonomes.

C04c.2 ajoute les étapes `MoveTo` et `WaitFor` et un parcours immuable. Le plan résout les durées, prépare ses segments et cherche directement celui correspondant à la date demandée. Il ne coupe pas les coins, distingue attente et mouvement, et refuse un budget insuffisant sans renvoyer un trajet tronqué. La définition peut être exportée explicitement ; segments calculés, bornes et échantillons sont reconstruits. Il n’y a ni sauvegarde automatique, ni journal, ni nouvelle autorité de pose. Le [guide C04c.2](docs/C04C2_PARCOURS_ET_ATTENTES.md) donne quatre exemples autonomes.

C04c.3 ajoute un contrôleur facultatif pour la position courante. Une pause fige le temps consommé dans le parcours, y compris pendant une attente ; la reprise réutilise le parcours préparé. Un changement de consigne repart de la position atteinte. Les commandes peuvent être préparées puis engagées en un seul état, avec refus des préparations périmées ou étrangères. Ce contrôle local n’impose aucun historique de commandes. À l’arrivée, le parcours est libéré et la date réelle de fin reste disponible. L’export séparé permet de reprendre cette exécution ; conserver seulement la position permet de redémarrer sans l’ancienne intention. Le [guide C04c.3](docs/C04C3_EXECUTION_ET_INTERRUPTION.md) donne quatre exemples autonomes et précise l’intégration à une scène qui possède déjà sa pose.

## Les 18 familles

Les familles sont des frontières de responsabilité, pas une obligation de créer dix-huit processus, bibliothèques binaires ou objets géants.

| ID | Famille | Primitive utile la plus fine |
| --- | --- | --- |
| F00 | [Contrats et données communes](docs/families/F00-contrats.md) | Identifiant, quantité typée, valeur de version, commande ou événement |
| F01 | [Temps et exécution](docs/families/F01-temps.md) | Instant dans une horloge et transition ordonnée |
| F02 | [Espaces et topologies](docs/families/F02-espaces.md) | Position, cellule adressable, interface ou arc de passage |
| F03 | [Matière, objets et assemblages](docs/families/F03-matiere.md) | Portion de matière ou objet identifiable avec propriétés choisies |
| F04 | [Dynamique, champs et contacts](docs/families/F04-dynamique.md) | Échantillon de champ, état dynamique ou contrainte de contact |
| F05 | [Réseaux et transport](docs/families/F05-reseaux.md) | Port, connexion et transfert d’une quantité |
| F06 | [Processus, travail et transformation](docs/families/F06-processus.md) | Transition avec conditions et effets ; travail et réservations selon les capacités |
| F07 | [Vivant et écologie](docs/families/F07-vivant.md) | Variable fonctionnelle et transition d’un organisme ou d’une population |
| F08 | [Information, perception et mémoire](docs/families/F08-information.md) | Observation ou assertion attribuée à une source et un détenteur |
| F09 | [Agents et décisions](docs/families/F09-agents.md) | État de décision produisant une intention bornée |
| F10 | [Relations et interactions](docs/families/F10-relations.md) | Lien contextualisé entre acteurs et événement qui le modifie |
| F11 | [Société, institutions et démographie](docs/families/F11-societe.md) | Appartenance, position, règle ou cohorte |
| F12 | [Économie et échanges](docs/families/F12-economie.md) | Droit sur une ressource, engagement ou écriture de compte |
| F13 | [Génération et construction procédurale](docs/families/F13-generation.md) | Règle ou opérateur produisant un candidat sous contraintes |
| F14 | [Échelles et niveaux de résolution](docs/families/F14-resolution.md) | Unité de représentation avec contrat de conservation et de perte |
| F15 | [Persistance et évolution des formats](docs/families/F15-persistance.md) | Enregistrement versionné ou frontière de reprise cohérente |
| F16 | [Présentation et adaptateurs](docs/families/F16-presentation.md) | Définition graphique, instance ou vue ; projection de lecture et commande selon l’usage |
| F17 | [Validation et observabilité](docs/families/F17-validation.md) | Assertion, cas de conformité, mesure ou trace causale |

Chaque fiche détaille le minimum nécessaire, les extensions optionnelles, les interactions internes et externes, les coûts, les limites et les lots de développement. « Plus fine » signifie *plus petite unité pertinente pour le contrat*, jamais atome universel de toute simulation.

## Trois choix structurants

### Un socle réduit, des moteurs indépendants

Les types de F00 permettent d’échanger sans imposer un stockage commun. F01 fournit un ordonnanceur utilisable, mais un moteur peut recevoir ses dates d’une application hôte conforme au même contrat. La composition choisit les services et relie leurs ports ; elle ne cache pas toutes les dépendances dans une variable globale `world`.

Une relation n’exige ni coordonnées ni masse. Un objet inerte n’exige ni citoyen ni système politique. Lorsqu’on les combine, un effet passe par une règle explicite : une pénurie observée peut modifier une confiance ; cette règle appartient au profil choisi et ne s’active pas implicitement.

### Des granularités différentes, des échanges cohérents

Le **pas de grille de 0,5 m** est le placement assisté fourni par défaut dans C10a, tout en restant configurable. Les objets et conduites peuvent être plus petits et occuper plusieurs cellules. Un caisson de 6 m peut rester une instance unique ; une composition détaillée n’est ajoutée que si son usage la demande. Le placement ne force pas l’allocation d’objets-cellules.

Le **quantum logique de 1/120 s** est un profil temporel initial à éprouver, pas une boucle globale ni une précision maximale. Les intégrateurs peuvent employer des sous-pas ; les échanges nécessitant une datation plus fine doivent choisir une horloge compatible. Les décisions sociales, récoltes et travaux se calculent à leurs échéances. Une simulation peut avancer de plusieurs jours sans parcourir tous les tics intermédiaires, lorsqu’elle dispose d’un modèle autorisant cette avance.

L’affichage interpole des états déjà validés. Une baisse de cadence graphique ne change pas les lois de la simulation. Les durées de fabrication raccourcies sont des conventions de jeu paramétrées, distinctes de la vitesse d’affichage du temps.

### Une trajectoire de portage progressive

La première référence utilise **Python 3.12 et sa bibliothèque standard**, pour la lisibilité et les essais locaux. Des boucles coûteuses pourront être portées en Nim ou dans un autre langage après mesure, sans imposer ce langage à toutes les familles. Une interface native par lots et un format d’échange documenté permettront plusieurs implémentations.

Le modèle, l’export SVG et les tests sans fenêtre utilisent seulement la bibliothèque standard. La fenêtre demande Tk ; sa recette native en CI utilise Xvfb. La construction facultative d’un paquet utilise `setuptools` ; elle reste distincte de l’utilisation depuis le dépôt. NumPy, un solveur, SQLite, Qt/PySide, SDL, SimPy, un moteur graphique ou un standard de cosimulation sont des options à examiner selon les besoins, jamais des obligations globales. Le dépôt a été rendu public par Quentin ; la licence de réutilisation reste à choisir et les droits des éventuels réemplois restent à vérifier.

## Ordre de réalisation

1. Partir des tranches livrées : socle C01, adresses/assemblages/occupation/interactions C02, liens/avis C03, mécanique/appui C04a–b, segments/parcours/exécution/admission C04c.1–4, stocks C05a, réseaux C05b, réservations C05c, transformations et effets C05d, activités à jalons C05e, coordination locale C05f, reprise facultative C05g, travail variable C05h, moyens exclusifs C05i, reprise commune C05j, arbitrage et attente C05k, affectations alternatives C05l, conditions datées C05m, inspection causale C05n, présentation située C05o et présentation C10a. Leurs numéros décrivent des convergences ; ils n’imposent pas de dépendances globales.
2. Le profil bloquant **C04c — déplacements prescrits dans le temps**, porté par F04/F01, est livré jusqu’à C04c.4. C05e ajoute les activités finies à temps actif et leurs résultats aux jalons, après les réservations C05c et transformations instantanées C05d. Le réseau C05b reste facultatif. Contrôles spatiaux C02d, activités F06, décisions F09 et présentation restent des raccords choisis. Le [plan détaillé](docs/PLAN_AVANCEMENT.md), le [point C05e–j](docs/PLAN_C05E_ET_SUITES.md), le [point C05k](docs/PLAN_C05K_ET_SUITES.md), le [point C05l](docs/PLAN_C05L_ET_SUITES.md), le [point C05m](docs/PLAN_C05M_ET_SUITES.md), le [point C05n](docs/PLAN_C05N_ET_SUITES.md) et le [point C05o](docs/PLAN_C05O_ET_SUITES.md) distinguent les capacités disponibles des étapes encore à développer.
3. Poursuivre les capacités délimitées selon les besoins : demandes d'action explicites depuis les vues situées, appuis finis et réponses aux obstacles. Leurs modèles propres doivent préciser les bilans, les moments de prélèvement et de production, et les effets réellement publiés. La reprise locale C05g/j/k/l/m ne constitue ni une écriture résistante aux pannes ni une sauvegarde de tous les propriétaires du jeu.
4. Relier des familles par des profils explicites : laboratoire, relations abstraites ou société agrégée, avant les composants propres aux jeux clients.
5. Prouver la reprise, les changements de résolution et le coût CPU ; mesurer sur la cible puis établir une seconde implémentation d’un contrat réduit.
6. Migrer une fonction à la fois dans les jeux clients, après comparaison et avec retour possible au dernier état compatible.

Les lots précis, dépendances et critères de passage sont dans le [plan d’avancement](docs/PLAN_AVANCEMENT.md), complété par le [point C05e–j](docs/PLAN_C05E_ET_SUITES.md), le [point C05k](docs/PLAN_C05K_ET_SUITES.md), le [point C05l](docs/PLAN_C05L_ET_SUITES.md), le [point C05m](docs/PLAN_C05M_ET_SUITES.md), le [point C05n](docs/PLAN_C05N_ET_SUITES.md) et le [point C05o](docs/PLAN_C05O_ET_SUITES.md). L’extension de l’arbre ne doit jamais retarder la livraison d’une brique utile et autonome.

### C04c.4 — Admission spatiale

Le [profil facultatif de contrôle des parcours](docs/C04C4_ADMISSION_SPATIALE.md) relie les dates à l'occupation : contrôle des portions et des coins, budget partagé, refus intégral, projection de la forme entière depuis une ancre stable. Le contrôleur sans admission reste utilisable seul. Pas de recherche de chemin ni de simulation simultanée de corps.

### C05b — Réseaux à capacité bornée

Le module `noyau.networks` sert les demandes dans leur ordre déclaré, avec capacité de liaison, sens, fermeture et quantités entières. Il ne contient pas d’horloge et ne déduit ni pression ni tension électrique. Chaque appel couvre l’intervalle choisi par l’hôte ; répéter un calcul ne réserve aucune capacité pour la suite.

`noyau.network_stocks` prépare les transferts d’un unique `StockBook`, en décomposant les flux finaux pour relier chaque source à une destination atteignable. Il distingue le manque dû à la place disponible de celui dû aux sources ou au transport. Le calcul entier reste sans publication en cas de budget insuffisant. Voir le [contrat](docs/F05_1_RESEAUX_A_CAPACITE.md), le [reçu](receipts/c05b-2026-12-27.json) et le [plan](docs/PLAN_AVANCEMENT.md).


### C05c — Réservations locales

`ReservationBook` possède un `StockBook` et ses allocations actives dans un même
instantané immuable. Réserver six unités les rend indisponibles pour une autre
action ; cela ne les déplace pas. Utiliser quatre unités puis libérer le reliquat
rend seulement les deux restantes disponibles. Une opération libre respecte les
engagements, et un ticket utilise strictement sa propre allocation.

La capacité de destination reste à vérifier au transfert. Une expiration est une
libération explicite demandée par l'hôte ; aucune lecture ne fait avancer le temps.
Les réservations terminées ne sont pas conservées par défaut. Le [guide](docs/C05C_RESERVATIONS_LOCALES.md)
fournit trois exemples exécutables : usage autonome, composition avec réseau et
publication d'un coût comptable avec un effet immuable. Il distingue cette recette
locale des capacités de conversion C05d désormais disponibles et d'une transaction entre propriétaires.
Voir le [reçu](receipts/c05c-2026-12-27.json) pour les vérifications et mesures.


### C05d — Transformations et effets coordonnés

Une `Recipe` décrit ses entrées, sorties, produits, résidus et frontières
extérieures. Ses ports sont associés à des contenants existants au moment de
l'utilisation. Les lois de bilan activées comparent des contributions nommées ;
elles n'additionnent pas implicitement des ressources hétérogènes. Un lot exige
toutes ses entrées brutes avant ses sorties, même lorsque son bilan net est nul.
Le raccord réservé consomme seulement les allocations autorisées et conserve
les autres tickets, leurs reliquats et leur lignée.

`ResourceState` prépare puis publie un candidat de ressources avec l'effet d'une
règle pure sur des données détachées. Les préconditions utiles, dont un choix de
recette, doivent être vérifiées sur ce même instantané. Un refus ne publie ni
coût ni effet. Cette composition locale reste sans historique obligatoire ;
elle ne coordonne pas des écritures chez des propriétaires extérieurs.

Le [guide et ses exemples](docs/C05D_TRANSFORMATIONS_ET_EFFETS.md) décrivent les
profils, limites et diagnostics. Les [cas fixes de conformité](tests/fixtures/c05d-vectors.json)
préparent un futur portage sans constituer un codec public ni une seconde
implémentation. Le [reçu du lot](receipts/c05d-2026-12-27.json) porte les preuves
et mesures. **C05e — activités, progression et interruptions** compose maintenant
ces transformations à des jalons temporels explicites.

### C05e — Activités dans le temps

Une activité avance seulement pendant son temps actif. Les jalons peuvent fournir
un produit intermédiaire, payer une étape ou produire un effet abstrait. Les
ressources, leur réservation restante, les données d’effet et la progression sont
adoptées ensemble. Pause et annulation ont des sens différents : la première
garde le reliquat engagé, la seconde le libère sans effacer les résultats acquis.
Une avance refusée ne publie aucun préfixe de cette avance.

Le [guide C05e](docs/C05E_ACTIVITES_DANS_LE_TEMPS.md) contient trois exemples
exécutables et les limites de conservation. Le [reçu](receipts/c05e-2026-12-28.json)
relie les preuves à la [PR nº 26](https://github.com/ThomasValbret/noyau-universel/pull/26).

### C05f — Coordination locale d’activités

`ActivityGroup` conserve un seul `ResourceState` pour plusieurs occurrences.
Les prochaines échéances sont ordonnées par date, rang d’admission et étape ;
les activités sans jalon franchi ne sont pas recalculées. Les lectures du progrès
sont analytiques et ne livrent aucun produit. Annuler une tâche libère son propre
reliquat sans toucher à celui des autres. Une avance refusée laisse la décision
de correction ou de suspension à l’hôte ; aucune attente automatique n’est cachée.

Le [guide C05f](docs/C05F_COORDINATION_ACTIVITES.md) fournit trois exemples :
ressources communes, granularités temporelles et visibles hétérogènes, réseau
facultatif. La [fiche F14](docs/families/F14-resolution.md) distingue cette
coexistence des futures conversions de représentation. Voir le
[reçu](receipts/c05f-2026-12-28.json) et la [PR nº 27](https://github.com/ThomasValbret/noyau-universel/pull/27).

### C05g — Reprise facultative des ressources et activités

Le jeu choisit de conserver le groupe ou de n’en garder que les acquis.
L’instantané commun vérifie quantités, allocations, occurrences, règles déclarées
et dates sans exécuter les jalons passés. Les totaux, disponibilités et échéances
sont reconstruits ; les nouveaux handles et tickets remplacent les anciennes
capacités locales. Les fonctions restent fournies par l’application et aucun
code n’est désérialisé depuis le fichier.

Le [guide C05g](docs/C05G_REPRISE_RESSOURCES_ACTIVITES.md) donne trois exemples
exécutables et les frontières du profil local fermé. Le [reçu](receipts/c05g-2026-12-28.json)
et la [PR nº 28](https://github.com/ThomasValbret/noyau-universel/pull/28) regroupent
les validations. La conservation reste indépendante de la granularité graphique.

### C05h.1–3 — Travail variable et ressources

`noyau.work` fournit des seuils de travail et changements de taux datés. `ResourceActivity` accepte ce profil sans dupliquer les règles de consommation. Le [guide](docs/C05H_TRAVAIL_VARIABLE.md), le [catalogue](catalogue/c05h.json) et le [reçu](receipts/c05h3-2026-12-28.json) délimitent le raccord. Le groupe mixte et sa reprise sont disponibles via C05h.4.

### C05h.4 — Coordination et reprise mixtes

Un groupe local combine activités fixes et travaux à taux variable avec une seule autorité de ressources. Les lectures distinguent temps actif et travail acquis. Les sauvegardes fixes v1 restent lisibles ; le profil mixte v2 reprend sans rejeu. Voir [guide](docs/C05H_TRAVAIL_VARIABLE.md), [tests](tests/test_mixed_work_group.py) et [reçu](receipts/c05h4-2026-12-28.json).

### C05i — Moyens exclusifs réutilisables

Une activité peut exiger un ensemble de moyens identifiés. L’ensemble est acquis ou refusé, sans consommer les objets ni immobiliser un sous-ensemble après un échec. La fin et l’annulation libèrent leurs propres moyens ; une pause applique la politique déclarée. Le composant autonome ignore le temps, les stocks et les représentations visibles. La composition optionnelle garde une seule autorité sur travail, matière et moyens.

Le [guide C05i](docs/C05I_MOYENS_EXCLUSIFS.md) fournit trois exemples exécutables. Le [reçu](receipts/c05i-2026-12-28.json) conserve les preuves et limites. Aucune file d’attente, productivité, proximité, compétence ou droit d’usage n’est déduit. La reprise de ce propriétaire composé est fournie séparément par C05j ; l'arbitrage facultatif est fourni séparément par C05k.

### C05j — Reprise commune des moyens et activités

Le jeu peut conserver une activité avec ses moyens occupés, ses matières engagées et ses produits acquis. La politique de pause survit au chargement ; une reprise indisponible reste refusée. Les nouveaux tickets et handles empêchent les anciennes références d’agir sur l’état restauré. L’abandon choisi ne conserve que les acquis et le catalogue des moyens, en libérant les engagements sans remboursement.

Le [guide C05j](docs/C05J_REPRISE_MOYENS_ACTIVITES.md) fournit trois exemples exécutables. Le [catalogue](catalogue/c05j.json) et le [reçu](receipts/c05j-2026-12-29.json) distinguent reprise locale, limites du codec et validation. L’hôte fournit les règles d’effet et adopte le résultat complet ; aucun code n’est chargé depuis les données et aucune écriture de stockage durable n’est imposée.

### C05k — Affectation explicite et attentes

Une demande attend sans acquérir de nouveau moyen. L'hôte choisit l'ordre, les prérequis, les conditions déclarées et les fenêtres de démarrage, puis demande une passe à la frontière courante. Les succès et les décisions sont adoptés ensemble ; un refus métier reste explicable et une exception ne publie aucun préfixe. Retirer ou laisser expirer la demande ne signifie pas annuler l'activité. La reprise commune conserve ces distinctions, sans rejouer les choix.

Le [guide C05k](docs/C05K_AFFECTATION_ET_ATTENTE.md), le [plan](docs/PLAN_C05K_ET_SUITES.md), le [catalogue](catalogue/c05k.json) et le [reçu](receipts/c05k-2026-12-29.json) délimitent les garanties. Les trois [profils de démonstration](examples/c05k_scenarios.py) comparent une urgence sur un outil rare, des politiques concurrentes et une chaîne conditionnée par une information. Ils produisent de vrais états calculés, sans prétendre livrer un jeu complet, une narration automatique ou un arbitrage universellement juste.

### C05l — Affectations alternatives compatibles

Une demande peut porter plusieurs ensembles complets de moyens, explicitement autorisés et ordonnés par préférence. La recherche passive distingue premier admissible, liste épuisée et budget insuffisant. La composition adopte ensemble la configuration réellement choisie, les acquisitions, le travail et les ressources. Aucun outil retenu n'est échangé silencieusement ; aucun choix ne modifie à lui seul la recette ou le rendement.

Le [guide C05l](docs/C05L_AFFECTATIONS_ALTERNATIVES.md), le [plan](docs/PLAN_C05L_ET_SUITES.md), le [catalogue](catalogue/c05l.json) et le [reçu](receipts/c05l-2026-12-29.json) précisent les contrats et limites. La sauvegarde facultative conserve les alternatives encore en attente et les moyens réellement adoptés, sans relancer de recherche au chargement. Le choix local ne garantit pas l'optimum global ; une interface ou un scénario utilise les motifs effectivement produits plutôt que de leur attribuer une décision inexistante.

### C05m — Conditions datées et justification de l'admission

Une condition porte une provenance, un sujet, un contexte et des dates distinctes d'observation, disponibilité, validité et enregistrement. Son remplacement vise son occurrence courante ; une ancienne correction ne révoque pas un jugement renouvelé. Expiration, absence et invalidation restent inconnues pour l'admission, avec des motifs distincts. Les conditions n'annulent pas rétroactivement les activités déjà commencées.

Le [guide C05m](docs/C05M_CONDITIONS_DATEES.md), le [plan](docs/PLAN_C05M_ET_SUITES.md), le [catalogue](catalogue/c05m.json) et le [reçu](receipts/c05m-2026-12-29.json) exposent les garanties et leurs limites. La reprise facultative vérifie que les booléens dérivés correspondent aux justificatifs conservés. Le raccord aux avis différés ne lit que les messages reçus ; la validité part de l'observation, sans être prolongée par un relais ou une réception tardive. Aucun modèle de vérité, de confiance ou d'authentification n'est implicitement ajouté.

### C05n — Inspection causale des demandes

Une vue réutilisable expose les demandes et les décisions effectivement calculées, sans relancer leurs règles. Les lectures indépendantes, préparations, refus de passe et adoptions gardent des phases distinctes. Les détenteurs et les motifs proviennent des rapports ; les alternatives non examinées n'acquièrent pas de cause de refus inventée. Les justificatifs restent un contexte à relier aux contrôles réellement effectués.

Le [guide C05n](docs/C05N_INSPECTION_CAUSALE.md), le [plan](docs/PLAN_C05N_ET_SUITES.md), le [catalogue](catalogue/c05n.json) et le [reçu](receipts/c05n-2026-12-30.json) précisent les garanties. Les rapports ne conservent pas les propriétaires, règles ou tickets. Leur fraîcheur locale peut être vérifiée ; leur export n'autorise aucune commande. Le texte CPU et les données restent facultatifs. L'hôte filtre les informations accessibles à chaque rôle avant un affichage joueur ; aucune politique de divulgation n'est inventée par ce diagnostic.

### C05o — Présentation située des diagnostics

L'hôte choisit les occurrences et champs communicables au destinataire effectif, puis les lie à un rapport exact. La vue retournée contient seulement les données publiques et leurs alias. Les références, sources, motifs et dates ont des permissions distinctes ; les compteurs globaux, révisions et rangs internes ne sont pas exportés. Les ordres et résumés sont produits après projection. Aucun changement de simulation, droit d'action ou nouvelle connaissance n'est déduit de l'affichage.

Le [guide C05o](docs/C05O_PRESENTATION_SITUEE.md), le [plan](docs/PLAN_C05O_ET_SUITES.md), le [catalogue](catalogue/c05o.json) et le [reçu](receipts/c05o-2026-12-30.json) délimitent ce profil. Les tests comparent les sorties publiques de mondes et diagnostics aux informations cachées différentes. La garantie dépend des permissions fournies par l'hôte et ne couvre pas les inférences depuis les conséquences divulguées, les autres écrans ou le temps CPU. Pas de stockage obligatoire, de rôle canonique ou de système d'authentification ajouté.
