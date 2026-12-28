# F06 — Processus, travail, transformations et capacités d'action

**Statut : transitions géométriques C02d, réservations C05c, transformations/effets locaux C05d et activités à jalons C05e disponibles ; extensions de travail variable et coordination multi-activités proposées, 28 décembre 2026.** Cette famille décrit comment une intention devient une activité vérifiable et comment cette activité transforme un état. Elle peut faire fonctionner un atelier, une réparation, une construction, une livraison ou une démarche institutionnelle. Elle ne contient pas une économie, une intelligence artificielle ou un calendrier obligatoires.

[C02d](../C02D_INTERACTIONS_ET_MOUVEMENT.md) livre une première convergence entre capacités, règle et effets : une demande de translation peut déplacer une cible, la remplacer explicitement ou la pénétrer. Les changements géométriques sont préparés ensemble ; tout refus laisse l'état courant intact. Le protocole est local, sans travail écoulé, énergie consommée ni reprise durable. Fragmentation, contenance, dommage et processus biologiques peuvent réutiliser cette séparation des responsabilités, avec leurs propres états et contrats.

**Déplacement après C03b.** C04c.1–2 fournissent segments et parcours datés avec attentes planifiées ; [C04c.3](../C04C3_EXECUTION_ET_INTERRUPTION.md) ajoute l’exécution interruptible. F06 peut suivre ce déplacement comme une activité avec demande, attente, interruption et résultat, sans refaire le calcul de trajectoire. Ce raccord reste à développer et demeure facultatif : le mobile daté répond déjà directement à l’hôte. Voir le [plan C04c](../PLAN_AVANCEMENT.md).

[C05c](../C05C_RESERVATIONS_LOCALES.md) livre la première partie de F06.3 sans dépendre d'une activité temporelle : réserver, utiliser une allocation, libérer son reliquat et refuser un ticket ancien. Une recette hôte prépare coût comptable et effet immuable puis adopte une référence unique. [C05d](../C05D_TRANSFORMATIONS_ET_EFFETS.md) livre maintenant les recettes instantanées, bilans déclarés et publication commune des ressources et d’un effet détaché. [C05e](../C05E_ACTIVITES_DANS_LE_TEMPS.md) les applique aux jalons d’une activité interruptible. Les outils/créneaux, la reprise durable composée et la coordination de contrôleurs externes restent distincts.

### Portée livrée de C05d et C05e

`noyau.transformations` importe seulement les stocks et la bibliothèque standard. `noyau.reserved_transformations` raccorde les engagements existants sans les réinitialiser. `noyau.resource_actions` réutilise le codec et les réponses Accept/Reject de F00, sans imposer CommandOwner ni historique. L’effet peut être purement abstrait avec `resources=None`. Le callback vérifie ses préconditions dans la charge courante et reste pur ; son temps de calcul n’est pas borné par le codec. Un résultat refusé ne publie aucun coût.

`noyau.activities` fournit une occurrence à temps actif et des étapes finies, sans ressources, scène ni agent. L’hôte peut s’arrêter à `next_event_at`. `noyau.resource_activities` ajoute la réservation au démarrage et le coût/effet aux jalons, dans un état courant composé. Le checkpoint autonome de `noyau.activity_state` est facultatif ; il ne restaure pas les tickets et ressources de la composition. Les étapes ci-dessous décrivent la famille complète et ses suites, pas des capacités toutes achevées. C05e ne livre pas un ordonnanceur multi-activités, une productivité variable, une reprise durable composée ou une déduplication réseau.

## 1. Rôle et frontières

F06 porte le contrat d'une **action réalisable** : conditions, moyens, durée ou travail, ressources, effets et issues. Elle suit son exécution. F09 peut décider d'entreprendre l'action ; un joueur ou un script peut aussi la commander directement. F03 détient les stocks matériels ; F05 fournit les flux nécessaires ; F11 peut contrôler un droit ; F12 peut régler un paiement. F06 coordonne ces contributions selon une recette explicite.

Une action annoncée n'est pas encore un effet réalisé. « Construire une porte » peut être une intention, puis une réservation, puis du travail effectué, puis un assemblage livré. La bibliothèque doit rendre ces états inspectables. Elle ne doit pas confondre une animation terminée avec une production réellement disponible.

## 2. Arbre des sous-familles

- **F06.A — Capacités et possibilités d'action** : actions offertes ; participants ; outils admissibles ; entrées et sorties ; domaine d'utilisation.
- **F06.B — Recettes et transformations** : préconditions ; quantités ; travail ; conversions ; produits ; déchets ; variantes ; rendement.
- **F06.C — Instances d'activité** : identité ; état ; progression ; propriétaire de l'exécution ; résultats ; événements ; cause d'arrêt.
- **F06.D — Travail et ressources de service** : effort cumulé ; productivité ; disponibilité de main-d'œuvre ; puissance ; outil partagé ; occupation de poste.
- **F06.E — Réservations et arbitrage** : stocks ; emplacements ; créneaux ; équipements ; concurrence ; validité d'une réservation.
- **F06.F — Plans et dépendances** : étapes ; précédences ; parallélisme autorisé ; conditions de reprise ; points de décision ; sous-processus.
- **F06.G — Interruption et récupération** : pause ; suspension ; annulation ; échec ; déchets ; démontage ; reprise ; compensation définie.
- **F06.H — Adaptateurs de domaine** : fabrication ; construction ; réparation ; maintenance ; transport ; service ; procédure sociale ou administrative.

Cette liste ne signifie pas que tout événement du monde est une tâche. Une chute libre et une diffusion spontanée appartiennent à leurs modèles propres. F06 peut déclencher ou surveiller ces phénomènes, sans les réimplémenter comme des recettes artificielles.

## 3. Granularité minimale utile

La primitive minimale est **une transition d'état avec préconditions et effets déclarés**. Une activité prolongée ajoute un état de progression et des rendez-vous temporels. Le plus petit « morceau de travail » dépend de la capacité : une unité entière, un temps de service, une énergie, une quantité traitée ou une grandeur de travail abstraite explicitement définie.

L'heure de simulation, le calendrier narratif et la durée de fabrication n'ont pas à être égaux. Une recette peut demander trente secondes de service dans un jeu où l'on construirait l'objet en plusieurs heures dans la réalité. Ce choix raccourcit la recette ; il ne rend pas les déplacements ou la gravité trente fois plus rapides. Le profil de jeu nomme cette convention.

Une tâche peut être détaillée par étapes ou représentée par un progrès agrégé. On n'ajoute pas après coup des sorties fines incompatibles avec les ressources déjà consommées. F14 précise comment un chantier agrégé devient un ensemble de pièces et d'étapes suivies. La finesse peut être disponible dès la préparation d'un Germe, même si le joueur utilise initialement un préfabriqué.

## 4. Données nécessaires et options

| Primitive | Données nécessaires | Options |
| --- | --- | --- |
| Capacité | Identifiant et version, participants admissibles, préconditions, résultats possibles | Géométrie d'accès, compétence, outil, droit, risque de jeu |
| Recette | Entrées, sorties, règles de transformation, progression et critère de fin | Étapes, variantes, déchets, température, qualité, calendrier |
| Activité | Définition/version, état courant, progrès, horloge si temporelle et autorité locale | Identité durable, participants, provenance de commande, échéance, priorité, client, coût et reprise selon le profil |
| Réservation | Ressource, quantité ou créneau, détenteur, validité et politique de libération | Expiration, renouvellement, partage ou exclusivité |
| Effet proposé | Cible, opération, unité et précondition de l'état source | Clé d'idempotence durable si requise, compensabilité, résultat partiel et causalité |
| Résultat | État final ou intermédiaire, effets appliqués, ressources consommées et cause | Mesure de qualité, provenance, observations publiables |

Un prérequis optionnel devient obligatoire lorsque la recette l'active. L'absence de moteur de compétences ne doit pas imposer une compétence cachée de niveau zéro. Le profil peut fournir un facteur constant déclaré, ou refuser la recette si l'information est nécessaire.

Les dimensions sont explicites : secondes de service, joules, kilogrammes ou unités de production ne s'additionnent pas directement. Une productivité est une relation entre une grandeur de progression et une durée. Une durée positive n'implique pas que la tâche progresse pendant une panne, un déplacement ou une indisponibilité de l'agent.

## 5. Cycle de vie et protocole d'effet

Le cycle minimal est `proposée → validée → active → terminée`, avec des états explicites de refus, suspension, annulation et échec. La préparation propose les réservations et vérifie leur admissibilité sur la vue choisie. Leur acquisition, leur effet sur la disponibilité et le démarrage de l'activité sont engagés ensemble. Une activité dont la reprise durable est activée doit conserver ses réservations dans un point de reprise cohérent ; cette reprise composée reste future pour C05e. Les éventuels verrous temporaires internes sont distincts des réservations métier et libérés en cas d'échec. Aucun module ne doit écrire directement dans l'état interne d'un autre.

Une étape d'exécution suit une séquence définie :

1. Lire un instantané cohérent et les disponibilités confirmées.
2. Calculer le progrès possible jusqu'à l'échéance ou au prochain événement.
3. Proposer les consommations, transferts, productions et changements d'état.
4. Valider les versions et les contraintes de tous les fournisseurs concernés.
5. Publier l'ensemble accepté une fois, puis les événements correspondants.

Cette transaction peut être locale en mémoire ; elle n'impose ni serveur, ni protocole distribué. Si une contrainte a changé, l'activité recalcule ou se suspend sans produire une moitié invisible de son effet. Les commandes répétées avec la même identité d'opération ne doivent pas fabriquer deux objets dans un profil de déduplication durable ; C05e fournit seulement des propositions locales liées à leur état source et un curseur de jalons déjà engagés.

La réservation ne signifie pas consommation. Les ressources peuvent être consommées progressivement, au début ou à une étape précise : la recette le déclare. Une annulation libère ce qui est encore réservé ; elle ne recrée pas ce qui a déjà été brûlé, usé ou transformé. Des matériaux récupérables, un objet incomplet et des déchets sont des sorties possibles documentées. Une compensation est une nouvelle action, pas un effacement arbitraire du passé.

C05e applique cette convention avec des jalons ordonnés et des actions C05d. Une grande avance ne publie aucun de ses jalons si un jalon ultérieur de la même avance échoue ; les opérations déjà engagées auparavant restent acquises. La pause garde les allocations, l'annulation et la fin libèrent leur reliquat. Les produits intermédiaires sont des ressources explicites, utilisables par les étapes suivantes selon leur mode de financement.

## 6. Temps, concurrence et interactions

Une activité peut demander un rendez-vous à sa fin prévisible, à l'épuisement d'une réserve ou lors d'un seuil de progression. Si rien ne peut changer avant cette échéance, il n'est pas nécessaire de la recalculer à chaque tic de rendu. Une activité alimentée par un réseau variable réévalue ses prévisions lorsque la disponibilité change.

Les tâches concurrentes peuvent partager des ressources divisibles, mais un outil exclusif ou une quantité réservée n'est attribué qu'une fois. L'arbitrage utilise une politique annoncée : ordre de commande, priorité, partage proportionnel ou règle du jeu. Un tri par adresse mémoire ou une vitesse d'exécution différente entre threads ne peut décider du gagnant.

| Partenaire | Usage | Condition et frontière |
| --- | --- | --- |
| F02 — Espaces | Poste de travail, accès et emplacement réservé | Seulement pour une activité située ; une procédure abstraite n'a pas besoin de carte |
| F03 — Matière | Entrées, outils, sorties et assemblages | Transferts et consommations transactionnels ; aucun stock interne concurrent |
| F04 — Dynamique | Actionneur, déplacement ou effort mécanique | F06 demande ; F04 vérifie l'évolution et retourne les effets mécaniques réalisés |
| F05 — Réseaux | Puissance, débit et approvisionnement | Le progrès suit le service réellement reçu ; interruption si le minimum requis manque |
| F07 — Vivant | Fatigue, exposition et disponibilité | Si le jeu active ce modèle ; la quantité de travail n'est pas une loi biologique universelle |
| F08 — Information | Rapport d'avancement et résultat connu | Les observateurs reçoivent ce qu'ils peuvent connaître, pas automatiquement tous les états internes |
| F09 — Agents | Choix, affectation et changement d'intention | Un agent peut être remplacé par une commande directe ou un script |
| F10/F11 — Relations et société | Engagements, droits, obligations et procédures | Conditions locales explicites ; les faits d'exécution ne déterminent pas seuls une confiance ou une sanction |
| F12 — Économie | Contrats, coût, salaire et livraison | Règlement et production sont deux effets coordonnés, pas un crédit automatique à chaque animation |
| F13/F14/F15 | Plans, résolution, sauvegarde et reprise | Les activités, réservations, quantités consommées et échéances conservées doivent être reprises ensemble |

F00 et F01 constituent les dépendances de base pour une activité temporelle. Une transformation pure validée peut être utilisée sans ordonnanceur actif. Tous les services de domaine sont des ports optionnels, requis uniquement par les capacités déclarées de la recette choisie.

## 7. Mise en œuvre CPU et robustesse

Un hôte peut conserver une file d'activités actives ou en attente d'événement. Il ne doit pas parcourir chaque citoyen et chaque recette à chaque image. C05e fournit une occurrence autonome et sa prochaine échéance, pas cette file globale. Les définitions sont partagées, les états d'instance compacts, et les prédictions invalidées seulement par leurs dépendances.

Les transitions instantanées sont autorisées, mais les chaînes sans progrès temporel ou sans consommation d'une ressource bornée doivent être détectées. Une boucle de recettes produisant gratuitement leur propre entrée est un problème de configuration à signaler. Le profil fixe une limite d'événements à un même instant et renvoie un diagnostic au lieu de bloquer le système. C05e borne le nombre total d'étapes et les jalons par avance, avant tout effet.

Les fournisseurs doivent pouvoir être remplacés à un point sûr : aucune étape ne reste à moitié publiée, les réservations conservées sont exportables selon un format choisi, et une reprise vérifie les versions des recettes. Une migration qui change les rendements d'une recette en cours requiert une politique explicite ; elle n'altère pas rétroactivement les produits déjà livrés. Les capacités locales de C05c ne sont pas encore des tickets durables exportables ; ce raccord reste un chantier distinct.

## 8. Plan de développement

| Lot | Livrable | Dépendances | Critères d'acceptation |
| --- | --- | --- | --- |
| **F06.1 — Capacités et transitions** | Schémas d'action, états et résultats ; exécution pure. Tranche locale C05d livrée | F00 | Précondition échouée sans effet ; capacités manquantes nommées ; application idempotente selon le profil |
| **F06.2 — Activités et temps** | Tranche C05e livrée : temps actif, jalons, prochaine échéance, pause/reprise et annulation | F00/F01 ; C05d seulement pour l'adaptateur productif | Même résultat avec découpage temporel équivalent lorsque toutes les avances sont admises ; dates réelles et pause sans progrès ; calendrier distinct de la durée |
| **F06.2a — Raccord au déplacement C04c (prévu)** | Suivi d’une consigne, attente, pause/reprise et résultat d’arrivée | Port d’exécution C04c et dates F01 ; F09 facultatif | Acceptation distincte d’arrivée ; pause sans chemin parcouru ; changement de consigne sans double exécution ; aucune seconde pose chez F06 |
| **F06.3 — Réservations et effets coordonnés** | Stocks locaux C05c, coût/effet C05d et jalons C05e livrés ; outils et emplacements réservés futurs | Port transactionnel de ressources (F03.2 ou hôte) ; port spatial uniquement pour les tâches situées | Deux tâches ne dépensent pas le même stock ; annulation conserve consommations et déchets ; conflit de révision sans effet partiel |
| **F06.4 — Plans et alimentation variable** | Étapes séquentielles C05e livrées ; dépendances, service réseau variable et coordination multi-activités futurs | F06.3 ; F05 si activé | Machine suspendue en panne ; reprise correcte ; parallélisme sans double utilisation d'outil ; boucle instantanée détectée |
| **F06.5 — Recettes réutilisables et migration** | Atelier médiéval, maintenance SF, service abstrait et transfert d'activité | F06.1–4 ; F15 pour reprise persistante | Même contrat utilisé dans les trois contextes ; sauvegarde au milieu d'une étape ; changement de fournisseur sans duplication de produit |

Le [point d’avancement C05e](../PLAN_C05E_ET_SUITES.md) fixe le périmètre actuel et les critères des prochaines convergences, sans modifier la taxonomie des familles.

## 9. Scènes et limites

Le premier atelier transforme un lot de matière en objet avec travail et déchets déclarés. Le même mécanisme sert ensuite à réparer un composant du Germe avec une réserve et un outil, ou à assembler une porte en bois. Une demande de service sans matière vérifie que le module ne dépend pas de la physique.

Les durées, rendements, risques et facteurs de productivité sont des paramètres de modèle, pas des données réalistes par défaut. Une compression ludique précise les paramètres modifiés et reste compatible avec les débits, puissances, rendements et bilans des ports activés ; raccourcir la durée n'autorise pas une consommation d'énergie impossible dans ce modèle. La planification générale optimale, la négociation autonome et les savoir-faire universels ne sont pas inclus dans le premier moteur de processus. Ils peuvent se brancher sur les capacités et résultats sans en changer les garanties fondamentales.

Critère transversal d’autonomie : exercer les ports requis avec un fournisseur minimal de test, sans import du moteur de domaine facultatif correspondant.

[C04c.1](../C04C1_DEPLACEMENTS_DATES.md) fournit le calcul pur du segment daté et [C04c.2](../C04C2_PARCOURS_ET_ATTENTES.md) celui du parcours avec attentes. Leur statut `arrived` est une lecture du plan. [C04c.3](../C04C3_EXECUTION_ET_INTERRUPTION.md) engage séparément la progression et les interruptions ; son état arrivé porte la date effective d’arrivée. La publication commune avec une activité ou d’autres ressources reste à composer : un plan local C04c.3 ne constitue pas une transaction multipropriétaire.
