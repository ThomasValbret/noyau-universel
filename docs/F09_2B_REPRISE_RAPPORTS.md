# F09.2b — Reprise du flux après perte d’accusé D

**[Déc* — LOGICAL_DELEGATION]** Une tentative, un hôte sérialisé, un
destinataire. Cette extension facultative de [F09.2](F09_2_SUIVI_INTENTION.md)
conserve la connaissance de l’agent et les rapports restant à acquitter.
Elle ne change ni les statuts ni les règles de réception existants.

**Exemple conceptuel, sans simulation.** Un service d’inspection a enregistré
une interruption. Son accusé se perd avant que l’expéditeur apprenne cette
réception. Le rapport de reprise est déjà disponible. L’expéditeur renvoie
d’abord le rapport d’interruption. Si le service confirme le doublon,
l’expéditeur peut transmettre la reprise. Aucun nouvel ordre d’interruption
n’est émis.

## Note de passage D → hôte, X, V, F06 et coordination

L’émetteur autorisé produit chaque `Report` au moment du fait et conserve sa
date F01. L’hôte rattache le flux à la bonne lignée et décide de la divulgation.
Seule `intention` décrit la connaissance de D. Ne pas exposer `pending`,
le point de reprise ou les curseurs à la politique. Un rapport terminal
peut déjà y figurer à l’insu de l’agent.

| Valeur | Sens et unité |
| --- | --- |
| `issued` | Dernier rang émis et conservé par l’hôte, zéro à l’ouverture |
| `intention.latest` | Dernier rang adopté et son fait, absent à l’ouverture |
| `acknowledged` | Dernier rang acquitté, zéro à l’ouverture |
| `pending` | Originaux des rangs `acknowledged + 1` à `issued`, en ordre |
| `awaiting_ack` | La tête est déjà adoptée, son accusé manque |

Les rangs sont des entiers sans unité. La date de soumission appartient à la
fenêtre semi-ouverte de la proposition F09.1. Les rapports peuvent arriver
après cette fenêtre. Les dates de fait et de réception sont des tics de la
même horloge F01 déclarée par l’hôte. À date égale le rang fait foi.
La réception respecte les bornes F09.2, dont la dernière réception adoptée.
Un doublon conserve sa première date de réception. Aucun pas de temps imposé.

### Procédure pour l’hôte

1. Ouvrir `ReportStream(intention)` à la soumission. Enregistrer chaque
   original par `stream = stream.append(report)` avant toute divulgation.
   Le contrôle de continuité utilise `receive` sur des valeurs temporaires.
   Aucune réception d’essai n’est publiée. Le plafond local de 32 rapports
   non acquittés borne chaque contrôle. Prévoir la place avant production.
   Si le tampon est plein, retenir l’original à la source et suspendre les
   émissions. Aucun écrasement.
2. Présenter uniquement `stream.next_report`. Une tête absente signifie que
   le flux est à jour, même si le travail continue. En D autonome,
   `stream, answer = stream.deliver(at=date)` conserve la tête et installe
   la connaissance reçue. Publier cette paire connaissance et file comme
   une seule valeur avant de traiter l’accusé. Avec X, suivre le chemin
   distinct ci-dessous.
3. Sur `applied` ou `duplicate` de la tête adoptée, installer
   `stream = stream.acknowledge(answer)`. Cette opération seule libère la
   tête. L’accusé vise l’objet de connaissance courant. Ne pas réutiliser
   un accusé détaché après chargement. En cas de perte, reprendre à l’étape 2
   sur décision explicite de l’hôte. Aucun nouvel effet de domaine, aucun
   réessai implicite. Ne pas avancer sur silence, lacune ou conflit.
4. Attendre la clôture **et** une file vide avant le remplacement. En D
   autonome, `next_attempt` délègue à F09.2 la validation de la nouvelle
   décision. Le rapport d’une autre proposition ne peut pas la compléter.

| Point de coupure pour le rang n | Après chargement |
| --- | --- |
| Avant adoption | Présenter n, qui peut donner `applied` |
| Après adoption, avant acquittement | Représenter n, qui donne `duplicate` |
| Après acquittement | Présenter n + 1 s’il existe |

### Sauvegarde facultative et erreurs

`export_stream` et `restore_stream` échangent `noyau.report_stream` v1
via `noyau.codec`. L’enveloppe contient un seul `noyau.intention` v1
(profil `ordered-intention-reports/v1`), la proposition commune à toute la
file, les deux curseurs décimaux et le suffixe de faits. Le chargement
vérifie longueur, bornes, transitions, dates et liaisons puis réunit la tête
et le dernier fait s’ils sont identiques. Il ne livre aucun rapport.

Une incohérence de bornes donne `stream_length` ou `stream_cursor`.
Une transition invalide conserve le diagnostic F09.2, par exemple `gap`
ou `foreign_binding`. `stream_full`, `stream_empty`, `wrong_ack` et
`pending_reports` refusent respectivement le débordement, la livraison à
vide, un mauvais accusé et le remplacement prématuré. Les erreurs remontent
sans installation partielle. Conserver la dernière valeur cohérente.
L’hôte garantit l’origine, la fraîcheur, le stockage indivisible et
l’ordre des écritures. La validation structurelle ne détecte pas un ancien
point cohérent réutilisé, ni deux lignées aux mêmes valeurs. Aucun historique
complet, stockage obligatoire ou protocole distribué.

### Raccord à une session X encore vivante

[X1](X1_SUIVI_INTENTION.md) reste propriétaire de l’émission et de la
réception du raccord. À la soumission, capter
`ReportStream(follow.intention, follow.reports)`, puis ajouter chaque
nouveau rapport original. Ne pas appeler `stream.deliver` dans ce chemin.

```python
from examples.intake_session import AGENT, CLOCK, make_session
from noyau.intake_followup import IntakeFollowup
from noyau.report_stream import ReportStream
from noyau.report_stream_state import export_stream, reconnect, restore_stream

session = make_session(agent=AGENT, value=4)
follow = IntakeFollowup(session)
proposal = session.choose(disclose=True, budget=1).proposal
assert follow.submit(proposal, permitted=True, disclose=True) == "allowed"
stream = ReportStream(follow.intention, follow.reports)
saved = export_stream(stream)
follow.receive(stream.next_report, at=CLOCK.instant(0))

stream = reconnect(restore_stream(saved), follow.intention, follow.reports)
answer = follow.receive(stream.next_report, at=CLOCK.instant(1))
assert answer.reason == "duplicate"
stream = stream.observe(follow.intention).acknowledge(answer)
assert stream.next_report is follow.reports[1]
assert stream.intention.received_at == CLOCK.instant(0)
```

L’hôte fournit le tuple complet des originaux de cette tentative. Le nombre
émis, le dernier fait connu et le suffixe doivent correspondre. La réception
vivante peut avoir exactement une adoption d’avance si la réponse a été
perdue avant `observe`. Sinon une divergence impose l’arrêt et l’examen
des deux états (`stream_mismatch`). Cette comparaison ne prouve pas l’origine.
Une copie JSON reste irrecevable par X. Le rattachement récupère ses objets
natifs. Aucun redémarrage de X, de F06 ou de V n’est couvert.

La perte de l’accusé D n’autorise ni `confirm` ni un nouvel apport.
La réconciliation d’un transit avec V reste chez X. Avant confirmation
finale vérifiée, D peut rester à `running`. Après annulation, les apports
acquis demeurent. Une fois la file vide, respecter encore `receipt_pending`
chez X jusqu’à la date de réception avant renouvellement.

## Reproduction

[O] Les [essais contrôlés](../tests/test_report_stream.py) et le
[raccord réel](../tests/test_report_stream_x1.py) sont distincts.
Le [reçu](../receipts/f09-2b-2026-12-31.json) épingle les versions.
L’[exemple exécutable](../examples/report_stream.py) utilise deux rapports
contrôlés. Sa sortie `duplicate 7 2 running` désigne le doublon, la réception
conservée puis le rang et le statut du prochain fait à livrer.

```bash
set -eo pipefail
for py in python3.12 python3.13; do
  "$py" -S -m examples.report_stream
  for p in 'test_report_stream*.py' 'test_intentions*.py' 'test_intake*.py' 'test_functional_reserve.py' 'test_decisions*.py'; do
    "$py" -S -m unittest discover -s tests -p "$p"
  done
done
python3.12 -S - <<'PY' | python3.13 -S -c '
import sys
from noyau.codec import loads
from noyau.report_stream_state import restore_stream
from noyau.temporal import Instant
s = restore_stream(loads(sys.stdin.read()))
s, answer = s.deliver(at=Instant(s.intention.proposal.at.clock_id, 9))
assert answer.reason == "duplicate" and s.intention.received_at.ticks == 7
ready = s.acknowledge(answer)
assert ready.next_report.sequence == 2
print(answer.reason, s.intention.received_at.ticks, ready.next_report.sequence, ready.next_report.status)
'
from examples.limited_decision import example
from noyau.codec import dumps
from noyau.contracts import StableId
from noyau.intentions import Binding, Intention, Report
from noyau.report_stream import ReportStream
from noyau.report_stream_state import export_stream
from noyau.temporal import Instant
p = example()[1].proposal
b = Binding(StableId("ticket", "8"), StableId("execution", "42"))
s = ReportStream(Intention(p, p.at))
for i, status in enumerate(("accepted", "running"), 1):
    s = s.append(Report(p, i, p.at, status, b))
s, _ = s.deliver(at=Instant(p.at.clock_id, 7))
print(dumps(export_stream(s)))
PY
```

[R] Prochaine tranche proposée à X et à la coordination, qualifier comment
réidentifier un original après arrêt de l’émetteur, sur une seule tentative
close et sans transit ouvert. Le présent raccord s’arrête si les originaux
vivants sont indisponibles.
