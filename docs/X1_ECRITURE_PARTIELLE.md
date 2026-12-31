# X1 — Réutiliser l’emplacement inactif après une écriture interrompue

[Déc* — LOGICAL_DELEGATION] Front X, profil E. [Hôte de publication](X1_PUBLICATION_ACQUITTEMENT.md)
· [Clôture de la PR 61](https://github.com/ThomasValbret/noyau-universel/pull/61#issuecomment-8256983513)
· [Passage de coordination](https://github.com/ThomasValbret/noyau-universel/pull/62#issuecomment-8257106967).

## Fiche de raccord et cas d’acceptation

[R] Sur le même hôte local sérialisé, une tentative close, un destinataire
et une première publication valide. Garder les contrats de X, D, V et F06.

1. Arrêter réellement le processus après écriture d’un préfixe strict
   du document candidat, fichier encore ouvert. Constater les octets
   laissés dans l’emplacement inactif et la conservation de la référence
   courante et de son document. Aucune réparation par la lecture.
2. Interrompre plusieurs tentatives successives sur le même emplacement.
   Après reprise, le réécrire en entier puis le retrouver comme emplacement
   courant. Vérifier la réutilisation des deux emplacements.
3. Distinguer une adoption restée privée d’un acquittement interrompu
   après adoption publiée. D garde la tête, l’adresse et la première
   réception publiée. Un ancien accusé reste irrecevable.
4. Comparer fin, annulation et refus aux témoins sans arrêt, à même date
   de première réception publiée. Contrôler la connaissance, les octets,
   la clé X, les points et le curseur V, les stocks et réservations F06.
   Aucune reprise du monde, aucune garantie de panne machine.

## Note de passage de X à D, V, F06 et coordination

[O] Raccord éprouvé sur le [banc X](../tests/test_intake_partial_write.py)
avec les partenaires réels du [reçu](../receipts/x1-ecriture-partielle-2026-12-31.json).
[PR 63 et CI](https://github.com/ThomasValbret/noyau-universel/pull/63).
L’[hôte de la PR 61](../examples/intake_publication.py) reste inchangé.

**Exemple conceptuel.** Un destinataire connaît déjà la fin d’une activité.
Le processus qui enregistre son acquittement s’arrête en pleine écriture.
Au redémarrage, l’hôte retrouve la fin en attente, représente le même
rapport et utilise la réponse fraîche pour acquitter. L’activité reste close.

### Autorités et reprise

- Une tentative close, sans transit ouvert. Le répertoire est privé et
  toutes les opérations sont sérialisées. L’hôte conserve la lignée à part.
  Seul le remplacement atomique de `current` par `next` publie. Le numéro
  d’emplacement et la clé X désignent un document UTF-8
  `noyau.intake_recovery` v1. Aucune sélection par date ou taille de fichier.
- Après un arrêt, rouvrir depuis `current` avec la lignée attendue.
  D garde la tête, le rang sans unité et la connaissance du destinataire
  dans `noyau.report_stream` v1. Résoudre l’adresse `noyau.report_reference`
  v1 ne livre rien. Seule la tête en attente peut être représentée.
  L’ancien accusé est refusé avec `wrong_ack`. Publier séparément
  l’acquittement avec la réponse du nouvel hôte.
- Une référence courante absente, incohérente ou illisible impose l’arrêt.
  Les erreurs de lecture et de contrat remontent. Ne pas promouvoir le
  fichier inactif. La lecture ne répare rien. La prochaine publication
  réécrit entièrement ce fichier, le ferme et le vérifie avant la bascule.
- Les tics entiers appartiennent à l’horloge F01 du cas, sans fréquence
  imposée. À date égale, le rang ordonne les rapports. La réception par D
  ne redéfinit ni le tic du fait ni les acquis de V et F06.

### Coupure et témoin

[O] Seule l’écriture du fichier inactif est instrumentée dans le processus
à arrêter. Sur un candidat de N octets, trois processus successifs écrivent
respectivement N − 1, ⌊N/2⌋ et 1 octet sur le même chemin. Chacun appelle
`flush()` puis `os._exit(24)` avant fermeture, relecture et préparation de
`next`. Le préfixe exact raccourcit sans conserver de suffixe. Les octets de
`current` et du document actif restent identiques après chaque arrêt et
après consultation. Cette injection ne coupe pas un appel système en vol.

Un autre processus sans instrumentation résout l’adresse conservée,
représente la tête à 10 et vérifie la publication avant d’acquitter.
Pour les activités admises, le démarrage a déjà été reçu et acquitté à 8.
Le refus n’a pas de démarrage.

| Écriture interrompue | Emplacement réutilisé | Retour à 10 | Première réception terminale publiée |
| --- | --- | --- | --- |
| Adoption tentée à 9 | `1.json` pour l’adoption | `applied` | 10 |
| Acquittement après adoption publiée à 9 | `0.json` pour l’acquittement | `duplicate` | 9 |

Dans les deux cas, la file finale est vide. Le rang résolu désigne le
dernier rapport connu. Le document réécrit, la référence finale, la clé X
et la connaissance correspondent au témoin sans arrêt à la **même date
de première réception publiée**.

| Cas | Tic du fait | Points V | Curseur V | Unités en stock F06 | Unités réservées |
| --- | ---: | ---: | ---: | ---: | ---: |
| Fin | 6 | 8 | 2 | 2 | 0 |
| Annulation après un acquis | 3 | 7 | 1 | 3 | 0 |
| Refus | 2 | 4 | 0 | 4 | 0 |

Ces valeurs sont celles du banc. La session native est conservée à part
pour comparaison. Le processus de reprise ne charge ni la session ni les
modules de V et F06. Aucune reprise d’activité ni persistance du monde.

Le test suppose une première publication valide et un remplacement
atomique local. Aucune garantie de durabilité physique, de concurrence ou
de détection du retour externe à une ancienne paire cohérente.
[R] Essai suivant proposé sur le même hôte, couper l’écriture partielle
de la référence préparée `next`, puis la réutiliser avant remplacement.

## Reproduction

Depuis la racine du dépôt. Les deux méthodes supplémentaires portent la
sélection à 126 par version. Chaque sens croisé ajoute six cas de reprise
et dix-huit arrêts de processus, sans les compter comme méthodes distinctes.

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
from tests.test_intake_partial_write import PartialWriteTests
PartialWriteTests.writer, PartialWriteTests.reader = sys.argv[1:]
suite = unittest.defaultTestLoader.loadTestsFromTestCase(PartialWriteTests)
if not unittest.TextTestRunner(verbosity=2).run(suite).wasSuccessful():
    raise SystemExit(1)
PY
done
```

Suite complète par version avec `python -m unittest discover -s tests -v`.
