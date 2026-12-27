# F05 — Réseaux, transport et échanges de grandeurs

**Statut : transferts C05a et réseaux à capacité C05b disponibles ; flux continus et équipements spécialisés encore proposés, 27 décembre 2026.** Cette famille relie des capacités de production, de stockage, de consommation et de transport. Elle propose une structure commune et plusieurs lois spécialisées ; elle n'assimile pas eau, chaleur, électricité et information à une unique grandeur interchangeable.

[C05a](../C05A_STOCKS_ET_TRANSFERTS.md) fournit une première primitive locale réutilisable : transfert exact entre contenants d’une même ressource, capacités et publication commune sous un propriétaire. Cette capacité n’implémente pas encore les ports, la connectivité, le temps de parcours, le débit ou les pertes du réseau décrit ci-dessous. Elle fonctionne sans carte, tuyau affiché ni ordonnanceur.

[C05b](../F05_1_RESEAUX_A_CAPACITE.md) fournit une tranche de F05.1–2 : graphe d’une ressource, liaisons orientées ou bidirectionnelles, fermeture, demandes par priorité, allocation bornée et raccord aux stocks. Une capacité est une quantité par allocation, pas un débit implicite. La topologie ne possède aucun stock. Le partage proportionnel, les délais, les réservations de capacité et les lois de milieu restent à développer.

[C05c](../C05C_RESERVATIONS_LOCALES.md) peut limiter les offres C05b à la quantité libre ou à l'allocation d'un ticket. Le résultat réseau est ensuite soumis au registre réservé ; publier directement le plan C05a contournerait les engagements. Réservation de quantité source, capacité de liaison et place en destination restent trois contraintes différentes.

## 1. Rôle et frontières

F05 calcule ce qui peut passer d'un endroit ou d'un équipement à un autre, à quel débit, avec quel délai, quelles pertes et quelles contraintes. Le premier usage peut être un circuit d'eau, un réseau énergétique abstrait, une ventilation, un échange thermique ou un acheminement de lots entre lieux.

La structure est un graphe de ports et de connexions ; elle peut exister sans coordonnées. Les tuyaux visibles viennent de F02/F03 si le jeu en a besoin. La fabrication ou la conversion d'une ressource relève de F06. La décision de commander une pompe appartient au contrôleur choisi. F05 applique les demandes admissibles et décrit les conséquences, sans donner aux agents une connaissance automatique de toutes les pannes.

## 2. Arbre des sous-familles

- **F05.A — Ports et connexions** : extrémités typées ; sens permis ; compatibilité ; activation ; capacité ; topologie ; réseaux distincts sur un même objet.
- **F05.B — Réserves et frontières** : réservoir ; capacité ; source externe ; puits ; milieu extérieur ; état aux limites ; inventaire en transit.
- **F05.C — Transport discret** : transfert de lots ; files ; réservation ; débit maximal ; délai de trajet ; perte ; livraison partielle.
- **F05.D — Flux continus simplifiés** : bilan de quantité ; conductance ; potentiel moteur ; résistance ; mélange ; redistribution.
- **F05.E — Milieux spécialisés** : liquides ; gaz et atmosphères ; énergie électrique abstraite ou circuit sélectionné ; conduction et échanges thermiques.
- **F05.F — Équipements de réseau** : conduite ; vanne ; pompe ; échangeur ; stockage ; répartiteur ; interrupteur ; filtre ; capteur.
- **F05.G — Résolution et allocation** : contraintes de débit ; limites de stockage ; partage entre demandes ; priorités explicites ; convergence ; composants connexes.
- **F05.H — Incidents et diagnostic** : rupture ; obstruction ; fuite ; saturation ; panne ; isolation ; récupération ; événements de seuil.

Le transport d'un message peut réutiliser un délai et une capacité ; sa signification et sa réception cognitive appartiennent à F08. La géométrie d'un réseau routier et le mouvement d'un véhicule ne sont pas remplacés automatiquement par un débit abstrait de marchandises.

## 3. Granularité minimale utile

La primitive minimale est **un port typé relié à un autre port par une loi de transfert**, avec une quantité stockée si le modèle possède de l'accumulation. Un port n'est pas forcément situé sur une cellule. Un conduit étroit peut traverser plusieurs cellules de construction sans imposer leur subdivision.

Un réseau d'air peut commencer par des volumes considérés homogènes, connectés par des ouvertures. Cette hypothèse ne décrit pas les tourbillons ou les gradients fins de chaque pièce. Un réseau de chaleur peut commencer par des capacités thermiques et des conductances. Un réseau d'énergie peut commencer par un bilan de puissance et un stockage, sans prétendre reproduire un circuit électrique complet.

La résolution est déclarée par réseau : « pièce homogène », « conduit à délai », « liaison instantanée à l'échelle choisie », etc. Un raffinement n'est accepté que si les quantités et frontières sont convertibles selon F14. Le résultat ne doit pas changer simplement parce qu'une caméra s'approche d'une conduite.

## 4. Données nécessaires et options

| Primitive | Données nécessaires | Options |
| --- | --- | --- |
| Port | Identifiant, type de grandeur, unité, fournisseur de stock ou de frontière, sens admis | Position, pression, température, composition, capacité de raccordement |
| Connexion | Identifiant, ports, loi de transport et paramètres, état actif | Longueur, délai, pertes, état matériel, dépendance à un actionneur |
| Réserve | Quantité autoritaire, unité, capacité ou limite annoncée, révision | Composition, énergie interne, état thermodynamique simplifié |
| Source ou puits | Contrat de frontière, quantité ou puissance disponible, intervalle de validité | Débit variable, coût, provenance ou limite cumulative |
| Demande | Consommateur, quantité/débit souhaité, intervalle et politique d'allocation | Priorité, minimum utile, interruption possible |
| Fournisseur de résolution | Modèle, domaine, tolérances, limites et états nécessaires | Pas adaptatif, prédiction d'événements, parallélisation interne |

Les unités ne sont pas implicites : kg/s n'est pas m³/s sans loi de conversion ; W représente une puissance et J une énergie ; K est une température et non une quantité conservée. Une capacité « infinie » ou une source illimitée est une frontière de scénario explicite, enregistrée au bilan.

**Autorité.** Une réserve matérielle peut être possédée par F03 ou par le modèle de milieu distribué F05. Le contrat sélectionne un seul propriétaire. F05 ne tient alors qu'une vue révisée ou une réservation chez l'autre fournisseur. La composition et l'énergie transportées par un fluide suivent les transferts déclarés ; elles ne sont pas reconstituées après coup à partir d'une moyenne arbitraire.

## 5. Bilans et lois de transfert

Pour une grandeur conservée par le modèle, le bilan d'un nœud sur un intervalle est :

$$
Q_{fin}-Q_{début}=\sum Q_{entrées}-\sum Q_{sorties}+Q_{sources}-Q_{puits}.
$$

Les pertes ont une destination ou un compte externe explicite. Une fuite de gaz vers l'extérieur sort du système fermé local ; elle n'est pas une disparition inexpliquée. Une conversion entre plusieurs grandeurs relève d'une loi nommée, avec ses rendements et déchets. La température moyenne n'est pas conservée : un mélange thermique doit se fonder sur le modèle d'énergie et de capacités retenu.

Le débit calculé respecte à la fois le stock disponible, l'espace dans la destination, les contraintes des connexions et le domaine de la loi. Un grand pas ne doit pas vider un réservoir au-delà de zéro. Il faut réduire l'intervalle, borner la quantité transférée de manière cohérente ou intégrer analytiquement l'événement d'épuisement.

Les boucles de réseau sont légitimes. Le contrat peut sélectionner une résolution simultanée ou une itération convergente avec tolérance annoncée. Il ne faut pas dépendre de l'ordre accidentel des arêtes. Un réseau sous-déterminé, par exemple faute d'une condition de frontière requise, produit un diagnostic explicite. Le modèle ne résout pas une singularité en injectant une valeur cachée.

## 6. Contrats, temps et couplages

Interfaces conceptuelles : `connect(ports, law)`, `request_supply(demand)`, `predict_next_boundary()`, `advance_until(deadline, inputs)` et `read_balance(interval)`. Une topologie nouvelle est préparée, validée et publiée dans une transaction cohérente. Un tuyau démonté ne peut laisser passer un flux pendant une partie de l'étape sans que ce choix soit daté.

F01 fournit les échéances. Les réseaux au repos peuvent dormir ; un changement de demande, de stock, de commande ou de topologie les réveille. Les modèles lents n'utilisent pas obligatoirement le pas de la mécanique. Lorsque le couplage est fort, la recette de composition choisit un échange plus fréquent ou une résolution itérative, avec limite de travail et critère d'arrêt.

| Partenaire | Contrat | Condition d'utilisation |
| --- | --- | --- |
| F02 — Espaces | Frontières, volumes et connectivité | Si une porte ou une séparation spatiale modifie le réseau |
| F03 — Matière | Réserves, matériaux, équipements et capacités | Si le réseau utilise des objets ; propriété du stock désignée une fois |
| F04 — Dynamique | Pression exercée, pesanteur, mouvement ou chaleur dissipée | Si la loi dépend de la mécanique ; fréquence de couplage déclarée |
| F06 — Processus | Demandes, conversion, production et consommation | Une pompe ou machine doit obtenir les ressources nécessaires avant de produire un effet accepté |
| F07 — Vivant | Ressources respirables, chaleur et autres expositions | Seulement si le modèle biologique connaît ces grandeurs et leurs unités |
| F08 — Information | Mesures et état observable | Une panne réelle et une panne connue par un agent restent distinctes |
| F11/F12 — Société et économie | Priorités, accès et coût | Si la politique d'allocation les utilise ; le réseau ne fabrique pas une légitimité sociale |
| F14/F15 | Agrégation, état et reprise | Conservation des stocks, des quantités en transit et des échéances |

Le noyau descriptif dépend de F00. Le transport évolutif utilise F01. Les fournisseurs de stocks peuvent être locaux : une démonstration autonome à trois réservoirs n'a besoin ni d'objets graphiques, ni d'agents, ni de société.

## 7. CPU et modes de dégradation

Le calcul se concentre sur les composants connexes actifs. Les coefficients ou factorisations réutilisables sont invalidés seulement quand leurs dépendances changent. Les grands domaines homogènes peuvent rester agrégés. Le modèle détaillé est une capacité optionnelle, jamais une condition préalable à un jeu fonctionnel.

Un dépassement de budget retourne l'instant atteint et le diagnostic. Il peut conduire le jeu à ralentir le temps simulé ou à sélectionner explicitement un modèle compatible plus simple à une frontière de migration. Réduire secrètement un débit pour conserver le nombre d'images par seconde serait une modification de règle, donc une erreur.

## 8. Plan de développement

| Lot | Livrable | Dépendances | Critères d'acceptation |
| --- | --- | --- | --- |
| **F05.1 — Ports et bilans** | Graphe typé, réserves, frontières et registre des transferts | F00 ; stock local ou F03.2 | Unités compatibles ; source et puits explicites ; aucun double propriétaire ; bilan fermé sans perte inexpliquée |
| **F05.2 — Transport et allocation** | Capacité, délai, files, réservations et partage de demandes | F05.1 ; F01 | Saturation, concurrence et livraison partielle ; reprise conserve les quantités en transit ; ordre stable ou simultané défini |
| **F05.3 — Premières lois continues** | Un modèle thermique simple et un modèle de milieu homogène sélectionné | F05.1–2 ; propriétés du modèle fournies explicitement ou via F03 | Équilibre simple attendu ; absence de stock négatif ; variation de pas contrôlée ; domaine annoncé |
| **F05.4 — Topologie et incidents** | Vannes, ouvertures, coupures, fuites et diagnostic | F05.3 ; F02 facultatif | Fermeture à date connue ; isolation d'une branche ; perte comptée vers une frontière ; réveil après modification |
| **F05.5 — Couplages et recettes** | Actionneur alimenté, atelier, habitat et tests de boucle | F05.1–4 ; F04/F06/F07 selon recette | Besoin d'énergie réellement satisfait ; pas de double conversion ; stabilité du couplage dans le domaine testé ; fonctionnement sans GPU |

## 9. Scènes et limites

Trois premières scènes suffisent à éprouver des usages distincts : réserve d'eau et vanne ; pièce chauffée avec échange vers l'extérieur ; habitat pressurisé relié à une réserve. Une scène de moulin médiéval et une scène de refroidissement spatial réutilisent ensuite ports, lois et bilans avec des paramètres différents.

Les équations complètes de fluide, les circuits électriques haute fidélité, la propagation électromagnétique et les phénomènes turbulents ne sont pas requis par ce plan initial. Une capacité de réseau générique n'est pas une preuve de fidélité à chacun de ces domaines. Chaque spécialisation devra préciser ses variables d'état, sa validation et son coût mesuré.

Critère transversal d’autonomie : exercer les ports requis avec un fournisseur minimal de test, sans import du moteur de domaine facultatif correspondant.
