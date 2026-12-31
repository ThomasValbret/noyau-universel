# F09.2d — Reprendre un rang depuis la publication de l’hôte

[Déc* — LOGICAL_DELEGATION] Une tentative X close, un destinataire et un
répertoire privé sérialisé par l’hôte. Après une interruption d’écriture,
reprendre un rang explicitement adressé depuis le point de publication
courant. L’hôte de X sélectionne le document par `current` et garde la
responsabilité de ses écritures. [Contrat de publication X](X1_PUBLICATION_ACQUITTEMENT.md)

## Note de passage D → X, V, F06 et coordination

`examples.report_resume.resume_report(root, address, at=date)` rouvre
l’hôte de X avec la lignée de l’adresse. D résout cette adresse dans
l’émission restaurée. L’appel est destiné à un hôte déjà autorisé à
divulguer ce rapport. L’adresse désigne un rang entier dès 1. Elle
garde sa validité dans la même émission close. La lignée appartient à
l’hôte et ne doit jamais être réattribuée. [Contrat de référence D](F09_2C_REFERENCES_RAPPORTS.md)

| Rang et publication courante | Action | Résultat |
| --- | --- | --- |
| Tête en attente d’adoption | X publie l’adoption, puis l’acquittement | `applied` et date fournie par l’hôte |
| Tête adoptée, accusé perdu | X relivre puis publie l’acquittement | `duplicate` et première réception publiée |
| Rang déjà acquitté | Consultation seule | `already_acknowledged` |
| Rang derrière une tête encore en attente | Reprise refusée | `report_not_head` |

Les dates de fait et de réception sont des tics de la même horloge F01.
Le rang ordonne les faits de même date. La fenêtre F09.1 borne la
soumission. Le résultat de consultation donne la date de réception du
rang seulement si celui-ci reste le dernier fait adopté. Pour un rang
plus ancien, cette date est absente. La lecture n’avance ni l’horloge du
monde ni le curseur d’acquittement.

Chaque invocation travaille sur un seul rang. À la reprise, fournir une
date de réception à la même horloge et l’adresse initiale. Un nouvel
appel peut être utile si la réponse s’est perdue. Sans adoption publiée,
une réception calculée par le processus interrompu reste privée. Après
adoption publiée, le doublon retrouve sa date. Après acquittement publié,
le rang est uniquement consulté. Le point d’entrée conserve les
diagnostics des partenaires, dont `foreign_lineage`, `unknown_report`
et `wrong_cut`. Si `current` est illisible ou incohérent, arrêter et
examiner la publication. La commande renvoie le code de sortie 2 pour
les erreurs de contrat et de lecture.

**Exemple conceptuel.** Le registre d’inspection reçoit la fin des
travaux quand son écrivain s’arrête. Lors de la reprise à partir de la
dernière publication, le registre relit la fin et conserve la première
date déjà publiée. Les postes et le matériel restent sous l’autorité du
service d’inspection.

### Exemple autonome

```python
from pathlib import Path
from tempfile import TemporaryDirectory
from examples.intake_publication import ReportHost
from examples.intake_recovery import issue
from examples.intake_session import CLOCK
from examples.report_resume import resume_report
from noyau.report_references import ClosedReportIndex

with TemporaryDirectory() as folder:
    cut = issue()
    root = Path(folder) / "attempt"
    host = ReportHost.create(root, cut)
    host, reply = host.deliver(host.cut.stream.next_report, at=CLOCK.instant(8))
    host = host.acknowledge(reply)
    cut = host.cut
    index = ClosedReportIndex(cut.lineage, cut.stream.intention.submitted_at, cut.originals)
    address = index.reference(cut.stream.next_report)
    host.deliver(cut.stream.next_report, at=CLOCK.instant(9))
    result = resume_report(root, address, at=CLOCK.instant(10))
    assert result.reason == "duplicate"
    assert (result.report.at.ticks, result.received_at.ticks) == (6, 9)
    final = ReportHost.reopen(root, lineage=cut.lineage)
    assert final.cut.stream.next_report is None
```

Le même point d’entrée accepte un document JSON d’adresse sur l’entrée
standard et une date F01 explicite en argument.

```bash
python -S -m examples.report_resume "$directory" "$instant_json" < "$address_file"
```

La commande produit un objet JSON avec statut, rang, tic du fait, première
réception connue et raison. L’adresse reste privée à l’hôte.

## Versions et vérification

Le [reçu](../receipts/f09-2d-2026-12-31.json) épingle les têtes D et X et les
arbres testés. Le code consomme `noyau.report_reference` v1,
`noyau.intake_recovery` v1 via `ReportHost`, `noyau.report_stream` v1 et F01.
Il se trouve dans les exemples du dépôt. La publication repose sur
`os.replace` local avec un processus écrivain. Les tests qualifient les
interruptions de processus après une première publication valide.
La résistance à une panne machine, à la perte d’alimentation et la
reprise du monde relèvent d’autres contrats.

Depuis la racine du dépôt, sur la branche D.

```bash
set -eo pipefail
for py in python3.12 python3.13; do
  "$py" -S -m unittest tests.test_report_resume -v
  "$py" -S scripts/check_doc_examples.py docs/F09_2B_REPRISE_RAPPORTS.md docs/F09_2C_REFERENCES_RAPPORTS.md docs/F09_2D_REPRISE_PUBLICATION.md
  "$py" -m unittest discover -s tests -v
done
```

Le contrôle croisé suivant reprend le banc de deux coupures de X.
Son troisième processus passe par la commande D. Chaque scénario compare
les fichiers et la première réception à un témoin sans interruption.

```bash
set -eo pipefail
d=ed78b2b7775fa42676ee81e101c14a55ca01b7aa
x=29489c661b7cb44afb0e714bd9ed8770f1836b27
tree=$(git merge-tree --write-tree "$d" "$x")
test "$tree" = bd2cca12f7b10f372491a54bee22a6a0b06cf374
root=$(mktemp -d)
git archive "$tree" | tar -xf - -C "$root"
cd "$root"
for pair in 'python3.12 python3.13' 'python3.13 python3.12'; do
  set -- $pair
  "$1" -S - "$1" "$2" <<'PYCODE'
"""Run X's two-writer fixture with D as the final reader."""
import subprocess
import sys
import unittest

from examples.intake_publication import ReportHost
from examples.report_references import LINEAGE
from noyau.codec import dumps, loads
from tests.test_intake_publication import ROOT, at, index
from tests.test_intake_second_interruption import SecondInterruptionTests


class FinalReader(SecondInterruptionTests):
    writer, retry_writer = sys.argv[1:]
    reader = writer

    def child(self, python, module, *args, status):
        if module != "tests.test_intake_second_interruption" or args[4] != "publish":
            return super().child(python, module, *args, status=status)
        root, address, phase, tick = args[:4]
        host = ReportHost.reopen(root, lineage=LINEAGE)
        head = host.cut.stream.next_report
        self.assertEqual(index(host.cut).reference(head).to_wire(), loads(address))
        result = subprocess.run(
            [python, "-S", "-m", "examples.report_resume", str(root), dumps(at(host, tick).to_wire())],
            cwd=ROOT, input=address, capture_output=True, text=True, timeout=30,
        )
        self.assertEqual(result.returncode, status, result.stderr)
        answer = loads(result.stdout)
        self.assertEqual(answer["fact_at"], head.at.to_wire())
        self.assertEqual(answer["received_at"], at(host, 9 if phase == "ack" else tick).to_wire())
        return answer["reason"]


if not unittest.TextTestRunner(verbosity=2).run(
    unittest.defaultTestLoader.loadTestsFromTestCase(FinalReader)
).wasSuccessful():
    raise SystemExit(1)
PYCODE
done
```

[R] Prochain contrôle borné, rejouer le point d’entrée sur le premier
`main` qui contient les deux branches de revue. Les interruptions qui
touchent le support de stockage physique demandent une qualification propre.
