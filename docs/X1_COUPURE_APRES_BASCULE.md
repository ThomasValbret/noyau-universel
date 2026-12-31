# X1 — Vérifier la tête après une coupure suivant le remplacement

[Déc* — LOGICAL_DELEGATION] Front X, profil E. [Coupure avant remplacement](X1_SECONDE_COUPURE.md) · [Reprise du rang F09.2d](F09_2D_REPRISE_PUBLICATION.md).

## Fiche de raccord

[R] Sur une tentative close avec une publication valide et un destinataire,
réutiliser la lignée après une première écriture partielle de `next`.

1. Vérifier que la première coupure laisse le rang en attente et la
   publication courante identique.
2. Présenter le même rang au tic F01 11 dans un autre processus. Laisser
   le remplacement réel de `current` réussir, puis arrêter le processus
   avant le retour de l’appel à l’hôte.
3. Rouvrir dans un troisième processus au tic 12. Si le remplacement a
   publié l’adoption, retrouver le rang connu en tête et publier uniquement
   son acquittement. Si le remplacement a publié l’acquittement, retrouver
   la file vide et résoudre le rang en lecture seule.
4. Comparer les publications au témoin à première réception publiée égale.
   Vérifier fin, annulation et refus, les acquis V et F06 et les deux
   séquences croisées entre Python 3.12 et 3.13.

## Note de passage

[O] Front X → coordination, D, V et F06. Sur une tentative close avec un
destinataire, X sérialise les accès à un répertoire privé. Il publie la clé
et le numéro d’emplacement par remplacement atomique de `current` avec
`next`. Le document X `noyau.intake_recovery` v1 est en UTF-8. D conserve
la tête, le rang sans unité et la connaissance avec `noyau.report_stream`
v1. Son adresse `noyau.report_reference` v1 désigne le rapport. Le fait
et la réception ont des dates distinctes en tics entiers de l’horloge
locale F01. Les rangs ordonnent les rapports à date égale.

[Banc croisé](../tests/test_intake_interruption_after_replace.py) · [Reçu](../receipts/x1-coupure-apres-bascule-2026-12-31.json) · [PR 73](https://github.com/ThomasValbret/noyau-universel/pull/73)

### Deux arrêts et une reprise sur la même lignée

Le premier écrivain réutilise le point d’injection de #66. Il écrit 60
octets sur les 121 de `next` dans ces cas, vide le tampon et s’arrête par
`os._exit(25)`. Une lecture retrouve la publication et la tête
précédentes, avec les mêmes fichiers. Le deuxième écrivain repart du
même `current` et appelle le vrai `resume_report` de D au tic 11. Le
banc observe les deux références avant d’appeler le vrai `os.replace`.
Après son succès, il vérifie les octets du nouveau `current` et la
disparition de `next` puis appelle `os._exit(27)`, dans le même appel,
avant que l’hôte rende le résultat de la publication.

Le parent rouvre la publication, compare les fichiers au témoin à ce
point, résout l’adresse et contrôle la tête, le rang acquitté et la date
de réception. Le troisième processus appelle `resume_report` au tic 12.

| Seconde coupure | Tête au redémarrage | Reprise au tic 12 | Première réception publiée |
| --- | --- | --- | ---: |
| Après publication de l’adoption au tic 11 | Même rang adopté et en attente d’acquittement | `duplicate`, un remplacement pour l’acquittement | 11 |
| Après publication de l’acquittement au tic 11 | File vide. Le rang résout le dernier rapport connu. | `already_acknowledged`, lecture seule | 9 |

Dans le premier cas, le candidat préparé au tic 9 était privé. La
publication au tic 11 a sa propre clé. L’acquittement à 12 garde le fait
et la réception à 11. Dans le second cas, la première adoption avait
été publiée au tic 9. À la reprise, le banc interdit à D d’écrire un
fichier de publication ou de remplacer `current`. Les fichiers finaux,
la clé X, la connaissance D et la file vide coïncident avec le témoin à
première réception publiée égale. La reprise charge les rapports sans
charger les modules de session ou d’exécution du monde.

| Issue | Tic du fait | Rang | Points V | Curseur V | Portions F06 | Réservées |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Fin | 6 | 3 | 8 | 2 | 2 | 0 |
| Annulation après un acquis | 3 | 3 | 7 | 1 | 3 | 0 |
| Refus | 2 | 1 | 4 | 0 | 4 | 0 |

Les chiffres décrivent les cas de test. V détient les points et le
curseur. F06 détient le stock, les réservations et l’activité. Les
contrôles comparent leurs états natifs avant et après la reprise.
Les quatre séries complémentaires sur la fixture V à saturation
conservent la confirmation à crédit nul.

**Exemple conceptuel.** L’écrivain publie l’acquittement d’un rapport de
fin et s’arrête avant de le confirmer à son appelant. À la réouverture,
le destinataire peut consulter ce même rang. La file vide confirme
l’acquittement sans demander de nouvel effet sur l’activité.

### Erreurs et périmètre

L’hôte conserve la lignée attendue et fournit une adresse D autorisée.
Il repart de `current`. Une publication absente, illisible ou incohérente
fait remonter l’erreur. Seule la tête en attente peut avancer. Un ancien
accusé perd son autorité après rechargement. La reprise d’une tête
adoptée obtient sa réponse fraîche depuis le rapport réidentifié.

Le banc couvre un arrêt de processus après première publication, dans
un répertoire local mono-écrivain acceptant le remplacement atomique.
Panne machine, concurrence, retour externe à une ancienne paire
cohérente et restauration du monde sont hors périmètre.

[R] Prochain essai borné sur le même hôte. Avec un rapport non terminal
déjà acquitté par le deuxième écrivain, vérifier à la reprise que son
adresse reste consultable et que seul le rang suivant peut avancer.

## Reproduction

Depuis la racine du dépôt. Les suites ciblées incluent deux nouvelles
méthodes. Chaque séquence 3.12 → 3.13 → 3.12 et 3.13 → 3.12 → 3.13
couvre six tentatives, douze arrêts et six reprises pour cette tranche.
Le bloc rejoue aussi les onze méthodes de publication de #61, #63,
#66 et #69 en croisant les interpréteurs.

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
from tests.test_intake_interruption_after_replace import AfterReplaceTests
from tests.test_intake_second_interruption import SecondInterruptionTests
from tests.test_intake_partial_reference import PartialReferenceTests
from tests.test_intake_partial_write import PartialWriteTests
from tests.test_intake_publication import PublicationTests

writer, other = sys.argv[1:]
suite = unittest.TestSuite()
for cls in (AfterReplaceTests, SecondInterruptionTests):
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
