# X1 — Interrompre la publication du dernier acquittement

[Déc* — LOGICAL_DELEGATION] Front X, hôte local de test, profil E.
[Décision interfronts](https://github.com/ThomasValbret/noyau-universel/pull/60#issuecomment-8253398829)
· [Reprise X](X1_REPRISE_RAPPORT.md) · [Flux D](F09_2B_REPRISE_RAPPORTS.md)
· [Adresses D](F09_2C_REFERENCES_RAPPORTS.md).

## Fiche de raccord et cas d’acceptation

[R] Sur une tentative close déjà publiée, conserver la connaissance d’un
destinataire quand le processus disparaît pendant l’acquittement terminal.
Un hôte sérialise toutes les opérations. Deux emplacements bornés conservent
la version courante et la candidate du même document X. Seule la référence
courante désigne l’état publié.

- Après adoption publiée, écrire l’acquittement dans l’emplacement inactif.
  Arrêter le processus immédiatement avant ou après le remplacement de la
  référence. Charger dans un autre processus sans le monde.
- Avant remplacement, la tête est adoptée, encore à acquitter. Sa nouvelle
  présentation donne un doublon et garde la première réception publiée.
  Après remplacement, la file est vide. Le rang reste lisible par son
  adresse D dans les deux cas.
- Comparer chaque résultat final au passage sans arrêt. Vérifier la fin,
  l’annulation après un acquis et le refus. Vérifier les points V, le
  curseur, le stock et les réservations F06. Aucun effet à la relecture.
- Distinguer une interruption pendant l’adoption. Une réception restée
  privée ne peut pas devenir la première réception publiée.
- Sur référence absente, périmée ou incohérente, ne choisir aucun autre
  fichier par déduction. Écarter les anciennes réponses après rechargement.
  Aucun engagement sur les pannes de machine ou la durabilité physique.

## Note de passage de X à D, V, F06 et coordination

[O] Hôte de test implémenté et éprouvé avec les partenaires réels.
[Hôte](../examples/intake_publication.py) · [cas croisés](../tests/test_intake_publication.py)
· [reçu](../receipts/x1-publication-2026-12-31.json) · [revue et CI](https://github.com/ThomasValbret/noyau-universel/pull/61).
Le paquet et les formats partenaires restent inchangés.

**Exemple conceptuel.** Un destinataire a reçu le rapport de fin. Le
service s’arrête pendant qu’il enregistre l’acquittement. Au redémarrage,
l’hôte consulte la dernière publication pour décider s’il faut présenter
le même rapport ou simplement permettre sa consultation.

### Une référence courante par tentative

[Déc*] Une émission close, sans transit ouvert. Répertoire privé de
confiance, système de fichiers local acceptant le remplacement atomique
dans le même répertoire. L’hôte sérialise **lectures et écritures**.
Deux emplacements suffisent pour ce profil. Aucun journal à rejouer.

- `ReportHost.create(root, cut)` prend une capture X1 vérifiée et crée
  un répertoire neuf. Retirer le chemin vivant lors du transfert. Garder
  la lignée non réattribuée de la tentative hors de ce répertoire.
- `current` contient exclusivement le numéro d’emplacement 0 ou 1
  et la référence X `x1.cut.sha256`. L’emplacement désigné contient
  le document complet `noyau.intake_recovery` v1 en UTF-8. La référence
  D `noyau.report_reference` v1 désigne un rang de l’émission complète,
  indépendamment du choix d’emplacement et des curseurs.
- Une transition écrit dans l’emplacement inactif, ferme et relit le
  document avec `load_recovery`, puis écrit et vérifie la référence
  préparée dans `next`. **Seul le remplacement de current par next via
  os.replace publie la transition.** Un candidat valide peut survivre à
  un arrêt sans avoir jamais fait autorité.
- `ReportHost.reopen(root, lineage=...)` lit uniquement la référence
  courante et son document. L’hôte conserve les originaux en privé et
  contrôle la divulgation. Seule la tête du flux est livrable. Résoudre
  un rang ne change ni l’état de D ni la date du monde.
- `deliver` rend l’accusé après publication de l’adoption. Un doublon
  garde la première réception publiée sans réécriture. Publier ensuite
  l’acquittement avec `acknowledge`. Toujours reprendre l’hôte retourné.
  Après une interruption, recharger et écarter les anciennes réponses.
  La relivraison de la tête nécessite une action explicite.

### Exemple autonome

Le banc commence après le premier rang acquitté. Les tics entiers locaux
F01 de la fixture ne définissent aucune fréquence globale. Les rangs sont
des entiers sans unité. À date égale, le rang ordonne les rapports.

```python
from pathlib import Path
from tempfile import TemporaryDirectory
from examples.intake_publication import ReportHost
from examples.intake_recovery import issue
from examples.intake_session import CLOCK

with TemporaryDirectory() as directory:
    path = Path(directory) / "attempt"
    initial = issue()
    host = ReportHost.create(path, initial)
    host, answer = host.deliver(host.cut.stream.next_report, at=CLOCK.instant(8))
    host = host.acknowledge(answer)
    host, lost = host.deliver(host.cut.stream.next_report, at=CLOCK.instant(9))
    assert lost.applied and host.cut.stream.awaiting_ack

    # L’adoption a été publiée. L’accusé n’a pas été traité.
    host = ReportHost.reopen(path, lineage=initial.lineage)
    head = host.cut.stream.next_report
    host, answer = host.deliver(head, at=CLOCK.instant(10))
    assert answer.reason == "duplicate"
    assert (head.at.ticks, answer.intention.received_at.ticks) == (6, 9)
    host = host.acknowledge(answer)
    final = ReportHost.reopen(path, lineage=initial.lineage)
    assert final.cut.stream.next_report is None
    assert final.cut.stream.acknowledged == 3
```

### Résultats du banc

[O] Un écrivain séparé appelle `os._exit(23)` au point instrumenté.
Avant remplacement, les octets du candidat sont déjà présents. Après
remplacement, l’appel système réel a réussi mais l’écrivain n’a pas rendu
la main. Un autre processus reprend sans importer la session, son suivi
vivant, la réserve ou les activités de ressources.

| Publication interrompue | Coupure | État lu au redémarrage | Présentation à 10 | Première réception terminale publiée |
| --- | --- | --- | --- | --- |
| Adoption de la fin | Avant | Démarrage reçu à 8 | `applied` | 10 |
| Adoption de la fin | Après | Tête adoptée | `duplicate` | 9 |
| Acquittement terminal | Avant | Tête adoptée à acquitter | `duplicate` | 9 |
| Acquittement terminal | Après | File vide | Aucune | 9 |

Pour les deux coupures d’acquittement, la connaissance finale, la clé X
et les octets du document désigné sont identiques au témoin sans arrêt.
L’adresse D résout le même fait. Les identités Python sont locales à la
lecture. La comparaison ignore le fichier inactif.

| Issue de la fixture | Tic du fait | Rang | Points V | Curseur V | Portions F06 restantes | Réservées |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Fin confirmée | 6 | 3 | 8 | 2 | 2 | 0 |
| Annulation après un acquis | 3 | 3 | 7 | 1 | 3 | 0 |
| Refus initial | 2 | 1 | 4 | 0 | 4 | 0 |

Les contrôles de V et F06 portent sur les états natifs conservés pour
comparaison. Les lectures des rapports n’exécutent aucun débit, aucune
confirmation et aucune réinitialisation du monde.

### Erreurs, reprise et limites

Une référence absente ou incohérente, un fichier illisible ou une lignée
étrangère imposent l’arrêt. Ne sélectionner ni `next`, ni l’autre
emplacement, même si son contenu est lisible. Une référence X discordante
donne `wrong_cut`, un hôte périmé `stale_publication`, un accusé détaché
`wrong_ack`. Les erreurs du stockage, du codec et des partenaires remontent.
En cas de doute après écriture, rouvrir depuis `current` avant de décider.

Deux situations de reprise ont des conséquences différentes.

- Si un ancien objet `ReportHost` tente d’écrire, l’hôte relit `current`
  et son document. L’écart avec la publication en mémoire donne
  `stale_publication` avant toute écriture dans l’autre emplacement.
- Si une intervention extérieure rétablit un ancien couple cohérent
  référence-document, la réouverture ne peut pas détecter le retour en
  arrière. Il suffit de restaurer l’ancien `current` si l’emplacement
  qu’il désigne contient encore le document correspondant. La référence
  de rang D ne fournit aucun témoin de fraîcheur supplémentaire.

Le contrôle suppose un seul hôte. Il ne verrouille pas le répertoire.
Aucune garantie de reprise avant la première publication, de résistance
à la perte d’alimentation ou de reprise d’une activité en cours.
Aucun stockage obligatoire pour X1.

[R] Prochain essai borné, interrompre l’écrivain pendant une écriture
partielle de l’emplacement inactif puis réutiliser cet emplacement.

## Reproduction

Depuis la racine du dépôt, sur la tête de la PR avec Python 3.12 et 3.13.

```bash
set -eo pipefail
for py in python3.12 python3.13; do
  "$py" -S -m examples.intake_publication
  "$py" -S scripts/check_doc_examples.py docs/X1_REPRISE_RAPPORT.md
  "$py" -S scripts/check_doc_examples.py docs/X1_PUBLICATION_ACQUITTEMENT.md
  PYTHONPATH=tests "$py" -S -m unittest tests/test_intake*.py tests/test_intentions*.py tests/test_decisions*.py tests/test_functional_reserve.py tests/test_report*.py
done
for pair in 'python3.12 python3.13' 'python3.13 python3.12'; do
  set -- $pair
  "$1" -S - "$1" "$2" <<'PY'
import sys, unittest
from tests.test_intake_publication import PublicationTests
PublicationTests.writer, PublicationTests.reader = sys.argv[1:]
suite = unittest.TestSuite(PublicationTests(name) for name in (
    "test_terminal_ack_before_and_after_match_uninterrupted",
    "test_adoption_is_a_different_publication",
))
if not unittest.TextTestRunner(verbosity=2).run(suite).wasSuccessful():
    raise SystemExit(1)
PY
done
```

Chaque sens croisé couvre six arrêts d’acquittement et deux d’adoption.
Ces passages supplémentaires ne sont pas ajoutés au décompte des méthodes
de test. Suite complète par `python -m unittest discover -s tests -v`.
