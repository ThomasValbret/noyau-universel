# X1 — Vérifier la première réception publiée du rang 3 après réouverture

[Déc* — LOGICAL_DELEGATION] Front X, profil E. [Coupure sur acquittement du rang 2](https://github.com/ThomasValbret/noyau-universel/pull/82) · [Lecteur D](F09_2D_REPRISE_PUBLICATION.md).

## Fiche de raccord

[R] Sur une tentative close avec trois rapports et un destinataire,
reconstituer la même frontière de coupure que dans la PR 82.

1. Partir du rang 1 acquitté et du rang 2 adopté. Représenter le rang 2
   et couper l’écrivain après publication de l’acquittement frais.
2. Rouvrir la file. Le rang 3 est seul en tête. La simple réouverture
   conserve les fichiers et la connaissance.
3. Demander explicitement le rang 3 à une nouvelle date F01. Vérifier
   `applied` et relire le document d’adoption publié avant l’acquittement.
   Comparer le tic de réception au tic de présentation et conserver
   le fait original avec son propre tic.
4. Après l’acquittement, vérifier la file vide et consulter ce rang à
   une date ultérieure. Exiger `already_acknowledged` avec la première
   réception publiée et sans écriture. Comparer les publications au
   témoin à dates égales et vérifier les acquis V et F06.

## Note de passage

[O] Front X → coordination, D, V et F06. Sur une tentative close avec un
destinataire, X sérialise les accès à un répertoire privé. Il publie la clé
et le numéro d’emplacement du document UTF-8 `noyau.intake_recovery` v1
en remplaçant atomiquement `current` avec `next`. D conserve la
connaissance et la tête dans `noyau.report_stream` v1. Son adresse
`noyau.report_reference` v1 identifie le fait d’origine. Un rang est
sans unité. Le fait et sa réception utilisent les tics entiers de la
même horloge locale F01. Les rangs ordonnent les faits de même date.

[Banc croisé](../tests/test_intake_terminal_receipt_after_restart.py) · [Reçu](../receipts/x1-premiere-reception-rang-3-2026-12-31.json) · [PR 84](https://github.com/ThomasValbret/noyau-universel/pull/84)

### De la file rouverte au rapport terminal acquitté

L’émetteur a produit l’admission, le démarrage et le rapport terminal.
Le banc publie l’admission et son acquittement au tic 8, puis
l’adoption du démarrage au tic 11. Un premier processus reprend le rang
2 au tic 12 avec le vrai point d’entrée D. Le point d’injection de #73
laisse réussir le remplacement qui publie l’acquittement frais, vérifie
la référence et la disparition de `next`, puis arrête l’écrivain
dans l’appel. La réouverture vérifie la même frontière que #82.
Le démarrage reste le dernier fait connu et le rang 3 est seul en tête.
Les fichiers sont identiques au témoin à cette étape.

| Étape | Résultat pour le rang 3 | État publié |
| --- | --- | --- |
| Réouverture après l’arrêt | Rapport en attente | Rang 2 acquitté, connaissance au tic 11, rang 3 seul en tête. |
| Demande explicite au tic 14 | `applied` | L’adoption publie la première réception à 14. Le rang 3 adopté attend son acquittement. |
| Acquittement dans cette demande | Même réception et même fait | File vide. Un deuxième remplacement publie l’acquittement du rang 3. |
| Consultation au tic 15 | `already_acknowledged` | Même fait, réception toujours à 14, aucune ouverture en écriture. |

Le deuxième processus présente le rang 3 avec le point d’entrée D.
Au moment où D demande l’acquittement, le banc rouvre `current` et
exige que la connaissance du rang 3 et sa première réception soient
déjà lisibles sur disque. Le rang 2 reste le dernier acquitté à cet
instant. Les références avant et après chacun des deux remplacements
sont comparées à celles du témoin à dates égales. Après acquittement,
un troisième processus consulte le rang 3 avec la commande D et le
contrôle de lecture seule de #76. Il vérifie le rang, le tic du fait
et celui de la réception. Le parent vérifie la clé, la connaissance,
la file vide et les octets après consultation.

### Acquis de la tentative

| Issue de l’émetteur | Tic du fait de rang 3 | Tic de réception | Points V | Curseur V | Portions F06 | Réservées |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Fin | 6 | 14 | 8 | 2 | 2 | 0 |
| Annulation après un acquis | 3 | 14 | 7 | 1 | 3 | 0 |
| Fin à crédit nul | 4 | 14 | 12 | 2 | 2 | 0 |

Les chiffres décrivent le banc. V détient les points et le curseur.
F06 détient le stock, les réservations et l’activité. Les comparaisons
portent sur les états natifs, la confirmation et les fichiers du témoin
aux premières réceptions publiées 8, 11 et 14. Les lecteurs traitent
les rapports d’une tentative déjà close.

**Exemple conceptuel.** Le rapport de fin attend après redémarrage.
Le destinataire le demande et l’hôte enregistre sa réception à cet
instant. Une lecture ultérieure retrouve le même rapport avec la date
de l’activité et la date à laquelle le destinataire l’a reçu.

### Erreurs et périmètre

Rouvrir avec la lignée attendue et fournir une adresse autorisée. Une
publication absente, illisible ou incohérente fait remonter l’erreur.
Un rang déjà acquitté se consulte sans publication. Un rang ultérieur à
la tête répond `report_not_head`. La preuve couvre un arrêt de processus
après première publication, dans un répertoire local privé avec opérations
sérialisées et remplacement atomique. Panne physique, écrivains
concurrents et restauration du monde sont hors périmètre.

[R] Prochain essai borné. Sur cette reprise du rang 3, couper entre
l’adoption publiée et l’acquittement. Vérifier que la présentation
suivante conserve sa réception et publie le seul acquittement.

## Reproduction

Depuis la racine du dépôt. Une méthode nouvelle, trois cas par
séquence. La troisième série utilise une réserve à saturation. Les
séquences 3.12 → 3.13 → 3.12 et 3.13 → 3.12 → 3.13 font alterner les
processus d’acquittement du rang 2, de présentation du rang 3 et de
consultation finale. Chaque séquence couvre trois tentatives et trois
arrêts pour cette tranche. Le bloc rejoue les quinze méthodes des
PR 61, 63, 66, 69, 73, 76 et 79 déjà intégrées à la base.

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
from tests.test_intake_terminal_receipt_after_restart import TerminalReceiptAfterRestartTests
from tests.test_intake_second_rank_awaiting_ack import SecondRankAwaitingAckTests
from tests.test_intake_successor_after_ack import SuccessorAfterAckTests
from tests.test_intake_interruption_after_replace import AfterReplaceTests
from tests.test_intake_second_interruption import SecondInterruptionTests
from tests.test_intake_partial_reference import PartialReferenceTests
from tests.test_intake_partial_write import PartialWriteTests
from tests.test_intake_publication import PublicationTests

writer, other = sys.argv[1:]
TerminalReceiptAfterRestartTests.ack_writer = TerminalReceiptAfterRestartTests.reader = writer
TerminalReceiptAfterRestartTests.presenter = other
suite = unittest.defaultTestLoader.loadTestsFromTestCase(TerminalReceiptAfterRestartTests)
for cls in (SecondRankAwaitingAckTests, SuccessorAfterAckTests, SecondInterruptionTests):
    cls.writer = cls.reader = writer
    cls.retry_writer = other
    suite.addTests(unittest.defaultTestLoader.loadTestsFromTestCase(cls))
for cls in (AfterReplaceTests, PartialReferenceTests, PartialWriteTests, PublicationTests):
    cls.writer, cls.reader = writer, other
    suite.addTests(unittest.defaultTestLoader.loadTestsFromTestCase(cls))
result = unittest.TextTestRunner(verbosity=2).run(suite)
if not result.wasSuccessful() or result.skipped:
    raise SystemExit(1)
PY
done
```

Suite complète par version avec `python -m unittest discover -s tests -v`.
