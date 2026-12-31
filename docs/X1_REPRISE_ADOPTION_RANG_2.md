# X1 — Reprendre le rang 2 adopté après une coupure

[Déc* — LOGICAL_DELEGATION] Front X, profil E. [Tranche du rang suivant](X1_REPRISE_RANG_SUIVANT.md) · [Critère de coordination](https://github.com/ThomasValbret/noyau-universel/pull/76#issuecomment-8266578166) · [Lecteur D](F09_2D_REPRISE_PUBLICATION.md).

## Fiche de raccord

[R] Sur une tentative close avec trois rapports et un destinataire,
partir de l’admission déjà acquittée et du démarrage en tête.

1. Interrompre la préparation de l’adoption du rang 2 après un préfixe de
   `next`. Vérifier que la publication précédente fait toujours foi.
2. Représenter le rang 2. Interrompre le second écrivain juste après le
   remplacement réel qui a publié l’adoption, avant l’acquittement.
3. Vérifier que le rang 2 est connu et reste en tête. Demander le rang 3
   doit produire `report_not_head` sans écriture. Un accusé détaché même
   égal en valeur doit produire `wrong_ack`.
4. Représenter le rang 2. Exiger `duplicate` et la première réception
   publiée intacte. Seul l’acquittement frais publie à cette reprise.
5. Vérifier que le rang 3 devient alors la tête. Une demande distincte
   peut le prendre en charge. Comparer les publications au témoin à
   mêmes premières réceptions publiées et vérifier les acquis V et F06.

## Note de passage

[O] Front X → coordination, D, V et F06. Sur une tentative close avec un
destinataire, X sérialise les accès à un répertoire privé. Il publie la clé
et le numéro d’emplacement par remplacement atomique de `current` avec
`next`. Le document X `noyau.intake_recovery` v1 est en UTF-8. D conserve
la tête, le rang sans unité et la connaissance avec `noyau.report_stream`
v1. L’adresse `noyau.report_reference` v1 désigne le rapport d’origine.
Le fait et sa réception utilisent les tics entiers de l’horloge locale F01.
Les rangs ordonnent les faits de même date.

[Banc croisé](../tests/test_intake_second_rank_awaiting_ack.py) · [Reçu](../receipts/x1-reprise-adoption-rang-2-2026-12-31.json) · [PR 79](https://github.com/ThomasValbret/noyau-universel/pull/79)

### Le rang 2 reste en tête jusqu’à son acquittement

L’émetteur a produit l’admission, le démarrage et le rapport terminal.
L’admission est adoptée puis acquittée au tic 8 du destinataire.
Le premier écrivain tente l’adoption du démarrage au tic 9. Il s’arrête
pendant l’écriture de `next` après un préfixe strict, avec le point
d’injection de #66. La réouverture retrouve l’admission comme dernier fait
connu et le démarrage comme tête à présenter.

Le deuxième écrivain présente le rang 2 au tic 11 via `resume_report`.
Avec le point d’injection de #73, le vrai `os.replace` publie l’adoption.
L’écrivain vérifie la référence et la disparition de `next`, puis s’arrête
dans l’appel. La réouverture constate le rang 1 acquitté, le rang 2 connu
avec réception à 11 et les rangs 2 et 3 toujours en attente.

| Demande en reprise | Résultat | État après la demande |
| --- | --- | --- |
| Rang 3 au tic 12 | `report_not_head` | Le rang 2 reste à acquitter. Aucun fichier ouvert en écriture. |
| Acquittement avec une réponse détachée de valeur égale | `wrong_ack` | Publication et file identiques. |
| Rang 2 au tic 12 | `duplicate`, réception conservée à 11 | Un seul remplacement publie l’acquittement. Le rang 3 devient la tête. |
| Rang 3 au tic 13 | `applied`, réception à 13 | Demande distincte. Deux remplacements publient l’adoption puis l’acquittement de ce rang. |

L’accusé détaché vient du témoin sans interruption. Il décrit l’adoption
du même rang à la même date. Son intention est égale en valeur à celle de
la publication restaurée. L’identité de la réponse reste propre au témoin.

Le banc compare les deux documents et les références à chaque étape au
témoin à premières réceptions publiées égales. Il vérifie la clé, la
connaissance et la file à la réouverture, ainsi que l’adresse et le tic
du fait dans chaque réponse. Quand le rang 2 est représenté, sa
date de réception reste celle de l’adoption publiée. Son adresse
désigne toujours le même fait. D obtient une réponse fraîche avant de
demander l’acquittement.

### Acquis de la tentative

| Issue de l’émetteur | Tics des faits 1, 2 et 3 | Points V | Curseur V | Portions F06 | Réservées |
| --- | --- | ---: | ---: | ---: | ---: |
| Fin | 2, 2, 6 | 8 | 2 | 2 | 0 |
| Annulation après un acquis | 2, 2, 3 | 7 | 1 | 3 | 0 |
| Fin à crédit nul | 0, 0, 4 | 12 | 2 | 2 | 0 |

Les chiffres décrivent le banc. V détient les points et le curseur.
F06 détient le stock, les réservations et l’activité. Les comparaisons
portent sur les états natifs et la confirmation de la tentative close.
Le processus de reprise charge les rapports sans charger le monde.

**Exemple conceptuel.** Le destinataire a reçu l’avis de démarrage au
moment de l’arrêt. À la réouverture, l’avis de fin attend encore. Le
destinataire récupère une réponse fraîche pour acquitter le démarrage,
puis demande explicitement l’avis de fin.

### Erreurs et périmètre

Rouvrir avec la lignée attendue et fournir une adresse autorisée. Une
publication absente, illisible ou incohérente fait remonter l’erreur.
Un rang ultérieur à la tête répond `report_not_head`. Un accusé dissocié
de la connaissance courante répond `wrong_ack`. La preuve couvre un
arrêt de processus après première publication, dans un répertoire local
privé avec opérations sérialisées et remplacement atomique. Panne
physique, écrivains concurrents et restauration du monde sont hors
périmètre.

[R] Prochain essai borné. Sur la même émission, couper après le
remplacement qui publie l’acquittement frais du rang 2. Vérifier que ce
rang est consultable en lecture seule et que le rang 3 reste en tête à
la nouvelle reprise.

## Reproduction

Depuis la racine du dépôt. Une méthode nouvelle, trois cas par
séquence. La troisième série utilise une réserve à saturation. Les
séquences 3.12 → 3.13 → 3.12 et 3.13 → 3.12 → 3.13 couvrent chacune trois
tentatives et six arrêts de processus pour cette tranche. Le bloc rejoue
également les quatorze méthodes des PR 61, 63, 66, 69, 73 et 76.

```bash
set -eo pipefail
for py in python3.12 python3.13; do
  "$py" -V
  PYTHONPATH=tests "$py" -S -m unittest tests/test_intake*.py tests/test_intentions*.py \
    tests/test_decisions*.py tests/test_functional_reserve.py tests/test_report*.py
done
for pair in 'python3.12 python3.13' 'python3.13 python3.12'; do
  set -- $pair
  "$1" -S - "$1" "$2" <<'PY'
import sys, unittest
from tests.test_intake_second_rank_awaiting_ack import SecondRankAwaitingAckTests
from tests.test_intake_successor_after_ack import SuccessorAfterAckTests
from tests.test_intake_interruption_after_replace import AfterReplaceTests
from tests.test_intake_second_interruption import SecondInterruptionTests
from tests.test_intake_partial_reference import PartialReferenceTests
from tests.test_intake_partial_write import PartialWriteTests
from tests.test_intake_publication import PublicationTests

writer, other = sys.argv[1:]
suite = unittest.TestSuite()
for cls in (SecondRankAwaitingAckTests, SuccessorAfterAckTests, AfterReplaceTests,
            SecondInterruptionTests):
    cls.writer = cls.reader = writer
    cls.retry_writer = other
    suite.addTests(unittest.defaultTestLoader.loadTestsFromTestCase(cls))
for cls in (PartialReferenceTests, PartialWriteTests, PublicationTests):
    cls.writer, cls.reader = writer, other
    suite.addTests(unittest.defaultTestLoader.loadTestsFromTestCase(cls))
result = unittest.TextTestRunner(verbosity=2).run(suite)
if not result.wasSuccessful() or result.skipped:
    raise SystemExit(1)
PY
done
```

Suite complète par version avec `python -m unittest discover -s tests -v`.
