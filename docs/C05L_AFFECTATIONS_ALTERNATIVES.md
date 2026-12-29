# C05l — Affectations alternatives compatibles

29 décembre 2026 — profil expérimental `0.1.0a31`.

## Ce qui devient possible

[C05k](C05K_AFFECTATION_ET_ATTENTE.md) choisit quelles demandes démarrent, mais chaque activité y possède un ensemble de moyens fixé. C05l permet de fournir plusieurs ensembles complets, explicitement autorisés par l'application, et de retenir le premier actuellement admissible selon l'ordre choisi. Un ensemble peut représenter un poste et une équipe, un outil et un emplacement, ou une seule identité. Le noyau ne connaît pas ces métiers.

La convention est volontairement utilisable sans solveur général : **ordre des demandes C05k, puis ordre des alternatives de chaque demande**. La compatibilité et la préférence sont des entrées, pas des propriétés inférées des noms. Aucun produit cartésien de travailleurs et d'outils n'est construit implicitement. La granularité de chaque moyen reste indépendante de son graphisme et du détail des autres moyens.

| Composant | Responsabilité | Indépendance |
| --- | --- | --- |
| `noyau.assignments` | Définitions et recherche passive bornée sur un registre de moyens | Pas d'horloge, activité, stock, rendu ou sauvegarde |
| `noyau.assignment_dispatch` | Choix et démarrage/reprise adoptés avec la file, les ressources et les effets | Adaptateur facultatif aux moteurs C05i/k inchangés |
| `noyau.assignment_state` | Reprise cohérente de la file et de ses alternatives | Enveloppe facultative ; format C05k imbriqué inchangé |

Ce lot ne fournit ni modèle de compétence, ni consentement, ni droit, ni présence physique, ni transport. Une condition peut les représenter seulement si le jeu l'établit explicitement. Les recettes, quantités, rendements, règles d'effet et politiques de pause ne changent pas en fonction du candidat. Une substitution qui doit modifier ces propriétés demande une composition explicite supplémentaire.

## Déclarer les choix

`AssignmentOption(id, means, gates=())` contient un identifiant de configuration, un ensemble complet de moyens nommés et des conditions propres à ce candidat. L'ordre des moyens est canonique ; leur ordre interne n'est pas une préférence. `AssignmentOptions([...])` conserve en revanche l'ordre des candidats fourni par l'application. Les identifiants de candidat sont uniques dans cette liste et ne départagent pas les choix lexicalement.

Déclarer `(équipe-A, outil-A)` puis `(équipe-B, outil-B)` n'autorise pas `(équipe-A, outil-B)`. Les conditions de candidat doivent toutes être déclarées vraies. Faux et inconnu restent distincts ; aucune information supplémentaire n'est recherchée pendant cette lecture.

Un candidat sans moyen est autorisé **seulement lorsqu'il est explicitement déclaré**. Il signifie que cette configuration n'exige aucun moyen exclusif, pas que le moteur peut ignorer une exigence gênante.

Les définitions sont immuables et détachent les listes reçues. Le profil impose des limites structurelles, dont au plus 64 alternatives par demande, 128 moyens et 64 conditions par alternative. Ces bornes sont des conventions d'implémentation, pas des capacités matérielles mesurées. Le propriétaire composé ajoute des limites hôtes sur les alternatives et références conservées au total.

## Rechercher sans prendre

`select_assignment(book, alternatives, gates=None, held=None, max_checks=4096)` retourne :

| Résultat | Signification |
| --- | --- |
| `selected` | Premier ensemble admissible de la liste à cet état ; pas encore acquis |
| `unavailable` | Tous les candidats déclarés ont été examinés et sont actuellement exclus |
| `incomplete` | Le budget ne permet pas de trancher la question ; ce n'est pas une absence de solution |

Le résultat expose les candidats examinés, leurs causes d'exclusion, l'éventuel choix, les sondages consommés et les candidats non examinés. Une sélection répond à la question « premier admissible », sans prétendre avoir examiné toute la liste.

Un sondage compte par candidat, plus un par moyen et condition déclarés de ce candidat. Un candidat est examiné entièrement ou pas du tout. Cette métrique borne les sondages de recherche, pas toutes les instructions Python : validation des déclarations, lecture des contraintes communes, tri des demandes et copies de références restent distincts et bornés par les limites structurelles. Les déclarations de conditions pertinentes sont validées avant la recherche.

Les motifs comprennent moyen absent, désactivé, déjà détenu avec son détenteur, condition refusée ou inconnue, et ensemble conservé incompatible. Lire ne réserve rien, n'appelle aucun effet et ne sérialise aucun état. Plusieurs lectures peuvent donc sélectionner le même moyen libre ; seule une adoption permet de le détenir.

```python
from noyau.contracts import StableId
from noyau.exclusive import ExclusiveBook, ReusableMeans
from noyau.assignments import AssignmentOption, AssignmentOptions, select_assignment

first = StableId("demo", "first")
second = StableId("demo", "second")
book = ExclusiveBook([ReusableMeans(first), ReusableMeans(second)])
acquire = book.prepare_acquire("existing-owner", [first])
book = book.commit(acquire)
options = AssignmentOptions([
    AssignmentOption("preferred", [first]),
    AssignmentOption("fallback", [second]),
])
limited = select_assignment(book, options, max_checks=2)
assert limited.status == "incomplete"  # premier exclu, second pas encore examiné
result = select_assignment(book, options, max_checks=4)
assert result.selected.id == "fallback"
assert result.examined[0].blockers[0].holder == "existing-owner"
assert book.read(second).available  # la recherche n'a rien acquis
```

La disponibilité ne prouve pas l'acceptation d'une recette ou d'une règle d'effet. Une limite du registre peut aussi empêcher l'acquisition effective. Ces admissions sont contrôlées par l'opération composée, sans être transformées en propriétés physiques des moyens.

## Choisir et démarrer ensemble

`AssignmentQueue(dispatch, limits=AssignmentLimits(...))` ajoute les alternatives au propriétaire C05k. L'application adopte seulement cette valeur extérieure ; elle ne publie pas séparément la file, le groupe intérieur, les stocks ou le registre de moyens.

`prepare_enqueue(handle, alternatives=None, **request)` reprend les priorités, prérequis, conditions communes et fenêtres de C05k. `alternatives=None` conserve une demande ordinaire avec son ensemble fixé. Fournir des alternatives autorise explicitement le remplacement de cet ensemble lors du démarrage ou de la reprise, pas lors de la simple mise en attente.

`prepare_options(ticket, alternatives)` change les préférences d'une occurrence en attente sans réinitialiser son âge, son rang ou sa fenêtre. Une ancienne proposition de choix devient périmée. Retirer puis remettre une demande en attente crée au contraire un nouveau ticket C05k.

`read(ticket, max_checks=...)` expose les contraintes communes et, lorsqu'elles sont satisfaites, la recherche d'alternatives. `eligible` n'est pas une promesse de démarrage : les matières et effets ne sont pas exécutés à la lecture. `incomplete` reste visible, et les candidats exclus conservent leurs motifs.

`prepare_dispatch(max_requests=..., max_checks=..., max_events=...)` effectue une passe :

1. Vérifier les budgets de demandes et de jalons initiaux avant les règles d'effet.
2. Suivre l'ordre C05k choisi ; les fenêtres, dépendances et conditions communes précèdent les alternatives.
3. Rechercher un ensemble sur l'état candidat laissé par les succès précédents, avec un budget partagé de sondages.
4. Préparer la nouvelle exigence de moyens, leur acquisition entière et le démarrage/reprise via C05i.
5. Proposer la publication commune des décisions et des états résultants.

La priorité entre demandes est distincte de la préférence entre moyens. La politique stricte ou de contournement reste celle de C05k. Une demande bloquée ne garde pas une partie de son ensemble. Une demande expirée ne recherche rien et ne change pas la configuration du travail suspendu.

### Refus, budget et résultat candidat

Un refus métier de matière ou d'effet laisse la demande en attente sans publier sa nouvelle configuration. Il ne fait pas essayer chaque autre ensemble : la recette et l'effet sont identiques pour tous les candidats dans ce profil. Cette convention évite des rappels opportunistes d'une même règle. Les autres demandes sont traitées selon la politique stricte ou de contournement.

Un épuisement du budget de recherche est différent : **toute la passe est refusée**, même après des démarrages préparés. Le résultat ne contient ni état adoptable ni décisions de démarrage présentées comme acquises. Les évaluations de recherche restent disponibles comme diagnostics de cette tentative. Des règles pures ont pu être évaluées avant ce refus tardif ; aucun effet extérieur ne doit leur être confié. Une exception annule de même la préparation complète.

Les conditions et la configuration sont vérifiées à cette frontière, pas garanties pour tout le futur. Une priorité ne préempte pas le travail actif, un changement de condition ne le suspend pas automatiquement, et une avance temporelle n'arbitre pas secrètement. Il n'y a pas de démarrage rétroactif.

### Pause et substitution

Une pause qui conserve son ensemble ne peut sélectionner que ce même ensemble entier, en réutilisant son ticket. Le nom du détenteur ne suffit pas à reconnaître son autorité. Une autre combinaison, même partiellement commune, reste exclue : il faut une libération explicite avant un échange.

Une pause avec libération peut reprendre avec un autre candidat explicitement fourni. Le travail acquis et les matières engagées restent inchangés jusqu'aux règles normales des jalons. Le choix ne réinitialise pas la progression et ne modifie pas le taux. Un taux nul n'est toujours pas une pause ; le travail actif conserve ses moyens.

Après démarrage, l'offre temporaire disparaît de la file. **L'ensemble effectivement retenu demeure dans les exigences du groupe**, avec sa politique de pause. Un futur ordre de reprise sans alternatives reprend cet ensemble, pas une préférence oubliée. Le libellé de candidat reste un diagnostic facultatif du plan ; aucun historique obligatoire des choix n'est ajouté.

## Exemple composé autonome

Les durées et quantités de travail ci-dessous sont des paramètres de contrat abstraits, pas un modèle métier ou des mesures de productivité.

```python
from noyau.activities import ActivityDefinition, Stage
from noyau.work import WorkDefinition, WorkStage
from noyau.activity_group import ActivityGroup
from noyau.activity_dispatch import ActivityDispatch, DispatchPolicy
from noyau.assignment_dispatch import AssignmentQueue
from noyau.assignments import AssignmentOption, AssignmentOptions
from noyau.assignment_state import export_assignments, restore_assignments
from noyau.contracts import StableId
from noyau.exclusive import ExclusiveBook, ReusableMeans
from noyau.exclusive_activities import ExclusiveActivityGroup
from noyau.resource_actions import ResourceState
from noyau.temporal import Clock

clock = Clock(StableId("demo", "clock"), StableId("demo", "epoch"))
m0, m1 = StableId("demo", "m0"), StableId("demo", "m1")
group = ExclusiveActivityGroup(ActivityGroup(clock, ResourceState(None, None)),
                               ExclusiveBook([ReusableMeans(m0), ReusableMeans(m1)]))
a = group.prepare_add("A", WorkDefinition("work", clock, "u", [WorkStage("done", 10)]),
                      means=[m0], rate=2)
group, ha = group.commit(a), a.handle
b = group.prepare_add("B", ActivityDefinition("fixed", clock, [Stage("done", clock.duration(3))]), means=[m0])
group, hb = group.commit(b), b.handle
queue = AssignmentQueue(ActivityDispatch(group, DispatchPolicy("fifo", "bypass")))
choices = AssignmentOptions([AssignmentOption("prefer-m1", [m1]), AssignmentOption("then-m0", [m0])])
proposal = queue.prepare_enqueue(ha, choices)
queue = queue.commit(proposal)
queue = queue.commit(queue.prepare_enqueue(hb))  # demande fixe ordinaire
plan = queue.prepare_dispatch()
assert [r.outcome for r in plan.decisions] == ["started", "started"]
assert queue.group.read(ha).mode == "ready"  # état vivant encore intact
queue = queue.commit(plan)
assert queue.group.requirements["A"].means == (m1,)
advance = queue.dispatch.prepare_group(queue.group.prepare_advance(clock.instant(3)))
queue = queue.commit(queue.prepare_update(advance))
assert queue.group.read(hb).mode == "completed"
assert queue.group.read(ha).acquired == 6
saved = export_assignments(queue)
loaded = restore_assignments(saved)
queue = loaded.queue
advance = queue.dispatch.prepare_group(queue.group.prepare_advance(clock.instant(5)))
queue = queue.commit(queue.prepare_update(advance))
assert queue.group.read(loaded.handles["A"]).mode == "completed"
assert queue.group.means.leases == {}
```

Les commandes ordinaires de priorité, condition, retrait et annulation passent par `queue.prepare_update(queue.dispatch.prepare_...)`. Les commandes du groupe suivent le même raccord, comme l'avance de l'exemple. Préparer directement une passe C05k alors que des alternatives existent n'est pas un chemin de contournement : son adoption extérieure est refusée par `use_assignment_dispatch`. L'hôte doit toutefois utiliser la bonne opération dès la préparation, car un calcul intérieur peut déjà évaluer des règles pures.

## Reprise facultative et conservation

`export_assignments` conserve le C05k complet, sans changer son format, et ajoute le mode d'affectation de chaque demande courante. Une ligne explicite avec `options=null` distingue une demande fixe d'un enregistrement manquant. Les alternatives gardent leur préférence ; les identités internes et conditions sont canoniques.

`restore_assignments` vérifie les limites du receveur, les correspondances activité/ticket, les modes complets et les champs. Il reconstruit les références locales sans choisir, prendre un outil ou rappeler un jalon. Un moyen absent ou une condition inconnue ne sont pas réparés au chargement. Les disponibilités sont réévaluées seulement lors d'une nouvelle recherche explicite.

La configuration déjà adoptée est dans le groupe C05j imbriqué, avec les stocks, réservations, progressions et moyens réellement détenus. Les alternatives futures restent associées aux demandes encore présentes. Sauvegarder seulement l'ancien propriétaire C05k perdrait ces alternatives : l'application utilise l'enveloppe extérieure lorsqu'elle souhaite les conserver.

`keep_waiting=False` abandonne seulement les demandes dans la copie exportée. Cela n'annule pas les activités suspendues et ne libère pas leurs engagements. Pour abandonner également ces intentions, composer explicitement le retrait de la file puis l'abandon C05j, avec une seule adoption finale. Le format n'est pas un stockage durable, une authentification ou une preuve de tout l'historique absent.

## Limites de décision et de coût

Le premier choix admissible n'est pas un optimum global. Si A préfère un poste également nécessaire à B, A peut le prendre et faire attendre B même si A possède une autre possibilité. Inverser les préférences de A peut permettre les deux démarrages : c'est une autre décision d'entrée, pas une optimisation cachée. Un test explicite conserve ce contre-exemple.

La recherche parcourt seulement les candidats nécessaires jusqu'au premier admissible ou au budget. Les lectures ne calculent pas les produits ; les passes ne parcourent aucun tic. L'enregistrement de définitions, la vérification des contraintes communes et le tri de la file ont leurs propres coûts. Les écritures et démarrages successifs copient encore des tables de références ; la passe n'est pas annoncée de coût constant et les budgets ne sont pas une garantie de temps réel.

Aucune mesure de performance existante n'est relancée pour ce lot. Les tests contrôlent les compteurs d'effort et les frontières, pas un chronomètre. La qualification CPU sur Chromebook/ARM64 reste ouverte. Le code est Python standard, sans GPU ni navigateur ; les points d'adaptation internes C05i/k sont isolés dans ce module expérimental et couverts par les tests de composition.

## Preuves et suite

Le [reçu](../receipts/c05l-2026-12-29.json) épingle les exécutions acquises et la [PR nº 35](https://github.com/ThomasValbret/noyau-universel/pull/35) porte la validation de la tête finale puis de la fusion. Les tests portent sur des cas abstraits, pas sur l'exemple de jeu du compte rendu. Voir le [plan C05l et ses suites](PLAN_C05L_ET_SUITES.md) et le [catalogue](../catalogue/c05l.json).
