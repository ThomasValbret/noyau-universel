# F09.2 — Suivre une intention soumise

[Déc* — LOGICAL_DELEGATION] Front D, profil E expérimental
`ordered-intention-reports/v1`. [Famille](families/F09-agents.md) ·
[F09.1](F09_1_DECISION_ET_INTENTION.md) · [reçu](../receipts/f09-2-2026-12-31.json).

## Usage

Un agent suit une tentative à la fois. Il connaît le dernier fait autorisé
qu'il a reçu. F06 reste seul responsable de la progression, des engagements,
de l'interruption et du redémarrage effectifs. Un autre destinataire peut
fournir le même flux sans F06. Aucun accès au monde depuis le suivi.

Exemple autonome sur réponse contrôlée, sans exécution de domaine.

```python
from examples.limited_decision import example
from noyau.contracts import StableId
from noyau.intentions import Binding, Intention, Report, receive

_, decision = example()
p = decision.proposal
current = Intention(p, p.at)  # ici, l'hôte atteste la soumission à cette date
link = Binding(StableId("ticket", "8"), StableId("execution", "42"))
accepted = Report(p, 1, p.at, "accepted", link)
delivery = receive(current, accepted, at=p.at)
assert delivery.applied and delivery.intention.status == "accepted"
current = delivery.intention
assert not current.closed
assert receive(current, accepted, at=p.at).reason == "duplicate"
```

[Exemple complet](../examples/intent_followup.py) avec pause et reprise via
`python -m examples.intent_followup`.

## Note de passage D → F06, X et coordination

**Entrée.** L'hôte vérifie l'instance, la permission, la révision, la validité
et la cible selon F09.1. Lui seul soumet. Il installe le contrôle F09.1
même après refus. Une décision sans proposition n'ouvre aucun suivi.
`Intention(proposal, submitted_at)` constate une soumission. Elle n'envoie
rien. Le destinataire ou son adaptateur de confiance émet un seul flux de
faits autorisés par tentative, après adoption des effets correspondants.

**Identités.** La tentative est identifiée par l'agent et sa date de décision.
Chaque `Report` cite la proposition entière, comparée par valeur, y compris
cible, occurrence, opération, paramètres et expiration. Les unités des
paramètres restent celles du schéma de l'action. Le premier retour accepté
lie le ticket initial et l'occurrence d'exécution par deux `StableId` non
réaffectés. Seul un refus initial est dépourvu de liaison. Un identifiant de
définition, un libellé ou une position dans une liste ne suffisent pas.
L'hôte garantit la provenance et la correspondance avec ses références
natives. L'égalité des valeurs n'authentifie personne.

**Dates et ordre.** Une horloge locale F01, tics entiers sans fréquence
globale. Décision ≤ soumission < expiration. L'expiration ne limite ni
l'exécution ni la livraison ultérieure. Soumission ≤ date du fait ≤ réception.
Les dates des faits adoptés et celles de leurs réceptions ne reculent pas.
Une réception retardée conserve la date d'origine. Le numéro de séquence,
entier positif F00, commence à 1 et augmente de 1 par transition publiée,
y compris au même tic. Il ne compte ni les lectures ni les essais refusés
de reprise. Ce profil exige que le fournisseur conserve la possibilité de
relivrer un fait manquant. Épuiser l'espace des séquences sans clôture
exige un arrêt explicite du fournisseur, sans retour à zéro.

| Connaissance actuelle | Faits suivants admis |
| --- | --- |
| `submitted` | `accepted` ou `refused` |
| `accepted` | `running`, `cancelled` ou `failed` |
| `running` | `paused`, `completed`, `cancelled` ou `failed` |
| `paused` | `running`, `cancelled` ou `failed` |
| `refused`, `completed`, `cancelled`, `failed` | Aucune transition supplémentaire |

Une reprise demandée conserve `paused` jusqu'au retour effectif en activité.
Une interruption définitive utilise `cancelled`. Une exécution instantanée
peut publier acceptation, démarrage puis fin à une même date dans cet ordre.
Un retour terminal peut référencer un résultat par `StableId`. Son contenu,
ses quantités et sa visibilité restent sous la responsabilité du producteur.

**Publication et erreurs.** `receive(current, report, at=...)` retourne une
`noyau.intentions.Delivery`. L'hôte sérialise par agent la lecture de l'état
courant, la vérification et l'installation de la valeur renvoyée. Il ne
réagit qu'à une transition `applied`. Un seul retour est examiné par appel.
Aucune boucle, écriture de domaine, réémission ou attente interne.

| Motif sans adoption | Suite |
| --- | --- |
| `foreign_proposal`, `foreign_binding` | Vérifier le routage, ne jamais rattacher à l'intention courante. |
| `stale`, `duplicate`, `closed` | Ignorer un ancien rang, une répétition exacte du dernier fait ou une suite après clôture. |
| `conflict` | À liaison identique, contenu différent au dernier numéro. Signaler au producteur. |
| `gap` | Demander la séquence manquante puis relivrer explicitement la suite. Aucun tampon. |
| `backdated`, `invalid_transition` | Corriger la chronologie ou la transition chez le producteur. |

Toutes ces réponses rendent le même objet sans changer sa date de réception.
Types invalides, horloges incompatibles, réception anticipée ou régressive et
enregistrements mal formés lèvent `TypeError` ou `ContractError`. Après
clôture, `current.next_attempt(proposal, at=...)` exige le même agent, une
décision strictement plus récente et au moins à la date de clôture reçue.
Repartir volontairement d'un ancien instantané contourne cette discipline.

## Reprise et raccords éprouvés

**D seul.** `noyau.intentions` importe F00, F01 et F09.1. Le module facultatif
`noyau.intention_state` exporte et restaure un dictionnaire détaché
`noyau.intention` v1, utilisable avec `noyau.codec`. Il conserve proposition,
soumission et dernier fait avec liaison, résultat et réception, en espace
borné indépendamment du nombre de pauses. Versions et champs inattendus,
fenêtres, types, séquences ou états structurellement incompatibles sont
refusés. Un instantané seul ne prouve ni son origine ni l'historique omis.
Restaurer séparément le contrôle de décision, le flux et les liaisons de
l'hôte au même point cohérent. Aucun ordre exécuté au chargement, aucune
sauvegarde globale ou garantie de livraison distribuée.

**C05k.** Le [test de reprise](../tests/test_intentions_dispatch.py) associe
le ticket d'admission initial et le rang stable de l'activité à des alias
dans une seule lignée. Le ticket de remise en file appartient à C05k.
L'hôte restaure ses références fraîches via `restore_dispatch` et vérifie
le rang avant projection. La pause libère ici le moyen, conserve l'acquis
et la réservation résiduelle. L'autorisation manquante laisse la reprise
en attente. Après reprise effective, seul le travail restant est exécuté.

**X1.** Le [test de raccord](../tests/test_intentions_x1.py) choisit comme
objectif deux apports confirmés. X1 ne crée aucun ticket C05k. L'hôte attribue
un alias à la soumission admise et conserve l'occurrence exacte de session.
Le dernier jalon C05e peut avoir débité alors que le transit reste en attente.
Le suivi conserve alors sa dernière connaissance `running`. L'hôte publie
`completed` seulement après la fin C05e, la levée du transit et le reçu
`noyau.intake_session.Delivery` du dernier transit exact de cette occurrence.
Le curseur de V doit correspondre au numéro de cet apport. Le reçu porte
crédit et excédent en points. À saturation, le flux peut être clos avec un
crédit nul. La fin de traitement ne garantit aucune satisfaction du besoin.
L'identifiant du résultat renvoie
à la confirmation du flux local. Un refus ne déclenche aucun nouveau débit.
Cette liaison d'essai ne restaure aucune session X et ne modifie aucun partenaire.

**Exemple conceptuel non simulé.** Une inspection suspendue attend un nouveau
créneau. Une remise en file ne la termine pas. Si l'ordre est annulé puis
remplacé, le rapport de l'ancien ordre ne valide pas la nouvelle inspection.

**[R] Suite bornée.** Conserver côté hôte le lien entre le dernier rapport
adopté et le prochain rapport à relivrer après perte d'accusé. Vérifier la
reprise coordonnée avec un seul destinataire avant toute extension multi-agent.
