# X1 — Reprendre l’adoption publiée du rang 3

[Déc* — LOGICAL_DELEGATION] Front X, profil local E. [Première réception](https://github.com/ThomasValbret/noyau-universel/pull/84) · [Lecteur D](F09_2D_REPRISE_PUBLICATION.md).

## Fiche de raccord

[R] Sur une tentative close avec trois rapports et un destinataire,
partir de l’admission et du démarrage acquittés. Conserver l’adresse
d’origine du rang terminal.

1. Présenter le rang 3 au tic F01 14 et arrêter le processus juste après
   le remplacement réussi de `current` qui publie l’adoption.
2. Relire le document désigné par `current`. Le rang 2 reste le dernier
   rang acquitté. Le rang 3 est à la fois le seul en attente, en tête,
   et le dernier fait connu. Sa première réception est au tic 14.
3. Représenter la même adresse au tic 16. Attendre `duplicate`,
   le fait d’origine, la réception à 14 et un seul remplacement de
   `current` vers l’acquittement. Comparer les fichiers et l’état au
   témoin à première réception égale. La file est alors vide.
4. Consulter au tic 17. Attendre `already_acknowledged`, la réception
   à 14 et aucune écriture. Vérifier les acquis V et F06 pour une fin,
   une annulation après un acquis et une fin saturée à crédit nul.

## Note de passage

[O] Front X → coordination, D, V et F06. Le banc qualifie la reprise
sur les partenaires réels épinglés dans le [reçu](../receipts/x1-reprise-adoption-rang-3-2026-12-31.json).
Le [test](../tests/test_intake_terminal_awaiting_ack.py) réutilise le [point d’entrée D](F09_2D_REPRISE_PUBLICATION.md) et
[l’hôte de publication X](X1_PUBLICATION_ACQUITTEMENT.md).

Le document UTF-8 `noyau.intake_recovery` v1 contient l’émission close
et le `noyau.report_stream` v1. L’adresse `noyau.report_reference` v1
désigne le rapport d’origine dans cette émission. Elle reste valable
pour cette lignée tant que l’hôte autorise la lecture. Les rangs sont
des entiers sans unité. Le fait et sa réception utilisent la même
horloge locale F01. Les rangs ordonnent les faits de même date.

X est seul écrivain de `current` et de ses emplacements dans un répertoire
privé sérialisé. Il désigne le document publié en remplaçant `current`
avec `next` après validation. D tient la connaissance et le curseur
d’acquittement. V détient les points fonctionnels et le curseur d’apport.
F06 détient le stock en portions, les réservations et l’activité. Les
dates de demande du destinataire font partie du banc de réception.

### Coupure et reprise du rang terminal

| Moment | Résultat pour le rang 3 | Réception | Publications de `current` |
| --- | --- | ---: | ---: |
| Écrivain coupé au tic 14 | Adoption publiée, rang 3 à acquitter | 14 | 1 |
| Reprise au tic 16 | `duplicate`, rang 3 acquitté, file vide | 14 | 1 |
| Consultation au tic 17 | `already_acknowledged`, fait et réception conservés | 14 | 0 |

Le banc réutilise l’injection de [la PR 73](https://github.com/ThomasValbret/noyau-universel/pull/73).
L’écrivain exécute `os.replace`, vérifie les octets de `current` et
la disparition de `next`, puis sort avec `os._exit(27)` avant le retour
de l’appel. Le parent rouvre la publication et résout la référence du
rapport, qui reste la seule tête. Il refuse avec `wrong_ack` une réponse
de même valeur issue du témoin indépendant, dont l’intention est un
autre objet. Ce refus conserve les fichiers à l’identique.

À la reprise, le compteur du banc n’autorise que le remplacement
de la référence d’adoption par celle d’acquittement. Il vérifie
l’emplacement désigné et compare tous les fichiers au témoin à première
réception égale. La consultation suivante interdit les ouvertures en
écriture dans le répertoire et les remplacements.

| Issue de l’émetteur | Tics des faits 1, 2, 3 | Points V | Curseur V | Portions F06 | Réservées |
| --- | --- | ---: | ---: | ---: | ---: |
| Fin | 2, 2, 6 | 8 | 2 | 2 | 0 |
| Annulation après un acquis | 2, 2, 3 | 7 | 1 | 3 | 0 |
| Fin à crédit nul | 0, 0, 4 | 12 | 2 | 2 | 0 |

Ces valeurs paramètrent le banc abstrait. Au dernier jalon à saturation,
V crédite zéro point et confirme un excédent de huit points. Les états
natifs, les balances et la confirmation de fin restent égaux pendant la
reprise. Les processus de reprise ouvrent uniquement la publication du
destinataire.

**Exemple conceptuel.** Un registre reçoit le rapport de clôture d’une
activité. Il publie la réception, puis son écrivain s’arrête. Lors
de la reprise, une demande pour le même rapport retrouve la date déjà
publiée et acquitte ce rapport. Le registre peut alors relire la clôture
à son adresse initiale.

### Erreurs et périmètre

Utiliser la lignée attendue et l’adresse initiale avec une date sur la
même horloge. Une référence inconnue ou étrangère et une publication
illisible ou incohérente font remonter le diagnostic des propriétaires.
Une réponse détachée ne permet pas l’acquittement. La limite est un hôte
local privé, un écrivain à la fois, un destinataire et une tentative close
après première publication valide. Panne matérielle, écritures
concurrentes et restauration du monde restent hors périmètre.

[R] Prochain essai borné. Couper juste après le remplacement qui publie
l’acquittement du rang 3, puis vérifier sa consultation sans écriture
avec le fait et la première réception conservés et la file vide.

## Reproduction

Depuis la racine du dépôt. Le nouveau test exerce trois tentatives et
trois arrêts de processus par sens de croisement. Dans chaque sens,
l’adopteur et le lecteur utilisent la première version, le processus
qui publie l’acquittement la seconde. Le bloc rejoue aussi les méthodes
de reprise déjà intégrées.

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
from tests.test_intake_terminal_awaiting_ack import TerminalAwaitingAckTests
from tests.test_intake_restart_after_fresh_ack import FreshAckRestartTests
from tests.test_intake_second_rank_awaiting_ack import SecondRankAwaitingAckTests
from tests.test_intake_successor_after_ack import SuccessorAfterAckTests
from tests.test_intake_interruption_after_replace import AfterReplaceTests
from tests.test_intake_second_interruption import SecondInterruptionTests
from tests.test_intake_partial_reference import PartialReferenceTests
from tests.test_intake_partial_write import PartialWriteTests
from tests.test_intake_publication import PublicationTests

writer, other = sys.argv[1:]
TerminalAwaitingAckTests.adopter = TerminalAwaitingAckTests.reader = writer
TerminalAwaitingAckTests.resumer = other
FreshAckRestartTests.writer = FreshAckRestartTests.reader = writer
FreshAckRestartTests.ack_writer = other
suite = unittest.TestSuite()
for cls in (TerminalAwaitingAckTests, FreshAckRestartTests):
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
