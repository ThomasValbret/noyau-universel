# Point C05m — Conditions datées et suites

29 décembre 2026. Complément du [plan général](PLAN_AVANCEMENT.md) et du [point C05l](PLAN_C05L_ET_SUITES.md). Les statuts d'exécution et de fusion sont ceux de la [PR nº 36](https://github.com/ThomasValbret/noyau-universel/pull/36) et du [reçu](../receipts/c05m-2026-12-29.json), pas une promesse tirée de ce plan.

## Tranches du lot

| Tranche | Capacité | Frontière |
| --- | --- | --- |
| C05m.1 | Registre autonome des jugements courants attribués, validité et invalidation | Pas de vérité omnisciente, confiance ou résolution automatique des contradictions |
| C05m.2 | Projection et admission commune dans C05l | Conditions de démarrage/reprise, pas invariants continus du travail |
| C05m.3 | Raccord aux avis réellement reçus de C03b | Durée choisie par l'hôte depuis l'observation ; réception distincte de l'adoption du jugement |
| C05m.4 | Reprise facultative autonome ou commune | Vérification de cohérence, nouveaux tickets, pas de rejeu ni authentification de l'histoire |

Le [guide](C05M_CONDITIONS_DATEES.md) expose les opérations réellement implémentées et deux exemples contractuels autonomes. Les anciens composants restent utilisables sans ce registre. Les granularités visibles, simulées et conservées restent indépendantes.

## Décisions déléguées

[Déc* — LOGICAL_DELEGATION] Une condition courante contient une valeur, un sujet, un contexte, une origine et des dates. Sa disponibilité pour le destinataire ne prouve ni son exactitude ni sa validité actuelle. Expiration, absence, refus et invalidation gardent des motifs distincts.

[Déc* — LOGICAL_DELEGATION] Un remplacement vise le ticket actuel ; aucune politique universelle « dernier arrivé gagne ». L'application choisit explicitement son jugement. Une collection de preuves contradictoires, des règles de confiance et des croyances individuelles pourront rester des composants séparés.

[Déc* — LOGICAL_DELEGATION] Les booléens de la file sont une projection, pas une seconde autorité. L'application publie le propriétaire composé uniquement. Une nouvelle preuve périme l'ancienne préparation même à valeur identique. Conditions et moyens ne se transforment pas rétroactivement en résultats acquis.

[Déc* — LOGICAL_DELEGATION] Le chargement ne reçoit aucun message, ne choisit aucun moyen, ne réexécute aucun jalon. Abandonner les justificatifs retire leur projection et laisse les conditions inconnues, sans annuler les activités. Les historiques complets restent facultatifs.

## Passage et limites

Contrats aux frontières temporelles, tickets périmés, budgets, refus tardifs, absence de rejeu, oracles indépendants et exemples isolés doivent être exécutés. Le code de référence reste en Python standard, sans GPU. Les mesures déjà publiées ne sont pas relancées. La qualification Chromebook/ARM64 et le plaisir humain ne se déduisent pas des tests.

Les coûts des copies et de la projection complète restent exposés. Une optimisation incrémentale ne sera pas justifiée par une promesse de temps réel. Le jeu doit présenter les changements externes aux bonnes dates ; une condition connue de l'organisateur n'est pas nécessairement connue de tous ses agents.

## Suite proposée C05n — Inspection causale des demandes

[R] Produire une vue réutilisable des demandes et décisions réellement calculées : prérequis, détenteurs de moyens, alternatives examinées, provenance et âge des conditions, limites de recherche. Distinguer une possibilité lue, un démarrage préparé et un résultat adopté. Rendre ces états accessibles à une interface CPU, sans inventer des causes ou laisser la présentation modifier le monde.

Ce travail doit exploiter les rapports existants plutôt que créer un nouveau moteur de décision. Un premier périmètre utile peut être la projection de lecture et ses commandes explicites, sans imposer un navigateur ni un rendu global. La granularité et la conservation des traces restent des choix du jeu.

[O] Restent séparés : contrôle continu pendant l'activité, calcul métier des aptitudes/droits, vérité matérielle, transport, arbitrage entre preuves concurrentes, abonnements aux changements extérieurs, stockage durable et sauvegarde de tous les propriétaires. Aucun de ces systèmes n'est annoncé livré par C05m.
