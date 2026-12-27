# Portabilité, dépendances et exécution sur CPU

**Statut :** stratégie proposée, 26 décembre 2026. Aucune performance sur le Chromebook de Quentin n'est encore établie par ce document. Les technologies citées sont des options documentées ; leur présence dans cette liste ne signifie pas qu'elles sont déjà installées ou imposées au projet.

**Choix appliqués dans C01a :** Python 3.12 minimum, bibliothèque standard à l’exécution et pour les tests, valeurs exactes et JSON strict borné. `setuptools>=70.1` est une dépendance de construction facultative du paquet, pas du runtime ; les tests depuis le dépôt ne l’importent pas. Voir [l’API expérimentale](C01A_FONDATIONS.md) pour les formats et les limites effectivement implantés. Aucune compatibilité ARM64 ou Nim n’est certifiée par cette seule implémentation.

## 1. La contrainte de départ

Le noyau et les composants de simulation doivent s'exécuter sur CPU, sans GPU de calcul et sans contexte graphique. La cible prioritaire est un environnement Linux utilisable sur Chromebook ARM64. Les capacités et restrictions du modèle exact restent à mesurer. Le fonctionnement hors ligne et une interface de commande locale constituent la voie de base ; un navigateur peut être un client, sans devenir le lieu obligatoire de la simulation.

Il faut distinguer la simulation, le dessin et l'environnement de bureau. Un composant peut ne demander aucun GPU alors que le compositeur du système utilise le circuit graphique intégré pour afficher une fenêtre. L'exigence contrôlable du projet est l'absence de dépendance à une accélération GPU pour ses calculs et la disponibilité d'une présentation modeste adaptée au CPU.

Cette contrainte favorise les états creux, les événements, les caches invalidés explicitement et les populations agrégées lorsque le contrat le permet. Elle ne justifie pas une baisse silencieuse de la précision ou une modification des règles selon la charge de la machine.

## 2. Séparer quatre formes de portabilité

| Forme | Engagement visé | Ce qu'elle ne garantit pas seule |
| --- | --- | --- |
| Portabilité du modèle | Les unités, états, règles et invariants sont décrits indépendamment du langage | Un programme compilable dans tous les langages |
| Portabilité des données | Une sauvegarde et des vecteurs d'essai sont lisibles par plusieurs implémentations | Une reprise si un consommateur ignore des capacités nécessaires |
| Portabilité de l'interface | Un fournisseur compatible peut remplacer un autre | Une compatibilité binaire entre processeurs différents |
| Portabilité du comportement | Les résultats respectent un profil de conformité annoncé | L'identité bit à bit de tout calcul flottant |

La première livraison doit investir dans les deux premières formes et dans de petites interfaces. Une implémentation dans un autre langage pourra alors être traduite et vérifiée morceau par morceau. Générer automatiquement une deuxième version de tout le moteur avant d'en avoir stabilisé les contrats créerait deux bases mouvantes à maintenir.

## 3. Python comme référence, Nim sur les besoins mesurés

**Choix expérimental pour C01a :** des composants de référence en Python et leur bibliothèque standard. Le choix sert la lisibilité et la rapidité de vérification. Il ne prétend pas que Python atteindra tous les volumes souhaités. Le moteur de référence doit rester sans interface graphique, sans dépendance de modèle IA et sans import des applications clientes.

Nim peut ensuite fournir certains composants ou certaines boucles coûteuses. Son compilateur sait produire du C, compilé par l'outil de la plateforme [S1], et son manuel documente les mécanismes d'import/export vers C [S2]. Cela ouvre une voie d'interopérabilité ; cela ne dispense pas de choisir le compilateur, les options, le mode de gestion mémoire et les plateformes réellement testées.

L'ordre proposé est : profiler un scénario représentatif, déterminer le calcul dominant, stabiliser son contrat, conserver une référence lisible, porter ce calcul, puis comparer coût et résultats. Le gagnant peut être une meilleure structure de données en Python. Une traduction est acceptée pour un bénéfice mesuré et un coût de maintenance raisonnable.

Les API publiques évitent de dépendre d'un héritage complexe Python, de pointeurs internes Nim, d'une boucle d'événements graphique ou d'une représentation de données spécifique à un fournisseur. Les deux langages peuvent néanmoins utiliser des représentations internes différentes.

## 4. Types et conventions à fixer avant le portage

Les contrats F00 décrivent explicitement les largeurs et plages des entiers échangés, le signe, les unités, les règles d'arrondi et le traitement des dépassements. Un entier Python arbitrairement grand n'autorise pas une valeur hors de la plage du contrat. Un entier natif dont la largeur dépend de l'architecture n'est pas un format d'échange.

Les identifiants sont opaques et stables. Leur format ne dépend ni d'une adresse mémoire ni d'un numéro d'index dans une liste affichée. Les quantités exactes, par exemple un nombre d'objets ou une monnaie à subdivision fixée, peuvent être représentées par des entiers bornés avec une échelle explicite. Une quantité continue précise son domaine, son unité et sa tolérance.

Le temps logique utilise une représentation définie par le profil : compteur d'unités exactes, fraction rationnelle ou autre encodage spécifié. Une durée de 1/120 s est représentable comme choix de profil, sans devenir une limite universelle de résolution. On ne déduit pas la durée simulée du nombre d'images affichées.

Pour les collections, le contrat précise quand l'ordre est significatif. Il impose un ordre stable pour les effets qui peuvent se concurrencer : événements simultanés, demandes sur un stock insuffisant, réductions numériques. Une table associative ne doit pas décider accidentellement du bénéficiaire d'une ressource.

## 5. Trois profils de reproductibilité

| Profil | Applications typiques | Critère de conformité |
| --- | --- | --- |
| **E — Exact discret** | Identités, compteurs, réservations, ordre d'événements, règles discrètes | Même état canonique et même suite d'effets observables pour les mêmes entrées et versions |
| **N — Numérique tolérant** | Trajectoires, diffusion, débits ou bilans approchés | Erreurs absolues/relatives, conservation et seuils acceptés, explicitement définis par scénario |
| **S — Statistique** | Certains modèles agrégés de population ou distributions procédurales | Critères statistiques et invariants définis à l'avance, sur un protocole reproductible |

Un composant annonce son profil et les conditions qui le rendent applicable. Une application peut combiner les trois, mais doit déclarer comment elle transforme un résultat numérique en événement discret. Une petite erreur de trajectoire près d'un seuil de collision peut changer la suite des événements : une simple tolérance sur la position finale ne suffit donc pas à valider ce couplage.

Le profil E ne se réduit pas à enregistrer une graine. Il faut aussi fixer les données de définition, les versions de règle, les règles d'égalité, l'ordre des opérations et les frontières de concurrence. Pour les nombres pseudo-aléatoires destinés au jeu, utiliser un générateur établi, versionné, avec des flux séparés par domaine et un état sauvegardable. Les vecteurs de conformité doivent couvrir les sorties consommées par chaque contrat. Cette exigence de reproductibilité n'attribue aucune propriété cryptographique au générateur.

Le profil N ne promet pas l'égalité bit à bit entre toutes les architectures ou bibliothèques mathématiques. Les options de compilation qui modifient les opérations flottantes doivent être déclarées ; une optimisation ne devient pas transparente parce qu'elle porte le même nom de fonction. Le profil S n'autorise pas à remplacer une identité persistante par une personne réinventée à chaque zoom.

## 6. Échanges de données lisibles d'abord

JSON UTF-8 est un premier candidat pour les définitions, snapshots modestes et vecteurs de conformité. La RFC 8259 donne les règles du format et signale les limites d'interopérabilité des nombres ; notamment, `NaN` et les infinis ne sont pas des nombres JSON, et la plage entière communément exacte est limitée par les lecteurs utilisant le binaire64 [S3].

Le profil d'échange du projet doit donc imposer :

- les identifiants et grands entiers encodés en chaînes décimales si leur plage dépasse l'interopérabilité choisie ;
- les durées exactes accompagnées de leur échelle, ou d'un numérateur et dénominateur définis ;
- les unités et repères présents dans le schéma, pas devinés depuis un nom de champ ;
- le rejet des valeurs non finies et des clés répétées ;
- la distinction entre champ absent, valeur nulle, valeur inconnue et zéro ;
- les limites de taille, profondeur, quantité d'éléments et longueur des chaînes ;
- une version d'enveloppe, de schéma et de modèle pour chaque contenu persistant.

Le module JSON de Python accepte certains écarts par défaut, dont les nombres non finis et les noms répétés ; le codec du projet devra appliquer son profil strict explicitement [S4]. Sérialiser des objets Python arbitraires ne fournit pas un format de sauvegarde multilangage.

Un exemple de donnée temporelle serait `{"ticks":"9007199254740993","ticks_per_second":"120"}` : les chaînes conservent les entiers sans supposer la précision du lecteur. Cet exemple illustre une règle d'encodage, pas un schéma final. Les matrices volumineuses pourront employer plus tard un format binaire documenté ; leur ajout exige d'abord une mesure du coût réel de JSON et une description de leur ordre, type, alignement et boutisme.

L'évolution des schémas distingue ajouts optionnels, changement de sens et rupture. Les lecteurs refusent les capacités indispensables inconnues. Ils peuvent préserver des extensions opaques seulement si leur contrat garantit qu'elles ne compromettent pas les calculs qu'ils poursuivent.

## 7. Trois chemins d'interopérabilité

### A. Bibliothèque appelée dans le même langage

C'est le premier chemin : fonctions et composants Python, contrats simples, imports limités à leurs dépendances effectives. La console, le rendu et les applications construisent la composition. Les tests de conformité restent accessibles sans installer une interface graphique.

### B. Interface native C par lots

Une interface C future permettra de relier Python, Nim et d'autres clients. Python dispose de `ctypes` pour appeler des bibliothèques partagées et représenter des types compatibles C [S5]. Le choix final entre ce mécanisme et une autre liaison dépendra des besoins constatés.

Le contrat binaire devra fixer les points suivants avant publication :

| Sujet | Règle à documenter |
| --- | --- |
| Version | Numéro d'ABI, taille des structures, capacités négociées |
| Données | Types de largeur fixe, disposition et alignement documentés |
| Mémoire | Qui alloue, qui libère, durée de validité et mutabilité des buffers |
| Identités | Handles opaques avec détection des références périmées |
| Erreurs | Codes et détail récupérable ; aucune exception ne traverse la frontière |
| Concurrence | Réentrance, fil propriétaire, autorisations de lecture et mutation |
| Transfert | Lots de cellules, liens ou événements ; éviter un appel natif par attribut |
| Ressources | Fermeture explicite et reprise après échec de création partielle |

Les objets gérés par un ramasse-miettes ne traversent pas directement cette frontière. Un pointeur « sans copie » n'est permis que si sa durée de vie, sa stabilité et les accès concurrents sont maîtrisés. Les callbacks sont limités aux besoins démontrés ; ils compliquent la réentrance et la gestion des erreurs.

Une ABI C commune ne produit pas un binaire universel. Chaque plateforme nécessite une construction compatible avec son architecture et son système ; la matrice de distribution doit distinguer Linux ARM64, Linux x86-64 et les autres cibles effectivement validées.

### C. Processus séparé et protocole local

Un protocole local JSONL peut servir aux outils, à l'isolement ou à un client dans un autre langage. Il doit annoncer sa version, borner la taille des messages, identifier commandes et réponses et gérer annulation, arrêt, reprise et saturation. Il n'est pas approprié pour envoyer chaque cellule plusieurs dizaines de fois par seconde sans mesurer ce coût.

Ce mode est une option d'adaptation, pas une obligation de serveur. WebAssembly ou une exécution dans le navigateur restent des ports ultérieurs possibles. Ils ne doivent pas dicter aujourd'hui les types de sauvegarde ni bloquer la console native.

## 8. Dépendances par couche

| Couche | Proposition initiale | Dépendances supplémentaires possibles | Condition d'adoption |
| --- | --- | --- | --- |
| Contrats et premières familles | Python et bibliothèque standard | Aucune par défaut | Exemples autonomes et imports séparés |
| Tests initiaux | Outils de test standard | Outil spécialisé si besoin concret | Gain démontré, pas une obligation pour utiliser le moteur |
| Persistance | Export/import indépendant | SQLite via adaptateur | Profil de reprise et transactions définis |
| Optimisation | Référence CPU scalaire | Nim et chaîne C pour les modules retenus | Profilage, conformité et construction ARM64 |
| Présentation | Terminal et export de vues | Qt/PySide en rendu logiciel, client web optionnel | Installation et charge vérifiées sur machine cible |
| Algorithmes spécialisés | Contrats et implémentations minimales | Bibliothèque numérique ou solveur ciblé | Besoin, licence, taille, coût et absence de GPU obligatoire vérifiés |
| IA de décision | Règles et fonctions locales | Adaptateur ML ou LLM optionnel | Aucun besoin pour charger ou faire progresser le monde |

SQLite est un candidat intéressant parce que son format de fichier est portable entre architectures et qu'il fournit des transactions [S6, S7]. Un fichier en cours d'utilisation ne doit cependant pas être copié arbitrairement comme s'il s'agissait nécessairement d'un instantané cohérent ; l'adaptateur devra définir la procédure de sauvegarde.

Qt documente une voie de dessin raster sur CPU, notamment `QRasterWindow` [S8]. Cela justifie d'examiner cette option, sans garantir la disponibilité de paquets PySide adaptés au Chromebook ni une cadence d'affichage donnée. L'adaptateur Qt ne doit pas être importé par F00 à F15.

Chaque dépendance adoptée fait l'objet d'une fiche : rôle, version ou plage compatible, plateformes testées, licence, alternative, coût d'installation et justification. Les dépendances de développement et les options graphiques restent séparées de l'installation minimale. Aucun moteur graphique, modèle IA, service distant ou accélérateur matériel ne devient un prérequis implicite.

## 9. Mesurer ce qui compte sur le Chromebook

Le premier profil matériel sera une mesure, pas une supposition. Il indiquera processeur, architecture, mémoire disponible, système Linux, versions d'interpréteur ou de compilateur, mode d'alimentation et processus concurrents pertinents. Les résultats d'une machine de développement plus puissante ne seront pas présentés comme une validation de cette cible.

La campagne distingue import à froid, chargement, avancement sans affichage, sauvegarde et présentation. Elle mesure durée totale, distribution du coût des étapes, maximum de mémoire, nombre d'objets ou de liens actifs, longueur des files et fréquence des dépassements. Une horloge monotone de mesure, comme `perf_counter_ns` en Python, sert à chronométrer l'exécution [S9] ; elle ne décide jamais de l'histoire simulée.

Les jeux d'essai couvrent un petit monde dense, un grand monde creux, une population sociale sans géométrie, un réseau fortement connecté et un épisode de forte activité. Les budgets et seuils de confort sont fixés après la première campagne sur le matériel cible. On rapporte médiane et percentile élevé, par exemple p95, avec le protocole et le nombre d'observations ; aucun nombre de citoyens « garanti » ne précède cette mesure.

Pour maîtriser le coût : ne calculer que les zones actives, demander aux processus leur prochaine échéance, borner les files et caches, regrouper les accès aux données, conserver les résultats dérivés tant que leurs entrées n'ont pas changé. Un dépassement ralentit ou suspend proprement l'avancement ; il ne supprime pas des événements ni des stocks.

Le parallélisme vient après la correction du parcours scalaire. Les travaux indépendants peuvent être distribués, mais la validation des effets suit un ordre déterminé. Les optimisations SIMD restent optionnelles et possèdent une voie CPU générale. Les performances ne doivent pas dépendre d'un seul jeu d'instructions.

## 10. Plan de mise en œuvre de la portabilité

| Lot | Livraison | Critère d'acceptation |
| --- | --- | --- |
| P1 — Contrats | Types, unités, erreurs, profils E/N/S et enveloppes de données | Un lecteur peut implémenter un consommateur sans lire les classes internes |
| P2 — Référence | Premiers composants Python et vecteurs de conformité | Exécution hors ligne sans fenêtre, GPU ni famille inutile |
| P3 — Matériel | Campagne reproductible sur Linux ARM64 et machine de développement | Mesures distinctes, environnement décrit et limites publiées |
| P4 — Deuxième langage | Un composant Nim choisi après profilage | Entrées communes, sorties conformes et gains documentés |
| P5 — Liaison native | ABI minimale par lots et client d'essai | Propriété mémoire, erreurs et répétitions validées |
| P6 — Distribution | Paquets minimaux et options indépendantes | Installation et sauvegardes testées sur la matrice annoncée |

Il n'est pas nécessaire d'attendre P6 pour développer un jeu. Dès P2, l'application peut utiliser les contrats et une référence simple. Le remplacement ultérieur suit le guide d'intégration progressive ; l'application n'a pas à réécrire ses règles pour profiter d'un calcul porté en Nim.

## Sources techniques primaires

Sources consultées le 26 décembre 2026. Elles documentent des possibilités techniques ; les choix de conception et les critères de recette restent ceux proposés dans ce document.

- **S1 — Nim :** [Compiler User Guide](https://nim-lang.org/docs/nimc.html), compilation C et chaîne native.
- **S2 — Nim :** [Manual, Foreign Function Interface](https://nim-lang.org/docs/manual.html#foreign-function-interface), contrats avec C et pragmas d'export.
- **S3 — IETF :** [RFC 8259](https://www.rfc-editor.org/rfc/rfc8259.html), format JSON et interopérabilité des nombres.
- **S4 — Python :** [JSON, conformité et interopérabilité](https://docs.python.org/3/library/json.html#standard-compliance-and-interoperability).
- **S5 — Python :** [ctypes](https://docs.python.org/3/library/ctypes.html), appels vers bibliothèques partagées.
- **S6 — SQLite :** [Single-file Cross-platform Database](https://www.sqlite.org/onefile.html).
- **S7 — SQLite :** [SQLite Is Transactional](https://www.sqlite.org/transactional.html).
- **S8 — Qt :** [QRasterWindow](https://doc.qt.io/qt-6/qrasterwindow.html), rendu raster sur CPU.
- **S9 — Python :** [time.perf_counter_ns](https://docs.python.org/3/library/time.html#time.perf_counter_ns), mesure de durée d'exécution.


## Adaptateur graphique C10a

La convention d’usage est désormais fournie par [C10a](C10A_BRIQUES_GRAPHIQUES.md). Les définitions, placements, mesures, projections et exports SVG utilisent seulement Python et sa bibliothèque standard. L’atelier natif ajoute le module optionnel `tkinter` et Tcl/Tk fournis par la distribution Python ou le système ; il n’ajoute aucune dépendance pip au paquet. Les autres familles restent importables sans Tk.

`python3 -m tkinter` permet de vérifier la disponibilité de cette interface sur la machine. La [documentation Python officielle](https://docs.python.org/3/library/tkinter.html) précise le caractère optionnel du module et le rôle de Tcl/Tk. Canvas conserve des objets de dessin modifiables ; ses opérations sont documentées dans le [manuel Tk](https://www.tcl-lang.org/man/tcl8.6/TkCmd/canvas.htm). L’atelier emploie ce chemin natif sans OpenGL ni service externe. Un affichage graphique reste nécessaire pour la fenêtre ; l’export SVG et les tests de projection fonctionnent sans affichage.

Les coordonnées de présentation sont des flottants finis et les pixels peuvent être arrondis. Ce profil visuel ne promet pas une image identique sur chaque plateforme. Le moteur faisant autorité conserve ses garanties propres ; son adaptateur convertit explicitement les valeurs utiles à la présentation. Porter ce profil demande de conserver mètres, axes, ancrages, dimensions et règles d’invalidation, sans reproduire les classes Python ou l’organisation de Tk.


## Occupation C02c et adaptation des repères

`noyau.occupancy` utilise uniquement la bibliothèque standard ; il ne charge ni F00/C02a, ni Tk, ni le modèle graphique. Son profil utilise des coordonnées flottantes finies en mètres, dans un repère nommé, et une tolérance de recouvrement explicite. Pour exploiter des données exactes C02a, l’hôte transforme d’abord les coordonnées vers ce repère, convertit les unités en mètres, puis réalise la conversion numérique vers ce profil. Cette conversion n’altère pas les sources exactes.

`noyau.graphics_placement` est une composition facultative de C10a et C02c. Son profil déclare le choix des boîtes graphiques comme formes d’occupation ; l’application peut employer le cœur avec d’autres formes sans importer cette composition. La fenêtre Tk reste l’unique dépendance native facultative du parcours fourni.

Un portage conserve les bornes, le contact, la tolérance, le domaine connu, l’exclusion de l’objet déplacé, les catégories de coexistence et la distinction résultat complet/incomplet. Les blocs de recherche et les structures de stockage peuvent changer tant que les mêmes requêtes respectent ces règles. Aucun format persistant d’occupation ni second langage n’est livré dans cette tranche.

Les [neuf vecteurs C02c](../tests/fixtures/c02c-vectors.json) sont des entrées/sorties de conformité écrites à la main. Ils préparent le portage des conventions de contact, tolérance, ouverture, hauteur, domaine et espace libre ; leur format de test ne constitue pas un format de sauvegarde du registre.

## Interactions C02d et fournisseurs de règles

`noyau.motion` dépend de l'occupation et de la bibliothèque standard ; `noyau.interactions` ajoute les profils, règles et plans locaux. Aucune horloge, interface graphique, base de données ou bibliothèque scientifique n'est requise. L'adaptateur `noyau.graphics_interactions` compose ces capacités avec les outils graphiques ; l'export SVG reste indépendant.

La première référence calcule les rencontres de translations avec les rapports exacts des flottants d'entrée, localement, puis annonce des bornes de parcours flottantes. Les enveloppes sont conservatrices et la pose finale réellement stockée est vérifiée. Un autre langage peut choisir une technique différente s'il respecte ces conventions et les cas limites ; le profil ne demande pas l'égalité arbitraire de tous les résultats intermédiaires.

Les règles portent une identité/version et une échelle nommée. Une fonction Python ne se sérialise pas en règle portable : un portage fournit son implémentation du même contrat et ses paramètres. Les [vecteurs C02d](../tests/fixtures/c02d-vectors.json) couvrent les effets déclarés ; les tests du trajet donnent les tangences, diagonales et limites numériques. Aucun second langage ni nouveau format de sauvegarde de ces plans n'est livré.

Les limites de paires, cibles et substitutions sont partagées par l'opération. Elles bornent le travail géométrique demandé ; elles ne limitent pas la durée d'une fonction personnalisée arbitraire. Les règles d'application sont du code de confiance, pur par contrat, sans évaluation de texte ni service distant obligatoire.

## Mécanique élémentaire C04a

`noyau.mechanics` dépend uniquement de la bibliothèque standard. Son profil SI numérique tolérant précise masse, vitesse, force, impulsion, accélération, repère et durée en secondes ; il ne charge ni types rationnels, ordonnanceur, occupation, rendu ni moteur scientifique. Une application peut convertir explicitement ses quantités F00 et ses durées F01 vers ce profil.

Le portage conserve l’ordre du modèle `semi-implicit-euler/v1`, les bornes, le refus des données non finies et des sources répétées, la somme des contributions et la provenance. Il doit comparer les résultats selon les scénarios numériques, sans prétendre une égalité bit à bit universelle. Les [vecteurs C04a](../tests/fixtures/c04a-vectors.json) sont des cas de conformité, pas un format de sauvegarde des états ou des fonctions. Aucun second langage ni distribution PyPI n’est ajouté dans ce lot.

## Appui et déplacement C04b

`noyau.mechanics_motion` compose explicitement `mechanics`, `interactions`, `motion` et `occupancy`. Aucun graphique, ordonnanceur ou moteur de matériau n’est requis. `noyau.graphics_mechanics` est la composition facultative vers la scène et son index ; elle ne charge ni Tk ni le rendu. L’export SVG historique reste indépendant de cette mécanique.

Le modèle `horizontal-support/block/v1` impose une condition de bord infinie Z+, au plus deux translations et une réaction normale sans rebond. Le portage conserve les fractions du pas, l’ordre effectif des segments, les refus et le budget partagé. Les [vecteurs C04b](../tests/fixtures/c04b-vectors.json) préparent cette conformité. Les différences de flottants près d’un seuil doivent être traitées explicitement, en particulier lors de l’arrondi de l’atterrissage et de la recomposition des boîtes graphiques.

Les plans scellés sont locaux à un processus et à leurs instantanés ; ils ne sont pas des messages sérialisables. Une reprise ou une liaison native devra porter les valeurs pertinentes et reconstruire leur validation, sans sérialiser une adresse mémoire ou une fonction Python.

## Stocks et transferts exacts C05a

`noyau.stocks` dépend uniquement de la bibliothèque standard. Les quantités et capacités sont des entiers exacts du profil ; aucune quantité flottante, booléenne ou conversion d’unité n’est admise implicitement. L’identité de ressource décide la compatibilité des transferts, pas son seul libellé d’unité.

Chaque contenant est borné à `2**63 - 1` unités ; la somme dérivée d’au plus 10 000 contenants est bornée à `MAX_QUANTITY * MAX_BINS`. Un port doit représenter aussi ce total sans débordement (entier suffisamment large ou représentation décimale explicite). Un consommateur qui utilise le nombre JSON binaire64 ne peut pas lire arbitrairement ces entiers sans perte. Les [vecteurs C05a](../tests/fixtures/c05a-vectors.json) préparent une conformité exacte ; ils ne constituent pas un format de sauvegarde du registre ou des plans.

Les contenants et les définitions immuables se partagent entre instantanés ; les dictionnaires de références restent copiés lors d’une publication qui change les quantités. Le contrat porte sur les entrées, l’ordre des transferts, les refus et les bilans, sans imposer cette représentation Python à un autre langage.

## Avis différés C03b

`noyau.information` réutilise le codec, les identités, les dates exactes et le propriétaire de commandes C01. `noyau.information_delivery` ajoute la file et les fragments de budget de ce socle ; il n’importe ni espace, mécanique, relation ou interface. `noyau.information_relations` est le raccord facultatif à C03a. Les trois modules utilisent uniquement la bibliothèque standard.

Les schémas `noyau.assertion`, `noyau.notice`, `noyau.inbox` et `noyau.notice_delivery` sont en version 1. Tics, versions de définition et capacités bornées emploient des chaînes décimales canoniques ; la version de schéma reste un entier JSON ; un contenu exact distingue `1` et `true`. Les fonctions ne sont jamais exportées. Un port retrouve une règle et ses paramètres déclarés, valide les liens croisés et ne réexécute pas les effets à l’import. La vérification structurelle ne prouve ni la vérité de l’assertion ni l’histoire absente des données métier.

Les [vecteurs C03b](../tests/fixtures/c03b-vectors.json) et le [guide](C03B_AVIS_DIFFERES.md) fixent des cas d’ordre, de temps, de réception, de reprise et d’effet. Ils préparent le portage ; aucun second langage n’est qualifié. Les avis reçus peuvent être relus sans conversion JSON ; réception, validation et reprise parcourent encore des historiques bornés. Le modèle de sauvegarde est un état commun à sérialiser par l’hôte, pas un service de stockage durable ou une transaction répartie.


## Segments prescrits datés C04c.1

`noyau.locomotion` utilise les valeurs spatiales exactes de C02a, les dates de F01, les contrats et le codec F00, ainsi que la bibliothèque standard. Il ne charge aucun fournisseur de forces, occupation, information, agent ou rendu. Les règles datées se consultent sans créer de file ni de propriétaire de pose.

Les schémas `noyau.locomotion_duration_rule`, `noyau.locomotion_speed_rule` et `noyau.move_plan` sont en version 1. Le plan conserve les points, le départ et la règle ; l’arrivée et les différences dérivées sont recalculées à l’import. Les tics et rationnels suivent les bornes existantes ; les versions de schéma restent des entiers JSON. La vue `MoveSample` n’est pas un schéma de sauvegarde d’exécution.

Pour la règle de vitesse, le port doit retrouver le plus petit nombre entier de tics dont la distance possible couvre la distance euclidienne. Le calcul de référence compare exactement les carrés et peut employer des entiers intermédiaires plus larges que 64 bits. Il n’accepte pas qu’un débordement ou une approximation flottante anticipe l’arrivée. Une position intermédiaire hors du profil rationnel est refusée explicitement, même si les extrémités sont valides. Une autre politique numérique devra annoncer un autre contrat.

Le [guide C04c.1](C04C1_DEPLACEMENTS_DATES.md) expose les exemples et les erreurs. Les formats préparent une seconde implémentation sans en revendiquer la conformité. Le calcul analytique évite de parcourir les tics intermédiaires ; il ne constitue pas une mesure de cadence sur Chromebook ni une validation ARM64.

## Parcours fournis C04c.2 et conservation choisie

`noyau.routes` compose les points et règles de C04c.1 avec des étapes `MoveTo` et `WaitFor`. La bibliothèque standard suffit ; aucun ordonnanceur, propriétaire, journal, GPU ou stockage n’est requis. Le contrat porte sur les entrées, la règle effective par étape, les dates, les positions et les refus. Un autre langage peut choisir ses structures internes tout en préservant les bornes demi-ouvertes, le traitement des étapes nulles et la cohérence des définitions d’horloge.

Le schéma `noyau.route_plan`, version 1, conserve `origin`, `start`, `rule` et `steps`. Il ne conserve ni les segments préparés, ni leurs dates de fin dérivées, ni les échantillons, ni le budget local `max_steps`. L’import reconstruit ces valeurs sous le budget choisi par son lecteur. Les formats des points, des durées et des règles sont ceux des contrats existants ; les [vecteurs C04c.2](../tests/fixtures/c04c2-vectors.json) préparent une comparaison de portage sans qualifier un second langage.

L’export complet est facultatif. Un jeu peut n’utiliser que le parcours en mémoire, sauvegarder sa définition ou le reconstruire depuis ses propres données. Une grande définition peut respecter le budget d’étapes et dépasser celui du codec à l’export, sans devenir invalide pour la consultation. Le constructeur de chaque segment C04c.1 garde sa validation existante ; la construction d’un parcours n’effectue pas en plus une sérialisation JSON globale.

La simplicité du profil et sa conservation sont des choix distincts. Réduire une règle ou omettre un cache est possible sans promettre une reprise identique de données volontairement abandonnées. Les effets et engagements conservés doivent rester cohérents avec l’état chargé. Les données de calcul, reçus durables et traces de diagnostic n’ont pas un format ou une durée de vie obligatoirement communs. Voir le [guide C04c.2](C04C2_PARCOURS_ET_ATTENTES.md) et [F15](families/F15-persistance.md).

## Exécution locale C04c.3 et adaptateur de reprise séparé

`noyau.route_execution` utilise les points, horloges, durées et parcours déjà disponibles. La bibliothèque standard suffit ; aucun GPU, navigateur, ordonnanceur, moteur de forces ou propriétaire C01 complet n’est ajouté. Le contrôleur garde un état courant immuable et le parcours actif ; il ne conserve pas un historique des commandes ou des positions. Son module n’importe pas automatiquement `noyau.route_execution_state`.

Un portage conserve les transitions, la monotonie des dates, la progression par temps consommé, la distinction entre attente et pause et la date réelle d’arrivée. La reprise d’un parcours suspendu réutilise sa définition initiale ; elle n’exige pas de redater ses segments. Le profil numérique exact des points et règles reste celui de C04c.1–2. La définition complète d’horloge reste stable, la fin projetée doit tenir dans les tics INT64 admis et une position non représentable est refusée avant publication.

La préparation et l’engagement sont un contrat local : un plan appartient à une instance et à son état source. L’implémentation Python utilise des identités d’objets locales ; un portage peut choisir un mécanisme équivalent sans en faire des identifiants de transport. Réengager le même plan est sans effet tant que son résultat est encore courant. Après une autre mutation, ou dans une nouvelle instance, il est refusé. L’hôte sérialise les appels ; aucune protection entre fils d’exécution ou déduplication de requêtes réseau n’est implicite.

L’adaptateur facultatif expose `export_execution` et `restore_execution`. Son schéma fermé `noyau.route_execution`, version 1, contient `clock`, `now`, `revision`, `mode`, `position`, `route`, `elapsed` et `arrived_at`, avec `schema` et `version`. Horloge, point, date, durée et parcours reprennent leurs formats existants ; les champs sans rôle dans le mode courant sont `null`. Les données dérivées — progression, phase, segments et index — ne sont pas exportées. Les plans préparés, l’identité locale de l’instance, un historique et le budget choisi par l’hôte n’y figurent pas non plus.

La restauration vérifie l’état courant, reconstruit le parcours actif sous le budget du lecteur et recalcule la position et la progression pour contrôler leur cohérence. Elle crée une instance distincte ; une préparation de l’ancienne instance ne peut pas lui être remise. Ce format restaure une exécution locale, pas une scène, un stock ou une transaction commune à plusieurs propriétaires. Les vecteurs et scénarios du lot préparent la comparaison d’une autre implémentation sans en revendiquer la conformité.

L’exécution courante n’effectue pas d’export global automatique. La validation locale des petits segments C04c.1 demeure à leur construction ; le budget JSON de l’exécution complète intervient seulement lors de l’échange demandé. Un export refusé n’arrête pas un parcours utilisable en mémoire. Le jeu peut aussi conserver seulement la position et la date, avec une horloge connue, et recréer un contrôleur `idle` : il choisit alors d’abandonner l’intention.

Le [guide C04c.3](C04C3_EXECUTION_ET_INTERRUPTION.md) donne quatre exemples Python autonomes. Cette tranche ne qualifie ni une implantation Nim, ni ARM64, ni le Chromebook de Quentin. Le contrôle spatial C04c.4 et le raccord de ce contrôleur à l’atelier graphique restent à développer.


## Profil C05b — quantités distribuées sur un graphe

`noyau.networks` est autonome (bibliothèque standard). `noyau.network_stocks`
importe seulement le réseau et C05a. Une quantité et une capacité individuelles
sont des entiers dans `0..2**63-1`. Les sommes de plusieurs ports, et la capacité
résiduelle d'une liaison bidirectionnelle, peuvent dépasser cette borne : un port
Nim/C/Rust doit utiliser des intermédiaires assez larges ou un calcul vérifié,
sans rétrécissement silencieux. L'ordre des demandes est sémantique ; le tri des
identités de liaisons et des sources rend les parcours reproductibles.

Une capacité couvre un appel d'allocation. Le choix de sa durée et la conversion
d'un débit en quantité appartiennent à l'hôte. Cette tranche ne garantit pas
l'équivalence d'une grande période et de plusieurs petites périodes, qui peuvent
modifier la concurrence ou les arrondis. Aucun solveur de fluide, scheduler,
service réseau informatique ni GPU n'est requis. L'oracle de petits graphes et
les scénarios du [contrat C05b](F05_1_RESEAUX_A_CAPACITE.md) constituent des points
de départ pour un second langage ; aucun port n'est encore qualifié.


## Profil C05c — réservations en mémoire

`noyau.reservations` importe seulement `noyau.stocks`. Le réseau, les dates,
l'ordonnanceur, l'affichage et les codecs de sauvegarde sont des raccords
facultatifs. Le stock, les allocations et la révision composée sont publiés
ensemble par remplacement d'un instantané. Le nom réutilisable d'une réservation
ne suffit pas à autoriser une opération : un ticket distingue chaque occurrence.
Un portage peut employer un handle avec génération, avec refus explicite à
l'épuisement de sa plage ; il ne doit pas confondre deux occurrences.

Les quantités et limites C05a restent exactes. Les révisions locales Python ne
sont pas de nouveaux champs filaires bornés ; un format de reprise futur devra
choisir ses bornes et régénérer les tickets locaux. Les tests de séquences et les
exemples du [guide C05c](C05C_RESERVATIONS_LOCALES.md) fixent les refus, l'ordre de
contrôle et les états utiles sans imposer les classes Python aux autres langages.

## Profil C05d — recettes instantanées et publication locale

Le noyau `transformations` importe seulement `stocks`. Le raccord `reserved_transformations` ajoute `reservations`. Le coordinateur facultatif `resource_actions` réutilise les charges exactes du codec et Accept/Reject ; aucun ordonnanceur, réseau, affichage ni base de données n’est nécessaire.

Chaque recette contient au plus 128 ports et 16 lois de bilan ; une loi fournit au plus 128 coefficients entiers non négatifs. Quantités par port, multiplicateur et coefficients individuels sont bornés par `2**63-1`. Le produit quantité × multiplicateur est calculé exactement, puis refusé s’il ne tient pas cette borne par port. Les débits agrégés atteignent au plus `128 * MAX_QUANTITY` ; chaque somme pondérée exécutée au plus `128 * MAX_QUANTITY**2`. Un port doit conserver ces domaines dérivés avec des intermédiaires assez larges ou un calcul vérifié. Les quantités de types différents ne s’additionnent que via une contribution explicitement déclarée.

Les charges d’effet conservent le profil JSON exact existant : nombres entiers jusqu’à `2**53-1` en valeur absolue, absence de flottants et documents bornés. Une grande quantité de stock est encodée en chaîne décimale par une règle qui en a besoin ; aucune conversion silencieuse n’est fournie. Le callback et ses paramètres déclarés ne sont pas un programme portable sérialisé.

Les [vecteurs C05d](../tests/fixtures/c05d-vectors.json), oracles et exemples du [guide](C05D_TRANSFORMATIONS_ET_EFFETS.md) peuvent servir de référence à une implantation Nim/C/Rust. Les identités locales de plans et tickets nécessitent une convention équivalente propre au portage. Aucun second langage, export global de recette ou codec de reprise composé n’est encore qualifié.
