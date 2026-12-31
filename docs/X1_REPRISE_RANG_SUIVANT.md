# X1 — Reprendre le successeur d’un rang non terminal acquitté

[Déc* — LOGICAL_DELEGATION] Front X, profil E. [Coupure après remplacement](X1_COUPURE_APRES_BASCULE.md) · [Reprise du rang F09.2d](F09_2D_REPRISE_PUBLICATION.md).

## Fiche de raccord

[R] Sur une tentative close avec trois rapports et un destinataire,
partir de l’admission publiée et encore à acquitter.

1. Un premier processus s’arrête pendant l’écriture de `next` pour
   l’acquittement. Vérifier la publication intacte et l’admission en tête.
2. Le deuxième écrivain publie le même acquittement par remplacement
   effectif de `current` et s’arrête avant de rendre la main.
3. À la réouverture, consulter l’admission par son adresse d’origine.
   Vérifier que le démarrage est seul en tête. Demander le rapport terminal
   à ce point doit donner `report_not_head` sans changer les fichiers.
4. Adopter puis acquitter le démarrage avec D. Vérifier le rapport terminal
   comme nouvelle tête encore à présenter, et retrouver l’admission
   historique en lecture seule. Comparer les publications au témoin à
   premières réceptions publiées égales et vérifier les acquis V et F06.

## Note de passage

[O] Front X → coordination, D, V et F06. Sur une tentative close avec un
destinataire, X sérialise les accès à un répertoire privé. Il publie la clé
et le numéro d’emplacement par remplacement atomique de `current` avec
`next`. Le document X `noyau.intake_recovery` v1 est en UTF-8. D conserve
la tête, le rang sans unité et la connaissance avec `noyau.report_stream`
v1. L’adresse `noyau.report_reference` v1 identifie le fait d’origine.
Le fait et sa réception utilisent les tics entiers de l’horloge locale F01.
Quand deux faits ont la même date, leur ordre suit leur rang.

[Banc croisé](../tests/test_intake_successor_after_ack.py) · [Reçu](../receipts/x1-reprise-rang-suivant-2026-12-31.json) · [PR 76](https://github.com/ThomasValbret/noyau-universel/pull/76)

### Reprendre dans l’ordre

L’émetteur a produit l’admission, le démarrage et le rapport terminal.
Au tic 9 du destinataire, l’hôte publie l’adoption de l’admission.
Le premier processus tente l’acquittement au tic 10. Il s’arrête après
écriture et vidage du tampon d’un préfixe de `next` avec le point
d’injection de #66. Le parent vérifie le document inactif complet,
le préfixe et les fichiers publiés. Le rang 1 reste en tête et attend
toujours l’acquittement.

Le deuxième écrivain présente le même rang au tic 11 via `resume_report`.
Il réutilise le point d’injection de #73. Le vrai `os.replace` publie
l’acquittement. Le processus vérifie la référence et la disparition
de `next`, puis s’arrête dans l’appel avant de rendre la main.
La réouverture retrouve le rang 2 en tête, avec les fichiers du témoin
au même point.

| Demande explicite | Retour de D | État après la demande |
| --- | --- | --- |
| Rang 1 au tic 12 | `already_acknowledged`, réception à 9 | Rang 2 en tête. Lecture seule. |
| Rang 3 au tic 12 | `report_not_head` | Rang 2 en tête. Fichiers identiques. |
| Rang 2 au tic 12 | `applied`, réception à 12 | Deux remplacements publient l’adoption puis l’acquittement. Rang 3 en tête. |
| Rang 1 au tic 13 | `already_acknowledged`, date historique absente | Rang 3 en tête. Lecture seule. |

Chaque demande s’exécute dans un processus neuf. Le banc observe les
ouvertures en écriture et les remplacements pour les demandes en lecture
seule et le refus. Il compare le vieux `current` et le `next` entier aux
références du témoin avant chaque remplacement du successeur. Il vérifie
également le nouveau `current`. Le rang 3 reste en attente d’une demande
distincte. L’adresse et le tic du fait de rang 1 sont stables. Après
l’adoption du rang 2, la connaissance stockée est celle du dernier fait
adopté. La consultation du rang 1 renvoie alors une date de réception
absente, conformément au contrat D.

### Acquis de la tentative

| Issue de l’émetteur | Tics des faits 1, 2 et 3 | Points V | Curseur V | Portions F06 | Réservées |
| --- | --- | ---: | ---: | ---: | ---: |
| Fin | 2, 2, 6 | 8 | 2 | 2 | 0 |
| Annulation après un acquis | 2, 2, 3 | 7 | 1 | 3 | 0 |
| Fin à crédit nul | 0, 0, 4 | 12 | 2 | 2 | 0 |

Les chiffres décrivent le banc. V détient les points et le curseur.
F06 détient le stock, les réservations et l’activité. Les comparaisons
portent sur les états natifs, la confirmation et les fichiers du témoin
aux premières réceptions publiées 9 et 12. La reprise utilise les
rapports d’une tentative déjà close.

**Exemple conceptuel.** Un destinataire retrouve l’avis d’admission
au redémarrage. L’hôte avait déjà publié son acquittement. La consultation
le laisse en place dans l’émission, et le destinataire demande le
démarrage, qui est le prochain rapport attendu.

### Erreurs et périmètre

Rouvrir avec la lignée attendue et fournir une adresse autorisée. Une
publication absente, illisible ou incohérente fait remonter l’erreur.
Un rang ultérieur à la tête répond `report_not_head`. Un rang déjà
acquitté se consulte sans publication. La preuve couvre un arrêt de
processus après première publication, dans un répertoire local privé
avec opérations sérialisées et remplacement atomique. Panne physique,
écrivains concurrents et restauration du monde sont hors périmètre.

[R] Prochain essai borné. Sur la même émission, couper après publication
de l’adoption du rang 2, avec le rang 3 encore en attente, puis vérifier
qu’un refus de saut précède l’acquittement frais du rang 2.

## Reproduction

Depuis la racine du dépôt. Une méthode nouvelle, trois cas par
séquence. La troisième série utilise une réserve à saturation. Les
séquences 3.12 → 3.13 → 3.12 et 3.13 → 3.12 → 3.13 couvrent chacune trois
tentatives et six arrêts de processus pour cette tranche. Le bloc rejoue
également les treize méthodes de publication de #61, #63, #66, #69 et #73.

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
from tests.test_intake_successor_after_ack import SuccessorAfterAckTests
from tests.test_intake_interruption_after_replace import AfterReplaceTests
from tests.test_intake_second_interruption import SecondInterruptionTests
from tests.test_intake_partial_reference import PartialReferenceTests
from tests.test_intake_partial_write import PartialWriteTests
from tests.test_intake_publication import PublicationTests

writer, other = sys.argv[1:]
suite = unittest.TestSuite()
for cls in (SuccessorAfterAckTests, AfterReplaceTests, SecondInterruptionTests):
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
