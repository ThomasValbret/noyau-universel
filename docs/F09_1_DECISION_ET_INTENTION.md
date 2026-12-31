# F09.1 — Décider à partir d'une vue limitée

[Déc* — LOGICAL_DELEGATION] Front D, profil expérimental E `limited-view-decision/v1`.
[O] Implémentation et essais dans le [reçu](../receipts/f09-1-2026-12-31.json).
[Coordination](FRONTS_ET_CONVERGENCES.md) · [Famille](families/F09-agents.md) ·
[Exemple exécutable](../examples/limited_decision.py).

## Décider et publier

`decide(control, policy, view, at=..., budget=...)` est une fonction pure.
Seuls `noyau.contracts` et `noyau.temporal` sont importés en plus de la
bibliothèque standard. L'hôte appelle la fonction sur changement utile ou
échéance. Il sérialise par agent les opérations suivantes.

1. Régler les faits antérieurs et les entrées de cette date dans l'ordre du
   profil. Obtenir la vue autorisée pour ce destinataire et fixer la politique.
2. Calculer. Avant publication, vérifier que le contrôle, la politique, les
   liaisons de cibles et la révision du fournisseur sont encore courants.
   En cas de changement, écarter le calcul. Ne pas boucler au même tic.
3. Installer ensemble `decision.control` et la décision locale, y compris
   l'attente ou l'incomplétude. Seule `decision.proposal`, si présente, peut
   ensuite être transmise au destinataire autorisé. Les motifs et les
   préférences restent privés. Un refus extérieur ne réarme pas le contrôle.

Recalculer sur les mêmes entrées reproduit la valeur. Rejouer un ancien
contrôle ne protège ni des doublons ni de deux rédacteurs concurrents.
L'hôte conserve le dernier contrôle installé pour chaque identité non
réaffectée. Aucune transaction entre propriétaires, file ou reprise F15.

## Vue, politique et motifs

- `DecisionView` porte l'agent, le fournisseur, la révision de la projection,
  la date observée, la disponibilité, la fin de validité exclusive et la
  complétude **du périmètre autorisé**. Le fournisseur garantit la cohérence
  et la fraîcheur de cette révision. F09 ne peut détecter seul sa révocation.
- Une horloge F01 déclarée par l'hôte, tics logiques entiers, sans cadence
  imposée. `observed_at <= available_at <= at < valid_until` pour choisir.
  Aucune conversion implicite. Un réveil indique une date utile à l'hôte.
  Une nouvelle information peut justifier une décision plus tôt, à une date
  strictement postérieure au dernier contrôle.
- Chaque `Candidate` contient une action, un rang unique non négatif et une
  préférence ordinale entière signée ou `None`. Le rang est fourni, indépendant
  des libellés, des identifiants et de l'ordre de parcours. Aucun droit,
  prix, point biologique ou rang de file ne découle de la préférence.
- `Policy(id, version, minimum, order)` rend éligibles les préférences au moins
  égales au seuil. `preference` maximise puis départage au plus petit rang.
  `rank` retient le plus petit rang éligible. Changer les règles exige une
  politique ou une version distincte. Aucune promesse d'équité entre agents.
- Identités F00, entiers signés sur 64 bits hors booléens, version positive,
  révision et budget non négatifs. Au plus 1 024 candidats, 16 paramètres
  nommés uniques par action, tuples immuables. Ce sont des bornes du profil.
  La construction de la vue valide toute la liste. Une décision sur vue
  construite examine au plus le budget en candidats, en un passage sans tri.

| Résultat et motif, dans l'ordre de contrôle | Fait et suite |
| --- | --- |
| `refused / date_not_advanced` | Date antérieure ou déjà adoptée. Contrôle inchangé. |
| `wait / not_available` | Aucune évaluation. Réveil à la disponibilité. |
| `incomplete / expired_view` ou `partial_view` | Obtenir une nouvelle vue. |
| `wait / no_candidates` | Liste autorisée complète et vide. |
| `incomplete / candidate_budget` | Budget inférieur à `required`. Zéro examen, aucune impossibilité déduite. |
| `incomplete / unknown_preference` | Premier rang rencontré sans préférence connue, même après un bon candidat. |
| `wait / below_minimum` | Maximum observé dans `preference`, sous le seuil. |
| `intent / selected` | Rang et préférence retenus, politique, source, révision, date, budget et nombre examiné consultables. |

Sur liste vide ou sous le seuil, réexaminer au changement ou à l'expiration.
Pour les autres résultats sans `wake_at`, attendre une entrée utile à une date
strictement ultérieure. Le manque de budget ne provoque aucun réessai.
Les types invalides, horloges incompatibles, vues d'autrui, fenêtres invalides
ou rangs dupliqués lèvent `TypeError` ou `ContractError` avant tout effet.

## Note de passage V / D / F06

**V ou F08 → D.** [O] La [version V éprouvée ci-dessous](https://github.com/ThomasValbret/noyau-universel/blob/eefe17cdb22679e4a7d48eb582568def35d3e786/docs/F07_1_RESERVE_FONCTIONNELLE.md)
réserve la valeur interne à V. Exemple de conversion hôte v1 pour une action
d'apport envisagée pour [X1](https://github.com/ThomasValbret/noyau-universel/blob/116004f85828c4597b8124682d1f424a982888bc/docs/X1_APPORTS_ACTIVITES.md).
Le profil attribue 1 au besoin divulgué vrai, 0 au faux et `None` à
l'inconnu. Son seuil est 1. Ces valeurs sont conventionnelles. Pour un signal immédiat au tic t, observation et disponibilité à t,
expiration à t + 1 si représentable, sinon refuser cette conversion. Revalider
la même instance, date, révision et permission avant transmission, même à t.
Ne pas transmettre de valeur cachée par le rang ou la liste des candidats.
V désactivé autorise un autre profil explicite. V requis indisponible impose
une vue incomplète ou un arrêt. F09 n'importe pas V et ne calcule aucune physiologie de secours.

**D → F06.** `Proposal(agent, at, valid_until, action)` identifie une tentative
par le couple (agent, date F01), unique dans le flux sérialisé ci-dessus.
`Action(target, occurrence, operation, parameters)` désigne le destinataire,
l'occurrence exacte visée et l'opération. Son schéma hôte fixe unités et
domaines des paramètres entiers. Rejeter une opération ou une unité inconnue.
La validité limite la soumission, sans fixer de délai de fin. L'hôte vérifie
mandat, date et occurrence, puis demande l'admission. Aucun nom de remplacement.

[O] Le [raccord de test](../tests/test_decisions_dispatch.py) lie la paire
(cible, occurrence) à un vrai `ActivityHandle` et soumet immédiatement
`enqueue` sans paramètres à [C05k](C05K_AFFECTATION_ET_ATTENTE.md) de
`6e9098523bc1e6a8555442a720b3059f8af40c22`. Le ticket adopté atteste la mise
en attente. Seul l'arbitrage adopté démarre ici l'activité et prend les moyens.
Un doublon ou une référence étrangère laisse le propriétaire intact.
C05l conserve le choix des alternatives. Aucun adaptateur général livré.

**Exemple conceptuel, non simulé.** Un contrôleur demande l'inspection d'un
lot sur la base d'un avis accessible. Une seconde inspection peut viser le
même lot après remplacement de l'ordre de travail. Le premier compte rendu
concerne toujours le premier ordre. Un atelier ou une file de vérification
documentaire peuvent utiliser cette distinction.

**[R] F09.2.** Conserver une tentative en attente avec sa cible exacte,
puis associer à son acceptation le ticket et l'occurrence d'exécution natifs.
N'appliquer un retour qu'au couple tentative et occurrence liée encore ouvert.
Un résultat tardif, répété ou étranger ne ferme aucune nouvelle intention.
Tester interruption et reprise avec références rétablies avant toute promesse
de persistance. F09.1 ne suit ni acceptation, ni progression, ni résultat reçu.

## Vérification optionnelle avec V

[O] Essai limité à la projection d'un signal réel. L'hôte de test associe
une révision locale de vue au signal conservé pour revalidation. Il ne
tronque jamais la révision Python de V en entier F00. Le scénario caché et
le scénario autorisé au même tic sont des calculs indépendants sans adoption.
Les paramètres sont des fixtures. Cet essai ne soumet rien à F06 et ne confirme aucun apport.

Depuis la racine, avec les deux objets Git disponibles, dans un répertoire
temporaire neuf, le bloc suivant utilise Python 3.12 ou 3.13.

```sh
d=$(mktemp -d)
git archive 1a6d5e2c206eade5ab92f10668dc603ea21982af noyau | tar -x -C "$d"
git archive eefe17cdb22679e4a7d48eb582568def35d3e786 noyau/functional_reserve.py | tar -x -C "$d"
(cd "$d" && python3 -S - <<'PY'
from noyau.contracts import StableId
from noyau.decisions import Action, Candidate, Control, DecisionView, Policy, decide
from noyau.functional_reserve import FunctionalReserve, ReserveProfile
from noyau.temporal import Clock

def ident(name):
    return StableId("fixture", name)

clock = Clock(ident("clock"), ident("origin"))
profile = ReserveProfile(ident("reserve"), ident("stream"), ident("unit"), clock, 8, 2)
owner = FunctionalReserve(profile, now=clock.instant(0), value=5, rate=1)
policy = Policy(ident("threshold"), 1, 1)
action = Action(ident("service"), ident("activity-7"), ident("enqueue"))

def project(control, signal, now, revision):
    score = None if signal is None else int(signal.needed)
    if signal is not None:
        assert signal.at == now and signal.reserve_id == profile.reserve_id
    view = DecisionView(control.agent, ident("desk"), revision, now, now,
                        clock.instant(now.ticks + 1), True, (Candidate(action, 0, score),))
    return decide(control, policy, view, at=now, budget=1)

initial = project(Control(ident("agent")), owner.signal(disclose=True), clock.instant(0), 0)
assert initial.reason == "below_minimum"
now = owner.advance(clock.instant(8)).after.now
assert now == clock.instant(3)
before = owner.read()
hidden = project(initial.control, owner.signal(), now, 1)
assert hidden.reason == "unknown_preference" and hidden.proposal is None
signal = owner.signal(disclose=True)
result = project(initial.control, signal, now, 2)
assert result.proposal.action == action and owner.read() is before
owner.change_rate(now, 0)
current = owner.signal(disclose=True)
assert current.at == signal.at and current.needed == signal.needed
assert current.revision != signal.revision
outgoing = result.proposal if current == signal else None
assert outgoing is None
print(initial.reason, hidden.reason, result.status, "stale_revision")
PY
)
```
