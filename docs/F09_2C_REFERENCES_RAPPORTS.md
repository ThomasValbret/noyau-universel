# F09.2c — Réidentifier un rapport après arrêt de X

**[Déc* — LOGICAL_DELEGATION]** Une tentative close côté émetteur, un
destinataire, aucun transit ouvert. Le destinataire peut encore ignorer
l’issue. L’hôte veut retrouver dans la publication restaurée le rapport
qu’il désignait avant l’arrêt, même quand son rang est déjà acquitté.

**Exemple conceptuel, sans simulation.** Un registre d’inspection conserve
une référence au début des travaux. Après l’arrêt du service, le lecteur
retrouve le rapport correspondant. Si la réception est déjà acquittée,
le rapport reste consultable. Cette lecture ne redémarre aucune inspection.

## Note de passage D → X, V, F06 et coordination

| Objet | Autorité et durée de validité |
| --- | --- |
| Émission | X produit et conserve chaque fait original. L’hôte attribue un `StableId` de lignée propre à la tentative, jamais réattribué. |
| Publication X | [X, PR 56](https://github.com/ThomasValbret/noyau-universel/pull/56) fournit `noyau.intake_recovery` v1. L’hôte publie le texte et tient séparément la référence de la dernière publication de confiance. Elle change avec l’adoption et l’acquittement. |
| Référence D | `noyau.report_reference` v1 désigne un rang de cette lignée. Elle reste identique pendant la progression des réceptions. |
| Objet local | L’index emprunte les objets du propriétaire courant. Après chargement, reconstruire l’index sur les nouveaux originaux. Une ancienne instance ou une copie de valeur égale reste irrecevable. |
| Livraison | Seule la tête de [F09.2b](F09_2B_REPRISE_RAPPORTS.md) est livrable par X. Le rang résolu peut être un rang historique. L’hôte décide de la divulgation. |

Conserver l’index, le tuple et les références côté hôte. La politique de D
ne voit que la connaissance autorisée. Une résolution ne lit ni le monde,
ni un signal caché. Elle ne modifie aucun curseur.

**Avant arrêt.** X vérifie la clôture lors de la capture. Refus initial,
annulation effective ou fin confirmée sont les seules issues de ce raccord.
Un dernier débit F06, une activité terminée ou le seul curseur de V ne
suffisent pas pendant un transit. Respecter les [règles de confirmation
X1](X1_SUIVI_INTENTION.md). Un émetteur arrêté sans publication valide ne
peut pas être reconstruit par D.

```python
from examples.report_references import LINEAGE, finish
from noyau.intake_recovery import capture, dump_recovery
from noyau.report_references import ClosedReportIndex

for outcome in ("refused", "completed"):
    _, follow, stream = finish(outcome)
    cut = capture(follow, stream, lineage=LINEAGE)
    index = ClosedReportIndex(cut.lineage, cut.stream.intention.submitted_at, cut.originals)
    head = cut.stream.next_report
    address = index.reference(head).to_wire()
    assert address["sequence"] == ("1" if outcome == "refused" else "2")
    text, key = dump_recovery(cut)
    assert text and key
```

Publier le point de reprise cohérent et retirer l’émetteur sous contrôle
de l’hôte. Après arrêt, obtenir `expected` depuis l’index de confiance.
Le texte JSON de X reste intact. Les adresses D sont des références
facultatives conservées par le lecteur.

```python
from examples.report_references import save
from noyau.codec import loads
from noyau.intake_recovery import load_recovery
from noyau.report_references import ClosedReportIndex, ReportReference

# La fixture transporte la clé à part, comme l’index de l’hôte.
payload, expected = save()
text, addresses = loads(payload)
cut = load_recovery(text, expected=expected)
index = ClosedReportIndex(cut.lineage, cut.stream.intention.submitted_at, cut.originals)
report = index.resolve(ReportReference.from_wire(addresses[1]))
assert report is cut.stream.next_report
assert report.status == "running"
```

Si `report is cut.stream.next_report` et que la divulgation est autorisée,
appeler `cut, answer = cut.deliver(report, at=date)`. Publier la nouvelle
valeur avant de traiter la réponse. Sur perte d’accusé, résoudre de nouveau
la tête après chargement. `duplicate` conserve sa première réception.
Publier `cut.acknowledge(answer)` sur réponse positive de cette tête.
Une copie locale, un autre rang ou un ancien accusé ne font pas avancer
le flux. Un rapport acquitté reste disponible par `resolve` uniquement
pour consultation.

## Format et limites

- La clé comporte `lineage` et `sequence`, rang entier sans unité à partir de
  1, décimal canonique. Le profil de D accepte une émission complète de 1 à
  32 faits, limite locale de F09.2b. X1 en fournit un ou trois. La file
  résiduelle seule ne remplace jamais le tuple complet.
- `issuance` contrôle la cohérence du contenu si la même lignée est associée
  par erreur à une autre suite. C’est le SHA-256 hexadécimal minuscule du
  JSON canonique UTF-8 de `export_stream(ReportStream(start, originals))`,
  avec `start = Intention(proposal, submitted_at)`. Le calcul utilise
  `noyau.report_stream` v1 et `noyau.intention` v1. Il inclut tous les faits,
  même déjà acquittés, et exclut la progression de la réception. Il ne
  produit aucune publication. La référence ne confère aucun droit, ne prouve
  pas l’origine et ne protège pas contre un retour à une ancienne sauvegarde.
- Les dates restent des tics de l’horloge F01 déclarée. La fenêtre F09.1
  borne la soumission. Le rang ordonne deux faits au même tic. Résoudre ne
  redéfinit ni le tic du fait, ni celui de première réception.
- D refuse une émission absente ou ouverte (`missing_reports`,
  `open_issuance`), une copie à l’adressage (`unissued_report`), une lignée
  étrangère (`foreign_lineage`), une empreinte différente ou un rang hors
  émission (`unknown_report`). Les diagnostics de validation F00 et F09.2b
  restent applicables. Sur erreur, conserver la publication courante et
  vérifier les références. Aucune livraison par défaut, compensation,
  confirmation V, reprise de commande ou restauration du monde.
- [Le module D](../noyau/report_references.py) ne dépend pas de X. L’hôte
  doit lui remettre un tuple de confiance. L’index ne peut pas attester
  la fermeture d’un transit à partir des seuls rapports.

## Preuves et reproduction

[O] Voir le [reçu](../receipts/f09-2c-2026-12-31.json), les tests
[autonomes](../tests/test_report_references.py), [X vivant](../tests/test_report_references_live.py)
et [après arrêt](../tests/test_report_references_recovery.py). Le dernier
module signale une omission si la PR 56 est absente. Les deux premiers
s’exécutent sur la branche D seule. L’[exemple](../examples/report_references.py)
de passage entre processus exige la PR 56.

Reproduire l’arbre de code contrôlé depuis un clone contenant les deux
commits. La commande calcule un arbre temporaire sans modifier les branches.

```bash
set -eo pipefail
d=da7e3bdc775a539164856a2013fdce7b85200941
x=4ec5765b1d3245e52f8b7e776ce3c470222e5abd
tree=$(git merge-tree --write-tree "$x" "$d")
test "$tree" = 92cff39d7759cb722dc3b9017ea50802dbf13420
root=$(mktemp -d)
git archive "$tree" | tar -xf - -C "$root"
cd "$root"
for py in python3.12 python3.13; do
  for p in 'test_report_references*.py' 'test_report_stream*.py' 'test_intake*.py' 'test_intentions*.py' 'test_decisions*.py' 'test_functional_reserve.py'; do
    "$py" -S -m unittest discover -s tests -p "$p"
  done
  "$py" -S -m examples.report_references save > "$py.data" 2> "$py.key"
done
cmp python3.12.data python3.13.data
cmp python3.12.key python3.13.key
python3.13 -S -m examples.report_references resume "$(cat python3.12.key)" < python3.12.data
python3.12 -S -m examples.report_references resume "$(cat python3.13.key)" < python3.13.data
```

Ici le banc conserve la clé de X dans un fichier séparé. Les sorties
`2 running 2 8` et `3 completed 6 9` donnent rang, statut, tic du fait et
tic de réception. Le rang 1, déjà acquitté, est consulté sans relivraison.
Il s’agit de valeurs de fixture. Suite complète sur le même arbre avec
`python -m unittest discover -s tests -v`.

[R] Tranche suivante proposée, éprouver le remplacement de la publication
courante à une coupure d’écriture de l’hôte, sur une lignée close et sans
transit, avant toute extension à plusieurs destinataires.
