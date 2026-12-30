# C05o — Présentation située des diagnostics

30 décembre 2026 — API expérimentale. Le [reçu](../receipts/c05o-2026-12-30.json) et la [PR nº 38](https://github.com/ThomasValbret/noyau-universel/pull/38) décrivent les exécutions effectivement obtenues. Base KEEP : `e04403d13ae0b02528ce49c73c0e28b7fb48ca2f`.

## Une frontière avant le rendu

[C05n](C05N_INSPECTION_CAUSALE.md) expose un diagnostic interne. C05o en construit une **nouvelle valeur ne contenant que les informations explicitement divulguées**. Ne jamais transmettre le rapport brut au navigateur puis masquer ses champs dans le CSS. Le rendu joueur n'accepte que `SituatedInspection` ; le diagnostic développeur C05n reste séparé.

`noyau.admission_visibility` contient les déclarations, leur liaison locale et la projection. `noyau.situated_presentation` ajoute l'export borné et le texte de terminal. Aucun moteur historique n'est modifié ; lecture, projection et rendu ne modifient ni admission, ni connaissance, ni ressource. Python standard, sans GPU ni navigateur.

L'hôte de confiance choisit le destinataire effectif (individu incarné, rôle et contexte), les occurrences auxquelles il a accès et les faits qu'il peut recevoir. Le nom d'un rôle ne donne aucun droit implicite. **Droit de consulter, information effectivement disponible et vérité du monde sont trois questions distinctes.** Une permission ne délivre pas un message encore en transit et ne confirme pas une inspection ancienne. C05o ne calcule pas ces permissions ou connaissances : il applique leur décision explicite.

## Convention de divulgation

`bind_disclosure(report, audience, ...)` lie les déclarations à **ce rapport exact**, puis `project_situated(report, binding, audience=...)` construit la vue publique. La liaison est un objet interne qui conserve son rapport ; elle ne doit jamais être envoyée au destinataire. Une autre vue, même issue du même propriétaire, ou un autre destinataire, exige une nouvelle liaison. Ce contrôle évite un réemploi accidentel : **ce n'est ni une authentification, ni un bac à sable Python**.

Par défaut, aucune demande, alternative, condition, date ou phase n'est communiquée. Un rôle nommé `administrator` ne reçoit pas davantage. Le profil de jeu peut conserver une configuration de champs réutilisable, mais la lie explicitement aux occurrences et connaissances de chaque instantané. Aucune union automatique de rôles ni hiérarchie universelle n'est imposée.

| Déclaration | Portée exacte |
| --- | --- |
| `RequestGrant(activity, activity_rank, request_serial, alias, fields=(), candidates=())` | Autorise l'existence de cette occurrence d'attente et son alias ; aucun autre champ par défaut. |
| `CandidateGrant(candidate, alias, fields=())` | Autorise l'existence de cette option dans une demande autorisée, sans révéler les autres options. |
| `ConditionGrant(condition, alias, fields=())` | Autorise une ligne du contexte effectivement enregistré par C05n. Aucun justificatif absent du rapport n'est relu dans le monde. |
| `PublicLabel(kind, key, label)` | Autorise un libellé public typé pour une identité ou un motif ; n'autorise pas les autres données de cet objet. |
| `header=(...)` | Autorise seulement `phase` et/ou `at`. Pas de révisions, compteurs globaux, sceau ou politique interne. |

Les listes sont des tuples/listes explicites, détachées et bornées. Les types non canoniques, doublons, occurrences étrangères, champs inconnus et jokers sont refusés. Une extension future du diagnostic ne devient donc pas automatiquement visible. Les rangs et numéros de sélection restent côté hôte ; ils ne sont pas exportés et ne deviennent pas des ordres exécutables.

### Champs de demande

Chaque nom est une permission indépendante : `operation`, `status`, `reason`, `queued_at`, `waiting_ticks`, `priority`, `effective_priority`, `not_before`, `start_before`, `prerequisites`, `gates`, `means`, `blockers`, `failed_stage`, `failed_at`.

Les champs d'alternative sont `examination`, `selected`, `means`, `gates`, `blockers`. Pour montrer un résultat de décision, une recherche ou ses obstacles, la phase du rapport doit aussi être autorisée. Un démarrage seulement préparé ne peut ainsi être présenté sans sa mention « préparation non adoptée ». Autoriser cette phase constitue bien une divulgation, notamment pour une passe globalement refusée.

`reason` ne livre pas le code libre brut : il faut une correspondance `PublicLabel("reason", code, libellé)`. Sans cette correspondance, sa valeur est `None`, signifiant « aucun libellé transmis », pas « aucune cause ». La même règle vaut pour les codes d'obstacles et les raisons d'invalidation. Les textes métier peuvent contenir des identifiants ; aucun repli sur leur texte brut n'est permis.

### Références et obstacles

Afficher une demande n'autorise pas tous ses prérequis, outils ou détenteurs. Les références sont intersectées avec les alias explicitement accordés. Les demandes et conditions autorisées fournissent leurs propres alias aux références ; les autres identités nécessitent `PublicLabel`.

On peut communiquer la catégorie « équipement occupé » sans nommer l'équipement ou son détenteur. Les résumés identiques sont dédupliqués et triés **après** projection : la quantité et l'ordre des obstacles cachés ne sont pas rendus. Les noms de sujets dont le type n'est pas reconnu sont omis, jamais devinés.

Les demandes, alternatives, conditions et références sont rangées selon leurs alias publics. Cet ordre d'affichage n'est pas l'ordre de préférence ou d'arbitrage du moteur. Il n'y a pas de ligne « activité secrète », de compteur d'éléments cachés ni de trou dans une numérotation interne. Un alias partagé volontairement par plusieurs identités est un résumé, pas une preuve d'identité ; utiliser des alias distincts lorsque la distinction compte.

**Toutes les listes sont explicitement partielles.** Une liste vide signifie qu'aucune référence n'est communiquée, pas que le travail ne demande rien ou qu'aucun obstacle n'existe. Une ligne entière non autorisée est omise ; une information inconnue réellement communiquée conserve sa valeur `None`. Une condition périmée ne devient pas fausse.

### Champs de justificatif

Permissions indépendantes : `status`, `value`, `observed_at`, `available_at`, `recorded_at`, `valid_from`, `valid_until`, `age_ticks`, `source`, `reference`, `subject`, `context`, `basis`, `invalidation_reason`, `invalidated_at`.

L'âge peut être visible sans la source, ou la source sans les dates. `source`, `reference`, `subject`, `context` utilisent des `StableId` comme clés internes de leurs alias ; `basis`, `reason`, `activity`, `condition`, `stage` utilisent des chaînes. Les identifiants de provenance, d'horloge et de contexte ne sont jamais repris par défaut. Un champ autorisé dépourvu de valeur ou de libellé transmet `None` ; le nom du champ en précise le sens. Omettre le champ signifie qu'il n'a pas été communiqué.

L'export conserve les entiers comme chaînes décimales exactes. Les dates sont les tics du diagnostic, pas une nouvelle horloge publique : l'application doit fournir son unité/localisation autorisée. Sans permission `at`, aucune date globale n'est exportée. La vue ne se prétend pas courante : elle décrit un instantané. Si l'âge d'une information doit être visible, il faut autoriser ses dates/son âge, pas lui en inventer.

## Exemple technique autonome : statut et cause résumée sans détenteur

Ces exemples sont des fixtures de contrat, pas des scénarios de jeu.

```python
from noyau.activities import ActivityDefinition, Stage
from noyau.activity_group import ActivityGroup
from noyau.activity_dispatch import ActivityDispatch, DispatchPolicy
from noyau.exclusive import ExclusiveBook, ReusableMeans
from noyau.exclusive_activities import ExclusiveActivityGroup
from noyau.resource_actions import ResourceState
from noyau.contracts import StableId
from noyau.temporal import Clock
from noyau.admission_inspection import inspect_plan
from noyau.admission_visibility import RequestGrant, PublicLabel, bind_disclosure, project_situated, situated_document
from noyau.situated_presentation import render_situated

sid = lambda name: StableId("situated-demo", name)
clock = Clock(sid("clock"), sid("epoch"))
means = sid("private-means")
group = ExclusiveActivityGroup(ActivityGroup(clock, ResourceState(None, None)),
                               ExclusiveBook([ReusableMeans(means)]))
handles = []
for name in ("private-A", "private-B"):
    added = group.prepare_add(name, ActivityDefinition("fixed", clock,
                              [Stage("done", clock.duration(3))]), means=[means])
    assert added.accepted
    group, handle = group.commit(added), added.handle
    handles.append(handle)
owner = ActivityDispatch(group, DispatchPolicy("fifo", "bypass"))
for handle in handles:
    owner = owner.commit(owner.prepare_enqueue(handle))
report = inspect_plan(owner.prepare_dispatch())
row = report.rows[1]
# Only this waiting occurrence, status and a coarse obstacle category are shared.
grant = RequestGrant(row.activity, row.activity_rank, row.request_serial,
                     "Demande visible", ("status", "blockers"))
policy = bind_disclosure(report, "operateur-local", requests=[grant], header=["phase"],
                        labels=[PublicLabel("reason", "busy_means", "Equipement occupe")])
view = project_situated(report, policy, audience="operateur-local")
public = situated_document(view)["view"]
assert public["header"] == {"phase": "prepared"}
assert public["requests"][0]["fields"]["status"] == "waiting"
assert public["requests"][0]["fields"]["blockers"] == [{"code": "Equipement occupe"}]
text = render_situated(view)
assert "private-A" not in text and "private-B" not in text and "private-means" not in text
assert owner.group.read(handles[0]).mode == "ready"  # inspection, not adoption
```

## Exemple technique autonome : ancienneté sans identité de source

```python
from noyau.activities import ActivityDefinition, Stage
from noyau.activity_group import ActivityGroup
from noyau.activity_dispatch import ActivityDispatch, DispatchPolicy
from noyau.assignment_dispatch import AssignmentQueue
from noyau.condition_dispatch import ConditionedAssignments
from noyau.conditions import ConditionEvidence, EvidenceSource
from noyau.contracts import StableId, Origin
from noyau.temporal import Clock
from noyau.exclusive import ExclusiveBook
from noyau.exclusive_activities import ExclusiveActivityGroup
from noyau.resource_actions import ResourceState
from noyau.admission_inspection import inspect_waiting
from noyau.admission_visibility import ConditionGrant, bind_disclosure, project_situated, situated_document

sid = lambda name: StableId("situated-demo", name)
clock = Clock(sid("clock"), sid("epoch"))
group = ExclusiveActivityGroup(ActivityGroup(clock, ResourceState(None, None)), ExclusiveBook([]))
added = group.prepare_add("task", ActivityDefinition("fixed", clock, [Stage("done", clock.duration(3))]))
group = group.commit(added)
owner = ConditionedAssignments(AssignmentQueue(ActivityDispatch(group, DispatchPolicy("fifo", "bypass"))))
owner = owner.commit(owner.prepare_enqueue(added.handle, gates=["admit"]))
source = EvidenceSource("declaration", Origin("input", sid("private-source"), sid("private-input")),
                        sid("private-reference"), sid("private-subject"), sid("private-context"),
                        clock.instant(0), clock.instant(0))
owner = owner.commit(owner.prepare_record(ConditionEvidence("admit", True, source,
                                                            clock.instant(0), clock.instant(2))))
owner = owner.commit(owner.prepare_advance(clock.instant(2)))
report = inspect_waiting(owner)
policy = bind_disclosure(report, "role-local", conditions=[
    ConditionGrant("admit", "Inspection", ("status", "age_ticks"))])
public = situated_document(project_situated(report, policy, audience="role-local"))["view"]
assert public["conditions"] == [{"alias": "Inspection", "fields": {"status": "expired", "age_ticks": "2"}}]
assert public["requests"] == []  # no authority to reveal the waiting activity
assert "private-source" not in str(public)
```

## Garantie testée et limites

La propriété visée est relative aux valeurs explicitement divulguées : **à politique publique et valeurs divulguées égales, modifier les autres champs d'un diagnostic ne doit changer ni ses données publiques ni son texte**. Les tests comparent des mondes avec demandes et sources cachées différentes, des restaurations et des variations synthétiques de compteurs, ordre et multiplicité. La référence attendue de l'oracle est un document littéral calculé séparément, sans appeler le filtre de production pour décider de son contenu.

Cela ne signifie pas qu'un joueur ne peut rien déduire. Afficher qu'une tâche attend communique une conséquence réelle, même si sa cause reste cachée. Une politique de jeu doit autoriser ou non cette conséquence. C05o ne masque pas les effets matériels du monde ni les autres écrans. Les temps CPU, la cadence des rafraîchissements, tailles des messages dans d'autres canaux et erreurs du générateur de permissions sont hors de cette garantie. Les exceptions internes et rapports bruts ne doivent pas être transmis au joueur.

L'hôte doit vérifier ses permissions et connaissances actuelles avant une nouvelle projection. Il peut utiliser `is_current` de C05n en interne, mais afficher son changement après chaque écriture cachée créerait un canal supplémentaire. Préférer une cadence publique ou comparer seulement les valeurs publiques. Le filtre ne fait aucun appel au monde pour cela.

Retirer un droit ne peut pas faire oublier une copie déjà communiquée. La vue ancienne demeure une valeur ; ne pas la réutiliser dans le cache d'un autre destinataire. Aucun historique de vues ou format de sauvegarde de permission n'est imposé. Après chargement, recalculer les permissions à partir des propriétaires compétents et reconstruire la liaison. Les acquis matériels ne sont pas altérés.

`DisclosureLimits` borne les déclarations et le nombre de valeurs publiques produites ; les définitions C05n bornent déjà le diagnostic source. La construction parcourt encore les lignes sources pour les indexer. L'export codec et le rendu texte ne voient que la vue publique et possèdent leurs propres limites. Une limite échouée ne produit pas de vue partielle et n'invalide pas une commande du monde. Ce n'est pas une garantie de coût constant ou de temps réel. Aucun benchmark publié n'est relancé.

Voir le [plan](PLAN_C05O_ET_SUITES.md) et le [catalogue](../catalogue/c05o.json). Une interface, une politique métier correcte, l'authentification réseau et le plaisir humain restent à éprouver dans les applications.
