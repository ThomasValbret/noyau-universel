# Fronts de développement et convergences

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
