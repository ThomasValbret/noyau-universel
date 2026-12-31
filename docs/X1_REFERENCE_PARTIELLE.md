# X1 — Réutiliser la référence préparée après une écriture partielle

[Déc* — LOGICAL_DELEGATION] Front X, profil E.
[Hôte local](X1_PUBLICATION_ACQUITTEMENT.md) · [Coupure du document](X1_ECRITURE_PARTIELLE.md)
· [Critères de coordination](https://github.com/ThomasValbret/noyau-universel/pull/63#issuecomment-8260116858).

## Fiche de raccord et cas d’acceptation

[R] Sur une tentative close avec une publication valide et un destinataire,
interrompre plusieurs fois l’écriture de `next` sur le même chemin.

1. Constater le document inactif complet et vérifié, un préfixe strict
   non vide de la référence préparée, et la publication précédente intacte.
   La réouverture et la résolution du rang ne changent aucun fichier.
2. Distinguer une adoption restée privée et un acquittement interrompu
   après adoption publiée. Conserver la tête et l’adresse du rang de D.
   Rejeter une réponse détachée après rechargement.
3. Dans un autre processus, observer `next` intégralement réécrit avant
   chaque remplacement réel de `current`. Contrôler la référence
   intermédiaire d’adoption, puis la publication de l’acquittement.
4. Comparer fin, annulation et refus aux témoins sans arrêt à première
   réception publiée égale. Préserver les acquis V et F06. Éprouver les
   deux sens entre Python 3.12 et 3.13 sans charger le monde à la reprise.

## Note de passage de X à D, V, F06 et coordination

[O] Raccord éprouvé sur le [banc X](../tests/test_intake_partial_reference.py).
[Reçu et versions combinées](../receipts/x1-reference-partielle-2026-12-31.json) · [PR 66 et CI](https://github.com/ThomasValbret/noyau-universel/pull/66).
L’hôte de #61 et les contrats partenaires restent inchangés.

**Exemple conceptuel.** Un destinataire a reçu une fin d’activité.
L’hôte a écrit le document qui acquitte cette fin, puis s’arrête en
préparant la référence qui devait le publier. À la réouverture, la fin
est toujours en attente d’acquittement. Présenter à nouveau le même rang
permet d’obtenir une réponse locale et de publier l’acquittement sans
consommer une nouvelle portion.

### Ce qui fait foi

Une tentative close, un destinataire et une première publication valide.
L’hôte sérialise lectures et écritures dans un répertoire privé de
confiance et garde la lignée attendue à part. Il écrit le document X
`noyau.intake_recovery` v1 en UTF-8 dans l’emplacement inactif, le relit
et vérifie sa clé. Il prépare dans `next` le numéro d’emplacement et la
clé X, puis relit cette référence. **Seul le remplacement atomique de
`current` par `next` publie**. La validité du document seul ne suffit pas.

D possède la tête, le rang sans unité et la connaissance du destinataire
dans `noyau.report_stream` v1. Résoudre une adresse `noyau.report_reference`
v1 reste une lecture. Les tics entiers locaux F01 datent séparément le
fait et sa réception. À date égale, le rang ordonne les rapports.
V conserve les points et le curseur. F06 conserve le stock et les réservations.

### Arrêt et réutilisation

[O] Le processus écrivain observe le retour de la validation réelle du
candidat. À l’écriture de `next`, il vérifie la référence complète demandée,
écrit un préfixe, appelle `flush()` et s’arrête par `os._exit(25)`, fichier
encore ouvert. Trois écrivains successifs laissent N−1, ⌊N/2⌋ puis un octet.
Sur les cas du banc N vaut 121 octets. Cette longueur ne fixe pas le format.

Après chaque arrêt, le parent compare tous les fichiers aux octets attendus
et vérifie séparément le candidat complet avec sa clé. L’hôte rouvre
uniquement la publication désignée par `current`. Le rang résolu demeure
la tête, avec la même position d’acquittement. La consultation et le rejet
de l’ancienne réponse laissent les fichiers intacts.

Un autre processus reprend à 10. Juste avant **chaque** appel réel à
`os.replace`, le test compare le couple `current`, `next` aux références
entières du témoin sans arrêt. Juste après, il vérifie le nouveau
`current` et la disparition de `next`. Il rouvre aussi l’adoption avant
d’acquitter. La reprise n’importe aucun module de session, de suivi du
vivant, de réserve fonctionnelle ou d’activité de ressources.

| Coupure de `next` | Présentation à 10 | Première réception terminale publiée | Remplacements observés à la reprise |
| --- | --- | ---: | --- |
| Adoption tentée à 9 | `applied` | 10 | Adoption vers 1, puis acquittement vers 0 |
| Acquittement après adoption publiée à 9 | `duplicate` | 9 | Acquittement vers 0 uniquement |

L’adoption à 10 produit une référence différente de la candidate privée
à 9. Dans le second cas, la référence de l’acquittement doit être réécrite
en entier même si la clé attendue reste la même. La comparaison finale
porte sur les deux documents, la référence, la connaissance et la file
vide. L’adresse D retrouve le dernier rapport connu.

| Cas | Tic du fait | Rang | Points V | Curseur V | Portions F06 | Réservées |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Fin | 6 | 3 | 8 | 2 | 2 | 0 |
| Annulation après un acquis | 3 | 3 | 7 | 1 | 3 | 0 |
| Refus | 2 | 1 | 4 | 0 | 4 | 0 |

Les chiffres décrivent les cas de test. L’état natif reste à part pour
comparaison. La reprise concerne uniquement la livraison des rapports.

### Erreurs et limites

Après interruption, écarter les réponses en mémoire et rouvrir avec la
lignée attendue. Une réponse détachée donne `wrong_ack`. Présenter
explicitement la tête en attente et utiliser la réponse fraîche. Si la
référence courante ou son document est absent, illisible ou incohérent,
laisser remonter l’erreur. Ne promouvoir ni `next` ni un candidat isolé.

La coupure est injectée pendant l’écriture applicative. Aucune interruption
au milieu d’un appel système, panne électrique, concurrence ou restauration
externe d’une ancienne paire cohérente n’est couverte. Aucune garantie
avant la première publication. Le stockage reste facultatif.

[R] Prochain essai proposé sur ce même hôte, couper la réutilisation une
seconde fois après vérification du nouveau `next` complet, juste avant le
remplacement, puis reprendre depuis `current` avec une nouvelle date.

## Reproduction

Depuis la racine du dépôt. Les deux nouvelles méthodes rejoignent les
tests ciblés. Les passages croisés rejouent aussi les deux méthodes de
#63 et les cinq de #61. Chaque sens comprend, pour cette tranche, six
reprises après dix-huit arrêts sur `next`.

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
from tests.test_intake_partial_reference import PartialReferenceTests
from tests.test_intake_partial_write import PartialWriteTests
from tests.test_intake_publication import PublicationTests

suite = unittest.TestSuite()
for cls in (PartialReferenceTests, PartialWriteTests, PublicationTests):
    cls.writer, cls.reader = sys.argv[1:]
    suite.addTests(unittest.defaultTestLoader.loadTestsFromTestCase(cls))
result = unittest.TextTestRunner(verbosity=2).run(suite)
if not result.wasSuccessful() or result.skipped:
    raise SystemExit(1)
PY
done
```

Suite complète par version avec `python -m unittest discover -s tests -v`.
