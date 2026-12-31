# X1 — Retrouver le prochain rapport après arrêt de l’émetteur

[Déc* — LOGICAL_DELEGATION] Fiche de raccord du front X, profil E.
[Émission X1](X1_SUIVI_INTENTION.md) · [Flux D](F09_2B_REPRISE_RAPPORTS.md) ·
[Passage de coordination](https://github.com/ThomasValbret/noyau-universel/pull/53#issuecomment-8248691051).

## Frontière et cas d’acceptation

[R] L’hôte veut livrer un rang manquant après disparition de la session
émettrice. Une seule tentative X1 terminée côté métier, un destinataire.
Une connaissance encore incomplète est normale. La reprise porte sur la
livraison seule. La session, les stocks, la réserve et le transit restent
hors de cette sauvegarde.

- Capter les originaux émis avec la connaissance et la position d’acquittement
  F09.2b au même point. Accepter le refus initial, l’annulation effective et
  la fin confirmée. Refuser toute activité ouverte ou confirmation incertaine.
- Distinguer les lignées même à valeurs identiques. Contrôler la référence
  de la dernière publication fournie par l’hôte. Après rechargement, lier
  chaque rang à un objet local unique. Une copie reste irrecevable.
- Après une lacune au rang 2, retrouver le démarrage puis l’issue à leurs
  dates initiales. Une adoption sans accusé exige d’abord la relivraison
  du même rang. Ne pas avancer en silence sur un accusé ancien.
- Éprouver toutes les coupures avant adoption, avant et après acquittement,
  y compris entre processus. Le chargement ne livre rien. Aucune opération
  métier à la reprise, aucune restauration globale ou reprise de commande.

## Note de passage de X à D, V, F06 et coordination

[O] Implémenté et éprouvé sur les versions du
[reçu](../receipts/x1-reprise-2026-12-31.json).
[Code](../noyau/intake_recovery.py) · [banc](../examples/intake_recovery.py) ·
[tests](../tests/test_intake_recovery.py) · [PR 56](https://github.com/ThomasValbret/noyau-universel/pull/56).
La décision de fusion relève de la coordination.

**Exemple conceptuel.** Un agent a reçu l’acceptation d’une demande
d’apport. Le service termine les deux livraisons puis s’arrête alors
que le destinataire attend encore le démarrage. Au redémarrage, l’hôte
retrouve le rapport de démarrage avant de communiquer la fin. Il n’a
besoin ni d’une nouvelle commande ni d’une nouvelle lecture du stock.

### Quand prendre le relais

| Situation | Autorité et opération |
| --- | --- |
| X vivant, état de livraison perdu | [F09.2b](F09_2B_REPRISE_RAPPORTS.md) peut rattacher le flux à la même session par `reconnect` avec ses originaux. |
| Transit ouvert ou confirmation incertaine | Arrêter la capture. X1 et V règlent le transit exact en mémoire. Un débit, une fin native ou un curseur acquis seuls sont insuffisants. |
| Dernier rapport effectivement émis | Avant arrêt, transférer la livraison à `IntakeRecovery`. Le destinataire peut encore ne connaître que la soumission. |
| Émetteur disparu avant publication de l’instantané | Aucune récupération garantie. Ne fabriquer aucun rang à partir du monde. |
| Instantané publié, émetteur arrêté | Charger la livraison seule. La reprise ne propose aucune opération de renouvellement, de débit ou de confirmation. |

[Déc*] L’hôte sérialise les appels et choisit un `StableId` de lignée
jamais réattribué pour cette tentative et ce destinataire, même si deux
sessions emploient les mêmes alias locaux. Il conserve les originaux
privés. Seule `stream.intention` exprime la connaissance de D.

1. À la soumission, capter `ReportStream(follow.intention, follow.reports)`.
   Avec l’émetteur vivant, ajouter chaque nouveau rapport par `append`,
   utiliser `follow.receive`, puis `observe` et `acknowledge` selon #55.
2. Appeler `capture(follow, stream, lineage=attempt_id)` avant remplacement
   de la tentative. Le flux doit inclure toutes les émissions. Une adoption
   d’avance de la tête originale est observable si la réponse a été perdue.
   Un refus donne un rang. Une admission donne trois rangs, y compris si
   l’annulation intervient au tic de démarrage. La fin exige le reçu X1
   déjà contrôlé. La référence de résultat désigne le dernier apport.
   Elle ne transporte ni points, ni excédent, ni preuve de gain positif.
3. `text, key = dump_recovery(cut)` donne un document JSON borné F00 et
   sa référence de publication. Conserver les octets UTF-8 exacts. L’hôte
   range le document puis publie indivisiblement sa référence courante
   dans son index de confiance pour cette tentative. Retirer le chemin
   vivant lors de ce transfert exclusif. En cas d’échec avant engagement,
   conserver l’autorité précédente. Ne jamais exploiter les deux à la fois.
4. Après arrêt, appeler `load_recovery(text, expected=key)` avec la
   référence obtenue indépendamment du document. La lecture valide le tout
   avant de rendre un nouvel ensemble d’objets. Les rangs déjà acquittés
   restent consultables par l’hôte. Un ancien objet, une copie égale ou
   un autre rang ne peut remplacer la tête. Une session X1 vivante
   continue de refuser les objets décodés.
5. Pour chaque présentation autorisée, une seule opération explicite.
   Sur perte de réponse après publication de l’adoption, représenter
   cette tête. Le doublon conserve la première date de réception.
   Après rechargement, écarter les accusés de l’ancienne instance.

Cet exemple autonome représente l’index de l’hôte en mémoire.
L’affectation du couple remplace la publication courante. Sur disque,
l’hôte doit conserver le document avant de publier sa référence.

```python
from examples.intake_recovery import issue
from examples.intake_session import CLOCK
from noyau.intake_recovery import dump_recovery, load_recovery

current = dump_recovery(issue())
text, key = current
cut = load_recovery(text, expected=key)
head = cut.stream.next_report
assert head.sequence == 2 and head.status == "running"
adopted, answer = cut.deliver(head, at=CLOCK.instant(8))
current = dump_recovery(adopted)  # publier avant de traiter la réponse
assert answer.applied and adopted.stream.awaiting_ack
cleared = adopted.acknowledge(answer)
current = dump_recovery(cleared)  # publier aussi l’acquittement
restored = load_recovery(current[0], expected=current[1])
assert restored.stream.acknowledged == 2
assert restored.stream.next_report.sequence == 3
print(head.sequence, head.status, head.at.ticks, restored.stream.intention.received_at.ticks)
```

### Validité, erreurs et limites

- `noyau.intake_recovery` v1 contient la lignée, les originaux dans un
  `noyau.report_stream` v1 à la soumission, le rang adopté, la date
  de réception et le rang acquitté. Chaque fait est écrit une seule fois.
  Les curseurs extérieurs décrivent la progression réelle. Rangs entiers
  sans unité, zéro avant le premier. Un seul accusé peut manquer.
- Même horloge F01, tics entiers locaux. Les deux premiers rangs admis
  ont la date de soumission. La validité de la proposition expire au tic
  suivant. La livraison reste possible après expiration. Les rapports
  conservent leurs dates initiales. Le rang départage les faits simultanés.
  La réception ne fait avancer aucun monde.
- `issuer_open`, `issuer_mismatch`, `stream_mismatch` ou
  `unverified_intake` interrompent un transfert incohérent.
  `wrong_cut` refuse un autre document que la publication attendue.
  `unexpected_report`, `receipt_time`, `clock_mismatch` et `wrong_ack`
  laissent la dernière valeur valide disponible. Les erreurs des codecs
  et des partenaires remontent. Aucune relance automatique.
- La référence `x1.cut.sha256` couvre les octets de toute la publication,
  y compris la lignée et les curseurs. L’hôte garantit l’origine et la
  fraîcheur de la clé attendue. Une empreinte seule n’authentifie personne.
  Remplacer ensemble le document et son index par une ancienne paire
  cohérente contournerait ce contrôle.
- F09.2 sauvegarde une connaissance, F09.2b son suffixe à acquitter.
  C05g et C05j restaurent leurs groupes locaux. C05r et C05s ne restaurent
  ni l’hôte ni les originaux X1. F07.1 garantit ses confirmations en mémoire.
  Aucun de ces contrats ne fournit ici de redémarrage du monde, de
  résistance aux pannes du stockage ou d’atomicité distribuée.

### Rejouer

Depuis la tête de cette branche avec son parent D2b. Les deux fichiers
temporaires ci-dessous servent au banc. En production, la référence
attendue vient de l’index de l’hôte.

```bash
set -eo pipefail
d=$(mktemp -d)
for py in python3.12 python3.13; do
  for p in 'test_intake*.py' 'test_report_stream*.py' 'test_intentions*.py' 'test_decisions*.py' test_functional_reserve.py; do
    "$py" -S -m unittest discover -s tests -p "$p"
  done
done
for mode in save cancel; do
  for pair in 'python3.12 python3.13' 'python3.13 python3.12'; do
    set -- $pair
    "$1" -S -m examples.intake_recovery "$mode" > "$d/cut" 2> "$d/ref"
    "$2" -S -m examples.intake_recovery resume "$(cat "$d/ref")" < "$d/cut"
  done
done
```

[O] 107 tests ciblés par Python, dont 9 nouveaux. Les 17 coupures de
livraison couvrent 7 positions pour chaque issue admise et 3 pour le refus.
Dans le banc, le rang 2 daté de 2 est reçu à 8. Le rang 3 daté de 6
(fin) ou de 3 (annulation) est reçu à 9. Ces nombres sont des paramètres
et résultats de fixture.

[O] [Contrôle séparé avec D2c](https://github.com/ThomasValbret/noyau-universel/pull/56#issuecomment-8252891124).
L’index facultatif de D résout une référence de rang dans
`cut.originals`. Sa référence reste stable quand la progression change.
La référence de publication X évolue avec cette progression.

[R] Prochaine tranche bornée, tester un hôte qui interrompt le stockage
entre écriture du document et publication de la référence courante.
