# Point C05l — Affectations alternatives et suites

29 décembre 2026 — complément du [plan général](PLAN_AVANCEMENT.md) et du [point C05k](PLAN_C05K_ET_SUITES.md). Version expérimentale 0.1.0a31 ; la [PR nº 35](https://github.com/ThomasValbret/noyau-universel/pull/35) et le [reçu](../receipts/c05l-2026-12-29.json) portent l'état effectif de validation et de fusion.

## Périmètre du lot

| Tranche | Composant | Frontière |
| --- | --- | --- |
| C05l.1 | Ensembles candidats ordonnés et recherche autonome passive | Compatibilité déclarée, pas de déduction des aptitudes ou produit cartésien |
| C05l.2 | Composition avec l'attente C05k, conditions et budget partagé | Premier admissible local, pas d'optimum global ni de préemption |
| C05l.3 | Configuration des moyens et démarrage/reprise publiés ensemble | Même recette, mêmes effets et même taux pour les alternatives d'une demande |
| C05l.4 | Reprise commune facultative | File et moyens choisis conservés sans rejouer les effets ; pas de stockage durable |

Les moteurs, tests et reçus historiques restent inchangés. Le registre d'exclusivité n'est pas un catalogue de compétences. Les moyens restent des identités : un poste entier et un petit outil peuvent coexister sans subdivision graphique ou physique imposée.

## Décisions techniques déléguées

[Déc* — LOGICAL_DELEGATION] Fournir des ensembles complets admissibles et leur préférence explicite, plutôt qu'explorer toutes les combinaisons implicites. Un résultat incomplet reste distinct d'une liste épuisée. Le nombre de sondages est contrôlé sans le présenter comme un budget CPU mesuré.

[Déc* — LOGICAL_DELEGATION] Une pause conservant ses moyens ne peut en changer silencieusement. Une pause libérée peut choisir un autre ensemble à sa reprise, en conservant progression, réservations et recette. La nouvelle configuration n'est adoptée que si l'opération de démarrage/reprise l'est également.

[Déc* — LOGICAL_DELEGATION] Les erreurs de budget refusent la passe entière ; un refus métier attend selon la politique C05k. Un refus métier n'autorise pas à rappeler le même effet avec chaque autre outil. Les effets doivent être purs ; les opérations de disque, réseau et autres propriétaires ne sont pas des callbacks transactionnels.

[Déc* — LOGICAL_DELEGATION] Sauvegarder les alternatives pendantes et les ensembles réellement adoptés, pas l'historique de recherche. Chaque demande sauvegardée porte explicitement son mode fixe ou alternatif. Le nom d'une option est un diagnostic ; la configuration matérielle retenue est le fait utile conservé dans le groupe.

## Critères de passage

Les tests doivent vérifier les budgets exacts, les motifs d'exclusion, les refus sans publication partielle, les tickets locaux, la coexistence fixe/variable, la reprise inter-processus et un oracle indépendant. Les exemples documentaires sont autonomes. Aucun test logiciel ne prouve le plaisir de jeu ni les performances du Chromebook. Aucun exemple de jeu formulé en fin de compte rendu n'est simulé pour cette livraison.

## Suite proposée C05m — Conditions datées et justification de l'admission

Relier une condition d'admission à une observation, une déclaration ou une règle identifiée, avec date de validité et raison d'invalidation. Distinguer une information effectivement reçue du fait matériel qu'elle décrit. Rendre inspectables les causes d'une condition inconnue ou périmée, sans faire d'un booléen un fait omniscient ni provoquer une action lors de sa lecture.

Ce raccord pourrait utiliser F08/C03b avec F09/C05k/l, mais reste facultatif et non implémenté par C05l. Une compétence, un consentement, un trajet ou un droit nécessitent toujours leurs propres autorités. L'attribution de moyens à capacités partagées, les créneaux futurs, les coûts propres à une configuration et un solveur global restent des chantiers séparés.

Autre besoin concret indépendant : présenter au joueur les alternatives retenues ou écartées à partir des rapports réellement produits. Cette vue n'est pas un moteur de décision ni un générateur de récit.
