# F04 — Dynamique, champs, contacts et contraintes

**Statut : cinématique C02d, mécanique C04a, appui C04b et segments/parcours/exécution/admission C04c.1–4 disponibles ; contacts généraux encore proposés, 26 décembre 2026.** La famille regroupe des modèles physiques sélectionnables, avec leur domaine de validité. Elle vise une cohérence utile au jeu et à la simulation ; elle ne promet pas un réalisme universel. Le fonctionnement de base utilise le CPU et ne dépend d'aucun moteur graphique.

[C02d](../C02D_INTERACTIONS_ET_MOUVEMENT.md) fournit le contrôle continu d'une translation de boîtes et les rencontres associées. Son paramètre de parcours va de 0 à 1 sans horloge imposée. La règle commune d'interaction compare un score d'effort et une résistance ; elle peut être spécialisée. Déplacement coordonné, remplacement et pénétration sont des effets configurables, sans impulsion, gravité ou dommage déduit. Ce profil utilisable ne constitue pas l'intégrateur ni le solveur de contacts décrits plus loin.

[C04a](../C04A_MECANIQUE_ELEMENTAIRE.md) livre séparément masse, vitesse, forces et impulsions nommées, accélérations uniformes explicites et intégration Euler semi-implicite bornée. Son résultat est une proposition de vitesse et de déplacement ; aucune pose concurrente, collision, ressource consommée ou gravité automatique n’est créée. Le calcul est autonome, sans dépendance d’exécution à F00/F01/F02. Il couvre une partie de F04.B/D/E ; le plan complet ci-dessous garde ses autres critères.

[C04b](../C04B_APPUI_ET_DEPLACEMENT.md) compose C04a et C02d : un corps par opération, obstacles immobiles, appui horizontal infini explicite, au plus deux segments jusqu’au contact puis tangentiel. Il prépare vitesse, occupation et réaction normale avant publication ; l’adaptateur graphique facultatif ajoute la scène au même engagement local. Repos validé, invalidations et réveil sont explicites. Une plateforme finie, un rebond, un frottement ou une collision multibody ne sont pas déduits de ce premier appui.

**C04c.1 — Segment prescrit daté est livré après C03b.** [`noyau.locomotion`](../../noyau/locomotion.py) fournit une règle de durée et une règle de vitesse maximale, avec position analytique à la date demandée. Ce calcul exact 2D/3D n’exige ni masse, force, agent, occupation ni affichage. Il ne publie aucune pose. Le [guide C04c.1](../C04C1_DEPLACEMENTS_DATES.md) précise le profil. [C04c.2](../C04C2_PARCOURS_ET_ATTENTES.md) compose ces segments en parcours fournis et attentes, avec règle commune ou par étape. Lecture directe et export facultatif ne demandent ni journal ni position autoritaire.

[C04c.3](../C04C3_EXECUTION_ET_INTERRUPTION.md) ajoute un contrôleur facultatif pour exécuter ce parcours avec démarrage, pause, reprise, arrêt et remplacement de consigne. Il publie ensemble position et progression, distingue date courante et temps consommé, et réutilise le parcours lors d’une reprise. L’état courant suffit en mémoire ; un adaptateur séparé permet sa conservation. [C04c.4](../C04C4_ADMISSION_SPATIALE.md) fournit le raccord bloquant facultatif, par portions réellement traversées, avec occupation dérivée d’une ancre et budget partagé.

## 1. Rôle et frontières

F04 calcule comment les forces, les impulsions, les champs et les contraintes font évoluer un état mécanique. Elle peut être utilisée pour une pierre qui tombe, une porte articulée, un véhicule ou un intérieur soumis à une accélération. Le calcul d'une accélération locale peut être utilisé seul, sans solveur complet de corps rigides.

F02 fournit les repères et les supports de requêtes ; F03 fournit les propriétés matérielles ; F01 organise les rendez-vous temporels. F04 possède les poses et vitesses des corps dont elle est le fournisseur actif. Le rendu interpole des instantanés ; il ne corrige jamais une trajectoire autoritaire pour que l'image soit plus jolie.

Le choix de modèle est explicite : trajectoire prescrite, point matériel, corps rigide ou règle d'appui simplifiée ne signifient pas la même chose. Un personnage qui suit une route abstraite n'est pas présenté comme un corps soumis à toutes les collisions physiques.

## 2. Arbre des sous-familles

- **F04.A — Cinématique** : pose ; vitesse ; accélération ; orientation ; trajectoire prescrite ; contraintes de validité.
- **F04.A1 — Trajet linéaire livré par C02d** : translation de volumes entiers ; rencontres continues ; contrôle des positions finales publiées ; budget et domaine explicites. Les mouvements courbes, rotations et changements de forme continus suivent leurs propres contrats.
- **F04.A2 — Déplacement daté C04c** : C04c.1 livre le segment à durée ou vitesse maximale ; C04c.2 les parcours et attentes fournis ; C04c.3 l’exécution interruptible, avec position unique et export de reprise facultatif. C04c.4 raccorde l’exécution au contrôle continu C02d dans le profil bloquant. La sélection autonome de destination appartient à F09 et la recherche de parcours à F02.
- **F04.B — Champs** : champ uniforme ; gravitation centrale ; champs composés ; échantillonnage spatial ; domaines et frontières.
- **F04.C — Référentiels accélérés** : accélération de l'origine ; rotation ; vitesse angulaire ; accélération angulaire ; effets inertiels ; transformations cohérentes.
- **F04.D — Forces et impulsions** : force appliquée ; point d'application ; couple ; impulsion ; modèle d'actionneur ; réaction et source d'énergie éventuelle.
- **F04.E — Corps et intégration** : point matériel ; corps rigide ; masse et inertie ; intégrateur ; estimation d'erreur ; sous-pas ; mise en sommeil.
- **F04.F — Contacts et appuis** : candidats de collision ; distance ou pénétration ; normale ; réaction ; frottement ; restitution ; maintien d'un appui.
- **F04.F1 — Appui plan livré par C04b** : condition de bord infinie déclarée ; contact et glissement sans frottement ; réaction normale explicite ; refus intégral devant les autres obstacles ; preuve de repos réutilisable sur le même instantané.
- **F04.G — Contraintes et liaisons** : fixation ; articulation ; liaison déformable simplifiée ; limite ; rupture déclarée ; résolution des contraintes.
- **F04.H — Extensions spécialisées** : orbites ; propulsion ; mécanique relativiste limitée ; déformation ; modèles fluides détaillés. Chaque extension est facultative et annonce ses hypothèses.
- **F04.H1 — Orbites et trajets simplifiés** : ellipse fixe autour d'un seul parent, position lue à toute date ; trajet autour d'un seul astre à la fois ; aucun problème à N corps ; [contrat](../F04H_ORBITES_ET_TRAJETS.md).

Ces capacités peuvent être livrées séparément. La présence d'un catalogue de champs n'oblige pas à installer un moteur de contacts complexes.

## 3. Granularité minimale utile

La primitive la plus fine est **un état mécanique situé dans un repère**, ou **une contribution de force/champ appliquée à cet état**. Une cellule de construction n'est pas automatiquement un corps rigide. Un bâtiment immobile peut partager un ensemble de formes statiques ; seules une porte mobile, une poutre détachée ou une pierre lancée deviennent des corps actifs.

La précision spatiale du corps dépend de sa géométrie, indépendamment des cellules de 0,5 m proposées pour la construction. Le pas d'intégration dépend du modèle et de ses critères de stabilité ou d'erreur. Le quantum logique de 1/120 s est un profil d'ordonnancement proposé ; il ne doit ni interdire un sous-pas plus court, ni imposer 120 évaluations de toute la physique par seconde.

Les événements de contact et changements de modèle ont un temps et une politique d'arrondi explicites. Une collision détectée entre deux échéances ne peut être placée arbitrairement après la fin du mouvement si cela permet de traverser une paroi.

## 4. Données nécessaires et options

| Capacité | Données nécessaires | Options |
| --- | --- | --- |
| État cinématique d’un corps | Identifiant du corps, repère, pose, instant, mode de mouvement | Historique compact, trajectoire prescrite, limites |
| Calcul pur de trajectoire | Origine, destination ou étapes, départ daté et règles utiles | Export de définition ; identité du mobile et conservation laissées à l’hôte |
| Exécution locale de parcours C04c.3 | Horloge, position, date courante, mode et révision ; parcours et temps consommé seulement tant qu’il est actif | Révision attendue, préparation avant publication et export de reprise ; aucun identifiant de commande ou journal imposé |
| Point matériel dynamique | Masse positive, position, vitesse, forces et modèle d'intégration | Champ local, traînée, impulsions |
| Corps rigide | Données précédentes, orientation, vitesse angulaire, inertie valide et centre de masse | Formes de contact, attaches, articulations |
| Champ | Identifiant, unités, domaine, fonction d'échantillonnage et provenance | Gradient, dérivées, borne d'erreur et version |
| Contact | Deux participants, normale, géométrie de contact, convention de signe | Frottement, restitution, persistance du contact |
| Contrainte | Participants, degrés de liberté concernés, paramètres et politique de résolution | Limites d'effort, rupture et dissipation |

Les unités du profil SI sont m, s, kg, m/s, m/s², N, N·m et kg·m² ; les angles sont exprimés en radians. Masse, inertie et géométrie doivent être cohérentes. Une masse « infinie » appartient à une convention de corps statique ; elle n'est pas une valeur flottante injectée dans les calculs ordinaires.

Une loi d'effort maximal ou de dommage peut être une convention de jeu. Elle doit être identifiée comme telle, avec sa source de paramètres, au lieu de prendre l'apparence d'une limite médicale ou d'un calcul structurel validé.

## 5. Gravitation, référentiel et appui : trois responsabilités distinctes

Pour un modèle newtonien, une écriture utile dans le repère local est :

$$
\mathbf a_{rel}=R^T\bigl(\mathbf g_{ext}(\mathbf x,t)-\mathbf a_O\bigr)
-2\boldsymbol\omega\times\mathbf v_{rel}
-\boldsymbol\alpha\times\mathbf r
-\boldsymbol\omega\times(\boldsymbol\omega\times\mathbf r)
 +\mathbf F_{non\ grav}/m.
$$

Ici, `R` transforme du repère local vers le repère inertiel ; `a_O` est l'accélération inertielle de son origine ; `r`, `v_rel`, `omega` et `alpha` sont exprimés localement. Le contrat doit conserver ces conventions. La dernière contribution comprend notamment les contacts et les appuis, exprimés dans le même repère. Cette équation ne définit pas un modèle relativiste.

Un intérieur de vaisseau en chute libre soustrait l'accélération de son origine : un champ presque uniforme peut alors s'annuler localement, en laissant les variations spatiales. Un habitat posé sur un sol ne doit pas recevoir automatiquement ce traitement de chute libre. Le champ gravitationnel y reste présent et le sol fournit une réaction d'appui. Une centrifugation et l'effet de Coriolis exigent les vitesses relatives pertinentes ; retourner un terme calculable ne prouve pas qu'il est effectivement utilisé par la locomotion.

Deux représentations équivalentes peuvent être proposées : champ externe plus accélération inertielle du repère, ou champ différentiel plus accélération propre déclarée. Elles ne doivent pas être superposées, sous peine de compter une accélération deux fois. Chaque fournisseur annonce celle qu'il utilise.

Le service d'« appui acceptable » est une politique distincte du solveur de contact. Il peut comparer direction, pente et accélération à des seuils de gameplay. Cette commodité ne suffit pas à simuler une chute, un glissement ou la rupture d'une attache.

## 6. Contrats, temps et activation

Interfaces conceptuelles : `sample_field(position, velocity, frame, time)`, `apply_impulse(body, impulse, point)`, `propose_force(source, interval)`, `advance_until(deadline, inputs, budget)` et `read_snapshot(time)`. Les résultats d'avancement indiquent l'instant réellement atteint, les événements produits, le travail effectué et une éventuelle borne d'erreur. Un budget épuisé ne permet pas de prétendre que l'échéance a été atteinte.

F01 transmet une échéance et les événements prévisibles. F04 choisit ses sous-pas dans le profil autorisé et s'arrête aux discontinuités pertinentes : activation d'un actionneur, rupture, changement de champ ou frontière de contact. Une avance rapide analytique n'est permise que si le modèle et les événements intermédiaires sont compatibles. Le temps propre et le temps de référence d'une extension relativiste doivent rester identifiés séparément. Si un événement est découvert avant la cible demandée, les propositions couplées au-delà sont recalculées ou invalidées avant engagement commun ; le travail d'une machine ne continue pas après sa rupture détectée.

| Couplage | Données échangées | Condition et autorité |
| --- | --- | --- |
| F02 | Repères, géométrie et voisinages | Si un espace est utilisé ; F04 publie la pose dynamique datée |
| F03 | Masse, inertie, surfaces et attaches | Si le corps est lié à un objet matériel ; mise à jour atomique lors d'un changement de composition |
| F05 | Efforts, dissipation, pression ou énergie consommée | Si un réseau alimente ou charge le corps ; pas d'actionneur consommant une énergie fictive en parallèle |
| F06 | Activation et fin d'une action mécanique | Si une tâche pilote le mouvement ; intentions séparées des effets vérifiés |
| F07/F09 | Expositions et locomotion | Seulement si le modèle biologique ou comportemental les demande ; aucune interprétation médicale implicite |
| F14 | État agrégé et raffinement | Modèle de transfert annoncé ; conservation et erreurs évaluées |
| F16 | Instantanés et événements visuels | Lecture seule ; fréquence de dessin sans effet sur la trajectoire |

F00 fournit les types ; F01 est nécessaire à l'avancement orchestré. Une évaluation pure de champ peut être appelée avec un temps fourni, sans boucle F01 active. Les autres familles restent facultatives via des fournisseurs de données.

Pour un corps actif, un changement de composition exige aussi une politique mécanique : état des éléments entrants/sortants, repères, impulsions éventuelles, masse, centre de masse et inertie mis à jour. L'atomicité seule ne garantit pas la conservation de la quantité de mouvement. Un fournisseur sans ce modèle refuse la transformation sur un corps actif ou la limite aux situations explicitement admises par son profil.

## 7. CPU, sommeil et répétabilité

La première implantation privilégiera peu de corps dynamiques, des formes simples, une large phase de voisinage et des régions actives. Les corps au repos sont mis en sommeil avec des règles de réveil : contact modifié, force, mouvement de support ou champ significativement modifié. Le rendu ne décide pas ce réveil.

Un profil choisit les itérations, tolérances, limites et ordre de résolution. La répétabilité doit être qualifiée : mêmes commandes et même fournisseur peuvent produire un résultat identique dans un environnement fixé ; un changement de langage ou de solveur peut nécessiter une comparaison à tolérance. La parallélisation ne peut pas modifier silencieusement les priorités de contacts ou le bilan d'un actionneur.

## 8. Plan de développement

| Lot | Livrable | Dépendances | Critères d'acceptation |
| --- | --- | --- | --- |
| **F04.1 — Champs et cinématique** | Vecteurs dimensionnés, poses datées, champs uniformes et centraux simples | F00 ; repères F02 ou fournisseur équivalent | Champ et changement de repère cohérents ; erreurs hors domaine explicites ; aucun affichage requis |
| **F04.1a — Locomotion prescrite (C04c.1–4 livrés)** | Segment daté, parcours fourni, exécution interruptible et admission bloquante facultative | Types spatiaux C02a, dates/durées F01 et codec F00 pour l’échange ; C02d seulement pour le raccord choisi | Coins et bornes respectés ; pause sans progression ; reprise sans reconstruction ; position/progression publiées ensemble ; préparation périmée refusée ; conservation choisie |
| **F04.2 — Référentiels et intégration** | Accélération de repère, rotation, points matériels et sous-pas | F04.1 ; F01 | Chute libre versus habitat posé ; rotation avec vitesse relative non nulle ; convergence temporelle mesurée |
| **F04.3 — Corps et contraintes simples** | Masse, inertie, forces, couples et fixations | F04.2 ; F03 ou données explicites | Force sans couple, couple sans translation, rotation normalisée ; bilan de travail et dissipation annoncés |
| **F04.4 — Contacts et appuis** | Premières formes, contacts, frottement et sommeil | F04.3 ; port de requêtes spatiales, fourni par F02 ou l'hôte | Chute sur un plan, repos stable à tolérance, glissement configuré, réveil sur support changé ; aucun passage de paroi dans le domaine testé |
| **F04.5 — Extensions et migration** | Adaptateurs Vaisseau/Germe ; sélection d'un premier modèle spécialisé | F04.1–4 et contrats de migration | Scènes SF et médiévales ; comparaison aux preuves historiques ; divergences expliquées ; aucune équivalence globale revendiquée sans test |

### Conventions livrées en C04c.1–4 et extensions suivantes

Un mobile peut conserver son identité et sa taille entière chez l’hôte. Le plan pur conserve les points de départ et de destination, la date de départ et une règle immuable. `DurationRule` impose des tics logiques ; `SpeedRule` fournit une vitesse euclidienne maximale dans l’unité des coordonnées par seconde, avec quantum temporel déclaré. La durée est arrondie au premier tic respectant cette limite, puis le segment est parcouru uniformément. Une attente est un segment nul de durée positive. C04c.2 fournit les étapes explicites `MoveTo` et `WaitFor` et les compose dans l’ordre choisi. Accélération prescrite, rotations et locomotion liée au terrain viendront avec leurs preuves.

Le calcul pur fournit une position datée, une progression exacte et le statut du segment à cette date. La fin est calculée lors de la construction. La progression se calcule directement depuis l’origine datée, sans accumuler un petit déplacement à chaque image. C04c.3 utilise ce calcul pour avancer un état courant ; un changement de règle, de vitesse ou de consigne établit une nouvelle origine à la position effectivement atteinte. Une pause conserve cette position et le temps de parcours déjà consommé, même pendant une attente. Une reprise conserve le parcours et ses index ; une arrivée libère cette définition et garde sa date réelle.

Le contrat de C04c.1 fixe les bornes rationnelles exactes, la métrique euclidienne et l’arrondi de l’arrivée. Les points doivent partager repère, dimension et définition d’unité ; l’hôte effectue les conversions nécessaires. Une position intermédiaire non représentable est refusée explicitement. Les consultations sont pures et indépendantes de la cadence d’animation ou de la grille de construction. Le contrôleur C04c.3 prépare l’avance et la commande avant de publier ensemble position et avancement. Si le jeu possède déjà la pose, l’intégration choisit une autorité unique et une frontière de publication commune ; deux propriétaires mis à jour successivement ne fournissent pas cette garantie.

Le parcours C04c.2 prépare ses segments et leurs bornes temporelles une fois ; une consultation cherche l’étape active sans parcourir le passé. Règle commune, réglages d’étapes et attentes suffisent à la définition. Aucune identité d’action, file ou sauvegarde n’est imposée. L’export choisi ne conserve que les entrées, et le lecteur reconstruit les caches avec son propre budget. Le jeu peut abandonner ou recalculer une proposition tant que les conséquences et engagements qu’il conserve restent cohérents.

C04c.3 conserve un état courant sans imposer de reçus ni de propriétaire C01 complet. Ses plans préparés sont locaux à une instance et deviennent périmés après une autre mutation ; ils ne sont pas des commandes réseau portables. L’export facultatif de l’exécution ajoute la position, les dates, le mode et le temps consommé nécessaires à une reprise locale. Un jeu peut aussi ne garder que position et date, puis redémarrer sans l’ancienne intention. Aucun de ces choix ne restaure à lui seul une scène ou les effets d’un autre domaine.

Le contrôle d’occupation reste facultatif, mais obligatoire pour un profil qui le déclare. Dans ce cas, le calcul analytique ne permet pas de sauter un obstacle : chaque portion avancée doit être vérifiée par C02d ou un fournisseur conforme, avec ses budgets. Ce raccord est livré par C04c.4 : il refuse tout le pas en cas de blocage ou de preuve incomplète. Le contrôleur C04c.3 seul ne constitue pas un profil avec obstacles. Fatigue, coût énergétique, permissions, recherche de chemin et évitement entre mobiles ne sont pas déduits d’une vitesse ; ils se branchent ultérieurement par des règles et propriétaires explicites.

## 9. Références et limites

La documentation primaire [Box2D — Simulation](https://box2d.org/documentation/md_simulation.html), consultée le 26 décembre 2026, illustre la séparation entre corps, formes, contacts, événements et sous-pas. Elle conforte l'intérêt d'une API par identifiants et d'une fréquence physique indépendante du dessin. Box2D est un moteur 2D ; cette référence n'en fait ni une dépendance obligatoire, ni une solution choisie pour la 3D du projet.

Les implémentations du Vaisseau sont des candidates à comparaison et à récupération d'algorithmes validés. Elles ne fixent pas l'architecture générique. La physique de contacts générale, la structure déformable, les interactions gravitationnelles à très nombreux corps et les extensions relativistes ne font pas partie du premier socle obligatoire. Leurs limites devront être déclarées dans les capacités des fournisseurs concernés.

Critère transversal d’autonomie : exercer les ports requis avec un fournisseur minimal de test, sans import du moteur de domaine facultatif correspondant.
