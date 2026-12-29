# C05k — Mesures bornées de coût

29 décembre 2026. Résultats effectivement relevés dans le journal Python 3.12 de la [CI 52423258499](https://github.com/ThomasValbret/noyau-universel/actions/runs/52423258499), job `162164297050`, pour la tête `f1d8e7013f649b82cac18569f2bf1f891c45a0a5` et l'arbre `2ef04adf7ee2bb4754da4340a677cd59e29f397d`. Le commit de fusion de test est `14b33a0c5b8434f2a18acd9deb70cdd563cd85c5`. Les [valeurs brutes et conditions](../receipts/c05k-benchmark-2026-12-29.json) conservent les nanosecondes et octets exacts ; le [reçu du lot](../receipts/c05k-2026-12-29.json) distingue cette révision des contrôles documentaires ultérieurs.

## Protocole

CPython 3.12.16 ; Linux x86_64 `7.0.0-1024-azure`, glibc 2.43. Le [banc](../benchmarks/c05k_dispatch.py) emploie `perf_counter_ns` avec **`tracemalloc` actif pendant la mesure**. Chaque opération repart du même état immuable. Le tableau indique la médiane de trois essais et, pour la mémoire, le maximum du pic d'allocations tracées. Il ne s'agit pas de la mémoire résidente totale du processus.

Les constructions des groupes et files sont exclues des mesures. L'inspection lit la file ; la préparation propose une passe sans adoption ; la reprise charge son checkpoint complet. Les activités n'ont pas de callback métier dans ce banc. Les trois profils sont : demandes bloquées par une condition inconnue, demandes concurrentes sur un seul moyen, demandes indépendantes possédant chacune un moyen disponible.

## Résultats

Durées arrondies en millisecondes ; pic de préparation en kilo-octets décimaux. Le nombre de démarrages est vérifié, pas déduit du temps mesuré.

| Demandes | Situation | Démarrages proposés | Inspection (ms) | Préparation (ms) | Reprise (ms) | Pic de préparation (ko) |
| --- | --- | --- | --- | --- | --- | --- |
| 32 | Condition bloquante | 0 | 0,566 | 0,860 | 68,265 | 6,792 |
| 32 | Un seul moyen partagé | 1 | 0,448 | 1,200 | 66,334 | 9,978 |
| 32 | Moyens indépendants | 32 | 0,459 | 9,548 | 73,268 | 140,774 |
| 128 | Condition bloquante | 0 | 2,406 | 3,259 | 261,256 | 31,272 |
| 128 | Un seul moyen partagé | 1 | 1,759 | 3,703 | 252,621 | 30,906 |
| 128 | Moyens indépendants | 128 | 1,762 | 49,982 | 282,920 | 1 577,874 |

Ces données distinguent les attentes des changements d'état nombreux. Elles ne suffisent pas à établir une loi asymptotique. L'analyse du code montre néanmoins plusieurs copies de conteneurs de références par démarrage réussi : une passe riche en succès peut donc avoir un coût quadratique. L'inspection ne construit pas ces candidats. La restauration effectue une validation complète et reconstruit les autorités, contrairement à une lecture courante.

## Limites d'interprétation

L'instrumentation augmente le coût, en particulier celui des allocations. Les valeurs ne sont **ni un débit de production, ni un budget garanti de jeu, ni une qualification Chromebook/ARM64**. Elles portent sur les tailles et formes indiquées, sans génération de tâches, effets métier, interface, disque ou réseau. Les budgets bornés du [contrat C05k](C05K_AFFECTATION_ET_ATTENTE.md) n'annoncent pas que toutes leurs valeurs maximales sont adaptées à chaque machine.

Le banc reste appelable explicitement pour une future qualification distincte, autorisée et identifiée par un nouveau reçu. Les mesures déjà publiées ci-dessus ne sont pas relancées par la suite fonctionnelle.

```bash
python -m benchmarks.c05k_dispatch --sizes 32 128 --repeats 3
```

**Séparation ajoutée lors de la revue finale.** Les tests ordinaires vérifient les trois comportements du banc avec une frontière de mesure remplacée par une fonction non chronométrée. Ils interdisent l'appel au chronomètre et au traceur d'allocations. Les zéros de cette substitution sont des sentinelles de test, jamais des mesures publiées. Le reçu brut reste inchangé ; ni la vitesse variable des runners ni une remesure involontaire ne participent au critère de non-régression.
