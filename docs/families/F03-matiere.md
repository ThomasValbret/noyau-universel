# F03 — Matière, objets, stocks et assemblages

**Statut : nomenclature C02b, profils d'interaction C02d et stocks C05a, réservations C05c et transformations locales C05d implémentés, API expérimentale ; extensions proposées.** Cette famille fournit des objets configurables et des quantités conservées. Elle ne contient pas un catalogue obligatoire d'équipements, de technologies ou d'époques. Un matériau spécialisé est une configuration justifiée de propriétés et de lois disponibles, pas une nouvelle branche de code portant le nom d'un jeu.

[C02d](../C02D_INTERACTIONS_ET_MOUVEMENT.md) associe aux identités d'occupation des capacités individuelles : effets provoqués et réponses acceptées sont distincts. Les paramètres et résistances ne viennent ni du nom ni de la couleur. Un remplacement exige des substituts fournis et préserve leur provenance, mais ne transfère pas automatiquement les contributions C02b, stocks ou autres propriétés matérielles. Ces propriétaires doivent participer explicitement à une transformation matérielle complète.


La [livraison C02b](../C02B_NOMENCLATURE_STATIQUE.md) fournit `noyau.assemblies` : propriétés additives explicites, instances à origine déclarée, composition exclusive et références de vues. Son bilan exact compte chaque pièce sélectionnée une seule fois et conserve les contributions inconnues. Les 30 tests couvrent notamment cycles, unités, imports et limites ; une chaîne de 1 200 composants est parcourue sans récursion. Les stocks et transferts locaux sont désormais disponibles dans [C05a](../C05A_STOCKS_ET_TRANSFERTS.md). Fabrication, montage effectif et transformations de composition restent des capacités distinctes ; le placement est fourni par C02c.

C05a associe un type de ressource et son unité indivisible à des contenants de capacité explicite. `StockBook` possède leurs quantités exactes ; un transfert ou lot ordonné de transferts conserve les totaux et refuse tout effet partiel. Aucun poids de contenant, volume géométrique, débit, conversion, consommation ou création de matière n’est déduit. Le code est autonome sans F00, horloge ou espace.

[C05c](../C05C_RESERVATIONS_LOCALES.md) ajoute une composition facultative de C05a : quantité réservée distincte du contenu, disponibilité et transferts validés contre les engagements. Les allocations peuvent couvrir plusieurs natures de ressource ; aucune conversion ni propriété de contenant physique n'est inférée. Les stocks restent l'unique source de quantité.

## 1. Rôle et frontières

F03 décrit **ce qui existe matériellement**, en quelle quantité, dans quel état et dans quelle composition. Elle distingue une définition réutilisable, une instance persistante, un lot divisible et un assemblage. Un mur, un caisson, une cruche et une machine peuvent partager cette structure sans avoir les mêmes capacités.

La famille ne décide pas seule du mouvement, d'une réaction, du prix ou de l'usage social. F04 gère la dynamique ; F05 les transports distribués ; F06 les transformations ; F12 la valeur et les échanges. Un seul fournisseur possède chaque quantité autoritaire. Un inventaire F03 peut être la source d'un réseau F05, mais le réservoir physique ne doit pas être dupliqué en deux stocks consommables.

## 2. Arbre des sous-familles

- **F03.A — Définitions matérielles** : dimensions ; composition ; masse volumique ; propriétés thermiques, mécaniques, électriques ou autres ; domaine de validité de chaque loi.
- **F03.B — Quantités et lots** : comptage d'unités ; masse ; volume ; quantité de matière ; mélange ; qualité ; traçabilité ; division et réunion.
- **F03.C — Objets individuels** : identité ; géométrie ; masse ; état ; capacités ; composants optionnels ; emplacement ou contenance.
- **F03.D — Surfaces et couches** : épaisseur ; revêtement ; frontière matérielle ; perméabilité ; état local ; liaison avec une interface spatiale unique.
- **F03.E — Assemblages** : nomenclature ; pièces ; attaches ; contraintes de montage ; démontage ; agrégation de propriétés ; variantes.
- **F03.F — Contenants et réserves** : capacité ; compatibilité ; contenu ; réservation ; transfert ; accès transactionnel.
- **F03.G — État et altérations** : usure ; température ou énergie interne selon le modèle ; contamination ; défauts ; provenance d'une modification.
- **F03.H — Préfabriqués** : plans paramétrés ; substitution de matériaux ; ports exposés ; instanciation persistante ; édition de sous-assemblages.

Une propriété n'est pas nécessairement un nombre constant : elle peut être une table ou une fonction, avec unités et domaine. Sa présence n'oblige pas à activer le phénomène correspondant.

## 3. Granularité minimale utile

La primitive minimale est soit **une quantité typée appartenant à un stock**, soit **une instance portant une identité** lorsqu'il faut suivre son histoire. Il n'est pas nécessaire de créer un objet par grain, molécule ou vis. Un sac de grains peut être un lot ; une graine suivie individuellement devient une instance si le jeu en a besoin. L'opération de changement de résolution appartient à F14 et conserve ce qui a été déclaré conservé.

La géométrie matérielle est indépendante de la grille. Un panneau de 4 cm d'épaisseur peut être fixé sur la frontière de cellules de 0,5 m. La matière du panneau n'occupe pas automatiquement un cube plein. Un caisson de 6 m est un assemblage nommé qui contient ses parois, ouvertures et équipements à la résolution disponible ; son apparence monobloc n'efface pas cette composition.

Une subdivision n'ajoute pas de masse. Les masses des enfants et de la partie non détaillée doivent retrouver celle du parent selon la convention annoncée. Le même objet peut avoir une forme de collision simplifiée et une forme visuelle détaillée ; ces formes ne sont pas deux inventaires de matière.

## 4. Données nécessaires et options

| Primitive | Données nécessaires | Options et dépendances |
| --- | --- | --- |
| Définition | Identifiant stable, version, propriétés effectivement disponibles, unités | Lois spécialisées, apparence, tags d'univers, variantes |
| Lot | Identifiant, nature, quantité et unité, propriétaire de stockage, révision | Composition, qualité, origine, date limite ; pas de date imposée à toute matière |
| Objet | Identifiant, type de définition, composants déclarés, état initial | Position, masse, géométrie, capacités ; un objet abstrait peut ne pas être physique |
| Corps matériel | Masse positive ou politique de masse calculée, composition ou référence, forme nécessaire au consommateur | Centre de masse et inertie pour F04 ; propriétés thermiques pour F05 |
| Assemblage | Identifiant, liste d'enfants, attaches et politique d'agrégation | Ports, mobilité relative, démontage, remplacement de pièce |
| Stock | Unité de comptage, quantité disponible, réservations, contraintes et révision | Capacité, sécurité d'accès, mélange, température ; aucune quantité négative implicite |

Les champs requis dépendent d'une capacité annoncée : un objet n'a pas besoin d'une conductivité s'il ne participe pas à la chaleur. En revanche, déclarer la capacité « conducteur thermique » sans fournir la loi nécessaire est une erreur de validation, pas une permission d'inventer une valeur.

Les unités privilégiées du profil physique sont kg, m, m², m³, K, J et mol quand la quantité de matière est utile. Une conversion masse/volume nécessite une relation valide dans l'état considéré. Des « unités de minerai » de jeu restent possibles, mais elles ne sont pas ajoutées à des kilogrammes sans conversion explicite.

**Autorité.** L'état mutable de l'objet est détenu par un fournisseur identifié. Une température dérivée de l'énergie interne ne doit pas devenir une seconde variable indépendante non synchronisée. La masse calculée d'un assemblage ne doit pas être incrémentée par un achat économique puis à nouveau par son placement. Les vues de présentation restent dérivées.

## 5. Contrats et transactions

L'interface conceptuelle sépare `describe(definition)`, `inspect(instance, revision)`, `reserve(stock, quantity, purpose)` et `propose_transfer(source, destination, quantity)`. Les deux premières lisent ; les deux suivantes préparent une mutation contrôlée. Un transfert réussi débite une seule fois la source et crédite une seule fois la destination. La conversion ou la perte éventuelle est enregistrée comme telle.

`propose_assembly(plan, supplied_parts)` valide les pièces, les attaches, la contenance et les quantités. L'opération ne crée pas gratuitement les pièces manquantes. Un préfabriqué peut instancier une dotation de scénario, mais cette création porte alors un type « apport initial » et une provenance distincts d'une fabrication.

La tranche statique précède ce protocole de construction : elle décrit une nomenclature et calcule un bilan sur des instances déjà déclarées. Une référence depuis une face ou une case n’ajoute pas une nouvelle pièce au bilan. Valider une description ne consomme aucun stock et ne prouve pas que l’assemblage a été construit. Le passage de description à réalisation exige une opération distincte, avec les pièces fournies et son point d’engagement.

`split_lot` et `merge_lots` annoncent les propriétés préservées et les conditions de compatibilité. On ne fusionne pas deux produits de qualités différentes en supprimant silencieusement leur différence. Une réservation retire une quantité de la disponibilité pour les autres consommateurs, sans faire disparaître la matière du bilan total.

Les résultats comprennent des erreurs structurées : quantité insuffisante, capacité dépassée, unité incompatible, version périmée, définition inconnue ou assemblage invalide. Les événements `StockChanged`, `ObjectCreated`, `AssemblyChanged` et `MaterialStateChanged` donnent la provenance et les variations effectivement appliquées.

## 6. Temps et interactions

Un stock statique n'a pas besoin d'un tic. Un vieillissement ou une usure dépend du temps ou du travail consommé et déclare sa loi. Les dates de péremption, échéances de réservation et transformations utilisent F01. Aucune animation de convoyeur ne peut déplacer un article autoritaire à elle seule.

| Partenaire | Usage | Condition et autorité |
| --- | --- | --- |
| F02 — Espaces | Empreintes, attaches et contenance spatiale | Activé pour les objets situés ; la position autoritaire reste attribuée au fournisseur choisi |
| F04 — Dynamique | Masse, inertie, géométrie, attaches | Activé seulement pour les corps simulés ; les objets au repos ne deviennent pas tous des corps actifs |
| F05 — Réseaux | Réservoirs, matériaux, ports et capacités | Contrat de stock partagé ou transfert atomique ; aucun double débit |
| F06 — Processus | Réservations, consommation, produits et déchets | Recette explicite, bilan et idempotence ; F06 n'écrit pas directement les dictionnaires d'inventaire |
| F07 — Vivant | Ressources et structures biologiques simplifiées | Si le modèle utilise des réserves matérielles ; aucun vivant complet requis |
| F10/F11 — Relations et société | Détention, droits d'usage et réputation d'un produit | Propriété sociale distincte de la présence physique ; ces familles ne changent pas la masse |
| F12 — Économie | Titres de propriété, échanges et disponibilité | Une vente peut changer un droit avant le transport matériel ; les deux événements sont distincts |
| F13/F14/F15 | Création, changement de résolution et sauvegarde | Conservation d'identités et bilans selon le profil ; versions de définitions enregistrées |

F00 est requis pour les types de base. F01 est nécessaire aux capacités temporelles. Les composants de description, de lot et d'assemblage restent utilisables sans physique, sans monde spatial et sans base de données externe.

## 7. Coût CPU et portabilité

Les définitions immuables sont partagées entre instances. Les composants optionnels n'allouent pas tous leurs champs pour chaque objet. Les lots homogènes et assemblages statiques peuvent être compacts ; les index de capacités évitent de parcourir tout le catalogue à chaque étape. Un besoin de masse totale peut utiliser un cache invalidé par les changements de composition.

Les contrats sérialisés n'exposent ni pointeur Python ni représentation interne d'un langage. Les identifiants, unités, versions et règles d'arrondi sont définis séparément. Les calculs flottants dérivés portent une tolérance ; les comptages discrets ou monétaires n'utilisent pas arbitrairement un flottant. Le choix de représentation ne promet pas une égalité bit à bit de toutes les lois physiques sur toutes les machines.

## 8. Plan de développement

| Lot | Livrable | Dépendances | Critères d'acceptation |
| --- | --- | --- | --- |
| **F03.1 — Définitions et quantités** | Schémas de propriétés, unités, lots, révisions et validations | F00 | Valeur absente distincte de zéro ; rejet d'unités incompatibles ; division/réunion conservent les quantités |
| **F03.2 — Stocks transactionnels** | Magasin local, capacité, puis réservation et transfert | F03.1 ; propriétaire local C01b ou contrat hôte équivalent ; coordination distincte si plusieurs propriétaires | Débit et crédit locaux indivisibles ; deux consommateurs ne dépensent pas la même unité ; reprise idempotente ; annulation libère la disponibilité sans modifier le total physique |
| **F03.3 — Objets et assemblages** | Nomenclatures statiques et bilan pur, puis opérations sur les instances | F03.1 pour la description ; F03.2 seulement si prélèvement/réservation ; F02 seulement si placement | Références physiques uniques, cycles de composition hiérarchique refusés, masse parent/enfants cohérente ; démontage/remontage sans duplication lors de l’ajout des mutations |
| **F03.4 — Matériaux spécialisés** | Premières lois mécaniques et thermiques sélectionnées par capacité | F03.3 ; F04/F05 dans les recettes de preuve | Loi manquante ou hors domaine explicitement rejetée ; propriétés constantes et tabulées testables sans rendu |
| **F03.5 — Préfabriqués et substitutions** | Plans paramétrés, ports exposés et remplacements de composants | F03.3–4 ; F13 facultatif | Caisson SF et atelier médiéval construits à partir des mêmes primitives ; substitution de matériau respecte les capacités requises |

**Première preuve C02b.** Deux vues d’une interface référencent une même pièce, puis un assemblage référence cette pièce et une seconde. Le calcul pur retrouve la masse et la composition déclarées sans double compte ; une référence cyclique est rejetée. Cette preuve ne dépend ni de F03.2 ni d’une file d’événements. Elle distingue une pièce partagée par plusieurs vues d’une pièce possédée plusieurs fois.

**Magasin local C05a et engagements C05c livrés.** Le magasin regroupe les emplacements dont le transfert doit rester indivisible ; le registre réservé conserve leurs allocations. [C05d](../C05D_TRANSFORMATIONS_ET_EFFETS.md) transforme des quantités typées et actualise leurs totaux selon une recette, sans modifier le type ou la capacité des contenants. Ses lois de bilan nomment les contributions contrôlées ; aucun total physique n’est inféré des libellés. Coût et effet peuvent appartenir à un même état local. Transit durable, reprise et transaction entre propriétaires indépendants demandent encore leurs preuves propres.

## 9. Scènes et limites

Les premières preuves utilisent des pièces aux propriétés déclarées et une nomenclature abstraite. Les matériaux nommés, contenants, conduits et assemblages équipés s’ajouteront selon les capacités disponibles. Une recette de jeu pourra ensuite remplacer un matériau sans modifier le code des primitives ; une simulation abstraite pourra se limiter aux lots et stocks. Aucun équipement propre à un univers n’est requis pour valider la famille.

La bibliothèque n'impose ni chimie exhaustive, ni rupture réaliste de tout matériau, ni modèle moléculaire. Les lois retenues annoncent leur domaine et leurs simplifications. L'objectif est la cohérence des quantités et la spécialisation contrôlée ; une couleur « acier » ne suffit pas à justifier une résistance mécanique.
