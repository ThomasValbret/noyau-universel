# X1 — Refuser un rang 2 d’une autre émission depuis la file vide

[Déc* — LOGICAL_DELEGATION] Front X, profil local E. [Tranche après refus hors lignée](https://github.com/ThomasValbret/noyau-universel/pull/95) · [Lecteur D](F09_2D_REPRISE_PUBLICATION.md).

## Fiche de raccord

[R] Sur une tentative close avec trois rapports et un destinataire,
rouvrir la file vide après l’arrêt qui suit la publication de
l’acquittement frais du rang 3.

1. Publier l’adoption au tic F01 14. Représenter l’adresse locale du
   rang 3 dans un nouveau processus au tic 16 et arrêter l’écrivain
   après le remplacement réussi de `current` qui publie l’acquittement.
2. Produire les rapports d’une seconde tentative avec les mêmes
   données jusqu’au démarrage et une autre issue terminale. Construire
   avec l’index D une référence du rang 2 de cette émission dans la
   même lignée de test. Vérifier qu’elle est résoluble dans cet index
   et que seule l’empreinte diffère de la référence locale.
3. Présenter cette adresse au répertoire rouvert au tic 17. Attendre
   le code de sortie 2, le diagnostic `unknown_report` et une sortie
   standard vide. Interdire les ouvertures en écriture et les remplacements.
4. Dans un autre processus, consulter l’adresse locale du rang 3 au
   tic 18. Attendre `already_acknowledged`, le fait à sa date d’origine
   et la première réception à 14. Après chaque demande, vérifier les
   fichiers, la clé, la connaissance et la file vide. Comparer les
   acquis V/F06 au témoin pour la fin, l’annulation après un acquis et
   la fin à crédit nul.

## Note de passage

[O] Front X → coordination, D, V et F06. Le [banc](../tests/test_intake_unknown_issuance_after_terminal_ack.py)
réutilise le [point d’entrée D](F09_2D_REPRISE_PUBLICATION.md) et
[l’hôte X](X1_PUBLICATION_ACQUITTEMENT.md). Le
[reçu](../receipts/x1-refus-rang-2-autre-emission-2027-01-01.json)
épingle les partenaires réels.

L’adresse `noyau.report_reference` v1 associe une lignée, une empreinte
d’émission et un rang entier sans unité. Le rang désigne un rapport
d’origine dans l’émission close autorisée. Les deux émissions du banc
ont les mêmes faits d’admission et de démarrage. Leur issue terminale
diffère. L’adresse de rang 2 de la seconde émission est construite dans
un index indépendant de même lignée. Cet index sert uniquement à
préparer la demande et sa coupe reste hors du répertoire publié.
Le fait et sa réception utilisent les tics de la même horloge locale
F01. Les rangs ordonnent les faits de même date.

X publie le document UTF-8 `noyau.intake_recovery` v1 en remplaçant
`current` avec `next` après validation, dans un répertoire privé
sérialisé. D tient la connaissance et le curseur d’acquittement dans
`noyau.report_stream` v1. V garde les points fonctionnels et le curseur
d’apport. F06 garde les portions, les réservations et l’activité.

### Refus et consultation après réouverture

| Action | Résultat observé | Publications de `current` |
| --- | --- | ---: |
| Écrivain coupé après acquittement frais à 16 | Rang 3 acquitté à la réouverture, file vide, première réception à 14 | 1 |
| Demande du rang 2 de l’autre émission à 17 | `unknown_report` sur la sortie d’erreur, code 2, sortie standard vide | 0 |
| Consultation du rang 3 local à 18 | `already_acknowledged`, fait terminal au tic d’origine, première réception à 14 | 0 |

L’injection de [la PR 73](https://github.com/ThomasValbret/noyau-universel/pull/73)
exécute le vrai `os.replace`, vérifie la référence publiée et la
disparition de `next`, puis arrête l’écrivain avec `os._exit(27)` avant
son retour. Ce banc part de l’adoption déjà publiée et vérifie sa
transition vers l’acquittement. La [PR 91](https://github.com/ThomasValbret/noyau-universel/pull/91)
éprouve les deux coupures successives.

Chaque demande appelle la commande D dans un processus neuf. Le
contrôle de [la PR 76](https://github.com/ThomasValbret/noyau-universel/pull/76)
interdit les ouvertures en écriture dans le répertoire et les
remplacements. La lignée correspond à la publication courante. L’index
de cette émission refuse l’empreinte de l’autre émission. Après chaque
demande, le parent compare les fichiers au témoin, rouvre par `current`
et vérifie l’emplacement, la clé, le curseur à 3, la file vide et
l’identité du rang 3 comme dernier fait connu.

| Issue de l’émetteur | Tics des faits 1, 2, 3 | Points V | Curseur V | Portions F06 | Réservées |
| --- | --- | ---: | ---: | ---: | ---: |
| Fin | 2, 2, 6 | 8 | 2 | 2 | 0 |
| Annulation après un acquis | 2, 2, 3 | 7 | 1 | 3 | 0 |
| Fin à crédit nul | 0, 0, 4 | 12 | 2 | 2 | 0 |

Ces valeurs paramètrent le banc abstrait. Au dernier jalon à saturation,
V crédite zéro point et confirme un excédent de huit points. Les états
natifs, les balances et la confirmation de fin restent ceux acquis avant
la livraison des rapports.

**Exemple conceptuel.** Deux dossiers de suivi ont le même démarrage et
des issues différentes. Le registre restauré refuse l’adresse issue de
l’autre émission. L’adresse de clôture locale reste consultable avec sa
première réception.

### Erreurs et périmètre

Rouvrir avec la lignée attendue et fournir l’adresse d’origine et une
date de la même horloge. Une empreinte ou un rang non reconnu dans la
lignée donne `unknown_report`. Une demande hors lignée donne
`foreign_lineage`. Si `current` est invalide, arrêter la reprise. La
preuve porte sur un arrêt de processus après première publication
valide, un hôte privé, un seul écrivain à la fois, un destinataire et une
tentative close. Panne matérielle, concurrence et restauration du monde
sont hors périmètre.

[R] Prochain essai borné. Sur la même file terminale, présenter avec
l’empreinte et la lignée locales une adresse bien formée vers un rang
absent de l’émission. Vérifier `unknown_report` sans écriture, puis
relire le rang 3.

## Reproduction

Depuis la racine du dépôt. Le nouveau test exerce dans chaque sens
trois tentatives publiées, trois arrêts, trois refus et trois
consultations réussies. La première version prépare la publication et
effectue les demandes. La seconde publie l’acquittement frais avant son
arrêt. Le bloc rejoue aussi les méthodes de reprise intégrées avant
cette tranche. La coordination a intégré #84 pendant l’ouverture de la
PR 98, puis #89 a ajouté son reçu à `main`. Le reçu de cette tranche
distingue le commit de départ, la base des suites locales et la
composition avec les têtes partenaires.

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
from tests.test_intake_unknown_issuance_after_terminal_ack import UnknownIssuanceAfterTerminalAckTests
from tests.test_intake_restart_after_fresh_ack import FreshAckRestartTests
from tests.test_intake_second_rank_awaiting_ack import SecondRankAwaitingAckTests
from tests.test_intake_successor_after_ack import SuccessorAfterAckTests
from tests.test_intake_interruption_after_replace import AfterReplaceTests
from tests.test_intake_second_interruption import SecondInterruptionTests
from tests.test_intake_partial_reference import PartialReferenceTests
from tests.test_intake_partial_write import PartialWriteTests
from tests.test_intake_publication import PublicationTests

writer, other = sys.argv[1:]
UnknownIssuanceAfterTerminalAckTests.reader = writer
UnknownIssuanceAfterTerminalAckTests.ack_writer = other
FreshAckRestartTests.writer = FreshAckRestartTests.reader = writer
FreshAckRestartTests.ack_writer = other
suite = unittest.TestSuite()
for cls in (UnknownIssuanceAfterTerminalAckTests, FreshAckRestartTests):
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
