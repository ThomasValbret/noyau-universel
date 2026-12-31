# X1 — Relire le rang 3 après la coupure de son acquittement frais

[Déc* — LOGICAL_DELEGATION] Front X, profil local E. [Tranche après adoption](https://github.com/ThomasValbret/noyau-universel/pull/88) · [Lecteur D](F09_2D_REPRISE_PUBLICATION.md).

## Fiche de raccord

[R] Sur une tentative close avec trois rapports et un destinataire,
partir de l’admission et du démarrage acquittés.

1. Présenter l’adresse d’origine du rang 3 au tic F01 14 et couper
   après le remplacement réussi de `current` qui publie l’adoption,
   avant que l’écrivain rende la réponse. Rouvrir et vérifier que le
   rang 3 est seul en tête, connu et encore à acquitter.
2. Présenter la même adresse au tic 16. Vérifier à l’entrée réelle de
   l’acquittement que la réponse fraîche est `duplicate`, liée à
   l’intention de cette reprise et datée de la première réception à 14.
   Laisser réussir l’unique remplacement qui publie l’acquittement,
   puis couper l’écrivain avant le retour.
3. Rouvrir par `current`. Le rang 3 est acquitté et reste le dernier
   fait reçu. La file est vide. Consulter à 17 puis à 18 depuis des
   processus distincts. Exiger `already_acknowledged`, le fait et la
   première réception conservés, sans ouverture en écriture ni
   remplacement. La file reste vide après chaque consultation.
4. Comparer les fichiers, la connaissance et les acquis V/F06 au
   témoin à première réception égale. Couvrir la fin, l’annulation
   après un acquis et la fin à crédit nul.

## Note de passage

[O] Front X → coordination, D, V et F06. Le [banc](../tests/test_intake_restart_after_terminal_ack.py)
utilise le [point d’entrée D](F09_2D_REPRISE_PUBLICATION.md) et
[l’hôte X](X1_PUBLICATION_ACQUITTEMENT.md). Le
[reçu](../receipts/x1-reprise-acquittement-frais-rang-3-2026-12-31.json)
épingle les partenaires réels.

L’adresse `noyau.report_reference` v1 désigne un rang entier sans unité
dans l’émission close identifiée par la lignée. L’adresse d’origine
reste utilisable par un hôte autorisé dans cette lignée. Le fait et sa
réception sont datés en tics de la même horloge locale F01. Les rangs
ordonnent les faits de même date.

X sérialise les accès au répertoire privé et publie le document UTF-8
`noyau.intake_recovery` v1 en remplaçant `current` avec `next` après
validation. D tient la connaissance et le curseur d’acquittement dans
`noyau.report_stream` v1. V tient les points fonctionnels et le curseur
d’apport. F06 tient les portions, les réservations et l’activité.

### Deux arrêts et deux consultations

| Étape | Observation | Publications de `current` |
| --- | --- | ---: |
| Adoption à 14, premier arrêt | Rang 3 seul en tête, connu et à acquitter | 1 |
| Reprise à 16, deuxième arrêt | `duplicate` à l’entrée de l’acquittement, réception conservée à 14, rang 3 acquitté à la réouverture | 1 |
| Consultations à 17 et 18 | `already_acknowledged`, fait et réception conservés, file vide après chaque lecture | 0 |

Les deux arrêts réutilisent l’injection de [la PR 73](https://github.com/ThomasValbret/noyau-universel/pull/73).
L’injection exécute le vrai `os.replace`, vérifie la référence publiée et
la disparition de `next`, puis arrête l’écrivain avec `os._exit(27)`
avant son retour. Pour le second arrêt, le banc interdit toute
publication avant l’entrée de l’acquittement. Il vérifie que la réponse
`duplicate` porte l’objet intention courant de ce processus et la
première réception à 14.

Chaque consultation appelle la commande D dans un processus neuf.
Le contrôle d’audit de [la PR 76](https://github.com/ThomasValbret/noyau-universel/pull/76)
interdit les ouvertures en écriture dans le répertoire et les
remplacements. Le parent compare les fichiers au témoin, rouvre par
`current` et vérifie que le curseur vaut 3, que la file reste vide et
que la même référence résout le dernier fait connu.

| Issue de l’émetteur | Tics des faits 1, 2, 3 | Points V | Curseur V | Portions F06 | Réservées |
| --- | --- | ---: | ---: | ---: | ---: |
| Fin | 2, 2, 6 | 8 | 2 | 2 | 0 |
| Annulation après un acquis | 2, 2, 3 | 7 | 1 | 3 | 0 |
| Fin à crédit nul | 0, 0, 4 | 12 | 2 | 2 | 0 |

Ces valeurs paramètrent le banc abstrait. Au dernier jalon à saturation,
V crédite zéro point et confirme un excédent de huit points. Les états
natifs, les balances et la confirmation de fin restent ceux acquis avant
la livraison des rapports.

**Exemple conceptuel.** Un registre publie l’acquittement d’un rapport
de clôture et s’arrête avant d’en informer l’appelant. Après redémarrage,
l’appelant peut retrouver le rapport à son adresse initiale. La
consultation laisse la file vide.

### Erreurs et périmètre

Rouvrir avec la lignée attendue et fournir l’adresse d’origine et une
date de la même horloge. Une référence inconnue ou étrangère et une
publication illisible ou incohérente font remonter le diagnostic des
propriétaires. Si `current` est invalide, arrêter la reprise. La preuve
porte sur l’arrêt de processus après première publication valide,
un hôte local privé, un seul écrivain à la fois, un destinataire et une
tentative close. Panne matérielle, concurrence et restauration du monde
sont hors périmètre.

[R] Prochain essai borné. Sur la même file terminale rouverte, consulter
un rang antérieur par son adresse d’origine. Vérifier la disponibilité
du fait, l’absence de date de réception historique dans ce contrat, puis
la consultation intacte du rang 3 et la file vide.

## Reproduction

Depuis la racine du dépôt. Le nouveau test exerce dans chaque sens
trois tentatives, six arrêts de processus et six consultations. La
première version exécute l’adoption et les consultations, la seconde
l’acquittement frais. Le bloc rejoue aussi les méthodes de reprise
intégrées.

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
import sys
import unittest
from tests.test_intake_restart_after_terminal_ack import TerminalAckRestartTests
from tests.test_intake_restart_after_fresh_ack import FreshAckRestartTests
from tests.test_intake_second_rank_awaiting_ack import SecondRankAwaitingAckTests
from tests.test_intake_successor_after_ack import SuccessorAfterAckTests
from tests.test_intake_interruption_after_replace import AfterReplaceTests
from tests.test_intake_second_interruption import SecondInterruptionTests
from tests.test_intake_partial_reference import PartialReferenceTests
from tests.test_intake_partial_write import PartialWriteTests
from tests.test_intake_publication import PublicationTests

writer, other = sys.argv[1:]
TerminalAckRestartTests.adopter = TerminalAckRestartTests.reader = writer
TerminalAckRestartTests.ack_writer = other
FreshAckRestartTests.writer = FreshAckRestartTests.reader = writer
FreshAckRestartTests.ack_writer = other
suite = unittest.TestSuite()
for cls in (TerminalAckRestartTests, FreshAckRestartTests):
    suite.addTests(unittest.defaultTestLoader.loadTestsFromTestCase(cls))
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
La CI du dépôt vérifie aussi la fenêtre native et l’export SVG.
