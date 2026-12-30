# C05n — Inspection causale des demandes et décisions

30 décembre 2026 — API expérimentale. La [PR nº 37](https://github.com/ThomasValbret/noyau-universel/pull/37) et le [reçu](../receipts/c05n-2026-12-30.json) épinglent les exécutions, pas cette description.

## Une vue des calculs, pas un deuxième décideur

C05n donne une surface de lecture commune aux propriétaires [C05k](C05K_AFFECTATION_ET_ATTENTE.md), [C05l](C05L_AFFECTATIONS_ALTERNATIVES.md) et [C05m](C05M_CONDITIONS_DATEES.md). Elle réutilise leurs lecteurs et rapports : aucun nouvel arbitrage, productivité, diagnostic matériel ou calcul de vérité. Les anciens moteurs et formats ne changent pas.

`noyau.admission_inspection` construit des valeurs immuables. `noyau.admission_presentation`, facultatif, les projette en données ou en texte de terminal. Ni navigateur, ni GPU, ni fenêtre, ni bibliothèque externe. Le runtime historique n'importe pas ces adaptateurs. Les rapports peuvent être jetés après consultation.

## Quatre situations différentes

| Appel | Phase | Ce que cela prouve |
| --- | --- | --- |
| `inspect_waiting(owner)` | `reading` | Lectures indépendantes à la date courante. Deux demandes peuvent viser le même outil libre ; aucun gagnant n'est calculé. Matières et effets ne sont pas essayés. |
| `inspect_plan(plan)` sur un plan accepté | `prepared` | Décisions et recherches réellement calculées dans cette passe, mais pas encore adoptées. |
| `inspect_plan(plan)` sur un plan refusé | `refused` | Motif global et éventuelles recherches conservées. Toutes les lignes portent `not_published` : aucun préfixe de décision n'est publié. |
| `adopt_with_inspection(owner, plan)` | `adopted` | Le commit immuable exact a retourné son résultat et son rapport ensemble, sans réexécuter les effets. L'hôte doit encore publier cette paire comme valeur courante. |

Une phase n'est pas le mode actuel de l'activité. Un événement `started` peut avoir immédiatement achevé une activité à durée nulle. Ce n'est pas une affirmation qu'elle est encore en cours. Un rapport adopté n'atteste aucune écriture externe sur disque ou réseau.

`inspect_waiting(..., tickets=[...])` limite la sélection à des occurrences d'attente courantes. Une chaîne portant le même nom n'est pas un ticket ; un ticket étranger, périmé ou dupliqué est refusé. L'ordre demeure celui de la politique existante, pas celui des clics ou des noms. Les numéros exportés servent à identifier une ligne d'un instantané, jamais à autoriser une commande.

## Ce que contient une ligne

Identité d'activité, rang de son occurrence, numéro de demande, opération, dates de mise en attente et fenêtre de démarrage, priorité déclarée et effective, prérequis, conditions et moyens configurés. Les motifs et détenteurs sont copiés des lecteurs ou décisions réellement produits. Une lecture ne prévoit pas l'effet de la politique stricte sur les autres tâches : `ordered_wait` vient seulement d'une passe qui l'a effectivement calculé.

Les alternatives restent dans l'ordre déclaré. Chaque candidat est `eligible`, `blocked` ou `not_examined`. Une alternative non examinée ne reçoit aucun motif de rejet inventé. `selected` désigne le choix de la recherche, pas une acquisition assurée : l'activité peut ensuite être refusée faute de matière ou par une règle d'effet.

Dans une passe, les motifs peuvent décrire un état provisoire après les démarrages précédents. C05n les conserve tels quels : il ne relit pas le monde initial pour les reconstruire. Un détenteur apparu au début de la passe reste donc correctement attribué à la demande suivante. Si la passe entière est refusée, ces recherches restent des diagnostics non publiés, pas des faits matériels.

Un refus matériel expose le code et l'éventuel jalon présents dans la décision. Le rapport n'invente pas le déficit chiffré, l'objet à acheter, l'unique réparation possible ou la motivation d'un agent.

## Justificatifs : contexte et causes rapportées

Une table de conditions partagée conserve les états et dates de C05m, la source attribuée, le sujet, le contexte, l'enregistrement, l'invalidation et l'âge en tics de l'horloge déclarée. Une condition booléenne C05k/l sans provenance reste une déclaration sans âge inventé.

`current_context` correspond à une lecture ; `pass_context` aux témoins enregistrés par C05m ; `source_context` aux déclarations de la source C05k/l. Les références des lignes et des candidats relient ce contexte aux obstacles réellement rapportés. La présence d'un justificatif ne signifie pas qu'il a causé le choix : il peut appartenir à une alternative jamais examinée. Les rapports ne constituent ni une preuve contrefactuelle, ni une explication exhaustive du monde.

Si la passe s'est arrêtée avant de recueillir ses témoins, `conditions_complete=False` le conserve. L'inspecteur ne les reconstruit pas après coup. Une information expirée n'est toujours pas un fait faux ; source attribuée n'est toujours pas source authentifiée.

## Fraîcheur et conservation

`is_current(report, owner)` compare un sceau local avec l'autorité exacte. Un changement de date, de politique, de moyen ou de provenance peut rendre la vue ancienne. Un vrai non-changement conserve sa validité. Une autre autorité ou un chargement de sauvegarde ne récupère pas l'ancien sceau, même avec la même révision et les mêmes données.

Le rapport seul ne conserve ni propriétaire de simulation, ni ticket, ni règle, ni charge utile d'effet. Il peut conserver les petits justificatifs immuables qu'il montre. Le sceau est une marque locale sans pouvoir de commande, pas une signature. La vue ancienne reste inspectable avec sa date ; il ne faut pas la relabelliser comme courante. Les rapports n'ont pas besoin d'être sauvegardés pour reprendre le jeu : une nouvelle vue se construit après restauration du propriétaire existant.

`inspection_document(report)` fournit une copie de données versionnée, avec les compteurs en chaînes décimales exactes. Le codec existant contrôle la taille complète. Aucun import de rapport vers un propriétaire exécutable n'est fourni. Le document est un diagnostic, ni une sauvegarde, ni un justificatif authentifié, ni un ordre à exécuter. Son échec d'export n'affecte pas la simulation.

## Budgets et coût

`InspectionLimits` borne les demandes sélectionnées, le détail déclaré, les noms de conditions distincts et les vérifications d'affectation. Le détail compte une ligne, chaque prérequis/condition/moyen configuré et chaque option avec ses références. Ce contrôle précède la recherche passive. Le budget des vérifications est partagé par toutes les lectures ; une recherche interrompue reste `incomplete`, pas `unavailable`. L'inspection d'un plan ne refait aucune recherche et conserve les compteurs de la passe : `max_checks` limite la lecture, pas un calcul passé.

Une limite structurelle refuse le rapport entier, sans troncature silencieuse. Les définitions déjà admises bornent également la taille des motifs. Le tri de la politique peut encore parcourir la file complète, même pour une sélection ; le coût n'est pas annoncé constant ou strictement proportionnel aux seules lignes affichées. Aucun parcours par tic ni calcul par image n'est imposé. L'application peut réutiliser sa vue tant que `is_current` reste vrai.

`render_inspection` a une limite de caractères indépendante et n'exporte pas de JSON pour dessiner. Son profil terminal échappe les identifiants, caractères de contrôle et marques Unicode invisibles ; une interface peut fournir sa propre localisation. La construction des données portables a son budget de codec distinct. Aucun nouveau benchmark ni performance Chromebook/ARM64 n'est déduit des tests.

## Intégration dans une interface

L'hôte conserve le propriétaire courant. Il affiche une lecture, prépare une action sur ce propriétaire, peut montrer son rapport, puis adopte explicitement le résultat. Un refus ou un état périmé doit être présenté comme tel. L'inspection n'ajoute pas de boutons magiques, d'annulation rétroactive, de réservation à la lecture ou de réessai caché. Les commandes de priorité, retrait, pause, reprise et renouvellement restent celles des modules existants ; les tickets restent côté hôte.

**Ce profil est un diagnostic de l'autorité fournie, pas un filtre de connaissances joueur.** Sélectionner des demandes ne suffit pas à autoriser la divulgation de leurs détenteurs, conditions ou sources. L'application doit choisir ses informations visibles et expurger le rapport avant affichage à un rôle qui ne sait pas tout. Une politique de visibilité située reste un raccord séparé ; aucune vue omnisciente n'est imposée au jeu.

### Exemple technique autonome : lecture, préparation et adoption

Les noms, quantités et dates ci-dessous sont des fixtures de contrat, pas un scénario de jeu.

```python
from noyau.activities import ActivityDefinition, Stage
from noyau.activity_group import ActivityGroup
from noyau.activity_dispatch import ActivityDispatch, DispatchPolicy
from noyau.exclusive import ExclusiveBook, ReusableMeans
from noyau.exclusive_activities import ExclusiveActivityGroup
from noyau.resource_actions import ResourceState
from noyau.contracts import StableId
from noyau.temporal import Clock
from noyau.admission_inspection import inspect_waiting, inspect_plan, adopt_with_inspection, is_current
from noyau.admission_presentation import render_inspection

sid = lambda s: StableId("inspection-demo", s)
clock = Clock(sid("clock"), sid("epoch"))
means = sid("means")
group = ExclusiveActivityGroup(ActivityGroup(clock, ResourceState(None, None)),
                               ExclusiveBook([ReusableMeans(means)]))
handles = []
for name in ("A", "B"):
    plan = group.prepare_add(name, ActivityDefinition("fixed", clock,
                             [Stage("done", clock.duration(3))]), means=[means])
    assert plan.accepted
    group = group.commit(plan)
    handles.append(plan.handle)
owner = ActivityDispatch(group, DispatchPolicy("fifo", "bypass"))
for handle in handles:
    owner = owner.commit(owner.prepare_enqueue(handle))
reading = inspect_waiting(owner)
assert [r.status for r in reading.rows] == ["eligible", "eligible"]
plan = owner.prepare_dispatch()
preview = inspect_plan(plan)
assert preview.phase == "prepared"
assert preview.rows[1].blockers[0].holder == "A"
assert owner.group.read(handles[0]).mode == "ready"
adoption = adopt_with_inspection(owner, plan)
owner = adoption.owner  # seule publication courante de l'application
assert is_current(adoption.report, owner)
assert not is_current(reading, owner)
assert "ADOPTION RETOURNEE" in render_inspection(adoption.report)
```

### Exemple technique autonome : justificatif ancien et vue reconstruite

```python
from noyau.activities import ActivityDefinition, Stage
from noyau.activity_group import ActivityGroup
from noyau.activity_dispatch import ActivityDispatch, DispatchPolicy
from noyau.assignment_dispatch import AssignmentQueue
from noyau.condition_dispatch import ConditionedAssignments
from noyau.condition_dispatch_state import export_conditioned, restore_conditioned
from noyau.conditions import ConditionEvidence, EvidenceSource
from noyau.contracts import StableId, Origin
from noyau.temporal import Clock
from noyau.exclusive import ExclusiveBook
from noyau.exclusive_activities import ExclusiveActivityGroup
from noyau.resource_actions import ResourceState
from noyau.admission_inspection import inspect_waiting, inspect_plan, is_current
from noyau.admission_presentation import inspection_document

sid = lambda s: StableId("inspection-demo", s)
clock = Clock(sid("clock"), sid("epoch"))
group = ExclusiveActivityGroup(ActivityGroup(clock, ResourceState(None, None)), ExclusiveBook([]))
added = group.prepare_add("task", ActivityDefinition("fixed", clock,
                          [Stage("done", clock.duration(3))]))
assert added.accepted
group, handle = group.commit(added), added.handle
owner = ConditionedAssignments(AssignmentQueue(ActivityDispatch(group, DispatchPolicy("fifo", "bypass"))))
queued = owner.prepare_enqueue(handle, gates=["admit"])
owner = owner.commit(queued)
source = EvidenceSource("declaration", Origin("input", sid("source"), sid("report")),
                        sid("report"), sid("subject"), sid("context"),
                        clock.instant(0), clock.instant(0))
owner = owner.commit(owner.prepare_record(ConditionEvidence("admit", True, source,
                                                            clock.instant(0), clock.instant(2))))
owner = owner.commit(owner.prepare_advance(clock.instant(2)))
reading = inspect_waiting(owner)
assert reading.conditions[0].status == "expired"
assert reading.conditions[0].age_ticks == 2
assert inspect_plan(owner.prepare_dispatch()).rows[0].reason == "gate_unknown"
restored = restore_conditioned(export_conditioned(owner)).owner
assert not is_current(reading, restored)
assert inspection_document(reading) == inspection_document(inspect_waiting(restored))
assert restored.group.read(restored.group.group.entries["task"].handle).mode == "ready"
```

Voir le [plan et les limites](PLAN_C05N_ET_SUITES.md) et le [catalogue](../catalogue/c05n.json). Les tests logiciels vérifient les opérations exercées, pas la lisibilité humaine ni le plaisir de jeu.
