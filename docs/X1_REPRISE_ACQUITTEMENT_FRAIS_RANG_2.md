# X1 — Relire le rang 2 après une coupure suivant son acquittement frais

[Déc* — LOGICAL_DELEGATION] Front X, profil E. [Tranche après adoption](X1_REPRISE_ADOPTION_RANG_2.md) · [Lecteur D](F09_2D_REPRISE_PUBLICATION.md).

## Fiche de raccord

[R] Sur une tentative close avec trois rapports et un destinataire,
partir de l’admission déjà acquittée et du démarrage en tête.

1. Publier l’adoption du rang 2. Couper l’écrivain avant son acquittement
   et vérifier que le rang 2 reste en tête à la réouverture.
2. Sur la même lignée, représenter le rang 2 et vérifier que D obtient
   `duplicate` avec la première réception publiée. Laisser réussir
   l’unique remplacement qui publie l’acquittement frais, puis couper
   l’écrivain avant qu’il rende la main.
3. À la réouverture, consulter le rang 2 par son adresse d’origine.
   Exiger `already_acknowledged` avec le fait et la réception conservés,
   sans ouverture en écriture ni remplacement.
4. Vérifier que le rang 3 est l’unique tête en attente après cette
   consultation. Le comparer au témoin à première réception publiée
   égale et vérifier les acquis V et F06.

## Note de passage

[O] Front X → coordination, D, V et F06. Sur une tentative close avec un
destinataire, X sérialise les accès à un répertoire privé. Le remplacement
atomique de `current` avec `next` publie la clé et le numéro d’emplacement
du document UTF-8 `noyau.intake_recovery` v1. D conserve la connaissance
et la tête dans `noyau.report_stream` v1. Son adresse
`noyau.report_reference` v1 identifie le fait d’origine. Les rangs sont
des entiers sans unité. Le fait et sa réception utilisent les tics de
la même horloge locale F01. Les rangs ordonnent les faits de même date.

[Banc croisé](../tests/test_intake_restart_after_fresh_ack.py) · [Reçu](../receipts/x1-reprise-acquittement-frais-rang-2-2026-12-31.json) · [PR 82](https://github.com/ThomasValbret/noyau-universel/pull/82)

### Deux publications suivies chacune d’un arrêt

L’émetteur a produit l’admission, le démarrage et le rapport terminal.
L’admission est adoptée puis acquittée au tic 8 du destinataire.
Le premier écrivain appelle le point d’entrée D pour le rang 2 au tic
11. Le banc laisse réussir le remplacement qui publie l’adoption et
arrête le processus avant le retour, avec le point d’injection de #73.
Le document publié indique le rang 1 acquitté. Les rangs 2 et 3 restent
en attente et le rang 2 est déjà connu.

Le deuxième écrivain rouvre la même lignée au tic 12 puis présente le rang
2. Le test observe l’appel réel d’acquittement. La réponse est `duplicate`,
son intention est l’objet courant de ce processus et sa réception reste
au tic 11. Le banc laisse réussir l’unique remplacement
d’acquittement. Il vérifie la référence publiée et la disparition de
`next`, puis arrête l’écrivain dans l’appel avant qu’il rende un résultat.

| Étape | Rang 2 | Tête de la file |
| --- | --- | --- |
| Réouverture après adoption publiée | Connu et à acquitter, réception à 11 | 2 |
| Réouverture après acquittement frais publié | Déjà acquitté, réception à 11 | 3 |
| Consultation du rang 2 au tic 13 | `already_acknowledged`, fait et réception conservés | 3 |

Le troisième processus consulte le rang 2 par son adresse d’origine
avec la commande D. Il réutilise le contrôle de #76 qui interdit une
ouverture en écriture dans le répertoire de la lignée ou un
remplacement pendant la consultation. Le parent compare les fichiers
au témoin avant et après lecture et vérifie que le rang 3 reste le seul
rapport en attente. Il attend une demande distincte.

### Acquis de la tentative

| Issue de l’émetteur | Tics des faits 1, 2 et 3 | Points V | Curseur V | Portions F06 | Réservées |
| --- | --- | ---: | ---: | ---: | ---: |
| Fin | 2, 2, 6 | 8 | 2 | 2 | 0 |
| Annulation après un acquis | 2, 2, 3 | 7 | 1 | 3 | 0 |
| Fin à crédit nul | 0, 0, 4 | 12 | 2 | 2 | 0 |

Les chiffres décrivent le banc. V détient les points et le curseur.
F06 détient le stock, les réservations et l’activité. Les comparaisons
portent sur les états natifs, la confirmation et les fichiers du témoin
aux premières réceptions publiées 8 et 11. La lecture ultérieure du
démarrage ne demande aucun effet à l’émetteur.

**Exemple conceptuel.** Le destinataire reçoit le rapport de démarrage.
Son hôte publie l’acquittement, puis s’arrête avant d’en informer
l’appelant. Après redémarrage, l’appelant retrouve le démarrage acquitté.
Le rapport de fin attend sa propre demande.

### Erreurs et périmètre

Rouvrir avec la lignée attendue et fournir une adresse autorisée. Une
publication absente, illisible ou incohérente fait remonter l’erreur.
Un rang déjà acquitté se consulte sans publication. Un rang en attente
au-delà de la tête répond `report_not_head`. La preuve couvre un arrêt
de processus après première publication, dans un répertoire local privé
avec opérations sérialisées et remplacement atomique. Panne physique,
écrivains concurrents et restauration du monde sont hors périmètre.

[R] Prochain essai borné. À partir de la file rouverte avec le rang 3
en tête, présenter ce rang à une nouvelle date et vérifier que sa
publication conserve son tic de fait et fixe sa première réception.

## Reproduction

Depuis la racine du dépôt. Une méthode nouvelle, trois cas par
séquence. La troisième série utilise une réserve à saturation. Les
séquences 3.12 → 3.13 → 3.12 et 3.13 → 3.12 → 3.13 couvrent chacune trois
tentatives et six arrêts de processus pour cette tranche. Le bloc rejoue
également les quinze méthodes des PR 61, 63, 66, 69, 73, 76 et 79.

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
from tests.test_intake_restart_after_fresh_ack import FreshAckRestartTests
from tests.test_intake_second_rank_awaiting_ack import SecondRankAwaitingAckTests
from tests.test_intake_successor_after_ack import SuccessorAfterAckTests
from tests.test_intake_interruption_after_replace import AfterReplaceTests
from tests.test_intake_second_interruption import SecondInterruptionTests
from tests.test_intake_partial_reference import PartialReferenceTests
from tests.test_intake_partial_write import PartialWriteTests
from tests.test_intake_publication import PublicationTests

writer, other = sys.argv[1:]
FreshAckRestartTests.writer = FreshAckRestartTests.reader = writer
FreshAckRestartTests.ack_writer = other
suite = unittest.defaultTestLoader.loadTestsFromTestCase(FreshAckRestartTests)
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
