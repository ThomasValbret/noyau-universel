# Fronts de développement et convergences

## Point courant — livraison du consommateur X2/P

**[Déc* — LOGICAL_DELEGATION]** Une seule livraison regroupe le consommateur
spatial et ses preuves. Depuis un ordre utilisateur, l’hôte conduit l’acteur
au poste et soumet l’activité F06. La vue montre les portions prélevées et le
crédit confirmé. Le diagnostic reste disponible, ainsi que l’obstacle et
l’arrêt. Les fronts répondent aux besoins de cette remise. La suite attend
le retour de Quentin. [Consigne de coordination](https://github.com/ThomasValbret/noyau-universel/pull/101#issuecomment-8291922027) ·
[Lancement et limites](../applications/front_p/README.md) ·
[Reçu agrégé](../receipts/x2-p-livraison-consommateur.json)

## Repère de lancement — convergence spatiale

**1ᵉʳ janvier 2027 · [Déc* — LOGICAL_DELEGATION]** Base relue [`59c2da6`](https://github.com/ThomasValbret/noyau-universel/commit/59c2da634af242c1da49e9ddc2114cc45d4bbb61), suivi [§13.49](https://app.notion.com/p/44070f92670b8163b401df1a775ce9c2). V1, D1, F09.2 et X1 sont utilisables dans leur périmètre. [M5 #59](https://github.com/ThomasValbret/noyau-universel/pull/59) est une adaptation hors paquet du chemin fourni. [X #61](https://github.com/ThomasValbret/noyau-universel/pull/61) est la publication locale de l’acquittement. Les deux PR sont déjà fusionnées. Les suites proposées dans les passages datés restent des options.

Le jalon initial visait un personnage qui rejoint un accès sur commande, réalise une activité sur place et laisse un résultat visible. **X a livré le déplacement commandé dans [#100](https://github.com/ThomasValbret/noyau-universel/pull/100). P/F16 a démarré la présentation dans [#104](https://github.com/ThomasValbret/noyau-universel/pull/104), avec une scène C04c en mode direct et un premier essai SVG sur une tête X épinglée.** La présence et le démarrage séparé faisaient partie du passage prévu. [Contrat spatial v1](X2_POSITION_ET_PROJECTION.md)

### Triage de la file ouverte

[O] Les onze têtes ont leurs trois jobs verts sur les bases GitHub respectives. Leur montage de revue local `bbd2dc98e1156319017f49d3402d045cdb58bc8c` avec `59c2da6` est sans conflit et ses 14 méthodes ciblées passent sous CPython 3.12.14 et 3.13.5. C’est une preuve de compatibilité des fichiers et des tests de cette file. Le raccord spatial reste à réaliser.

| PR et tête vérifiée | Triage | Périmètre | Ordre ou décision |
| --- | --- | --- | --- |
| [#88](https://github.com/ThomasValbret/noyau-universel/pull/88) · [`397e8f9`](https://github.com/ThomasValbret/noyau-universel/commit/397e8f990a909d6f365c10ba9495e1fd19e2de12) | Preuve complémentaire prête | Adoption publiée du rang 3 et reprise avec un seul acquittement frais. Hérite de la première réception prouvée par #84, déjà fusionnée. | Première revue X de finition. |
| [#91](https://github.com/ThomasValbret/noyau-universel/pull/91) · [`85a5a1e`](https://github.com/ThomasValbret/noyau-universel/commit/85a5a1e4641f54a5d07adcbea1b0fdba23e8df8d) | Preuve complémentaire prête | Coupure après publication de l’acquittement frais et consultation seule. Suit #88 dans le scénario. Les deux têtes sont indépendantes dans Git. | Après #88 si la fermeture de cette preuve est retenue. |
| [#93](https://github.com/ThomasValbret/noyau-universel/pull/93) · [`4769e83`](https://github.com/ThomasValbret/noyau-universel/commit/4769e8309ceb5db9f8c7da32fc6d79cf37a85542) | Extension de couverture différable | Lecture historique du rang 2 depuis la file vide. Le fait reste lisible et la réception du rang 3 reste courante. | Après #91 si un lecteur historique en a besoin. |
| [#95](https://github.com/ThomasValbret/noyau-universel/pull/95) · [`78a8e44`](https://github.com/ThomasValbret/noyau-universel/commit/78a8e44d6a833633349f351e43636c1d6511666c) | Extension de couverture différable | Refus d’une autre lignée et conservation du dernier fait. Aucun changement de contrôle en production. | Après #93 si un consommateur de reprise en a besoin. |
| [#98](https://github.com/ThomasValbret/noyau-universel/pull/98) · [`74abb6c`](https://github.com/ThomasValbret/noyau-universel/commit/74abb6c252dfb212840557220af41eb05c9fe534) | Extension de couverture différable | Même lignée et autre émission, refus par l’index D. Cas distinct du refus de lignée #95, sans correction de noyau. | Après #95 dans la revue des deux diagnostics, sans dépendance de branche. |
| [#87](https://github.com/ThomasValbret/noyau-universel/pull/87) · [`6d1eebe`](https://github.com/ThomasValbret/noyau-universel/commit/6d1eebeb1bedd82cec09b02e8638510c162bdb54) | Preuve complémentaire prête | Retrait et renouvellement d’un avis après restauration, deux volumes et même stock de gaz. Branche indépendante de #90. | Inscriptible seule en file secondaire. |
| [#90](https://github.com/ThomasValbret/noyau-universel/pull/90) · [`f47bc6c`](https://github.com/ThomasValbret/noyau-universel/commit/f47bc6c0ca36c66e57d56e6580a27cabdfa8ec3a) | Défaut d’hôte M8 démontré | Un constat favorable d’ancien volume encore valide peut être présenté avec le ticket courant. Le garde hôte le refuse avant préparation C05m. | Corriger l’hôte avant la suite M8. Aucun effet sur le jalon spatial. |
| [#92](https://github.com/ThomasValbret/noyau-universel/pull/92) · [`8bb8f0d`](https://github.com/ThomasValbret/noyau-universel/commit/8bb8f0d1fe7a517b80260d360db4668ea8114b4b) | Preuve complémentaire dépendante | Même volume revenu, ancienne référence et référence courante distinguées. Branche fille de #90. | Après #90, reciblage sur main et nouveau contrôle. |
| [#94](https://github.com/ThomasValbret/noyau-universel/pull/94) · [`15e60e2`](https://github.com/ThomasValbret/noyau-universel/commit/15e60e218dbed8485384f3006142e5278f334615) | Défaut d’hôte M8 démontré | Après restauration sans référence active, un avis favorable peut encore être exposé. L’hôte retire cet avis avant de rendre la file disponible. | Après #90 sur lequel repose le contrôle hôte. Reciblage puis contrôle. |
| [#96](https://github.com/ThomasValbret/noyau-universel/pull/96) · [`f817f1f`](https://github.com/ThomasValbret/noyau-universel/commit/f817f1faeb7a3e00bfc3d88161887808197d40ee) | Extension de couverture différable | Une mesure engagée garde son moyen, son reliquat réservé et son premier jalon, malgré le retrait de l’avis. Branche fille de #94. | Après #94 si le consommateur restaure une mesure active. |
| [#97](https://github.com/ThomasValbret/noyau-universel/pull/97) · [`7188d75`](https://github.com/ThomasValbret/noyau-universel/commit/7188d753436beaa4d457c141cbb9b064fe443c2b) | Extension de couverture différable | Annulation explicite après chargement, libération du seul reliquat et préservation de l’acquis. Branche fille de #96. | Après #96 si le consommateur doit annuler après reprise. |

**Ordre de travail.** Publier le contrat. X et P démarrent sur la base commune. Le montage réel X/P valide l’arrivée et le refus. M #103 et V #102 livrent leurs preuves séparément. Vient ensuite la présence avant activité, puis D sur les signaux V. Les défauts hôtes #90 et #94 bornent la suite M8. Aucun défaut de la file X1/M8 ne bloque le démarrage du jalon spatial. L’écart de format X2/P a été reproduit puis corrigé sur les têtes épinglées ci-dessous.

**Ordre secondaire de fusion.** X, #88 puis #91 si la campagne de reprise est retenue, puis la couverture différée par besoin. M8, #87 séparément, puis #90 avant ses deux branches, #92 d’une part et #94 → #96 → #97 d’autre part. Les PR empilées visent actuellement la branche parente. Après intégration du parent, contrôler ou recibler sur `main`, puis vérifier la tête exacte et le nouveau candidat. La présente reprise classe la file, conserve ses branches et donne priorité au jalon spatial.

### Responsabilités et fichiers du jalon

Les chemins nouveaux du tableau sont réservés au front indiqué pour son premier incrément. Les fichiers de socle sont consommés aux versions de la base commune. Toute modification d’un contrat partagé passe par la revue du fournisseur et de son consommateur.

| Front | Fichiers sous responsabilité | Interface et prochaine décision |
| --- | --- | --- |
| X — composition | [#100](https://github.com/ThomasValbret/noyau-universel/pull/100) · `examples/x2_route_intake.py`, `tests/test_x2_route_intake.py`, `docs/X2_PARCOURS_ET_APPORT.md` | Consomme [C04c.3](C04C3_EXECUTION_ET_INTERRUPTION.md), [C04c.4](C04C4_ADMISSION_SPATIALE.md) et le point d’accès hôte. Fournit `x2.projection` v1 à P. La première revue isole arrivée et refus sans rendu. La présence et le démarrage F06 suivent dans la même tranche X. |
| P/F16 — présentation | [#104](https://github.com/ThomasValbret/noyau-universel/pull/104) · `applications/front_p/`, `tests/test_front_p.py`, `tests/test_front_p_projection.py` et son reçu. | Mode direct C04c et [C10a](C10A_BRIQUES_GRAPHIQUES.md). Lecture SVG de refus et arrivée éprouvée avec X `7d974b0` et P `7d2ecba`. P reçoit la vue minimale et, pour dessiner l’accès, le contexte hôte. Résultat d’activité visible et animation native raccordée restent à vérifier. P garde caméra, sélection et dessin. |
| M — admission spatiale utile | [#103](https://github.com/ThomasValbret/noyau-universel/pull/103) · `examples/x2_supplied_passage.py`, `tests/test_x2_supplied_passage.py`, `docs/M_PASSAGE_FOURNI_X2.md` et son reçu. [M5](M5_CHEMIN_C04C2.md) reste disponible. | Vérifie le passage fourni et la frontière adoptée. Une admission du lot 07 attend un besoin de recherche identifié. M garde sa chaîne M8 séparée. |
| V — signal fonctionnel | [#102](https://github.com/ThomasValbret/noyau-universel/pull/102) · `noyau/spatial_reserve_profile.py`, `examples/spatial_reserve.py`, `tests/test_spatial_reserve_profile.py`, `docs/F07_1_SIGNAL_X2.md` et son reçu. [Socle V1](F07_1_RESERVE_FONCTIONNELLE.md) déjà intégré. | Fournit le signal daté et valide l’effet de l’apport confirmé à l’étape autonomie. V conserve l’autorité sur l’évolution de sa réserve. |
| D — intention et suivi | [`noyau/intentions.py`](../noyau/intentions.py) · [F09.1](F09_1_DECISION_ET_INTENTION.md) · [F09.2](F09_2_SUIVI_INTENTION.md) | Fournit l’intention et consomme les résultats datés de l’occurrence. Branche sur les mêmes commandes après la preuve commandée. |
| Expérimental — lot 07 | [`LOT_07.md`](https://github.com/ThomasValbret/noyau-universel/blob/221a6071108b2efb9f3c98cbb3e02f99791878bc/inventaire/LOT_07.md), [`agent_navigation.py`](https://github.com/ThomasValbret/noyau-universel/blob/221a6071108b2efb9f3c98cbb3e02f99791878bc/inventaire/f02_espaces/agent_navigation.py), [`profile_access.py`](https://github.com/ThomasValbret/noyau-universel/blob/221a6071108b2efb9f3c98cbb3e02f99791878bc/inventaire/f08_information/profile_access.py), [`embodied_actions.py`](https://github.com/ThomasValbret/noyau-universel/blob/221a6071108b2efb9f3c98cbb3e02f99791878bc/inventaire/f09_agents/embodied_actions.py), [essais](https://github.com/ThomasValbret/noyau-universel/blob/221a6071108b2efb9f3c98cbb3e02f99791878bc/tests/test_inventaire_embodied_actions.py) | Transmet à M et X les hypothèses, entrées/sorties, droits, annulation et cas de refus. Lot qualifié à `221a6071108b2efb9f3c98cbb3e02f99791878bc`. [Carte de passage M/X/P](https://github.com/ThomasValbret/noyau-universel/blob/073fca2c412813e44a0b75c844237a8a6677a09a/inventaire/PASSAGE_LOT_07.md) reçue sur la tête `073fca2c412813e44a0b75c844237a8a6677a09a` du brouillon #43. [CI du lot](https://github.com/ThomasValbret/noyau-universel/actions/runs/53053175337) réussie, journaux des deux Python relus, 18 méthodes dédiées par version. Le cas réduit sur la tête de passage atteint les six tics attendus sous les deux Python. Droits en attente pour toute admission du code. |
| Coordination | Ce document, [le contrat v1](X2_POSITION_ET_PROJECTION.md) et le suivi Notion | Consolide l’interface et tranche les conflits de propriété. Les rôles désignent des fronts et leurs livrables. |

**Recette de passage.** Sur une scène neutre, même arrivée et même refus avec ou sans vue. Comparer les révisions, la position, les dates et le résultat métier. Le banc direct de P vérifie la neutralité du rendu. Le montage local à l’arbre `c237697eb8b245221fb2257b63cc41e204cf6252` passe 22 méthodes des quatre fronts sous les deux Python. Le raccord de lecture entre X `05447dc` et P `b78369b` passe 12 méthodes et deux exports SVG par Python sur `5aaaf2cf78226eb144007a39150b55fbe98f4ca8`. Au refus, la vue conserve (4, 0) m au tic 2. À l’arrivée, elle montre (4, 4) m au tic 4. L’export garde les octets d’entrée et l’état du monde. Les valeurs sont celles du banc.

**Écart de raccord reproduit puis corrigé.** X `31ee3af` a réduit la vue v1. P `b78369b` exige encore `access`. Le montage `e3de763a4c7e8165c8d20b513e895b556a4388ae` reproduit `invalid_record` sous les deux Python. La coordination retient la vue minimale. Le lecteur P adapté rend la vue avec le point d’accès de l’hôte. Sur X `7d974b0` et P `7d2ecba`, 12 méthodes et quatre exports SVG par Python réussissent. Les deux états ont été relus avec une vue minimale plus un accès fourni, et avec le contexte de scène émis par X. Le rendu conserve les octets et l’état publié. Arbre testé `8a6021a37f8316a672f5255cc15263f259dadf37`. [Décision X](https://github.com/ThomasValbret/noyau-universel/pull/100#issuecomment-8270055910) · [Modification demandée à P](https://github.com/ThomasValbret/noyau-universel/pull/104#issuecomment-8270055183). Ensuite, contrôler qu’une présence absente interdit le démarrage, puis qu’une demande autorisée au poste produit un seul résultat F06 visible.

---

[Tableau et revues après fusion de la PR 44](#passages) · Les sections 1 à 7 conservent le cadrage initial.

31 décembre 2026 — point de coordination après C05s.

**[D — documentaire]** Ce document organise des travaux séparables. Il ne livre aucun nouveau moteur, ne lance aucun agent en arrière-plan et ne certifie aucun raccord futur. Référence d'exécution conservée : `cc9f6e0994276c7941548baa1124bdb1a89018fa` ; arbre `751715865405f60107fd9b9058ccc7170f4e82ac`.

**[Déc* — AUTHOR_EXPLICIT]** Quentin autorise l'ouverture de plusieurs fronts à condition de conserver leur communication et l'adéquation des mécanismes. **[Déc* — LOGICAL_DELEGATION]** L'organisation ci-dessous applique ce mandat : autonomie des composants, contrats d'échange et preuves de composition distinctes. Aucun changement de canon ni ajout au registre d'arbitrage 33.

## 1. Point d'avancement transversal

Les familles F00–F17 restent les frontières de responsabilité ; les lots C sont des livraisons qui peuvent en traverser plusieurs. Le catalogue général et le plan général datés du 27 décembre décrivent un état antérieur : leurs mentions de C05e comme futur ne remplacent pas les guides et reçus C05e–s. Ce point est un complément daté, pas une réécriture des preuves historiques.

| Familles | Capacité disponible à la référence | Limite maintenue |
| --- | --- | --- |
| F00, F01 | Identités, valeurs, commandes, dates et échéances ; progression bornée C05s | Pas de coordination universelle entre tous les propriétaires |
| F02, F03, F04 | Repères, occupation, assemblages, stocks ; mécanique élémentaire et parcours fournis | Pas de navigation générale, de cycle de vie matériel complet ni de physique générale |
| F05 | Réseaux à capacité et raccord aux stocks | Pas de lois générales de fluides, de chaleur ou d'électricité |
| F06 | Activités, ressources, moyens, attentes, alternatives, conditions et supervision C05e–s | Choix des objectifs, présence physique et règles métier restent distincts |
| F08, F10 | Avis reçus, jugements datés et liens contextualisés | Pas de perception universelle, d'apprentissage ou de société autonome |
| F15, F16, F17 | Reprises locales facultatives, présentation logicielle/située et preuves par lot | Pas de sauvegarde globale, de qualification Chromebook ou de second langage revendiqués |
| F07, F09 | Fiches et critères de premières tranches | Moteurs propres non livrés à cette référence |
| F11, F12, F13, F14 | Cadrage des institutions, échanges, génération et changements de résolution | Ne pas assimiler leurs dépendances disponibles à ces capacités elles-mêmes |

Le [plan général](PLAN_AVANCEMENT.md), le [catalogue](../catalogue/familles.json) et les [couplages](COUPLAGES_ET_PROFILS.md) gardent leur historique. Le [point C05s](PLAN_C05S_ET_SUITES.md) fixe le dernier périmètre de progression livré.

## 2. Fronts ouverts au cadrage

Chaque ligne décrit une première sortie utile, pas une obligation d'achever toute une famille. « Ouvert au cadrage » ne signifie pas que son code est implémenté ou en cours d'exécution.

| Front | Première sortie | Raccord à préparer | Statut |
| --- | --- | --- | --- |
| V — Vivant, F07.1 | Réserve fonctionnelle, évolution datée, seuil, apport confirmé ; profil de jeu explicite | Signaux accessibles vers F09 ; effet confirmé depuis F06 ; une seule autorité sur le stock externe | [R] Première tranche à implémenter |
| D — Décision, F09.1 puis tranche utile de F09.2 | Petite politique bornée qui reçoit une vue et propose une intention ; attente/refus distincts | Vue F08 ou fournisseur déclaré ; commande et résultat F06 ; référence d'occurrence pour les retours | [R] Première tranche à implémenter |
| M — Matériel et réemploi | Examiner une capacité source isolable, avec ses dépendances et un consommateur désigné | Contrats F02–F06 ; aucun second propriétaire de position, masse ou stock | [D] Collecte PR 43 ouverte ; [R] admission fonctionnelle à traiter séparément |
| X — Convergence et consultation | Banc abstrait entre besoins, décision et activités ; lecture et commandes situées réutilisables | Versions réellement testées ensemble ; extension spatiale et présentation séparées | [R] Critères définis, raccord non implémenté |

V et D peuvent progresser séparément sur des entrées contrôlées. Ni le réemploi matériel ni la nouvelle interface ne les bloquent. X est un travail explicite de composition, pas un nouveau moteur central. La suite de consultation proposée après C05s reste disponible comme microprojet indépendant, pas comme préalable au vivant ou à la décision.

**Réemploi existant :** [PR 43](https://github.com/ThomasValbret/noyau-universel/pull/43), branche `reemploi/vaisseau-pieces-detachees-20261231`, tête observée `8a12cc1e5142715f765c28c5992fbe26c4dffe20`. La description présente une collecte de référence hors paquet exécutable, avec admission et droits de réutilisation à examiner. Ce point ne refait pas cet audit, ne valide pas ses fonctions et ne fusionne pas cette PR. Les sources du Vaisseau ne deviennent pas les conventions du noyau par leur seule présence.

### Livrables autonomes

V1 s'appuie sur [F07.1](families/F07-vivant.md) : évolution calculable sans agent, carte, stock externe ou rendu. Une source extérieure simplifiée doit être déclarée ; elle n'est pas une création implicite de matière. L'échelle d'un besoin peut être abstraite sans se faire passer pour une quantité physiologique calibrée. La règle précise ce qui arrive à une borne ou à un seuil.

D1 s'appuie sur [F09.1](families/F09-agents.md) : politique utilisable avec une vue fournie et un destinataire de test. L'agent ne consulte pas directement tous les états du monde, ne réserve rien pendant une décision et ne déduit pas un succès de sa propre intention. L'exécution prolongée et le traitement des résultats tardifs relèvent de la tranche suivante F09.2, sans réécrire C05k/l.

M1 admet une seule capacité de réemploi à la fois, après examen de sa provenance, de ses hypothèses, de son contrat générique et de ses tests. Un algorithme correct mais lié à un jeu peut rester une référence hors paquet. Les autres fronts n'attendent pas la migration du Vaisseau.

## 3. Fiche de raccord obligatoire, courte et locale

Un format identique ne garantit pas un mécanisme compatible. Avant une promesse de composition, producteur et consommateur remplissent la même fiche :

| Champ | Question à régler |
| --- | --- |
| Sens et domaine | Que signifie la valeur ? Quelles bornes, unités ou échelles utilise-t-elle ? Un déficit abstrait n'est pas une masse. |
| Producteur et autorité | Qui possède le fait modifiable ? Qui ne reçoit qu'une copie ou une projection ? |
| Temps | Date du fait, disponibilité de l'information, validité et date d'application ; horloge et conversion explicite si nécessaire. |
| Transformation | Quelle règle versionnée convertit l'entrée en conséquence ? Quels paramètres sont des conventions de jeu ? |
| Déclenchement | Quelle modification ou échéance impose une réévaluation ? Aucune cadence graphique implicite. |
| Commande et résultat | Proposition, acceptation, réalisation et résultat reçu distincts ; cible et occurrence exactes. |
| Publication | Quelles modifications sont adoptées ensemble ? Quel refus ne publie rien ? Que conserve-t-on si un autre propriétaire répond plus tard ? |
| Absence et erreur | Désactivé, simple, inconnu, périmé, indisponible et recherche incomplète distingués ; aucun succès de remplacement silencieux. |
| Reprise et détail | Quels acquis et engagements sont conservés ? Quelles projections se reconstruisent ? Quelle perte de détail est acceptée ? |
| Compatibilité | Versions/SHAs du fournisseur, du consommateur et du raccord, cas attendus, limites et test commun. |

Aucune classe universelle n'est imposée. Les familles peuvent employer des structures et des fréquences internes différentes. À l'échange, elles doivent accorder leurs unités, dates, identités et garanties. Le quantum d'affichage n'impose pas un pas de calcul à toutes les familles.

**Même fait, même règle faisant autorité ; phénomènes différents, règles différentes possibles.** Une réserve fonctionnelle, un stock d'objets, une relation et un droit ne sont pas interchangeables parce qu'ils se représentent par des nombres. Les profils exacts, numériques tolérants et statistiques conservent leurs propres critères de conformité.

## 4. Autorités de la première convergence

| Fait | Autorité prévue | Ce que les autres peuvent faire |
| --- | --- | --- |
| Réserve interne ou état fonctionnel | Composant F07 | Lire une projection autorisée ou proposer un apport attesté |
| Objectif et intention | Composant F09 | Fournir une information ou un résultat ; ne pas réécrire l'objectif en secret |
| Progression et occurrence d'activité | Propriétaire F06 existant | Soumettre une demande et recevoir acceptation, refus ou résultat |
| Quantités matérielles et réservations | Propriétaire de ressources existant | Demander réserve, consommation, transfert ou libération |
| Position effectivement atteinte | Propriétaire du déplacement choisi | Demander un déplacement ; ne pas publier une seconde position depuis l'activité |
| Informations effectivement accessibles | Fournisseur F08 ou profil hôte déclaré | Recevoir la vue permise, pas les états cachés |
| Droits | Profil hôte explicite tant que F11 n'est pas livré | Vérifier le mandat ; ne pas le déduire d'un besoin, d'une relation ou d'un rôle nommé |

Le premier raccord consommation/apport doit choisir une frontière de publication locale commune ou un protocole de confirmation explicite. Avant cette réalisation, ne pas annoncer une atomicité entre les propriétaires. Dans un profil différé, le transit et l'apport restant à confirmer doivent être représentés ; aucune compensation supposée ne remplace leur suivi.

## 5. Convergences à prouver

**X1 — Sans carte.** État fonctionnel → signal disponible → intention → activité admise → coût et effet confirmés → nouvel état fonctionnel → nouvelle observation. La politique de décision peut être remplacée par une commande humaine ou un script sans changer les règles de consommation. Le banc utilise des paramètres abstraits déclarés, pas un modèle biologique empirique.

**X2 — Avec déplacement, facultatif.** Même chaîne avec un parcours fourni via C04c. Être affecté à un travail ne vaut pas arrivée ; arrivée, accessibilité et autorisation restent distinctes. Un blocage n'autorise ni téléportation ni effet à distance non prévu. Ce raccord ne prétend pas fournir une recherche d'itinéraire.

**X3 — Retour situé, séparé.** Réutiliser C05o/p/q pour afficher les conséquences autorisées et présenter des choix. Une lecture ne fait avancer ni réserve, ni déplacement, ni travail. Le retour après progression C05s ne transmet pas ses diagnostics privés directement au client.

Cas communs à exécuter sur le raccord réel avant de le déclarer compatible :

- Source épuisée ou réservée ailleurs : pas d'apport fictif ; aucune seconde consommation de la même réserve.
- Intention acceptée puis activité interrompue : seuls les effets effectivement acquis comptent ; pas de satisfaction anticipée du besoin.
- Information périmée ou état modifié entre préparation et adoption : refus ou réévaluation explicites, jamais substitution silencieuse de cible.
- Seuil et fin d'activité à la même date : ordre déclaré par le profil, identique avec petite ou grande avance dans le domaine annoncé. L'ordre de C05s reste natif d'abord ; aucun autre ordre n'est prétendu fourni.
- Résultat répété ou tardif : effet confirmé une seule fois dans le périmètre déclaré ; une ancienne occurrence ne termine pas une nouvelle intention.
- Chargement, absence d'un partenaire facultatif et panne d'un partenaire requis : engagements cohérents, modes distincts, pas de réactivation automatique cachée.
- Budgets épuisés : résultat incomplet distingué d'impossible ; pas de boucle infinie de réessais à la même date ni de cascade sans borne.
- Détail ou présentation différents : comparer les invariants promis, pas imposer des trajectoires identiques à deux modèles qui ne les promettent pas.

Les doubles de test servent à la validation autonome ; ils ne prouvent pas que deux moteurs réels communiquent. Une brique autonome peut être fusionnée avant son partenaire, mais le statut du raccord reste non éprouvé. La composition exige les deux implémentations réelles aux SHAs indiqués.

## 6. Communication entre microprojets et fusion

Chaque microprojet dispose, dès sa première modification, d'une branche dédiée, d'un reçu et d'une PR. Pas de branches vides créées pour donner l'apparence d'un travail commencé. Un responsable d'implémentation et un rôle de revue côté consommateur sont identifiés au démarrage ; aucune personne n'est affectée automatiquement par ce document.

La note de passage contient la base SHA, la capacité livrée, les contrats produits/consommés, les partenaires touchés, les changements de sens, les tests exécutés et les limites. Un changement d'interface signale les consommateurs concernés avant fusion. Une rupture est versionnée, avec adaptateur ou refus explicite ; modifier silencieusement le sens d'une valeur est exclu.

Le suivi Notion garde l'état courant des fronts et leurs blocages. GitHub garde les contrats techniques, code, tests et reçus. Le présent document sert de point de passage commun ; les fiches de famille ne deviennent pas des silos indépendants.

Les fusions restent petites et vérifiées sur leur tête exacte. Les dépendances non fusionnées sont épinglées ; les essais croisés donnent les SHAs réellement combinés. Si un contrat consommé change, les tests concernés sont rejoués, sans refaire les benchmarks déjà publiés. Aucun merge vert n'est à lui seul une preuve de plaisir humain ou de performance Chromebook.

## 7. Ordre pratique, sans nouvelle attente globale

Priorité de production : V1 et D1 séparables, puis X1 dès que leurs premières versions réelles sont disponibles. Le front M poursuit son admission indépendante ; X2 et X3 complètent la chaîne seulement quand le besoin de raccord est défini. F11/F12 et F13/F14 restent des fronts préparables, pas des prérequis à cette première convergence ni des moteurs prétendus livrés.

La livraison de ce point est documentaire : organisation, frontières et critères. Les premières tranches F07/F09 et les essais X1–X3 restent à implémenter et à exécuter. Les mécanismes C01–C05s, les anciens reçus, les formats et les branches existantes sont conservés.

Sources : [F07](families/F07-vivant.md), [F09](families/F09-agents.md), [couplages](COUPLAGES_ET_PROFILS.md), [C05s](C05S_PROGRESSION_SUPERVISEE.md), [PR 42 livrée](https://github.com/ThomasValbret/noyau-universel/pull/42), [PR 43 de référence](https://github.com/ThomasValbret/noyau-universel/pull/43), [suivi Notion](https://app.notion.com/p/44070f92670b8163b401df1a775ce9c2).

## Passages

### Première réception publiée du rang 3

**[O] Rejeu de coordination sur [`b2312ec`](https://github.com/ThomasValbret/noyau-universel/commit/b2312ecadf742e26d33fec724a8e461cbfcb6d87).** Un arrêt suit la publication de l’acquittement frais du rang 2. À la réouverture, le rang 3 est seul en tête. Une demande distincte fixe sa première réception dès le remplacement de `current` qui publie l’adoption, avant l’acquittement. [Banc X](X1_PREMIERE_RECEPTION_RANG_3.md) · [Reçu D](../receipts/f09-2d-rejeu-premiere-reception-rang-3-2026-12-31.json) · [Reçu de coordination](../receipts/c00-premiere-reception-rang-3-2027-01-01.json)

| Observation | Résultat et publication |
| --- | --- |
| Demande du rang 3 à 17 ou 21 selon la séquence | `applied`. Première réception au tic de demande. Le fait garde son tic F01 d’origine, 6, 3 ou 4 selon le cas de fixture. |
| Relecture après le premier remplacement | Rang 3 adopté et encore en tête, rang 2 dernier acquitté. Les deux dates sont déjà publiées. |
| Relecture après le second remplacement | Rang 3 acquitté, file vide. |
| Deux consultations ultérieures | `already_acknowledged`, mêmes dates et mêmes fichiers, sans écriture. |

**[O] Raccord.** Six séries indépendantes, trois par sens entre Python 3.12 et 3.13, dont deux à crédit final nul. Fichiers, clé, connaissance et acquis V/F06 concordent avec le témoin. Une tentative close, un destinataire et un stockage local privé avec opérations sérialisées. Les tics et soldes sont propres au banc. Panne physique et restauration du monde hors périmètre.

**[R] Prochaine preuve.** Couper entre l’adoption publiée et l’acquittement du rang 3. Vérifier la réception héritée et l’unique publication de l’acquittement frais.

### Coupure après acquittement frais publié du rang 2

**[O] Rejeu de coordination sur [`4c88e25`](https://github.com/ThomasValbret/noyau-universel/commit/4c88e25d2e6f7acc31e2043ce4ad3223a6e7b576).** Rang 1 acquitté. Le premier écrivain s’arrête après publication de l’adoption du rang 2 au tic F01 10. Le deuxième obtient `duplicate` au tic 11 avec la réponse locale fraîche, publie l’acquittement par remplacement réel de `current` et s’arrête avant retour. [Banc X](X1_REPRISE_ACQUITTEMENT_FRAIS_RANG_2.md) · [Reçu](../receipts/c00-acquittement-frais-rang-2-2026-12-31.json)

| Observation à la réouverture | Résultat et publication |
| --- | --- |
| Rang 2 aux tics F01 12 et 13 | `already_acknowledged`. Même fait, première réception à 10. Aucune écriture. |
| File après chacune des consultations | Le rang 3 est seul en tête et attend une demande distincte. |
| Publication et acquis | Même clé, mêmes fichiers et mêmes acquis V/F06 que le témoin à première réception publiée égale. |

**[O] Raccord.** Six séries indépendantes avec le vrai lecteur D, dont deux à crédit final nul. Deux arrêts et une reprise par série. X publie, D résout la référence autorisée, V et F06 conservent leurs acquis. Une tentative close, un destinataire et un stockage local privé avec opérations sérialisées. Tics et soldes propres au banc. Panne physique et restauration du monde hors périmètre.

**[R] Prochaine preuve.** Présenter le rang 3 à une nouvelle date sur cette file rouverte. Vérifier la distinction entre la date du fait d’origine et la première réception publiée.

### Coupure après adoption publiée du rang 2

**[O] Contrôle de coordination sur [`57368b0`](https://github.com/ThomasValbret/noyau-universel/commit/57368b0e8101c3269237ae202349d812ba708f78).** Rang 1 acquitté. Un premier arrêt laisse un préfixe de `next` pendant l’adoption du rang 2. Au second essai, l’écrivain publie cette adoption par remplacement réel de `current`, la vérifie et s’arrête avant retour. Le [lecteur D](F09_2D_REPRISE_PUBLICATION.md) retrouve le rang 2 adopté et encore en tête. [Critères](https://github.com/ThomasValbret/noyau-universel/pull/76#issuecomment-8266578166) · [Reçu](../receipts/c00-adoption-publiee-rang-2-2026-12-31.json)

| Demande à la reprise | Résultat et publication |
| --- | --- |
| Rang 1 acquitté | `already_acknowledged`. Son fait reste consultable. |
| Rang 3 avant acquittement du rang 2 | `report_not_head`. Fichiers et file intacts. |
| Acquittement avec une réponse détachée | `wrong_ack`. Aucun remplacement de `current`. |
| Présentation du rang 2 au tic F01 11 | `duplicate`. Première réception maintenue au tic 10. Un remplacement publie l’acquittement avec la réponse locale fraîche. |
| Après acquittement du rang 2 | `already_acknowledged` pour le rang 2. Le rang 3 est en tête et attend une demande distincte. |

**[O] Raccord.** Six séries avec les vrais partenaires, fin, annulation et fin à crédit nul dans les deux sens entre Python 3.12 et 3.13. Deux arrêts et une reprise par série. Les consultations et le refus du rang 3 sont observés sans ouverture en écriture. Les fichiers, la connaissance et les acquis V et F06 rejoignent le témoin à première réception publiée égale. Une tentative close, un destinataire et un stockage local privé avec opérations sérialisées. Tics et soldes propres au banc. Panne physique et restauration du monde hors périmètre.

### Seconde coupure après acquittement d’un rang non terminal

**[O] Contrôle de coordination sur [`fbf7609`](https://github.com/ThomasValbret/noyau-universel/commit/fbf7609652814cd3126cddd1ff82f8cd0de6b6aa).** Une première coupure laisse un préfixe de `next` pendant la préparation de l’acquittement du rang 1. Le second écrivain effectue réellement le remplacement, vérifie `current` et la disparition de `next`, puis s’arrête. Le [lecteur D](F09_2D_REPRISE_PUBLICATION.md) retrouve le rang 2 en tête de la file. [Critères](https://github.com/ThomasValbret/noyau-universel/pull/73#issuecomment-8266214540) · [Reçu](../receipts/c00-coupure-rang-non-terminal-2026-12-31.json)

| Demande à la reprise | Résultat et publication |
| --- | --- |
| Rang 1 acquitté | `already_acknowledged`, première réception à 8 tant que ce rang est le dernier adopté. Consultation seule. |
| Rang 3 prématuré | `report_not_head`. Fichiers et file intacts. |
| Rang 2 au tic F01 11 | `applied`, puis acquittement du seul rang 2. Le rang 3 reste en tête. |
| Nouvelle consultation du rang 1 | `already_acknowledged`, même fait. La date de réception n’est plus disponible après adoption du rang 2. |

**[O] Raccord.** Six séries avec les vrais partenaires, fin, annulation et fin à crédit nul dans les deux sens entre Python 3.12 et 3.13. Deux arrêts par série, vérification des références intermédiaires et des fichiers avec le témoin. Les consultations et le refus sont vérifiés sans ouverture en écriture. Les acquis V et F06 restent ceux du témoin. Une tentative close, un destinataire et un stockage local privé avec opérations sérialisées. Les dates et soldes sont des valeurs de test. Panne physique et reprise du monde hors périmètre.

### Seconde coupure après remplacement de `current`

**[O] Contrôle de coordination sur [`a7fd6c9`](https://github.com/ThomasValbret/noyau-universel/commit/a7fd6c991b1e7533d6ebe99c53ba61f705502019).** Une première coupure laisse un préfixe de `next`. Au second essai, l’écrivain remplace réellement `current` et s’arrête avant de rendre un résultat à l’appelant. Le nouveau `current` désigne le document publié et `next` a disparu. Le [point d’entrée D](F09_2D_REPRISE_PUBLICATION.md) relit la lignée avec l’adresse d’origine. [Critères](https://github.com/ThomasValbret/noyau-universel/pull/73#issuecomment-8262668433) · [Reçu](../receipts/c00-coupure-apres-bascule-2026-12-31.json)

| Publication du second écrivain | Lecture après arrêt | Reprise au tic F01 11 |
| --- | --- | --- |
| Adoption au tic 10 | Rang adopté, toujours en tête | `duplicate`, première réception à 10. Un remplacement pour acquitter avec la réponse fraîche. |
| Acquittement après adoption au tic 9 | File vide, rang toujours consultable | `already_acknowledged`, première réception à 9. Aucun remplacement et fichiers identiques. |

**[O] Raccord.** Seize séries sur les contrats réels de X, D, V et F06, dont quatre à crédit nul, avec deux arrêts par série et deux séquences entre Python 3.12 et 3.13. La clé, les documents et la connaissance D correspondent au témoin à première réception publiée égale. Les acquis V et F06 sont conservés. Une tentative close, un destinataire, une publication initiale valide et un remplacement atomique local. Tics et soldes propres au banc. Durabilité physique et reprise du monde hors périmètre.

### Seconde coupure après vérification de `next`

**[O] Contrôle sur [`cfc382f`](https://github.com/ThomasValbret/noyau-universel/commit/cfc382fba6e6ca7c3af7754caf36df4891030a63).** Une première coupure laisse un préfixe de `next`. Au tic F01 10, un autre processus réécrit puis relit la référence complète. Il s’arrête à l’entrée du remplacement de `current`. La réouverture depuis la lignée attendue retrouve la même tête et le même document actif après chaque coupure. Seul le remplacement de `current` publie. [Critères de revue](https://github.com/ThomasValbret/noyau-universel/pull/66#issuecomment-8261353112) · [Reçu](../receipts/c00-seconde-coupure-next-2026-12-31.json)

| Publication interrompue | État lu après chaque coupure | Reprise au tic F01 11 |
| --- | --- | --- |
| Adoption tentée à 9 puis 10 | Rang encore à livrer | `applied`. Les clés préparées à 9 et à 10 sont écartées. Adoption à 11, puis acquittement. |
| Acquittement après adoption publiée à 9 | Même rang adopté et en attente d’acquittement | `duplicate`. Première réception à 9. Acquittement avec la réponse locale fraîche. |

**[O] Raccord.** Seize séries sur les contrats réels de X, D, V et F06. Fin, annulation, refus et fin à crédit nul, dans les deux sens entre Python 3.12 et 3.13. Deux arrêts et une reprise par série. Après chaque arrêt, une lecture laisse les fichiers intacts et le rang stable. Après reprise, les références observées à chaque bascule, les deux documents et la connaissance rejoignent le témoin à première réception publiée égale. Tics et soldes propres au banc. Répertoire privé mono-écrivain, publication initiale valide et remplacement atomique local. Panne machine et restauration du monde hors périmètre.

### Écriture partielle de la référence préparée `next`

**[O] Revue indépendante sur [`45351da`](https://github.com/ThomasValbret/noyau-universel/commit/45351dac0d29ef8565e744d9a58255e869160dfd) après #63.** L’[hôte de X](X1_PUBLICATION_ACQUITTEMENT.md) a déjà écrit et vérifié le document inactif quand commence l’écriture de `next`. Même complet, ce document reste privé. Seul le remplacement de `current` publie. Après chaque arrêt, rouvrir avec la lignée attendue. La lecture laisse le préfixe de `next` en place. Ne promouvoir aucun candidat si `current` est invalide.

| Arrêt pendant la préparation de `next` | Représentation de la tête au tic F01 10 | Références observées juste avant chaque remplacement |
| --- | --- | --- |
| Adoption tentée à 9, restée privée | `applied`, première réception publiée à 10 | Nouvelle adoption à 10, puis acquittement séparé. La clé de l’adoption à 9 est écartée. |
| Acquittement, adoption publiée à 9 | `duplicate`, première réception maintenue à 9 | Uniquement l’acquittement avec la réponse locale fraîche. L’ancienne réponse est refusée. |

**[O] [Reçu de coordination](../receipts/c00-reference-next-2026-12-31.json) · [critère de revue](https://github.com/ThomasValbret/noyau-universel/pull/63#issuecomment-8260116858).** Seize séries sur les partenaires réels, hors CI, entre Python 3.12 et 3.13 dans les deux sens. Fin, annulation, refus et fin à crédit nul. Trois arrêts successifs par série sur le même chemin. Le rang de D, les acquis de V et les ressources F06 sont conservés. Après reprise, les deux documents et `current` correspondent au témoin à première réception publiée égale. `next` a disparu. Ces dates appartiennent au banc. La preuve suppose une publication initiale valide, un seul écrivain et un remplacement local atomique. Elle ne couvre ni une panne machine ni la restauration du monde.

### Réutilisation de l’emplacement inactif

**[O] Contrôle de coordination sur [`88e768e`](https://github.com/ThomasValbret/noyau-universel/commit/88e768e52acc430ee102102300060f9a76f1b38b) après les PR 61 et 62.** Avec l’[hôte de X](X1_PUBLICATION_ACQUITTEMENT.md) inchangé, la coordination a interrompu le processus écrivain pendant l’écriture du document inactif. Dans chacune des douze séries, il a laissé successivement presque tout le document, un seul octet, puis la moitié. Chaque préfixe a remplacé le précédent. La référence courante et les octets actifs sont restés intacts. La réouverture n’a rien réparé ni publié. [Reçu](../receipts/c00-ecriture-partielle-2026-12-31.json) · [Comparaison indépendante de la PR 63](https://github.com/ThomasValbret/noyau-universel/pull/63#issuecomment-8259051565).

| Écriture interrompue | Reprise explicite au tic F01 10 | Témoin à utiliser |
| --- | --- | --- |
| Adoption encore privée | Présenter la tête d’origine, obtenir `applied`, publier puis acquitter. | Première réception à 10 |
| Acquittement après adoption publiée | Présenter la même tête, obtenir `duplicate` et acquitter avec la nouvelle réponse. | Première réception à 9 |

**[O] Raccord.** Fin, annulation et refus dans les deux sens entre Python 3.12 et 3.13. L’emplacement interrompu a été intégralement réécrit. Une fois la file vide, la clé X, la connaissance de D et les fichiers correspondent aux témoins de ces essais. Le [rejeu à saturation de V](https://github.com/ThomasValbret/noyau-universel/pull/45#issuecomment-8259066260) confirme que les points et le curseur V ainsi que le stock et les réservations F06 restent inchangés même à crédit final nul. Les dates et longueurs des préfixes appartiennent aux fixtures. Seul le document désigné par `current` fait foi. Les limites de l’hôte local ci-dessous restent applicables.

### Publication de l’acquittement terminal

**[O] Revue du 31 décembre 2026.** [Preuve de raccord](https://github.com/ThomasValbret/noyau-universel/pull/61#issuecomment-8256800200) sur l’arbre de `main` à [`1048990`](https://github.com/ThomasValbret/noyau-universel/commit/1048990f191a293550786660d0f629645dc96eef) combiné avec [X à `85c32c7`](https://github.com/ThomasValbret/noyau-universel/commit/85c32c7bd69402a99a5fcac8e4918017b61e7260). Nouvel essai sur la [tête documentée `d04e034`](https://github.com/ThomasValbret/noyau-universel/blob/d04e0347bba4cebee5fc22e050f2dffc0c7ed7f1/docs/X1_PUBLICATION_ACQUITTEMENT.md) avec les mêmes résultats. Le [reçu de coordination](../receipts/c00-acquittement-x1-2026-12-31.json) distingue cette revue de la fusion de la [PR 61](https://github.com/ThomasValbret/noyau-universel/pull/61). Une tentative close, un destinataire et un hôte local. Le dernier rapport est déjà adopté et cette adoption publiée. L’hôte écrit l’acquittement dans l’emplacement inactif. Seul le remplacement de la référence courante le publie.

| Arrêt du processus | État lu par D après ouverture | Action autorisée à l’hôte |
| --- | --- | --- |
| Avant remplacement | Le rang terminal adopté reste en tête. L’ancienne réponse est inutilisable. | Présenter à nouveau cette tête. Sur `duplicate`, conserver la première réception et publier l’acquittement avec la réponse locale. |
| Après remplacement | File vide. Le rang reste consultable à la même adresse D. | Lire sans livraison. Refuser toute nouvelle présentation de ce rang. |

**[O] Comparaison au témoin sans arrêt.** Fin, annulation après un acquis et refus, dans les deux sens entre Python 3.12 et 3.13. Même connaissance, même référence finale et mêmes octets du document désigné. Les faits de la fixture X sont datés respectivement des tics F01 6, 3 et 2. La première réception publiée reste à 9, même en cas de présentation à 10. Les points et le curseur V, le stock et les réservations F06 restent inchangés. La coupure pendant l’adoption, décrite plus bas, a un autre résultat si la réception n’est pas encore publiée.

**[Déc* — LOGICAL_DELEGATION] Limites.** La référence courante est confiée à l’hôte. En cas d’absence ou d’incohérence, arrêter la reprise sans choisir un autre fichier. Ce banc ne couvre ni les écritures concurrentes, ni la panne machine, ni un retour à une paire ancienne cohérente. Aucun redémarrage du monde.

**[O] Réemploi indépendant.** Après [M3](M3_PORTS_C05B.md), [M4](M4_USURE_C05M.md) et [M5](M5_CHEMIN_C04C2.md) ont rejoint `main` à [`b9daf01`](https://github.com/ThomasValbret/noyau-universel/commit/b9daf018a0d6ecd139873048a248c18c204e7172) puis `1048990`. L’avis d’usure pour une nouvelle admission C05m ne réserve rien. Le parcours C04c.2 reste une prévision. Aucun des deux ne publie de rapport X. Les comparaisons aux fournisseurs de la [réserve](https://github.com/ThomasValbret/noyau-universel/pull/43) sont facultatives et hors CI. Ces exemples restent hors paquet et les droits des fournisseurs restent à établir.

### Reprise des rapports X1 et F09.2

**[O] 31 décembre 2026.** Sur [`fb58e5a`](https://github.com/ThomasValbret/noyau-universel/commit/fb58e5a1b6b6e910cdbd0266705e22f88fb622f8), une tentative et un destinataire. Une fois l’émission close et publiée, un autre processus peut terminer la livraison des rapports sans recharger la simulation. Les trois PR ont été intégrées successivement sur `main` après contrôle de leurs têtes et des arbres. Le [reçu de coordination](../receipts/c00-reprise-x1-2026-12-31.json) distingue les CI des PR, les essais locaux et les limites.

| Front et contrat | Autorité et consommation | Preuve de raccord |
| --- | --- | --- |
| D · [F09.2b](F09_2B_REPRISE_RAPPORTS.md) · [#55](https://github.com/ThomasValbret/noyau-universel/pull/55) · `b550a6d` | `report_stream.py` et `report_stream_state.py` gèrent la connaissance et les rangs restant à acquitter. Avec X vivant, rattacher les originaux de cette tentative avant réception. | 7 tests propres et 4 avec X vivant |
| X · [reprise](X1_REPRISE_RAPPORT.md) · [#56](https://github.com/ThomasValbret/noyau-universel/pull/56) · `5ba57f4` | `intake_recovery.py` vérifie la clôture et produit un seul document incluant les originaux et la progression D. L’hôte publie et transfère l’autorité. | 9 tests dont un couvrant 17 coupures de livraison |
| D · [F09.2c](F09_2C_REFERENCES_RAPPORTS.md) · [#58](https://github.com/ThomasValbret/noyau-universel/pull/58) · `90ac74e` | `report_references.py` retrouve un rang dans les originaux fournis par X. Cet index facultatif en lecture seule n’autorise aucune livraison. | 6 tests propres, 2 avec X vivant et 3 après transfert |
| V et F06 · [contrôle des acquis](https://github.com/ThomasValbret/noyau-universel/pull/45#issuecomment-8252977808) | V garde le crédit et son curseur. F06 garde les débits et réservations. Un transit ouvert empêche la capture même à saturation. | Fin à crédit nul, annulation et refus dans les deux sens entre Python 3.12 et 3.13 |

**[Déc* — LOGICAL_DELEGATION] [Règle de reprise](https://github.com/ThomasValbret/noyau-universel/pull/56#issuecomment-8253132216).** L’hôte attribue une lignée non réutilisée et sérialise chaque opération. Après refus initial, annulation effective ou fin confirmée, publier avant arrêt et retirer le chemin vivant lors du transfert. Sans publication valide, arrêter la reprise. La référence X courante désigne la publication à charger. La référence D d’un rang reste stable à travers les acquittements. Un rang acquitté reste consultable par l’hôte. Seul le premier rang en attente est livrable. Garder les originaux privés et ne divulguer à la politique que la connaissance autorisée.

Même horloge F01, profil E. La fenêtre borne la soumission. Le rang entier ordonne les faits de même date. Conserver séparément le tic du fait et celui de la première réception publiée. Publier l’adoption avant de traiter la réponse, puis publier l’acquittement. Sur perte de réponse, représenter explicitement la tête. Une référence périmée, une mauvaise lignée ou un accusé étranger imposent de conserver le dernier état valide. Aucun appel de confirmation V ni nouvel engagement F06 à la lecture.

**[O] [Coupure de processus de V](https://github.com/ThomasValbret/noyau-universel/pull/45#issuecomment-8253107613) rejouée sur `fb58e5a`.** Un fait daté de 6 est adopté en mémoire à 9. Après arrêt avant remplacement de la référence courante, la présentation à 10 donne `applied` et une première réception publiée à 10. Après remplacement, elle donne `duplicate` et conserve 9. Ces tics sont ceux de la fixture. La résistance à une panne machine, à la perte de la première publication ou au retour simultané du document et de son index à une ancienne version reste hors preuve.

**[R] Prochaine vérification.** X coordonne un seul hôte de test sur une émission close. Interrompre la publication de l’acquittement avant et après remplacement de la référence. D vérifie la stabilité de l’adresse et la tête attendue. V et F06 vérifient les acquis inchangés. Avant remplacement, la tête adoptée doit rester à acquitter. Après, elle ne doit plus être livrable. La coordination compare les deux reprises au passage sans interruption. M poursuit ses essais séparément.

**Exemple conceptuel, non simulé.** Un service ferme après avoir publié le résultat d’un apport. Son destinataire a reçu l’admission seule. À la reprise, l’hôte lui présente le démarrage puis l’issue d’origine, sans donner un nouvel ordre d’apport.

### Première convergence intégrée au 31 décembre 2026

**[O] Sur `main` à `40242fc`.** Après les PR 44, 49 et 48, les fronts ont levé leurs brouillons. La coordination a intégré [V1](F07_1_RESERVE_FONCTIONNELLE.md) à `540eae9`, [D1](F09_1_DECISION_ET_INTENTION.md) à `c44dc2a` puis [X1](X1_APPORTS_ACTIVITES.md) à `2944935`. La [CI de X1](https://github.com/ThomasValbret/noyau-universel/actions/runs/52926634530) a exécuté 1 872 tests par Python, dont 23 de raccord sans omission. Le [reçu de clôture](../receipts/c00-cloture-x1-2026-12-31.json) épingle les têtes, fusions et CI. Les tableaux suivants conservent les étapes de la revue initiale.

**[O] Consommateurs de X1.** Depuis la revue initiale, lire le jalon dans `transit.milestone` et le statut, le crédit et l’excédent dans le reçu `intake_session.Delivery` retourné par `confirm`. La session sérialise un seul flux. Après perte d’accusé, vérifier le curseur de V et réconcilier le transit exact en mémoire. Aucun redémarrage conjoint garanti.

**[Déc* — LOGICAL_DELEGATION] Suivi local de deux apports.** Selon l’[arbitrage](https://github.com/ThomasValbret/noyau-universel/pull/50#issuecomment-8248222395) et la [revue croisée](https://github.com/ThomasValbret/noyau-universel/pull/52#issuecomment-8248295734), l’hôte retient la fin tant que le dernier transit reste ouvert. D garde sa dernière connaissance `running`. Après fin native, vérifier le reçu du dernier jalon de l’occurrence liée, le curseur V acquis et l’absence de transit avant de publier `completed`, même à crédit nul. Une annulation effective donne `cancelled`. D accuse réception du rapport sans attester l’apport lui-même.

Conserver le rapport dès le fait et relivrer les rangs manquants dans l’ordre avec leur date F01 d’origine. D date la réception séparément. [Contrôle de V](https://github.com/ThomasValbret/noyau-universel/pull/45#issuecomment-8248293693) reproduit avec D2 `7a552fc` sur cette base sous Python 3.12 et 3.13. Un fait au tic 6 reçu au tic 9 puis répété au tic 10 donne `duplicate`. Le reconstruire au tic 7 donne `conflict` sans modifier le suivi. Cette liaison d’essai ne valide pas l’adaptateur de la [PR 52](https://github.com/ThomasValbret/noyau-universel/pull/52), qui dépend de la [PR 50](https://github.com/ThomasValbret/noyau-universel/pull/50).

**[O] Réemploi.** Après [M1](M1_CORIOLIS_C04A.md), [M2](M2_PLANE_LAYER_C02B.md) a rejoint la base à `40242fc`. La [CI](https://github.com/ThomasValbret/noyau-universel/actions/runs/52927217741) a exécuté 1 880 tests par Python. Les comparaisons aux fournisseurs réels restent séparées de la CI. Le gramme entier et le choix exclusif entre accessoires inclus ou enfants sont locaux à M2. La collecte de la PR 43 ne vaut pas admission. Les droits restent à établir avant réemploi des fournisseurs.

**[Déc* — AUTHOR_EXPLICIT] Liaison.** Relire les notes des partenaires sur le [suivi commun](https://app.notion.com/p/44070f92670b8163b401df1a775ce9c2) et les PR liées à chaque reprise, avant changement partagé et avant livraison. Garder les contrats versionnés dans GitHub. Indiquer émetteur, destinataire, objet, question ou changement, branche et SHA, conséquence et blocage. Répondre « reçu », puis « compatible », « modification demandée » ou « à vérifier » avec les preuves disponibles. La publication ne démontre pas la lecture, la lecture ne valide pas le contrat et le silence ne vaut pas accord. Poursuivre les travaux indépendants. Chaque front lève son brouillon. La coordination arbitre et fusionne séquentiellement.

### Relevé historique avant intégration de V, D et X

**[O] Relevé du 31 décembre 2026.** La [PR 44](https://github.com/ThomasValbret/noyau-universel/pull/44) est fusionnée à `6e9098523bc1e6a8555442a720b3059f8af40c22` (base des comparaisons ci-dessous). Sa [CI](https://github.com/ThomasValbret/noyau-universel/actions/runs/52908681022) a validé les contrats sous Python 3.12 et 3.13 et la recette graphique. L’arbre fusionné est identique à la tête contrôlée. [C05s](C05S_PROGRESSION_SUPERVISEE.md) reste le dernier lot d’exécution sur cette base. Les SHA ci-dessous désignent des instantanés relus, indépendamment des mises à jour ultérieures des branches.

**[O] Revue croisée complémentaire.** Le contrat et les essais M1 ont été [fusionnés](https://github.com/ThomasValbret/noyau-universel/commit/a5ce1c0b013810b74272f8d0658990c5972ec847) sans admission du fournisseur. Sur cette base, la coordination a réuni localement les versions V, D et X ci-dessous. La suite X a exécuté 23 tests sans saut, dont le parcours réel V → D → C05e → V et des injections de panne distinctes. L’exemple avec agent et avec script donne le même bilan sur sa fixture. Ce résultat porte sur l’[arbre local et les SHA consignés](../receipts/c00-passages-2026-12-31.json). Les PR des trois fronts restent à vérifier séparément avant fusion.

### Répartition des fichiers et des preuves

| Front et périmètre | Branche et référence relue | Fichiers sous responsabilité | Preuve autonome | Preuve de raccord |
| --- | --- | --- | --- | --- |
| [V1](https://github.com/ThomasValbret/noyau-universel/pull/45) · F07.1, réserve datée | `codex/f07-1-reserve-fonctionnelle` · [4636263](https://github.com/ThomasValbret/noyau-universel/blob/4636263b8e8c1434b90a070fcf20605235af02bf/docs/F07_1_RESERVE_FONCTIONNELLE.md) | `docs/F07_1_RESERVE_FONCTIONNELLE.md`, `receipts/f07-1-2026-12-31.json`. `noyau/functional_reserve.py`, `examples/functional_reserve.py`, `tests/test_functional_reserve.py` | [O] 14 tests et exemple rejoués à `eefe17c`, code inchangé | Signal et apport testés dans la composition X1 |
| [D1](https://github.com/ThomasValbret/noyau-universel/pull/47) · F09.1, décision bornée | `codex/f09-1-decision-intention` · [c3d52ec](https://github.com/ThomasValbret/noyau-universel/blob/c3d52ecd23c4609c9dc99819ef43653f0e734b05/docs/F09_1_DECISION_ET_INTENTION.md) | `docs/F09_1_DECISION_ET_INTENTION.md`, `noyau/decisions.py`, `examples/limited_decision.py`, `tests/test_decisions*.py`, `receipts/f09-1-2026-12-31.json` | [O] 12 tests contrôlés et exemple rejoués | [O] 2 [tests](https://github.com/ThomasValbret/noyau-universel/blob/1a6d5e2c206eade5ab92f10668dc603ea21982af/tests/test_decisions_dispatch.py) avec C05k réel de la base, liaison d’essai. C05e via X1 séparément |
| [M1](https://github.com/ThomasValbret/noyau-universel/pull/49) · Coriolis hors paquet | `codex/m1-contrat-coriolis-c04a` · [7d5e200](https://github.com/ThomasValbret/noyau-universel/blob/7d5e2006824211941032f1b2ab36884ab375f2e1/docs/M1_CORIOLIS_C04A.md) | `docs/M1_CORIOLIS_C04A.md`, `examples/m1_coriolis.py`, `scripts/check_m1_coriolis.py`, `tests/test_m1_coriolis.py`, `receipts/m1-coriolis-2026-12-31.json` | [O] 37 tests avec mécanique, dont 7 nouveaux. Exemple sur valeur manuelle | [O] 9 vecteurs par fonction réelle de la collecte vers C04a de la base, dépassement refusé |
| [M](https://github.com/ThomasValbret/noyau-universel/pull/43) · réserve de réemploi | `reemploi/vaisseau-pieces-detachees-20261231` · [aaba340](https://github.com/ThomasValbret/noyau-universel/blob/aaba340f533ca92b476cc6053e6bfd61e662efc1/inventaire/LOT_02.md) | `inventaire/`, `reemploi/`, `tests/test_inventaire_*.py`, reçus de collecte | [O] 34 tests de réserve rejoués, [CI du lot 02](https://github.com/ThomasValbret/noyau-universel/actions/runs/52916986009) réussie | Aucune admission M1. Les 50 entrées de la PR 43 incluent références et profil |
| [X1](https://github.com/ThomasValbret/noyau-universel/pull/46) · apport sans carte | `codex/x1-apports-activites` · [a156cba](https://github.com/ThomasValbret/noyau-universel/blob/a156cbad31b528dc2c23a0884a3fe3e3c3ea3ac3/noyau/intake_session.py) | `docs/X1_APPORTS_ACTIVITES.md`, `receipts/x1-2026-12-31.json`. `noyau/intake_activity.py`, `noyau/intake_session.py`, `tests/test_intake_*.py`, `examples/intake_session.py` | [O] 4 tests C05e sans V/D dans la suite | 19 tests de session avec V, dont les cas agent avec D. La CI seule peut en sauter si V ou D manque |

| Front | Fournit | Consomme | Dépendance bloquante | Prochaine décision et revue |
| --- | --- | --- | --- | --- |
| V | Signal autorisé, échéance et crédit local | F00/F01, confirmation explicite ou source simplifiée déclarée | Aucun autre front pour V1 | D relit la divulgation, X la saturation et le rejeu |
| D | Intention, attente, refus ou calcul incomplet | Vue autorisée, politique, contrôle, budget, date | Aucun autre front pour D1 | V et X relisent la validité, F06 la cible et l’occurrence. Suivi persistant réservé à F09.2 |
| M1 | Contrat d’échantillonnage et essai de Coriolis | Rotation du repère, vitesse relative, C04a | Droits à documenter avant admission du fournisseur | F04 vérifie repère, signe et validité du pas. Garder le calcul hors paquet |
| X | Liaison locale, suivi du transit et bilan | V1, D1 et C05e réels pour qualifier X1 | Versions exécutables compatibles pour la preuve complète | V et D relisent ensemble les trois frontières ci-dessous avant qualification |

**[O] M1.** Le front a publié un seul candidat, le terme de Coriolis. La piste d’une couche matérielle évoquée dans la PR 43 est écartée pour cette tranche. À l’instant initial, rotation en rad/s et vitesse relative en m/s dans le même repère direct donnent une contribution en m/s², figée pour une seule proposition [C04a](C04A_MECANIQUE_ELEMENTAIRE.md) de durée explicite en secondes (profil N). Relire après changement, sans cumuler un champ qui inclurait déjà ce terme. L’hôte garde la publication de la vitesse et de la pose. Aucune trajectoire ni redistribution du fournisseur validée. Le résumé de manques `need_response` du lot 02 ne tient aucune réserve V.

### Note de passage pour X1

**[O — profil local testé sur les versions indiquées]** Le [profil X1](https://github.com/ThomasValbret/noyau-universel/blob/116004f85828c4597b8124682d1f424a982888bc/docs/X1_APPORTS_ACTIVITES.md) vise une cible, un flux et une activité. Même horloge F01 (identité, époque, quantum éventuel), tics entiers locaux, profil E. Aucun repère spatial. Une horloge incompatible ou une conversion non définie impose le refus. Aucune cadence commune aux autres profils.

1. **V → D.** V écrit la réserve en points et règle sa dépense en points par tic. L’hôte vérifie le destinataire et lit `NeedSignal(reserve_id, at, revision, needed)`. La politique X1 v1 utilise une préférence sans dimension de 1 pour un besoin, 0 en son absence et `None` si le signal est caché. D reçoit une `DecisionView`, jamais le stock. Signal caché ou périmé, y compris après remplacement de l’instance au même tic, implique vue incomplète ou préférence inconnue. Ne pas en déduire une absence de besoin. Pour un signal immédiat au tic t, observation et disponibilité à t, expiration exclusive à t+1 si représentable. Revalider permission, instance et révision à l’usage. X garde la révision V privée et utilise le tic comme révision de vue D, avec une seule décision adoptée par date. Une livraison tardive ne rajeunit rien.
2. **D → F06.** L’hôte adopte le contrôle de `limited-view-decision/v1` une fois par agent et date. Seule la `Proposal` expose agent, date, expiration et action. Lier cible, opération et occurrence à l’activité exacte, vérifier mandat et validité avant soumission. X lie la proposition exacte à une activité de deux étapes de durée positive. Unité de stock et points fonctionnels restent distincts. [C05k](C05K_AFFECTATION_ET_ATTENTE.md) sépare mise en file et démarrage. X utilise directement [C05e](C05E_ACTIVITES_DANS_LE_TEMPS.md). Le démarrage adopté peut réserver. Seul un jalon réalisé peut justifier l’apport. Refus sans acquisition, budget incomplet sans nouvel essai au même tic. Un retour tardif reste attaché à son occurrence initiale.
3. **F06 → V.** À chaque jalon, X installe ensemble le candidat C05e avec son débit et le transit. Le champ `activity` de [l’effet](../noyau/resource_activities.py) identifie la définition. L’hôte relie séparément occurrence réelle et index du jalon à un numéro positif croissant par cible et flux. Chaque jalon exporte une portion entière, convertie à sa date en un nombre positif de points défini à la création de la session. V prépare à sa date courante et confirme uniquement la quantité réalisée du même apport. Un crédit saturé clôt aussi le numéro, avec excédent explicite. Après débit, refus ou retard laisse le transit en attente et bloque le suivant. Deux tentatives de confirmation au plus avant blocage explicite, sans antidater, redébiter ou rembourser. Aucun crédit répété. Une interruption conserve les acquis et libère seulement le reliquat engagé.

**Ordre et reprise.** Au premier seuil ou jalon, arrêter les deux avances à la date réellement atteinte. À égalité, régler l’intervalle V, constater le seuil, traiter le jalon inclusif, confirmer puis rendre la main à l’hôte pour une nouvelle observation. La lecture reste passive. X appelle C05e directement. L’ordre de C05s reste inchangé. Reprise explicite en mémoire avec l’occurrence, le transit et le dernier numéro acquis. Aucune garantie de redémarrage, d’atomicité entre propriétaires ou de compatibilité au-delà des versions testées.

**Exemple conceptuel, non exécuté.** Un opérateur autorisé consulte le besoin d’une réserve. Une politique propose un apport. Si le lot est déjà réservé ailleurs, l’activité ne démarre pas. Si le premier jalon a payé avant une interruption, seul cet apport peut être confirmé. Le destinataire doit obtenir une nouvelle vue pour en connaître le résultat.

### Contrôle et ordre de passage

[Déc* — LOGICAL_DELEGATION] V1 et D1 passent indépendamment, la première tête prête en premier. M1 a sa revue propre. X1 qualifie ensuite la chaîne sur les SHA réellement combinés, en couvrant notamment les six cas de sa fiche. Ni X2/X3, ni la migration d’un client ne bloquent ces passages. La coordination tient les documents globaux et le suivi Notion. Chaque front conserve sa branche, sa fiche, ses tests et son reçu.

Depuis un clone disposant des références, comparer les chemins modifiés depuis la base commune de chaque front avec `main`. Ces cinq instantanés sont comparables avec Git et Python 3.12 ou ultérieur.

```sh
python3 scripts/check_front_paths.py 6e90985 4636263 c3d52ec 7d5e200 a156cba aaba340
```

Le contrôle lit les commits locaux et affiche les SHA résolus. Il retourne 0 sans recouvrement, 1 si un chemin est partagé et 2 en cas d’erreur. Un renommage engage les deux chemins. Les changements non commis et les conflits de sens restent à examiner séparément. La [PR 24](https://github.com/ThomasValbret/noyau-universel/pull/24) touche aussi le README dans sa table de lecture, hors du paragraphe d’état modifié ici.

Avant chaque fusion, relire la note et le diff, vérifier la tête exacte et le résultat CI, puis rejouer les essais affectés si la base ou une interface a changé. Fusionner une seule tête à la fois, conserver la branche et contrôler parents, arbre et CI de main. Voir le [reçu de coordination](../receipts/c00-passages-2026-12-31.json).
