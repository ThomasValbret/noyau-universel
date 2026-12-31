# X1 — Reprendre après deux coupures avant publication

[Déc* — LOGICAL_DELEGATION] Front X, profil E. [Hôte local](X1_PUBLICATION_ACQUITTEMENT.md) · [Écriture partielle de next](X1_REFERENCE_PARTIELLE.md) · [Critère de coordination](https://github.com/ThomasValbret/noyau-universel/pull/66#issuecomment-8261353112).

## Fiche de raccord

[R] Sur une tentative close avec un destinataire et une publication
courante valide, provoquer deux arrêts successifs sur la même lignée.

1. Interrompre la première écriture de `next` après un préfixe strict.
2. Présenter la même tête dans un autre processus à une date ultérieure.
   Vérifier que l’hôte a réécrit et relu `next` en entier. Arrêter ce
   processus à l’entrée du remplacement, juste avant l’appel système.
3. Après chaque arrêt, contrôler les octets de `current` et du document
   désigné, le candidat privé, le rang et la connaissance D. La lecture
   laisse tous les fichiers en place. Refuser les accusés détachés.
4. Redémarrer à une troisième date. Comparer fin, annulation et refus aux
   témoins sans arrêt à première réception publiée égale. Vérifier la
   référence intermédiaire d’adoption, la file finale et les acquis V et F06.

## Note de passage

[O] Front X → coordination, D, V et F06. Le banc tourne avec l’hôte
de #61, la première coupure de #66 et les partenaires épinglés dans le reçu.

[Banc croisé](../tests/test_intake_second_interruption.py) · [Reçu](../receipts/x1-seconde-coupure-2026-12-31.json) · [PR 69](https://github.com/ThomasValbret/noyau-universel/pull/69)

Une tentative close, un destinataire et un répertoire privé de confiance.
X sérialise les lectures et écritures. Il détient la référence courante et
la lignée attendue. Le numéro d’emplacement et la clé X désignent un document
UTF-8 `noyau.intake_recovery` v1. Le remplacement atomique de `current` par
`next` est la frontière de publication. Jusqu’à cette bascule, `current`
désigne le seul état qu’une réouverture peut charger.

D possède le rang sans unité, la tête à livrer et la connaissance du
destinataire avec `noyau.report_stream` v1. Son adresse
`noyau.report_reference` v1 résout le rang en lecture seule. La date du fait
et la date de réception utilisent les tics entiers de la même horloge locale
F01. Le rang ordonne les rapports à date égale. V possède les points et le
curseur. F06 possède l’activité, le stock et les réservations.

### Les deux arrêts sur la même lignée

| Phase | Premier arrêt, préfixe de `next` | Second arrêt, `next` complet au tic 11 | Présentation au tic 12 |
| --- | --- | --- | --- |
| Adoption | Adoption privée au tic 9 | Adoption privée au tic 11 | `applied`, publie la réception à 12, puis l’acquittement |
| Acquittement | Adoption publiée à 9, doublon présenté à 10 | Doublon, réception publiée toujours à 9 | `duplicate`, conserve la réception à 9 et publie l’acquittement |

Le premier processus réutilise le point d’injection de #66. Il écrit un
préfixe de 60 octets sur les 121 de la référence du banc, vide le tampon
et s’arrête par `os._exit(25)`. Le second processus ouvre la même
publication et présente la même tête au tic 11. Le banc observe le retour
de la lecture intégrale de `next` par l’hôte. À l’entrée du remplacement,
il compare les octets lus à la référence attendue et arrête le processus
par `os._exit(26)` avant l’appel système réel.

Après chaque arrêt, le parent vérifie le document inactif complet et sa
clé, les octets de `current` et du document actif ainsi que le contenu de
`next`. Il rouvre l’hôte et résout le rang. Les fichiers restent identiques
après ces lectures. Si l’adoption est publiée, le même rang reste connu et
en attente d’acquittement. L’ancienne réponse est rejetée avec `wrong_ack`.

Le dernier processus repart de `current` et présente au tic 12. Il observe
le `next` intégral avant chaque remplacement réel et le nouveau `current`
après. En phase adoption, les clés préparées à 9, à 11 et à 12 sont
distinctes. Seule la référence de 12 est publiée avant l’acquittement.
En phase acquittement, la même référence peut être préparée à chaque
reprise. Le doublon donne une réponse locale fraîche et garde l’adoption de
9. Les deux fichiers d’instantané, la référence finale, la connaissance et
la file vide coïncident avec ceux du témoin à première réception publiée
égale. L’adresse D retrouve le dernier rapport connu.

| Cas | Tic du fait | Rang | Points V | Curseur V | Portions F06 | Réservées |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Fin | 6 | 3 | 8 | 2 | 2 | 0 |
| Annulation après un acquis | 3 | 3 | 7 | 1 | 3 | 0 |
| Refus | 2 | 1 | 4 | 0 | 4 | 0 |

Ces tics et bilans appartiennent aux cas de test. L’état natif reste
disponible chez le parent pour comparaison. Le dernier processus reprend
uniquement la livraison de rapports, sans charger la session ni les modules
qui exécutent les activités ou modifient la réserve.

**Exemple conceptuel.** La réception d’un rapport de fin a déjà été
publiée. L’écrivain s’arrête d’abord pendant la préparation de la référence
d’acquittement. Un deuxième écrivain prépare la référence entière puis
s’arrête avant la bascule. Au redémarrage suivant, le destinataire retrouve
son rapport à acquitter et reçoit une réponse fraîche pour le même rang.

### Erreurs et périmètre

Rouvrir avec la lignée attendue et représenter explicitement la tête en
attente. Une référence courante absente, incohérente ou illisible arrête
la reprise. Les erreurs remontent. Les candidats et réponses en mémoire
après un arrêt sont privés de toute autorité de publication.

Le banc couvre l’arrêt de processus après une première publication valide
sur un système de fichiers local acceptant le remplacement atomique. Le
profil suppose un seul hôte qui sérialise ses opérations. Une panne machine,
la concurrence, la restauration du monde et le retour externe à une
ancienne paire cohérente restent hors périmètre.

[R] Prochain essai borné sur le même hôte. Après le premier préfixe,
interrompre le second écrivain juste après le remplacement réel, avant
qu’il rende la main. Vérifier à la date suivante la tête déjà adoptée ou
la file déjà vide selon la phase.

## Reproduction

Depuis la racine du dépôt. Les suites ciblées incluent deux nouvelles
méthodes. Chaque séquence 3.12 → 3.13 → 3.12 et 3.13 → 3.12 → 3.13
couvre six tentatives, douze arrêts et six reprises finales pour cette
tranche. Le bloc rejoue aussi les neuf méthodes de publication de #61,
#63 et #66 dans les deux sens.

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
from tests.test_intake_second_interruption import SecondInterruptionTests
from tests.test_intake_partial_reference import PartialReferenceTests
from tests.test_intake_partial_write import PartialWriteTests
from tests.test_intake_publication import PublicationTests

writer, other = sys.argv[1:]
SecondInterruptionTests.writer = SecondInterruptionTests.reader = writer
SecondInterruptionTests.retry_writer = other
suite = unittest.TestSuite()
for cls in (PartialReferenceTests, PartialWriteTests, PublicationTests):
    cls.writer, cls.reader = writer, other
    suite.addTests(unittest.defaultTestLoader.loadTestsFromTestCase(cls))
suite.addTests(unittest.defaultTestLoader.loadTestsFromTestCase(SecondInterruptionTests))
result = unittest.TextTestRunner(verbosity=2).run(suite)
if not result.wasSuccessful() or result.skipped:
    raise SystemExit(1)
PY
done
```

Suite complète par version avec `python -m unittest discover -s tests -v`.
