# Préparer un jeu à recevoir les composants génériques

**Statut :** architecture proposée, 26 décembre 2026. Ce document décrit une méthode de construction et de migration ; les interfaces présentées ne constituent pas une API déjà implémentée. Les familles F00 à F17 désignent le catalogue du projet.

## 1. Le principe : commencer par une petite capacité remplaçable

Un jeu peut fonctionner avant que tous ses mécanismes soient détaillés. Il lui faut néanmoins savoir quels faits il conserve, qui les modifie et quelles opérations il demande à chaque composant. Une première simulation de village peut utiliser une production journalière, des déplacements abstraits et des relations entre quelques groupes. Plus tard, le calcul du travail, les trajets et certaines relations individuelles deviennent plus détaillés sans remplacer la sauvegarde entière.

La préparation consiste à définir des frontières utiles, puis à fournir une première implémentation honnête de chaque capacité nécessaire au jeu. Une absence de simulation doit être un choix du scénario. Elle ne doit pas se présenter comme un calcul physique réussi. Un composant futur est admissible s'il respecte le contrat exposé et annonce ses besoins supplémentaires.

L'application reste responsable de son univers, de ses règles de jeu, du scénario et des capacités qu'elle active. La bibliothèque apporte des mécanismes configurables. Une collection de modules dans un même processus suffit au départ : la modularité n'exige ni serveur, ni réseau, ni microservices.

## Commencer par le profil graphique fourni

Le [profil C10a](C10A_BRIQUES_GRAPHIQUES.md) permet d’afficher et manipuler des briques avant de brancher une simulation complète. Le catalogue contient les définitions graphiques ; la scène contient leurs instances et leurs poses ; la vue possède sa caméra et sa sélection. Une référence métier facultative relie une instance visible à l’objet faisant autorité.

La grille de placement de 0,5 m ne décompose pas l’objet. Un outil paramétrique peut produire un bloc entier, calculer son encombrement et son emprise, puis conserver ce résultat. Lorsqu’on branche C02b, l’identité et les propriétés de la pièce restent dans sa nomenclature. Modifier une couleur n’y change aucune masse ; modifier un contenu ne reconstruit pas nécessairement la géométrie ; déplacer la caméra ne change aucun état métier.

Pour un client de jeu, les opérations de manipulation du banc graphique deviennent des intentions vers les ports du jeu. Après acceptation, l’application met à jour la projection. Le banc de recette manipule seulement sa scène de présentation : ses placements ne constituent pas une autorisation de construction ni une dépense de ressources.

### Relier le contrôle d’occupation

[C02c](C02C_OCCUPATION_SPATIALE.md) permet d’interroger des volumes dans une zone connue, puis d’appliquer une politique de coexistence. Le choix de forme est explicite : une apparence, une enveloppe et un volume effectivement occupé peuvent être différents.

Dans l’atelier fourni, la scène est la source choisie pour les poses ; `GraphicPlacement` conserve un index dérivé, prépare le candidat puis publie seulement après validation. Si une application possède déjà une position faisant autorité dans un autre moteur, elle alimente l’index depuis ce fournisseur et envoie les intentions d’interface à ce propriétaire. Elle ne laisse pas le rendu entretenir une seconde position concurrente.

Une mutation extérieure de scène ou de catalogue rend la projection de placement périmée jusqu’à `synchronize()`. Cette opération adopte une géométrie ; elle ne délivre aucun droit de construction. Un refus, un domaine inconnu ou un budget insuffisant suspend la proposition concernée, sans empêcher les autres composants ni la consultation de fonctionner. L’état validé précédent reste disponible à ses lecteurs.

### Ajouter les interactions sans figer les lois du jeu

[C02d](C02D_INTERACTIONS_ET_MOUVEMENT.md) ajoute des profils par objet : capacité de mouvement propre, effets provoqués et réponses acceptées. L'application commence avec la formule commune effort/résistance, puis remplace une règle identifiée lorsque son modèle exige d'autres paramètres. L'effort de ce profil est un score ; un coût énergétique exige une réserve et son propriétaire.

La demande prépare le trajet linéaire et tous ses changements avant publication. Le plan nomme sa source ; une modification de pose ou de profil l'invalide. Dans l'atelier, `GraphicInteractions` compose `GraphicPlacement`, une projection d'occupation et les profils. Les instances graphiques, l'index et les profils sont préparés ensemble. Un refus sur le deuxième objet ne laisse pas le premier déplacé.

Pour un vrai jeu, le propriétaire de simulation peut utiliser `InteractionWorld` seul et projeter ensuite son état accepté dans le rendu. Le jeu doit choisir cette source au lieu de laisser l'atelier et le moteur modifier indépendamment la même position. Les substitutions de formes gardent la provenance, mais ne migrent pas automatiquement les liens, stocks ou propriétés détenus ailleurs.

Une pénétration n'implique pas une blessure ou une absorption. Un remplacement n'implique pas une disparition de matière. Ces effets sont des propositions supplémentaires adressées aux propriétaires concernés ; leur engagement commun exige un protocole adéquat. Les règles personnalisées sont du code de confiance, pur par contrat : la détection d'une écriture extérieure ne constitue pas un retour arrière de cette écriture.

## 2. Séparer six responsabilités

| Responsabilité | Exemple | Frontière à préserver |
| --- | --- | --- |
| Données de définition | Une recette, un type de relation, un matériau | Références et versions ; pas d'état courant caché dans le catalogue |
| État faisant autorité | Quantité d'eau, contrat signé, position | Un propriétaire de chaque fait, identifié dans la composition |
| Commandes | Construire, transférer, affecter un travail | Demandes contrôlées ; elles peuvent être refusées |
| Calculs | Débit, échéance, choix d'un trajet | Entrées explicites, hypothèses et précision déclarées |
| Événements validés | Réservoir vidé, commande achevée | Conséquences d'une mutation acceptée, pas promesses d'effets futurs |
| Présentation | Carte, animation, journal, terminal | Projections en lecture ; actions envoyées par commandes |

Le propriétaire est défini par domaine ou champ, pas nécessairement par entité entière. Un objet peut avoir une identité commune, une position gérée par F02/F04 selon le profil, un stock géré par son composant de matière, et un titre de propriété géré par F12. Les propriétaires se raccordent par des contrats, sans écrire directement dans les structures internes des autres.

**La quantité d'eau ne doit pas exister comme deux stocks modifiables**, l'un dans la physique et l'autre dans l'économie. L'économie référence ce stock et possède les droits, réservations commerciales ou écritures comptables qui le concernent. Un cache de lecture reste une projection avec une révision et une règle d'invalidation.

## 3. Définir un port avant une implémentation

Un port est un petit ensemble d'opérations décrivant un besoin du consommateur. Un atelier demande par exemple : « quelles ressources sont disponibles ? », « puis-je réserver ces quantités ? », « quel résultat produit cet engagement ? ». Il n'a pas besoin de connaître la classe interne d'un réservoir ni le solveur de débit.

Chaque port documente :

- le nom et la version du contrat ;
- les types, unités, repères et domaines des identifiants ;
- les préconditions, erreurs et effets autorisés ;
- les champs lus et les faits dont il est propriétaire ;
- la temporalité : lecture instantanée, intervalle couvert, échéance ou événement ;
- les garanties numériques, de conservation, d'ordre et de reprise ;
- le comportement lorsqu'une capacité optionnelle est absente.

Des opérations telles que `snapshot`, `validate`, `propose`, `commit` et `next_deadline` expriment les rôles possibles. Elles ne doivent pas devenir cinq méthodes obligatoires pour une fonction pure. Une bibliothèque de calcul géométrique autonome peut simplement prendre des données et retourner un résultat.

Une même interface peut être implémentée par un calcul simple, un moteur détaillé ou un adaptateur vers un moteur existant. Une variation qui change la signification des unités, des erreurs ou de l'autorité constitue une nouvelle version de contrat, même si les noms des fonctions restent identiques.

## 4. Composer explicitement les dépendances

L'application possède un manifeste de composition. Voici un exemple de données de conception, à stabiliser dans F00/F01 :

```yaml
composition_version: 1
time_profile: colony-local-v1
capabilities:
  resource_store:
    provider: simple-stock-v1
    required: true
  water_transport:
    provider: network-flow-v1
    required: true
  observed_events:
    provider: local-observation-v1
    required: false
    absence_policy: disabled
  social_relations:
    provider: relation-events-v1
    required: false
    absence_policy: disabled
rules:
  observed-shortage-v1:
    enabled_if_all: [observed_events, social_relations]
    input: observation.shortage
    output: relation.change_proposal
couplings:
  - from: network-flow-v1
    to: simple-stock-v1
  - from: network-flow-v1
    to: local-observation-v1
    enabled_if_all: [observed_events]
  - from: local-observation-v1
    to: observed-shortage-v1
    enabled_if_all: [observed_events, social_relations]
  - from: observed-shortage-v1
    to: relation-events-v1
    enabled_if_all: [observed_events, social_relations]
```

Dans cet exemple conceptuel, `enabled_if_all` active une règle ou une connexion seulement lorsque toutes les capacités nommées sont actives. Sans relations, la conversion sociale et ses connexions sont omises ; sans observations, aucune réaction à une pénurie observée n’est supposée.

Le chargement vérifie versions, unités, champs possédés, contrats requis et éventuels cycles. Deux fournisseurs ne peuvent pas revendiquer simultanément le même stock ou la même position. Une dépendance optionnelle reste conditionnelle : les relations peuvent évoluer sans position spatiale ; la connaissance d'un événement peut provenir d'une liste explicite de témoins plutôt que d'une simulation visuelle.

Une capacité manquante au démarrage et un composant qui tombe en erreur pendant une simulation sont deux situations différentes. La première peut avoir une politique de remplacement prévue. La seconde doit empêcher la validation des mutations incomplètes ; elle ne permet pas de convertir silencieusement le calcul en réussite simplifiée.

| Mode déclaré | Signification | Condition de validité |
| --- | --- | --- |
| Désactivé | Aucun effet de cette famille | Le jeu accepte explicitement cette absence |
| Inerte | L'état existe, sans évolution autonome | Les consommateurs savent que l'état est figé |
| Simple | Un modèle réduit fournit le contrat | Ses hypothèses et limites sont enregistrées |
| Détaillé | Un modèle plus fin fournit le contrat | Les données et budgets nécessaires existent |
| Indisponible | Le fournisseur attendu ne fonctionne pas | Erreur ou reprise contrôlée, pas un mode de jeu implicite |

Pour une partie sauvegardable, les choix de composition nécessaires à la reprise sont conservés ou reconstruits depuis une définition compatible. Un manifeste n’impose pas de sauvegarde à un usage temporaire. La difficulté, les hypothèses du monde ou la granularité ne doivent pas varier discrètement avec la vitesse de l’ordinateur.

## 5. Organiser le temps et les interactions

F01 fournit des instants, des durées, un ordre causal et un ordonnanceur facultatif. Il ne prescrit pas que tous les modules travaillent à la même cadence. Un moteur social peut recevoir trois événements par journée simulée ; un solveur de contact doit parfois avancer par intervalles courts ; une transformation longue peut calculer directement sa prochaine interruption.

Le quantum de 1/120 s est une hypothèse de profil local, pas la plus petite durée de toutes les simulations. Chaque couplage précise les instants d'échange et les erreurs temporelles admissibles. Les solveurs peuvent effectuer des sous-pas ; les applications nécessitant d'autres échelles choisissent une représentation temporelle adaptée. Les conversions entre calendrier, temps de simulation et temps propre d'un mobile restent explicites.

Un intervalle ne peut être franchi si une échéance pertinente impose de s'arrêter avant sa fin : épuisement d'une réserve, arrivée d'une commande, changement de règle ou rupture détectée. Un calcul analytique qui avance d'une journée doit donc annoncer les seuils qu'il sait détecter et ceux qu'il ne représente pas.

Les boucles de dépendance sont traitées selon leur nature :

| Boucle | Traitement |
| --- | --- |
| Réaction après un fait | Événement à un instant causal postérieur ou phase suivante définie |
| Valeurs simultanément dépendantes | Solveur de couplage explicite, tolérance et limite d'itérations |
| Événements sans délai qui se relancent | Règle de terminaison et borne ; diagnostic si dépassée |
| Calculs indépendants | Exécution éventuellement parallèle, restitution dans un ordre défini |

Un bus d'événements transporte des informations. Il ne résout ni la simultanéité, ni les conflits de propriété, ni les transactions. Les règles de couplage possèdent leur propre version et leurs tests.

## 6. Faire une mutation cohérente

Le profil de commandes C01 utilise un identifiant, une origine déclarée, une date logique, des cibles, des paramètres et les révisions attendues des états lus. Un calcul pur ou un appel local sans les garanties de ce protocole n’est pas obligé de devenir une commande C01. Le propriétaire vérifie les préconditions avant tout engagement. Le résultat est soit un refus structuré, soit une mutation validée et les événements qui en découlent.

Pour une opération touchant plusieurs propriétaires, le coordinateur local prépare un ensemble de changements sans les exposer, vérifie les contraintes communes, puis les valide à une frontière unique. Les réservations ont une identité, un propriétaire et des conditions de libération ; une expiration est facultative et doit avoir un exécutant explicite. Dans le protocole de commandes qui conserve des reçus, les répétitions d'une même commande ne consomment pas deux fois les mêmes ressources. La préparation propose les réservations ; leur effet métier n'est publié qu'à l'engagement. Si la préparation échoue, ses propositions et verrous internes sont abandonnés sans disponibilité fantôme. Les réservations d'une activité déjà engagée sont libérées seulement selon le contrat d'annulation de cette activité.

Si le profil conserve un journal de commandes et des événements à diffuser, ils doivent correspondre à la même validation que l’état publié. Une **boîte de sortie** durable peut conserver les événements encore à livrer ; chaque destinataire déduplique leur identifiant. Cela vise une seule application des effets, sans prétendre qu'un transport délivre physiquement chaque message exactement une fois. SQLite est un candidat de stockage transactionnel pour ce regroupement local [S1], sans devenir une dépendance obligatoire des familles.

Cette stratégie n'implique pas que toute dynamique continue soit une grosse transaction de base de données. Le solveur peut travailler en mémoire sur une copie de travail et produire un point validé. Le stockage persistant intervient aux frontières prévues par le profil de reprise.

## 7. Exemple : panne d'une pompe et confiance

Une colonie possède un réservoir, une pompe, un réseau d'eau, des habitants et une institution responsable de l'entretien. Le même montage peut représenter un village avec une roue hydraulique et un conseil local.

1. Une commande d'entretien ou un événement d'usure change l'état de la pompe auprès de son propriétaire. F05 reçoit l'événement confirmé et recalcule les transferts possibles.
2. Le réseau demande les débits au propriétaire des stocks. Il conserve les quantités transférées et comptabilise explicitement pertes et rejets ; un manque d'énergie peut limiter le débit si le couplage énergétique est actif.
3. Le calcul détermine l'échéance d'épuisement ou de rationnement. F01 arrête l'avancement à cette échéance. F06 annule ou suspend les travaux qui ne peuvent plus obtenir leur eau, en respectant les matières déjà transformées.
4. F08 produit des observations pour les personnes ou groupes concernés. Une panne ne devient pas automatiquement un fait connu de toute la société.
5. Une règle de jeu raccordée à F10 interprète l'observation : le responsable était-il connu ? Une promesse existait-elle ? Une réparation a-t-elle été annoncée ? Le moteur relationnel applique un changement contextualisé, daté et explicable.
6. F11 peut déclencher une procédure de remplacement ou de réaffectation si les normes du scénario le prévoient. F09 propose des actions, qui repassent par les commandes validées.

Sans F10/F11, l'eau et les travaux continuent de fonctionner. Sans F05 détaillé, un fournisseur simple peut offrir une capacité journalière assortie d'un contrat différent sur les délais. Une mesure de pénurie ne doit pas produire directement une perte universelle de « bonheur » imposée par le noyau.

```mermaid
sequenceDiagram
    participant C as Coordinateur
    participant R as Réseau et stocks
    participant I as Information
    participant S as Relations
    C->>R: Préparer intervalle jusqu'à échéance
    R-->>C: Propositions et épuisement détecté
    C->>R: Valider à l'instant commun
    R-->>I: Événement identifié de pénurie
    I-->>S: Observations avec portée et provenance
    S-->>C: Proposition de conséquence sociale
    C->>S: Valider selon les règles actives
```

## 8. Remplacer un composant sans arrêter le développement du jeu

La migration porte sur une capacité à la fois. Les fonctionnalités non concernées continuent à utiliser leurs fournisseurs actuels. Aucun chantier n'attend que l'ensemble des familles atteigne sa version finale.

| Étape | Travail | Condition pour avancer |
| --- | --- | --- |
| M1 — Délimiter | Inventorier états, règles, événements, unités et effets du composant existant | Aucun champ faisant autorité ni effet externe oublié |
| M2 — Encapsuler | Placer l'existant derrière le port choisi | Même comportement observable sur les scénarios de référence |
| M3 — Préparer | Définir les conversions utiles ; écrire export/import si l’état doit être conservé, ou une reconstruction annoncée | Migration répétable selon le profil ; pertes et incompatibilités explicites |
| M4 — Comparer | Exécuter le nouveau fournisseur sur une copie, sans effet réel | Différences expliquées selon le contrat numérique |
| M5 — Basculer | Préparer à une frontière cohérente ; conserver l’état nécessaire au retour, puis changer de fournisseur | Validation des invariants et retour adapté à l’état conservé |
| M6 — Consolider | Garder les sauvegardes utiles lorsqu’elles existent et retirer progressivement l’adaptateur | Recette et compatibilité requises par le profil terminées |

Le mode de comparaison en parallèle reçoit les mêmes commandes et données d'entrée, mais ne publie aucun événement de jeu, ne débite aucune ressource réelle et ne livre aucune commande externe. Les écarts ne sont pas tous des défauts : une correction peut être légitime si elle est justifiée et acceptée. Une trajectoire flottante n'a pas nécessairement une égalité bit à bit ; le profil de conformité fixe la comparaison.

Le point de reprise conserve les faits nécessaires au profil choisi : état faisant autorité, définitions compatibles, références encore utilisées, chronologie et effets à livrer que le jeu garde. Une intention peut être abandonnée ou reconstruite si le contrat le permet. Une réservation conservée doit rester cohérente avec la disponibilité des ressources ; une annulation décidée à la reprise doit être explicite. Les caches, positions intermédiaires calculées et traces de diagnostic n’ont pas à être enregistrés. Copier seulement les positions visibles ne suffit pas lorsqu’une autre donnée continue d’influencer les effets que l’on veut reprendre.

Un retour après échec restaure ce point avant de reprendre l'ancien fournisseur. Une reprise ne doit pas rejouer des effets externes déjà livrés ; la boîte de sortie et les accusés de traitement font partie du contrôle. Si la transformation de données est irréversible, on revient à la sauvegarde antérieure, pas à une conversion inverse inventée.

## 9. Application au Vaisseau et au Germe

Pour **Le Vaisseau**, la première frontière concerne les repères, cellules, interfaces et objets ; les systèmes de vol et de contact peuvent suivre séparément. Les calculs de gravitation, d'accélération du repère, de rotation et d'appui doivent conserver leur distinction. Le temps propre et le temps inertiel restent deux grandeurs explicitement reliées. Un habitat posé sur un astre ne doit pas hériter du traitement d'un référentiel en chute libre. Les fonctions existantes et leurs tests fournissent des cas de comparaison, sans imposer au noyau les catalogues, budgets, orientations de vaisseau ou classes d'interface graphique.

Pour **Le Germe**, un caisson de 6 m devient un assemblage nommé qui peut exposer ses cellules et interfaces. Si l'ancienne sauvegarde ne contient pas la disposition des canalisations, une migration ne peut pas prétendre l'avoir retrouvée. Elle doit conserver une représentation abstraite compatible ou appliquer un aménagement conventionnel identifié, daté et validé par les règles du produit. Le zoom ne régénère pas l'assemblage.

Un jeu médiéval sert de seconde épreuve : cellule, mur, réserve, travail, personne et relation gardent le même sens contractuel, tandis que leurs données de définition changent. Une simulation sociale sans carte sert de troisième épreuve à l'indépendance des familles.

## 10. Recette d'une application prête à migrer

La recette vérifie les capacités effectivement activées : fonctionnement sans fenêtre ni GPU ; absence prévue d’une famille optionnelle ; panne avant publication ; comparaison de cadences d’affichage si un rendu existe. Reprise au milieu d’un travail, refus d’une commande périmée, déduplication d’événement et boucle de couplage se testent lorsque le profil les expose. Une fonction pure ne demande pas une campagne de reprise d’activité durable.

Le critère final est concret : **un composant peut être remplacé derrière son contrat, avec des différences explicables et sans second propriétaire des faits**. Prévoir cette frontière dès le premier prototype coûte moins que convertir plus tard des classes du jeu qui mélangent rendu, règles, calculs et sauvegarde.

## Source technique

- **S1 — SQLite, transactions :** [SQLite Is Transactional](https://www.sqlite.org/transactional.html), consulté le 26 décembre 2026. Cette source documente les garanties du stockage ; les frontières de mutation et la boîte de sortie ci-dessus sont des choix d'architecture proposés pour le projet.

## Raccord disponible : une proposition mécanique sans deuxième pose

[C04a](C04A_MECANIQUE_ELEMENTAIRE.md) peut remplacer le calcul de vitesse d’un jeu sans lui imposer un nouveau propriétaire des positions. L’hôte fournit l’identifiant, la masse, la vitesse, le repère et les contributions de l’intervalle. Le résultat conserve l’état d’origine et propose un nouvel état mécanique ainsi qu’un déplacement.

Le point d’adaptation suivant est l’admission du trajet. L’hôte doit préparer ensemble la position candidate et la vitesse candidate, puis publier seulement si les contrôles requis aboutissent. Il ne met pas à jour la vitesse avant de découvrir que le volume ne peut pas se déplacer. C02d fournit un contrôle de segment linéaire ; les appuis et réactions demandent leur modèle propre. Une durée refusée n’est pas annoncée accomplie. Les règles de ressources doivent être composées avant toute affirmation de consommation ou de conservation énergétique.

L’affichage lit les états publiés. Afficher moins souvent ne réduit pas le nombre de pas mécaniques et dessiner plus souvent ne crée aucune force. Le pas de placement de 0,5 m reste indépendant des déplacements continus calculés, et un grand objet conserve son identité unique.

## Raccord disponible : l’appui et la publication commune C04b

Le [profil C04b](C04B_APPUI_ET_DEPLACEMENT.md) fournit cette première composition pour des volumes entiers. `MechanicalWorld` possède les vitesses et son instantané d’occupation ; `GraphicMechanics` choisit la scène comme source des poses et prépare sa projection commune avec les états mécaniques. L’hôte choisit l’un de ces parcours et évite de laisser deux contrôleurs écrire simultanément le même objet.

Un pas accepté ne signifie pas que tous les autres corps ont avancé. Cette API traite un corps avec les autres occupations figées ; un calendrier ou un solveur simultané relève d’une orchestration ultérieure. Le champ et les impulsions sont fournis pour chaque intervalle. Une impulsion livrée deux fois est demandée deux fois : les identités d’événement et la reprise durable restent chez l’hôte.

Le résultat `resting` peut aider l’hôte à interrompre les demandes tant que leurs entrées pertinentes restent inchangées. Ce n’est pas un abonnement automatique aux forces, au plan ou aux mouvements de voisins. La caméra ne participe pas à cette décision. Un objet masqué dans la scène conserve sa mécanique, et une modification de masse reste une déclaration de l’hôte qui nécessite sa propre politique de transfert matériel.

## Raccord disponible : une réserve locale avant les processus consommateurs

[C05a](C05A_STOCKS_ET_TRANSFERTS.md) permet au jeu de déclarer ses réserves et de préparer une répartition sans importer les réseaux ou la mécanique. Il réunit les contenants concernés sous un seul propriétaire de quantité. Un déplacement d’objet physique et un transfert de contenu sont deux actions distinctes : aucune position ni masse de réservoir ne découle du seul registre.

Pour préparer un futur équipement consommateur, le jeu sépare la demande, le stock disponible, le modèle de conversion et l’effet demandé. Le stock C05a ne délivre qu’un transfert conservatif entre contenants compatibles. Il n’autorise pas encore un carburant à devenir poussée ou chaleur. La conversion devra déclarer ses produits, pertes et domaines, puis publier ses bilans avec l’effet accepté.

La composition doit décider d’un engagement commun avant de modifier ses propriétaires. Préparer séparément un transfert et un pas mécanique peut être une étape de ce protocole ; engager l’un puis découvrir le refus de l’autre ne doit pas être présenté comme atomique. Aucune commande externe ni réservation n’est produite par une simple préparation de plan C05a.

## Remplacer progressivement une livraison d’information — C03b

Un jeu peut conserver ses identifiants, ses personnages et son horloge, puis introduire d’abord les assertions et avis comme données. Il choisit si son ordonnanceur appelle le modèle de réception ou si `NoticeDelivery` possède une file locale. Le premier choix garde la responsabilité de la date chez l’hôte ; le second fournit la reprise cohérente du transit et du reçu. Une vue d’agent reçoit seulement les avis arrivés, tandis que sauvegardes et inspection de file restent réservées à l’hôte.

Avant d’activer un effet, faire circuler les avis avec une règle absente. La comparaison porte sur les dates et les identités reçues. Pour activer ensuite une influence relationnelle, déplacer l’autorité de la donnée concernée dans l’état composé ou établir un véritable protocole de publication commun. Appliquer le reçu à un second propriétaire après coup ne rend pas les deux changements atomiques. L’adaptateur fourni conserve réception et état relationnel dans un propriétaire ; C03a reste autonome pour les autres usages. Le [guide C03b](C03B_AVIS_DIFFERES.md) donne les exemples et les formats.

Les règles C04c.1 suivent la même discipline : un jeu expose sa pose faisant autorité et prépare un segment daté à durée imposée ou vitesse maximale. Le calcul propose une position ; il n’écrit pas dans la scène. Le profil facultatif [C04c.4](C04C4_ADMISSION_SPATIALE.md) valide chaque portion parcourue avant publication. Le moteur générique ne reçoit pas une deuxième position concurrente, et son introduction n’attend ni un agent autonome complet ni la migration des relations.


## Introduire un calcul de déplacement daté — C04c.1

Commencer par un segment connu du jeu : lire départ, destination et date dans les unités et le repère choisis, puis construire un plan avec `noyau.locomotion`. Comparer ses positions aux résultats du fournisseur existant à quelques dates utiles. Aucune boucle de jeu ni fenêtre n’est requise pour cette première comparaison ; le [guide](C04C1_DEPLACEMENTS_DATES.md) donne quatre exemples autonomes.

Une règle `DurationRule` s’utilise avec les tics logiques de l’hôte. Une règle `SpeedRule` exige la conversion secondes/tics et une vitesse dans l’unité des coordonnées par seconde. Changer de mètres en centimètres nécessite de convertir les points et le paramètre de vitesse ; partager seulement la même valeur numérique changerait le mouvement. Les transformations de repères et conversions d’unités restent explicites.

Choisir ensuite une frontière de publication adaptée : la position calculée est une proposition à l’instant demandé. Si l’environnement exige des contrôles d’occupation, il faut vérifier le trajet entre l’état réellement engagé et la proposition, avec les versions et budgets du fournisseur retenu. Interroger seulement la destination ne suffit pas à vérifier un passage. C04c.1 n’effectue pas encore ce raccord et ne fournit pas un reçu d’exécution.

Un changement de consigne repart de l’état réellement atteint à son instant déclaré. Une interruption, un obstacle découvert ou une ressource manquante ne doit pas laisser publier plus tard une ancienne proposition. C04c.2 fournit le calcul du parcours et C04c.3 son contrôleur interruptible ; l’admission bloquante du trajet est fournie séparément par [C04c.4](C04C4_ADMISSION_SPATIALE.md). Le jeu peut conserver son exécuteur pendant qu’il remplace uniquement le calcul de segment.

## Introduire un parcours sans imposer sa sauvegarde — C04c.2

Le jeu fournit une suite de destinations et d’attentes à `noyau.routes`, avec une règle commune et des réglages par étape si nécessaire. Il peut comparer les positions prévues à son système existant, puis réutiliser ce calcul derrière le même propriétaire de pose. Une consultation ne publie aucune position et ne contrôle pas les obstacles. C04c.3 propose maintenant une exécution facultative ; le raccord spatial facultatif est fourni dans [C04c.4](C04C4_ADMISSION_SPATIALE.md). Le [guide C04c.2](C04C2_PARCOURS_ET_ATTENTES.md) fournit les exemples exécutables.

Choisir ensuite ce que le jeu veut conserver. Un déplacement décoratif peut rester temporaire. Un itinéraire prévu peut être recalculé depuis une destination et une politique connues. Un parcours dont la définition doit rester identique peut être exporté par ses seules entrées ; ses segments et index temporels sont reconstruits. Aucun de ces choix ne demande de sauvegarder les positions de toutes les images ou un journal de toutes les consultations.

Cette simplification ne modifie pas rétroactivement les conséquences déjà conservées. Si le départ a consommé une ressource ou retenu une réservation, la reprise choisit explicitement de poursuivre, d’annuler ou de reconstruire l’action en cohérence avec cet état. La bibliothèque n’impose pas une politique unique à tous les jeux ; l’application précise ce qu’elle veut retrouver et les pertes qu’elle accepte. Les garanties des composants C01/C03b restent inchangées lorsqu’ils sont utilisés.

La capacité de mémoire et celle d’export sont distinctes : `max_steps` limite le parcours admis par l’hôte ; le codec borne une définition exportée. Un refus d’export n’a aucun effet sur le parcours en mémoire. Les petits enregistrements des segments C04c.1 restent validés à leur construction ; le coût de cette validation est distinct d’une sauvegarde automatique.

## Introduire une exécution interruptible — C04c.3

[`RouteExecution`](C04C3_EXECUTION_ET_INTERRUPTION.md) fournit maintenant le cycle d’exécution d’un parcours en espace non contrôlé : démarrage, avance, pause, reprise, arrêt et remplacement de consigne. Il ne faut pas l’ajouter à côté d’un autre propriétaire de position en laissant les deux avancer le même objet.

| Situation du jeu | Intégration utile | Condition de publication |
| --- | --- | --- |
| Nouveau mobile sans propriétaire existant | Le contrôleur tient sa position, sa date et sa progression | Présentation et autres vues lisent `state` et en dérivent leurs données |
| Jeu qui possède déjà une pose cohérente | Garder cette autorité et adopter d’abord le calcul pur C04c.1–2 | Le jeu continue de publier la position selon son contrat existant |
| Migration du propriétaire vers C04c.3 | Transférer l’autorité, ou construire un adaptateur commun pour les états réellement couplés | Une seule validation rend le nouvel état autoritaire visible ; deux engagements successifs ne suffisent pas |

Le premier raccord concret peut rester petit : associer l’identifiant du mobile chez l’hôte à un contrôleur, lui fournir les étapes et la règle choisies, puis appeler `advance` aux dates décidées par la simulation. Un adaptateur de rendu lit la position publiée et la convertit dans le repère visuel. Il ne déclenche pas d’avance depuis une simple lecture, et l’interpolation d’image ne devient pas une nouvelle position du monde.

L’application peut préparer une commande avec `prepare_*`, inspecter `plan.before` et `plan.after`, puis l’engager si la décision reste valable. Une commande datée prépare l’avance et sa transition ensemble ; une validation tardive refusée ne publie pas l’avance seule. `expected_revision` protège une décision extérieure issue d’une lecture plus ancienne. Une autre mutation invalide le plan ; il faut alors décider à nouveau depuis l’état courant. L’hôte sérialise les appels. La répétition du même plan reste sans effet uniquement tant que son résultat est encore courant ; ce mécanisme ne remplace pas un protocole réseau.

Un remplacement part de la position atteinte à sa date déclarée. Une pause conserve le parcours et le temps déjà consommé, y compris pendant une attente ; la reprise réutilise ces données. La scène peut continuer à se dessiner pendant ce temps sans faire progresser le parcours. La date d’arrivée reste distincte d’une consultation plus tardive du contrôleur.

La reprise est un choix de l’hôte. S’il abandonne la consigne à la fermeture du jeu, position et date suffisent pour créer un contrôleur `idle`, avec l’horloge correspondante. S’il veut poursuivre exactement l’exécution locale, l’adaptateur séparé exporte le parcours actif et le temps consommé. La restauration crée une nouvelle instance : les plans préparés avant elle doivent être abandonnés. Ces deux politiques conservent leurs effets et engagements externes selon les règles de l’application ; elles ne restaurent pas une scène ou un stock par elles-mêmes.

Le critère de passage de cette intégration est observable : une lecture graphique laisse l’état intact ; une pause ne consomme aucun temps du parcours ; un remplacement utilise la position atteinte ; une préparation périmée ne déplace rien ; un choix explicite de reprise retrouve soit l’exécution, soit une position sans intention. Ces scénarios se vérifient sans GPU. Aucun adaptateur C04c.3 pour l’atelier existant n’est livré dans ce lot.

C04c.4 fournit maintenant le contrôle bloquant des portions parcourues, y compris entre deux dates éloignées. Attacher explicitement le contrôleur au monde d’occupation via `SpatialRouteExecution` ; la position exacte possède une enceinte métrique dérivée d’une ancre, non une seconde pose librement modifiable. Préparer puis publier son résultat cohérent, ou conserver tout l’état précédent. Les obstacles sont fixes pendant l’opération ; l’hôte synchronise les changements de monde à la frontière atteinte. Pour un profil qui exige l’évitement de foule, des réservations de passage ou des effets intermédiaires consommant une ressource, ce profil reste insuffisant. Voir le [guide](C04C4_ADMISSION_SPATIALE.md).


## Ressources : capacités utilisables séparément

[C05a](C05A_STOCKS_ET_TRANSFERTS.md) conserve les quantités ;
[C05b](F05_1_RESEAUX_A_CAPACITE.md) calcule un transport sous capacités ;
[C05c](C05C_RESERVATIONS_LOCALES.md) ajoute les engagements et la disponibilité.
Un client qui réserve choisit `ReservationBook` comme état courant et soumet tous
ses transferts à ce registre. Son `StockBook` est une vue immuable, pas une seconde
autorité modifiable. Le réseau reçoit des limites d'offre, propose des transferts,
puis le registre vérifie les engagements avant publication.

Le modèle minimal peut être un compte abstrait. La géométrie des contenants,
les équipements, les droits économiques et les activités ne sont ajoutés que
lorsque le jeu utilise leurs effets. Un objet conservé en une pièce peut référencer
un seul stock ; ni les quanta de ressource ni la grille de placement ne l'obligent
à devenir une collection de cellules simulées.

Pour un coût et un effet, le guide C05c propose un exemple exécutable d'état hôte
composé. La construction du résultat est entièrement privée ; l'hôte vérifie
l'instantané d'origine et adopte une référence unique. Un callback ne doit pas
modifier un moteur externe au milieu de cette préparation. Ce schéma ne rend pas
atomiques deux appels `commit` successifs à des contrôleurs déjà propriétaires.

Choisir une sauvegarde exige de décider ensemble du sort des stocks, des
réservations et des activités. Abandonner l'intention et son reliquat est un choix
valide ; oublier l'allocation tout en conservant une activité supposée garantie
ne l'est pas. Les tickets C05c sont locaux, à reconstruire et à rattacher aux
activités lors d'une reprise propre au client ; aucun format de reprise C05c
ou mécanisme d'échéance automatique n'est encore fourni.

## Transformer et relier le coût à son effet — C05d

Adopter progressivement les trois couches du [guide C05d](C05D_TRANSFORMATIONS_ET_EFFETS.md) : d’abord comparer les résultats de recettes pures avec le calcul existant, ensuite raccorder les allocations si elles existent, puis transférer l’autorité du coût et de l’effet dans un `ResourceState` lorsque le client peut publier cet ensemble d’un seul geste.

Le catalogue fournit des définitions immuables de recettes et de règles. Une occurrence choisit ses ports, ses frontières et son multiplicateur. Toute donnée qui décide de la validité de l’effet appartient à la charge courante, ou à une définition immuable explicitement liée. Si le choix de recette dépend de la charge, la règle revalide cette condition ; le sceau d’un plan de stock ne protège pas une condition extérieure.

Une commande prépare le plan de ressources depuis `current.resources`, puis `current.prepare(plan, rule=..., payload=...)`. En succès, l’hôte remplace `current` par `current.commit(proposal)`. Les vues lisent ensuite cet état. La règle reçoit des copies des charges et ne publie rien ailleurs. Une mutation concurrente invalide le plan composé ; l’hôte sérialise la vérification et l’adoption, sans déduire une synchronisation de la seule immuabilité.

Pour un client dont la mécanique ou l’économie demeure un propriétaire mutable indépendant, conserver ses frontières actuelles et utiliser d’abord la préparation comme comparaison. Deux engagements successifs ne deviennent pas atomiques. Une adaptation spécifique devra réunir les faits effectivement couplés ; elle ne bloque pas les autres briques du jeu. Les échanges extérieurs décrits par une recette ne déclenchent aucun envoi et n’autorisent aucun débit distant.
