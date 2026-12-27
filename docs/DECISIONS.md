# Décisions, hypothèses et points ouverts

**Registre initial — 26 décembre 2026.** Les décisions du demandeur priment. Les choix détaillés ci-dessous sont distingués des hypothèses techniques à éprouver. Ce registre ne présente pas un plan comme une réalisation.

## Décisions exprimées par Quentin

| ID | Décision | Motif et effet |
| --- | --- | --- |
| D01 | Constituer une bibliothèque généraliste de briques, objets ou processus | Réutilisation entre jeux, époques et simulations, au-delà d’un bac à sable de génération |
| D02 | Donner au noyau une architecture indépendante du Vaisseau | Il doit remplacer à terme les services concernés du Vaisseau ; les jeux sont des clients et épreuves |
| D03 | Fonctionner avec très peu de GPU, sur Chromebook | Le chemin minimal de simulation et d’inspection doit être CPU ; pas d’accélérateur requis |
| D04 | Inclure des familles non physiques, notamment relations et société | Elles doivent exister seules et pouvoir être reliées selon le contexte |
| D05 | Traiter le temps comme un déterminant commun sans rythme unique | Animation, déplacement, travail, événements et calendrier ne partagent pas nécessairement leur cadence |
| D06 | Prévoir une granularité fine et des assemblages pratiques | Tuiles de 1 m ou 0,5 m envisagées ; conduites sous-cellule ; caissons préfabriqués sans blocage du détail |
| D07 | Préparer d’autres langages et des usages hors navigateur | Modèles, formats et interfaces indépendants de la présentation |
| D08 | Publier README, arbre, plans et marches à suivre dans le nouveau dépôt GitHub | Le dépôt est la référence des documents techniques ; Notion conserve décisions et pointeurs |
| D09 | Représenter les éléments qui exercent une influence, y compris par des états non affichés, et rattacher chaque effet à une origine déclarée | Éviter les ressources, changements et dépendances implicites ; une source initiale ou extérieure peut être une frontière explicite du modèle |
| D10 | Développer d'abord les briques généralistes ; introduire progressivement les applications au Vaisseau et à un village médiéval de gestion | Ces projets clients éprouveront l'indépendance au moment approprié ; ils ne déterminent ni les premiers objets, ni l'API du socle, ni les livrables immédiats |
| D11 | Partager les propriétés et le sens des effets entre domaines, puis spécialiser les capacités et leurs conditions d'emploi | Une même grandeur conserve son sens quel que soit son producteur ; les conditions de production, de transport et de compatibilité restent explicites |
| D12 | Rendre le dépôt public pour permettre l'exécution des CI | Changement effectué par Quentin le 26 décembre 2026 ; la visibilité ne tranche pas le choix d'une licence |
| D13 | Une branche par microprojet, puis livraison et fusion des lots vérifiés | Séparer les responsabilités et conserver une reprise concrète de chaque capacité |
| D14 | Choisir des conventions utilisables pour construire et jouer | La bibliothèque fournit des choix par défaut ; elle ne poursuit pas une exploration ouverte de toutes les possibilités procédurales |
| D15 | Conserver les définitions et expliciter leurs rôles et leurs liens | Adressage, objet métier, ressource graphique et vue sont distincts ; une maille de 0,5 m ne subdivise pas obligatoirement un grand objet |
| D16 | Les outils calculent les valeurs dérivées et réutilisent ce qui reste valide | Calcul à la création ou au changement des entrées ; pas de simulation systématique de chaque partie à chaque image |
| D17 | De nombreux éléments d’un jeu peuvent être simplifiés ou ne pas être sauvegardés | Choisir le modèle utile et les faits à conserver ; reconstruire les caches ; ne pas imposer un historique exhaustif ou une reprise durable à chaque brique |

D01/D03/D04/D07/D08 proviennent de la demande du 26 décembre 2026 dans ce projet. D02/D05/D06 reprennent aussi les échanges précédents et la ratification enregistrée dans [35m, §13.2–13.3](https://app.notion.com/p/44070f92670b8163b401df1a775ce9c2).

D09/D10/D11 consignent les précisions du 26 décembre 2026 dans la conversation du projet. D10 intègre la correction ultérieure de Quentin : les briques applicatives viennent **au fur et à mesure**, après les fondations nécessaires. La représentation d'une influence n'impose ni un objet visible ni une simulation atomique. Sa portée pratique est précisée dans [Causalité et provenance](CAUSALITE_ET_PROVENANCE.md).

## Choix proposés dans ce cadrage

| ID | Proposition | Raison | Révision possible |
| --- | --- | --- | --- |
| P01 | 18 familles, avec sous-familles et capacités | Frontières explicites, notamment entre information, décision, relation et institution | Fusion/scission si les premières briques montrent un meilleur découpage |
| P02 | F00 réduit ; ordonnanceur F01 substituable par celui de l’hôte | Autonomie réelle et intégration progressive | Affiner les contrats à partir de deux usages indépendants |
| P03 | Python et bibliothèque standard comme première référence | Lisibilité, essais locaux, absence de dépendances lourdes | Mesurer puis porter les calculs qui le justifient |
| P04 | Un propriétaire par fait ; commandes et engagement coordonné | Éviter doubles stocks, dépenses, effets et états contradictoires | Implémentations de stockage différentes possibles sans changer le sens |
| P05 | Coordinateur futur dans un seul processus, après un protocole éprouvé chez un propriétaire | C01a livre une file d’échéances, C01b un propriétaire facultatif et C01c leur reprise commune ; la coordination de plusieurs propriétaires métier demeure distincte | Distribution seulement sur besoin et protocole distincts |
| P06 | Profils E/N/S de reproductibilité | Séparer exactitude discrète, tolérances numériques et équivalence statistique | Chaque capacité déclare son propre domaine testé |
| P07 | Console/import sans interface, rendu logiciel facultatif | Satisfaire la contrainte CPU ; ne pas bloquer les moteurs sur le choix graphique | Choisir le client natif après essai sur cible |
| P08 | Fonctionnement local et hors ligne par défaut | Limiter dépendances et faciliter les tests ; aucune IA nécessaire aux effets de base | Adaptateurs réseau/IA facultatifs, sans dépendance de chargement |
| P09 | Éprouver chaque primitive par des cas abstraits ; introduire cellules et relations sans carte lorsque leurs contrats sont prêts | Détecter les dépendances spatiales ou d'univers cachées sans anticiper les composants d'un jeu | Conserver la diversité des usages ; avancer les applications seulement au rythme des capacités disponibles |
| P10 | Migrations capacité par capacité, sans suppression immédiate | Maintenir les jeux fonctionnels pendant le développement | Bascule après contrats, conversion, comparaison et reprise |

Ces choix ne sont pas présentés comme des demandes supplémentaires imposées par Quentin. Ils constituent la réponse technique proposée à son mandat.

## Précision de portée — 26 décembre 2026

Le travail initial porte sur les responsabilités communes : identités, grandeurs, temps, causalité, propriété des états et composition. Chaque contrat reçoit seulement les données utiles à cette responsabilité. Il n'est pas nécessaire de créer immédiatement une infrastructure de provenance complète, toutes les propriétés physiques ou tous les consommateurs possibles.

L'origine d'un effet doit pouvoir être désignée et les règles qui le produisent doivent être explicites. Le niveau d'historique conservé, l'instrumentation et le détail interne sont des choix distincts. Un état agrégé peut être suffisant si sa signification, ses limites et ses interfaces sont documentées. Les clients applicatifs interviendront comme épreuves progressives, sans dépendance de la bibliothèque envers leurs catalogues, technologies ou règles de gestion.

## Hypothèses à éprouver

- **H01 — Grille initiale de 0,5 m**, comparée à 1 m ; dimensions d’objets et interfaces indépendantes, données creuses. Acceptée comme point de départ antérieur, pas optimum mesuré.
- **H02 — Quantum logique initial de 1/120 s** dans un profil de petit jeu animé ; autres résolutions autorisées selon les échanges. Aucun calcul global à 120 Hz.
- **H03 — Cadences indicatives** de rendu vers 60 Hz, physique locale à un pas adapté, décisions à événements/rythmes plus lents. Ce sont des points d’essai, pas des exigences du Chromebook.
- **H04 — Nim pour certaines boucles mesurées**, liaison native par lots si nécessaire ; pas de traduction intégrale simultanée.
- **H05 — JSON strict pour les premiers échanges**, SQLite comme adaptateur possible ; formats binaires ultérieurs selon mesure.

Une décision de modèle ou de fidélité est enregistrée. Elle ne varie pas silencieusement avec la charge CPU, la caméra ou la présence d’une fenêtre.

## À trancher au bon moment

Avant distribution : licence et droits de réemploi. Avant stabilisation des API C01 : retours des premières briques autonomes, mesures de coût des copies et de la rétention, compatibilité des formats et capacités nécessaires à leur évolution. La convergence file/propriétaire est fournie par C01c dans un profil borné ; elle ne stabilise pas à elle seule ces API. Avant annonce d’un budget de confort sur Chromebook : mesures réelles sur cette cible, dépendances adaptées à ARM64 et coût d’installation. Le profilage de la référence et les corrections algorithmiques peuvent commencer sur l’hôte de développement ; leurs résultats restent distincts de cette qualification. Avant bascule d’un client : matrice de compatibilité et données non convertibles.

Aucun choix de GPU, moteur graphique généraliste, moteur de physique externe ou service IA n’est nécessaire pour commencer C01.

## Choix d’implémentation expérimentaux de C01a

Le 26 décembre 2026, la première tranche adopte Python 3.12 minimum, les identités opaques à espace de noms, les entiers de contrat bornés sur 64 bits, les quantités rationnelles exactes et un codec JSON strict versionné. Les entiers de grande plage s’échangent comme chaînes décimales. Une horloge est logique ; sa conversion en secondes est facultative et aucune cadence n’est imposée. L’exécution et les tests utilisent seulement la bibliothèque standard ; la construction facultative d’un paquet utilise `setuptools`.

La file d’échéances expose une préparation sans mutation et une confirmation vérifiée sur sa propre révision. Cette confirmation signifie livraison par la file, pas engagement d’un effet chez un consommateur. Les enregistrements annulés et livrés restent mémorisés dans des limites déclarées ; le prototype refuse la saturation plutôt que d’effacer silencieusement les identités déjà utilisées. Les choix détaillés et les limites sont dans [C01a](C01A_FONDATIONS.md).

Ces choix ont été introduits dans l’API expérimentale `0.1.0a1`, sans statut de standard définitif ni de validation sur Chromebook. Les tranches suivantes de C01 sont décrites ci-dessous. Les briques applicatives et les deux projets clients restent différés selon D10.

## Choix d’implémentation expérimentaux de C01b

La tranche `0.1.0a2` ajoute un protocole de commande et un propriétaire facultatif, indépendant de l'horloge. Une capacité est une fonction définie par l'hôte ; le noyau ne fournit ni langage universel de modification de champs ni catalogue d'objets de jeu. Un modèle déclare ses capacités versionnées et un validateur d'état. Les fonctions doivent dépendre uniquement de l'état, de la commande et de définitions immuables versionnées ; toute configuration mutable qui influence les effets appartient à l'état ou aux entrées.

La commande désigne sa cible, sa capacité, sa version, sa révision attendue et son origine. La publication remplace ensemble l'état, la révision et le reçu accepté. Une répétition exacte retrouve ce reçu avant de vérifier la révision actuelle ou la saturation de la rétention. Une identité déjà acceptée ne peut plus recevoir une autre enveloppe. Un refus métier ne change pas l'état et ne réserve pas l'identité ; la révision compte les acceptations, pas le temps écoulé.

Le choix d'une rétention finie sans éviction évite de promettre une déduplication après oubli. Le profil initial conserve tous les reçus acceptés depuis la révision zéro. Les limites en nombre et celles du codec bornent l'instantané entier ; la saturation est explicite. Le compactage et le stockage durable restent des capacités futures, dont les garanties devront être définies séparément.

La reprise vérifie le manifeste du modèle, l'état courant et la cohérence structurelle des reçus. Les fonctions sont fournies par l'hôte et ne sont pas sérialisées. Leurs versions déclarées ne prouvent ni leur pureté ni leur identité effective ; l'instantané ne reconstitue pas les états historiques. L'atomicité se limite à un propriétaire en mémoire, avec appels sérialisés par l'hôte. L'accusé de livraison dans la file C01a, les entrées/sorties externes et les autres propriétaires ne participent pas à cet engagement.

Ces limites ont motivé la tranche [C01c](C01C_LIVRAISON_ET_REPRISE.md) : établir une frontière de reprise commune avant d'introduire des couplages plus larges. Les contrats et les cas d'usage restent abstraits conformément à D10. Voir [C01b](C01B_COMMANDES.md) pour l'API et les erreurs distinguées.

## Choix d’implémentation expérimentaux de C01c

La tranche `0.1.0a3` compose une file et un seul propriétaire métier, sans modifier leurs contrats autonomes. La composition clone des états initiaux vierges et possède ensuite ses états privés. Une commande complète est figée dès la planification, y compris sa révision attendue. Un identifiant associe exactement une échéance à une commande ; le traitement ne corrige jamais silencieusement une précondition devenue périmée.

Deux opérations explicites sont conservées : traiter puis acquitter. Cette séparation permet d'éprouver une véritable reprise après acceptation, avant confirmation de la livraison. Au plus un résultat est en cours. Les acceptations restent chez le propriétaire ; les refus sont conservés par la composition. Un refus est terminal pour cette livraison après acquittement : une autre tentative utilise une nouvelle identité. Les erreurs de protocole et exceptions restent des échecs sans publication, et ne sont pas transformées en refus ordinaires.

La publication porte sur un ensemble cohérent de protocole. Pendant l'en-cours, l'état peut inclure l'effet d'une échéance dont le temps n'est pas encore acquitté. Les lectures exposent les deux informations ; elles ne présentent pas cet état comme un état global à la seule date du curseur de la file. L'acquittement avance seulement jusqu'à l'échéance ; une avance sans événement est une opération distincte, refusée si une échéance doit être traitée ou si un résultat attend son acquittement.

Les imports vérifient les liens entre commandes, résultats, statuts et révisions en plus des sous-instantanés. Avant publication d'un résultat, la composition valide aussi le document qui existera après son acquittement. Les autres mutations étant bloquées pendant cet en-cours, cette vérification prévient un effet engagé dont l'acquittement serait rendu impossible par le budget JSON commun. Une enveloppe de budget distincte réserve également l'allongement des statuts et compteurs de la file dans le document composé. Elle ne représente pas un état importable. Du point de vue du budget JSON, cette réserve permet encore d'annuler une entrée ou d'avancer sur un intervalle vide après la dernière admission possible ; elle ne promet pas qu'un futur résultat métier arbitraire tiendra dans le plafond.

Ce profil est séquentiel, borné et sans éviction. Il ne garantit pas la persistance d'un fichier après arrêt brutal, la pureté du code de l'hôte ou une transaction entre plusieurs propriétaires métier. Il complète le périmètre minimal de référence C01, sans valider le coût sur Chromebook ni imposer cette composition aux autres briques.

## Corrections issues de la revue de conception

La revue de ce lot a précisé : lecture sans avance implicite ; recalcul des propositions quand une frontière est détectée plus tôt ; acquisition des réservations seulement à l’engagement ; fournisseurs minimaux pour éprouver l’autonomie ; protection de l’ordre causal lors d’arrondis ; compression ludique compatible avec énergie et puissance ; politique mécanique pour les changements de masse ; différence entre congestion simulée et charge CPU ; différence entre transaction immédiate atomique et opération métier durable.

Ces corrections sont des améliorations des contrats, pas des bugs déjà corrigés dans un moteur existant.


## Traitement de la critique indépendante — C01d

La [branche de critique](https://github.com/ThomasValbret/noyau-universel/blob/52cee380d58269473045c601b6d29dbdc03fc411/analyses/c01/README.md) examine la référence C01c `f66fe49`. Ses observations ont été confrontées au code ; elles ne sont pas toutes assimilées à des défauts ni automatiquement adoptées comme de nouvelles demandes de Quentin. Le [compte rendu C01d](C01D_CORRECTIONS_ET_INSPECTION.md) distingue corrections, comportements conservés et travaux futurs.

La version expérimentale `0.1.0a4` exige les types de valeurs canoniques exacts aux frontières. La classe Python ne fait pas partie du format d'identité ; accepter un sous-type dont l'égalité diffère après restauration créait un défaut de déduplication et de reprise. Le refus explicite conserve le sens du contrat sans effacer silencieusement une spécialisation locale. Les schémas filaires restent en version 1. Un historique ambigu n'est ni fusionné ni réparé par supposition.

L'import contrôle les bornes nécessaires de révision propres à l'historique complet. La composition ajoute la contribution de chaque acquittement individuel. Ces contrôles renforcent la cohérence structurelle ; ils ne prouvent pas l'authenticité d'une histoire métier.

L'inspection de progression est pure et n'exporte pas l'historique. Elle expose la prochaine entrée et les blocages connus. Une frontière acquittée, une absence momentanée d'entrée et une phase dont tous les producteurs ont terminé sont trois faits distincts. La file conserve l'ordre `(tic, phase, rang)` ; la convention de clôture reste à la composition hôte qui en a besoin.

Les mesures confirment un coût lié aux reconversions répétées de l'historique. Ce chemin reste le témoin de comportement avant optimisation de l'exécution et des budgets. La rétention sans éviction, les plafonds du codec et le refus explicite de saturation sont conservés. Augmenter des plafonds ou oublier des reçus ne résoudrait pas les garanties de coût et de rejeu. Aucun débit Chromebook n'est annoncé.

Les lots C02/C03 sont réduits à des preuves autonomes : adresse et interface ; nomenclature statique ; occupation explicite ; lien dirigé avec inconnu distinct de zéro ; puis notification différée. Les dépendances de transactions et d'horloge deviennent conditionnelles aux capacités qui en ont réellement besoin. Un propriétaire doit couvrir l'invariant qu'il engage ; une seule révision universelle et deux transferts locaux successifs ne constituent pas une solution générale de coordination.


## Exécution et budgets — C01e

Le 26 décembre 2026, Quentin autorise la fusion des lots vérifiés. Les PR 1 à 4 sont fusionnées dans cet ordre sur `main` ; la branche de critique reste intacte. La suite du travail conserve l’objectif de bibliothèque générale et les preuves abstraites.

La version `0.1.0a5` sépare l’exécution de la reconstruction de sauvegarde. Les commandes, reçus et fragments immuables sont réutilisés ; leurs contributions exactes contrôlent les budgets du document complet et de sa réserve. Les caches sont reconstruits en isolation depuis les données importées, et publiés seulement après validation exhaustive de l’ensemble. L’index des commandes attend aussi le contrôle croisé final avant sa construction. Un dépassement de budget repasse par le codec historique pour conserver le diagnostic prioritaire. Le futur acquittement est toujours essayé avant publication de l’effet.

Le choix répond au coût de reconversion mesuré, sans modifier les plafonds, la rétention ni les schémas v1. Il consomme davantage de mémoire retenue pour réduire le travail CPU et les reconstructions temporaires. Copies de références, parcours et tris subsistent ; aucun temps constant global ni débit Chromebook n’est annoncé. Les données dérivées ne sont pas sérialisées et ne constituent pas une nouvelle API publique.

La référence C01d est figée uniquement dans les tests. Les 194 tests et le banc CPU/mémoire sont décrits dans [C01e](C01E_EXECUTION_ET_BUDGETS.md). C02a et C03a restent les prochaines preuves autonomes ; elles ne sont pas obligées d’employer un propriétaire de commande ou un ordonnanceur.


## Convention graphique et calculs selon les changements — C10a

D14–D16 reprennent la correction de Quentin du 26 décembre 2026 après C02a/C02b/C03a. Les définitions existantes restent disponibles. La priorité devient une convention graphique munie d’un catalogue et d’outils concrets, avant une nouvelle extension abstraite.

Le choix d’implémentation est un profil en mètres, X/Y au sol et Z vertical, placement assisté sur 0,5 m, quarts de tour pour la construction, vue orthographique oblique et dessin CPU natif. Ces choix sont des valeurs par défaut remplaçables. Les flottants finis et l’arrondi aux pixels sont admis pour la présentation ; les contrats exacts de quantité, d’identité ou de reprise ne sont pas affaiblis.

Une brique de 6 × 3 × 2 m peut rester une seule instance et un seul volume graphique. Son emprise de 72 cellules est une plage calculée, sans création de 72 objets. Les 36 m³ indiqués sont un volume d’encombrement ; matière, vide et masse demandent leurs propres données. Une brique graphique n’invente pas ces propriétés métier.

C10a réutilise les géométries et projections jusqu’à modification de leurs entrées. L’absence de changement supprime le recalcul et le dessin ; la caméra invalide les projections de sa vue. C02b conserve son calcul pur de bilan à la demande : un cache métier incrémental général n’est pas livré par cette optimisation graphique. Un mécanisme actif dont l’état évolue continue à être calculé aux échéances nécessaires.

Le [contrat C10a](C10A_BRIQUES_GRAPHIQUES.md) et le [plan](PLAN_AVANCEMENT.md) deviennent les références de ce choix. Le critère de passage est une utilisation concrète du catalogue et des outils, avec vérification des calculs et du coût, pas l’égalité de toutes les images entre plateformes.


## Application pratique C02c — occupation et placement

Le lot C02c poursuit la convention graphique acceptée par Quentin. Il choisit des volumes simples en mètres et un repère déclaré, sans obliger chaque boîte à construire un registre d’unités ou une forêt de repères. Les contrats C02a restent disponibles pour transformer et convertir les entrées avant admission explicite dans ce profil flottant.

L’occupation est une union bornée de boîtes : une seule représente le grand objet, plusieurs permettent de conserver une ouverture. Les cellules de placement ne sont pas des parties matérielles ; les blocs de recherche ont une taille indépendante. Les grands volumes sont stockés une fois dans un ensemble complémentaire, au lieu de matérialiser leur couverture entière.

Le registre géométrique conserve les formes déclarées, y compris leurs recouvrements. Une politique de coexistence décide séparément quels recouvrements bloquent une proposition. Domaine inconnu et travail interrompu ne valent jamais disponibilité. Le contact sans pénétration est permis ; le cœur utilise une tolérance nulle par défaut, l’atelier choisit explicitement 1e-9 m.

L’index immuable prépare un candidat complet avant publication ; les enregistrements et couvertures inchangés sont partagés. Les dictionnaires de références peuvent encore être copiés. L’adaptateur graphique valide sa scène candidate avant de publier le nouvel index ; une modification extérieure exige une synchronisation. Cette discipline concerne un hôte mono-thread et ne prétend pas ajouter une transaction distribuée, une réservation de stock ou un droit de construction.

## Interactions configurables par objet — C02d

Quentin demande le 26 décembre 2026 que déplacement, remplacement, pénétration et futurs effets soient prévus comme possibilités activables par objet, avec une formule commune par défaut et des lois spécialisées possibles. Cette demande priorise C02d avant l'avis différé C03b, qui reste indépendant. Les exemples illustrent des combinaisons de capacités ; ils ne deviennent pas des exceptions codées selon l'espèce ou le nom de l'objet.

La convention initiale compare un score d'effort à une résistance dans une échelle nommée. Elle distingue ce que l'acteur provoque et ce que la cible accepte. Chaque réponse peut choisir une règle spécialisée, recevant un contexte immuable ; les capacités, le domaine et les budgets restent contrôlés hors formule. Le score n'est pas consommé par les rencontres. Un stock d'énergie ou une autre conséquence métier doit être explicitement composé.

La translation linéaire est vérifiée sur tout son trajet et sur ses formes finales stockées. Le paramètre normalisé de 0 à 1 n'impose aucune horloge. Les parties sont des volumes d'un objet entier, jamais des processus par cellule. Rotation continue et dynamique d'impulsion restent d'autres capacités.

Le déplacement de cible est une translation coordonnée ; un obstacle secondaire refuse l'ensemble, sans cascade automatique. Le remplacement demande des substituts non vides avec choix explicite d'identité ; la pénétration maintient les deux objets et ne donne qu'une permission par paire pour cette opération. Déformation, dommage, contenance, absorption et bilans matériels peuvent ensuite composer ces primitives et leurs fournisseurs, sans être prétendus déjà simulés.

Les plans locaux préparent un état complet. L'hôte publie seulement depuis le même instantané ; les adaptateurs graphiques vérifient aussi scène, catalogue et index. Cette garantie synchrone ne devient pas une transaction entre propriétaires indépendants, une sauvegarde ou un rejeu durable. Les [contrat et exemples](C02D_INTERACTIONS_ET_MOUVEMENT.md) fixent les limites du lot.

## Mécanique élémentaire et temps fourni — C04a

La suite utile de C02d sépare le calcul mécanique de l’admission du mouvement. `BodyState` contient masse et vitesse, sans deuxième pose : le propriétaire géométrique reste choisi par la composition. Forces, impulsions et accélérations sont des contributions finies, nommées et exprimées dans le même repère. La taille d’une brique ne fournit aucune masse ; un score d’effort ne fournit aucun newton. Une gravité uniforme vient explicitement de l’hôte.

Le modèle `semi-implicit-euler/v1` applique les impulsions, puis les accélérations pendant le pas, puis propose un déplacement à la vitesse finale. Ce segment est le trajet discret du modèle, pas la corde prétendument exacte d’une parabole. La borne par défaut de 1/60 s est un choix de profil, modifiable explicitement jusqu’à 1 s ; aucun minimum de temps, fréquence de dessin ou réveil global n’est imposé. L’hôte traite les discontinuités à leurs frontières et ne fusionne pas arbitrairement plusieurs pas.

Le résultat est pur, sans engagement d’effet ni consommation de ressource. Conserver les sources explique quelles contributions ont été demandées ; vérifier leur énergie, combustible ou contrepartie relève d’une composition ultérieure. Le raccord aux appuis et aux volumes contrôlés est une autre tranche, afin de garder le calcul utilisable seul. Voir le [contrat C04a](C04A_MECANIQUE_ELEMENTAIRE.md).

## Appui explicite et publication du pas complet — C04b

Le premier appui est une condition de bord horizontale infinie, nommée et placée à une hauteur déclarée, dans un repère Z+. Il n’est pas créé par le nom ou l’apparence d’un sol et n’est pas limité au contour d’une plateforme affichée. La géométrie ordinaire conserve son rôle d’obstacle. Cette séparation rend le domaine du modèle testable avant l’ajout d’arêtes, de pentes ou de plateformes mobiles.

La vitesse du modèle discret produit un trajet jusqu’au contact, puis un déplacement tangentiel sur le reste de l’intervalle. La vitesse normale est annulée sans rebond ni frottement ; une impulsion de réaction porte la source de l’appui. La gravité reste dans les entrées. Le même budget couvre toutes les vérifications C02d. Si le second segment échoue, aucun premier segment, changement de vitesse ou réaction n’est publié.

La tolérance d’appui borne un écart du côté libre ; elle n’autorise jamais une position sous le plan. Les translations restent celles de l’objet entier, sans corriger séparément ses sommets. Une représentation flottante inadmissible est refusée. Le repos ne donne un témoin de dégagement réutilisable qu’après vérification sur un instantané immuable exact ; modifier l’environnement ou l’appui invalide ce témoin.

L’adaptateur graphique applique les segments dans leur ordre et exige les mêmes formes finales que l’occupation préparée. Il publie scène, index et état mécanique ensemble. Les corrections externes doivent être synchronisées, et l’effacement d’une géométrie ne supprime son état mécanique qu’avec un choix explicite. Ce protocole est local et synchrone, sans horloge globale, journal de rejeu ou transaction entre services. Voir le [guide C04b](C04B_APPUI_ET_DEPLACEMENT.md).

## Réserves et transferts locaux exacts — C05a

La suite ajoute une responsabilité autonome : posséder une quantité disponible et transférer cette quantité entre contenants connus, sans création ni effacement implicite. Un type de ressource fixe l’identité et le libellé d’une unité indivisible. Chaque contenant admet une quantité et une capacité entières non négatives bornées à `2**63 - 1`. Le choix d’un millilitre, d’un grain ou d’une autre unité règle la granularité du profil ; le module ne convertit pas les unités et ne déduit aucune masse.

Un lot contient au plus 128 transferts évalués dans l’ordre. À chaque étape, la source doit disposer de la quantité et la destination de la capacité ; un réapprovisionnement ultérieur ne rend pas rétroactivement valide un premier prélèvement. Un échec conserve l’ensemble de l’état initial. Les quantités totales par ressource restent exactes, calculées une fois pour les réserves déclarées puis réutilisées lors des transferts qui les conservent. Leur borne dérivée est explicitée pour le portage.

Le plan est local et lié à son instantané. Une proposition n’est ni une réservation de stock ni un reçu durable ; conserver l’ancien instantané ne permet pas de publier un plan ancien sur un nouveau propriétaire. Des transferts qui s’annulent conservent leur description mais ne créent pas un événement temporel implicite. Réservation, débit, conversion, consommation et reprise attendent des contrats propres.

Relier un coût à une force exige ensuite un propriétaire composé ou un protocole d’engagement commun. Débiter le stock puis déplacer l’objet par deux engagements indépendants ne fournit pas cette garantie. Les [contrat et exemples C05a](C05A_STOCKS_ET_TRANSFERTS.md) distinguent cette frontière.

## Réception d’une information et effet choisi — C03b

Le 26 décembre 2026, C03b reprend la convergence autonome entre information et relations. Une assertion porte une source déclarée, un contexte, un contenu et la date rapportée ; elle ne certifie pas un fait. Une même identité d’assertion garde une définition constante dans les avis conservés localement. Un avis ajoute émetteur, destinataire, émission, réception prévue et identité de livraison. Plusieurs avis peuvent transporter la même assertion ; ils ne deviennent pas automatiquement une seule influence.

La composition temporelle programme des avis et construit la commande de réception à leur arrivée sur la révision courante. Elle ne modifie pas la convention C01c des commandes déjà formulées. Une opération prépare et publie ensemble la réception, les données affectées, le reçu et l’acquittement. Un effet explicitement refusé laisse les données précédentes mais conserve l’avis reçu ; une exception ou un dépassement de budget bloque tout changement. Le modèle sans ordonnanceur reste utilisable par un hôte qui garantit lui-même la date de réception.

La règle relationnelle fournie filtre un type et un contexte d’assertion, puis applique un delta rationnel à une dimension déjà connue d’un lien choisi. Ni valeur inconnue initialisée à zéro, ni création de lien, ni saturation ne sont implicites. Les paramètres font partie du manifeste ; les fonctions restent du code de confiance fourni par l’hôte. Les [contrat, exemples et limites](C03B_AVIS_DIFFERES.md) séparent cette garantie d’une théorie de croyance ou de réputation.

## Ordre demandé pour les règles de déplacement — C04c

Quentin demande ensuite des jeux de règles de déplacement en coordonnées et temps pour des individus ou d’autres objets, **après C03b**, sans accélérer ce chantier au détriment de l’ordre. Le [plan](PLAN_AVANCEMENT.md) réserve C04c à la cinématique F04.A et au contrat temporel F01. Un trajet fourni, une vitesse ou une durée, des attentes et des interruptions précèdent la recherche de chemin ou la foule. Le choix de destination F09, l’activité F06, le contrôle C02d et la présentation sont des couplages facultatifs. L’ordre de réalisation n’impose aucune dépendance au module d’information. La position reste sous une autorité unique ; la grille de placement de 0,5 m ne dicte pas la résolution du mouvement.


## Deux règles de segment daté — C04c.1

Après la livraison et la vérification de C03b, C04c.1 fournit le calcul pur qui était la première étape demandée : une règle de durée logique et une règle de vitesse euclidienne maximale. Le choix reste explicite par plan. La durée n’exige pas de secondes ; la vitesse exige un quantum déclaré et s’exprime dans l’unité des coordonnées par seconde. La fin de la règle de vitesse est le premier tic respectant le plafond, obtenu par comparaison exacte ; le mouvement est uniforme sur la durée retenue. Ce choix évite une arrivée arrondie trop tôt sans introduire un sous-tic caché.

La progression se recalcule depuis les extrémités et la date de départ. Elle ne dépend pas des lectures précédentes. Les points sont exacts, dans le même repère, la même dimension et la même unité ; les conversions sont explicites. Un segment nul de durée positive représente une attente. Une durée nulle ne déplace pas un point. Une fraction intermédiaire hors du profil numérique est refusée, sans arrondi de position implicite.

Le plan n’est pas propriétaire d’une pose et ne commande aucun mouvement. Son export conserve les entrées et la règle ; la fin est recalculée à l’import. Cette définition portable n’est pas une reprise d’action engagée. Les parcours C04c.2 et l’exécution interruptible C04c.3 complètent maintenant ce calcul dans des modules distincts ; l’admission du trajet C04c.4 reste à développer. Voir le [contrat et les exemples C04c.1](C04C1_DEPLACEMENTS_DATES.md).

## Parcours utiles et conservation facultative — C04c.2

Quentin rappelle que beaucoup d’éléments d’un jeu peuvent être simplifiés ou ne pas être sauvegardés. D17 précise la portée de D09 et D16 : représenter une influence et garder ses conséquences cohérentes n’oblige pas à conserver tous les calculs, échantillons, intentions ou événements passés. Le jeu choisit ce qui est temporaire, reconstruisible ou nécessaire à sa reprise. Une proposition sans effet peut être abandonnée ; un effet publié ou un engagement conservé exige un état repris cohérent, selon le profil choisi.

C04c.2 applique cette convention à une capacité bornée : `MoveTo`, `WaitFor` et un parcours pur. Les étapes peuvent partager une règle immuable ou fournir leur propre réglage ; une durée commune s’applique à chaque segment qui l’utilise. Les coins restent ceux de l’itinéraire fourni. La lecture trouve une étape par ses bornes temporelles et la calcule directement ; elle ne simule pas de nouveau les étapes passées.

Le parcours n’a ni identifiant d’action, journal, propriétaire de pose ou sauvegarde automatique. Son export facultatif conserve les entrées ; les segments, bornes, échantillons et budget de l’hôte ne sont pas sauvegardés. L’admission en mémoire et l’export JSON global ont des budgets distincts : refuser l’export d’une grande définition n’annule pas son usage courant. La validation de chaque petit segment C04c.1 reste inchangée.

Ce choix n’enlève pas de garanties aux API C01/C03b existantes : leurs reçus et points de reprise restent ceux de leurs contrats. Il évite de les imposer aux calculs qui n’en ont pas besoin. L’exécution interruptible C04c.3 prolonge ce choix avec un état courant minimal et un export séparé, avant le raccord spatial C04c.4. Voir le [guide C04c.2](C04C2_PARCOURS_ET_ATTENTES.md) et [F15](families/F15-persistance.md).

## Exécution locale, temps consommé et conservation choisie — C04c.3

Le contrôleur C04c.3 publie ensemble position, date courante, mode et progression. Un parcours en marche ou suspendu conserve sa définition initiale et le temps déjà consommé. La pause fige ce temps, y compris au milieu d’une attente ; la reprise réutilise les segments et l’index. Ce choix évite de reconstruire le trajet à chaque interruption et distingue la date du monde de l’avancement de la consigne.

Une grande avance conserve la date réelle d’arrivée, même si la date courante demandée est ultérieure. L’arrivée libère le parcours et garde la position finale ; l’arrêt abandonne la consigne depuis la position atteinte. Aucun historique de déplacements, d’identités de commandes ou de reçus n’est imposé pour obtenir ce comportement.

La préparation d’une commande datée calcule l’avance et sa transition avant publication. Un refus tardif n’en engage aucune partie. Le plan est lié à une instance et à son état source ; il est refusé après une autre mutation. Réengager exactement le même plan est sans effet seulement tant que son résultat est encore courant. La révision attendue facultative protège une décision extérieure devenue ancienne. Ce contrat local, à appels sérialisés par l’hôte, n’est pas une déduplication de requêtes réseau ni une transaction avec une scène ou un stock séparé.

L’exécution fonctionne sans export. L’adaptateur facultatif conserve les faits courants et la définition du parcours actif, puis reconstruit les valeurs dérivées à la reprise. La nouvelle instance ne réutilise aucun plan préparé auparavant. Si le jeu abandonne volontairement l’intention, il peut conserver position et date et créer un contrôleur `idle`, sans réintroduire les ressources ou engagements déjà conservés ailleurs. Ce choix met en œuvre la simplification demandée sans imposer le propriétaire complet C01 à cette brique.

L’autorité de position doit être choisie lors de l’intégration : contrôleur autoritaire et présentation dérivée, ou maintien de l’autorité existante avec un raccord de publication explicite. L’atelier graphique n’est pas migré par ce lot. Le contrôle des portions parcourues C04c.4 reste distinct ; aucune force, permission, collision ou recherche de chemin n’est déduite de l’exécution. Voir le [guide C04c.3](C04C3_EXECUTION_ET_INTERRUPTION.md).

## Transformations déclarées et publication locale — C05d

Choix d’implémentation du 27 décembre 2026 : une recette instantanée décrit des flux bruts typés. Les ports peuvent partager un contenant, mais leurs débits s’additionnent avant admission ; les sorties n’alimentent pas rétroactivement les entrées. Le multiplicateur forme un lot simultané. La place libérée dans un contenant est utilisable par sa sortie, ce qui distingue ce profil du transfert ordonné C05a.

Les comptes de ressources différentes ne sont pas réputés conservés par addition. Les lois sélectionnées décrivent des contributions entières dans une unité commune nommée ; les coefficients manquants sont refusés, les zéros doivent être déclarés. Le choix de quanta entiers rend le contrat simple et vérifiable sans inférer une loi physique. Une recette sans bilan activé annonce seulement sa convention de conversion. Produits, déchets et frontières doivent être explicites ; un nom de frontière ne prouve aucune disponibilité ou exécution extérieure.

Les transformations réservées préservent la lignée et les autres allocations ; seules les entrées brutes couvertes sont utilisées. Pour le coût et son effet, un propriétaire facultatif conserve les ressources et une charge détachée bornée. Le protocole réutilise Accept/Reject sans imposer CommandOwner ni historique. Le callback est pur et ses préconditions sont locales ; la bibliothèque garantit la publication commune, pas la validité scientifique d’une formule fournie. Le [contrat C05d](C05D_TRANSFORMATIONS_ET_EFFETS.md) distingue limites du calcul, de la conservation et de la reprise.
