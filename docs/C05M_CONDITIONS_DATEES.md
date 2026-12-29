# C05m — Conditions datées et justification de l'admission

29 décembre 2026 — API expérimentale. Le [reçu](../receipts/c05m-2026-12-29.json) et la [PR nº 36](https://github.com/ThomasValbret/noyau-universel/pull/36) portent les révisions effectivement validées.

## Une capacité pratique, pas un moteur de vérité

[C05k](C05K_AFFECTATION_ET_ATTENTE.md) et [C05l](C05L_AFFECTATIONS_ALTERNATIVES.md) peuvent attendre une condition. C05m précise **ce qui a été adopté comme condition, d'où cela vient, depuis quand cela est disponible et jusqu'à quand le profil accepte de s'y fier**. Le composant reste utilisable sans carte, rendu, agent ou mécanique métier.

Une condition est un jugement courant attribué, pas une autorité sur le fait matériel qu'elle décrit. Le registre ne déduit ni confiance, ni compétence, ni consentement, ni droit, ni sécurité réelle du nom d'une condition. Une information reçue peut être fausse, ancienne ou dépassée par un changement non encore connu. Les contraintes matérielles restent vérifiées par leurs propriétaires habituels.

| Composant | Responsabilité | Indépendance |
| --- | --- | --- |
| `noyau.conditions` | Jugements courants datés, lecture passive, remplacement et invalidation explicites | Contrats et horloge ; pas d'activité, de stock, de messagerie ou de rendu |
| `noyau.condition_dispatch` | Projection des conditions dans l'admission C05l et adoption commune | Raccord facultatif ; moteurs historiques inchangés |
| `noyau.condition_notices` | Transformer un avis C03b effectivement reçu en proposition de condition | Facultatif ; aucun avis en transit n'est consulté |
| `noyau.condition_state` | Reprise du registre autonome | Facultative ; données seulement |
| `noyau.condition_dispatch_state` | Reprise commune des conditions, attentes, alternatives, moyens et ressources | Enveloppe autour du format C05l inchangé |

## Définir un justificatif

`EvidenceSource` porte une base (`observation`, `declaration`, `rule`, `notice`), une `Origin`, une référence stable, un sujet, un contexte et deux dates : `observed_at` et `available_at`. Ce sont des attributions déclarées. Une référence à une règle doit identifier la version ou configuration réellement employée selon la convention de l'application ; aucun code n'est chargé ou appelé depuis cette référence.

`ConditionEvidence(name, value, source, valid_from, valid_until=None)` relie ce justificatif à un nom d'admission et une valeur strictement `True`, `False` ou `None`. Zéro, un et les chaînes ne sont pas convertis en booléens. Les noms utilisent les mêmes limites de longueur et caractères imprimables que les conditions de C05k, sans importer son moteur dans le registre autonome.

Les dates ont des rôles différents :

| Date | Sens |
| --- | --- |
| Observation | Date du constat ou de la déclaration décrit par le profil |
| Disponibilité | Date à partir de laquelle le destinataire dispose de cette information |
| Enregistrement | Date courante du registre lorsque l'application adopte ce jugement |
| Validité | Intervalle pendant lequel le profil accepte ce jugement pour une nouvelle admission |

L'observation précède ou égale la disponibilité, qui précède ou égale l'enregistrement. Le profil initial ne déclare pas de validité antérieure à l'observation. La validité est un intervalle non vide **[début inclus, fin exclue)** ; une fin absente reste un choix explicite sans expiration automatique. Une information déjà expirée peut être enregistrée comme telle. La recevoir tard ne prolonge pas sa validité.

## Lire, renouveler, invalider

`ConditionBook(clock, now=None, max_conditions=1024)` conserve un jugement courant par nom et une date logique. Un nom absent n'est ni faux ni vrai. `read(name)` retourne :

| Statut | Valeur d'admission | Interprétation |
| --- | --- | --- |
| `missing` | `None` | Aucun jugement conservé |
| `unknown` | `None` | Le jugement adopté déclare l'inconnu |
| `not_yet_valid` | `None` | Validité future |
| `expired` | `None` | Fin de validité atteinte |
| `invalidated` | `None` | Retrait explicite avec date, raison et origine |
| `refused` | `False` | Jugement négatif encore valide |
| `satisfied` | `True` | Jugement positif encore valide |

Le justificatif reste inspectable après expiration ou invalidation. **Expirer ne signifie pas devenir faux.** La lecture n'avance pas l'horloge, ne reçoit aucun message, ne réserve rien et ne déclenche aucun rappel. `next_change_at` donne une borne de validité connue, pas la prévision d'une future information extérieure.

`prepare_record(evidence)` admet un nom absent. Remplacer un jugement existant exige `expected=ticket_courant`. Cette convention évite qu'un rapport arrivé plus tard écrase mécaniquement une appréciation plus récente. Le choix de retenir une information contradictoire ou ancienne reste explicite. Le registre n'est pas une collection de toutes les preuves concurrentes.

`prepare_invalidate(ticket, reason, origin)` vise exactement cette occurrence. Une correction tardive visant l'ancien ticket ne révoque pas son remplacement. Répéter une invalidation identique conserve sa date initiale. Un nouvel examen explicite, même fondé sur le même justificatif, émet une nouvelle occurrence après invalidation. `prepare_forget(ticket)` abandonne le jugement courant, libère sa capacité et rend le nom inconnu ; le compteur local n'est pas remis à zéro. Ce n'est pas une déduplication persistante de tous les anciens messages.

Toutes ces opérations préparent un état immuable ; `commit(plan)` ne fait qu'adopter ce résultat, sans réexécuter la règle. Une préparation devenue périmée est refusée.

### Exemple autonome : expiration et renouvellement

Les dates et noms sont des données de contrat, pas une simulation de jeu ni des mesures.

```python
from noyau.conditions import ConditionBook, ConditionEvidence, EvidenceSource
from noyau.contracts import Origin, StableId
from noyau.temporal import Clock

sid = lambda value: StableId("demo", value)
clock = Clock(sid("clock"), sid("epoch"))
book = ConditionBook(clock, now=clock.instant(3))
source = EvidenceSource("declaration", Origin("input", sid("source"), sid("report-1")),
                        sid("report-1"), sid("subject"), sid("context"),
                        clock.instant(1), clock.instant(3))
proposal = book.prepare_record(ConditionEvidence("admit", True, source,
                                                 clock.instant(1), clock.instant(6)))
assert proposal.accepted
old_ticket = proposal.ticket
book = book.commit(proposal)
assert book.read("admit").value is True
book = book.commit(book.prepare_advance(clock.instant(6)))
assert book.read("admit").status == "expired"
assert book.read("admit").value is None
assert book.read("admit").entry.evidence.value is True

source2 = EvidenceSource("observation", Origin("event", sid("source"), sid("report-2")),
                         sid("report-2"), sid("subject"), sid("context"),
                         clock.instant(6), clock.instant(6))
fresh = ConditionEvidence("admit", True, source2, clock.instant(6), clock.instant(10))
renew = book.prepare_record(fresh, expected=old_ticket)
assert renew.accepted
book = book.commit(renew)
late = book.prepare_invalidate(old_ticket, "obsolete-correction",
                               Origin("input", sid("source"), sid("correction")))
assert not late.accepted
assert book.read("admit").value is True
```

## Admettre une activité avec ses justificatifs courants

`ConditionedAssignments(queue, conditions=None)` enveloppe une `AssignmentQueue` C05l. Les demandes fixes ordinaires fonctionnent aussi : aucune alternative n'est obligatoire. La composition exige la même horloge complète et la même date réglée. Elle possède **tout l'espace des noms de conditions de cette file** ; une condition absente est inconnue.

La table booléenne intérieure C05k/l est une projection dérivée du registre. Attacher des booléens préexistants sans justificatifs correspondants est refusé. Pour conserver un ancien comportement constant, fournir explicitement un jugement sans fin de validité avec sa provenance. Ne pas publier séparément le registre, la file, les stocks ou les moyens : l'application adopte seulement le propriétaire extérieur.

Les opérations usuelles sont `prepare_record`, `prepare_invalidate`, `prepare_forget`, `prepare_enqueue`, `prepare_advance` et `prepare_dispatch`. `prepare_update` enveloppe les autres propositions C05l/C05k (priorité, retrait, contrôle du groupe). Les écritures directes des booléens et les démarrages/reprises bruts ne sont pas des chemins d'adoption autorisés. L'application doit choisir le bon chemin dès la préparation : un calcul intérieur pourrait déjà évaluer une règle pure avant que l'adoption extérieure soit refusée.

Une avance réussie règle le groupe et actualise la projection des conditions à la même date. Si le groupe refuse l'avance, ni sa progression ni le registre ne changent. La seule expiration d'une condition **n'arrête pas un travail déjà engagé**, ne réquisitionne pas ses moyens et n'efface aucun produit. Un contrôle continu de danger ou de droit pendant le travail nécessite sa propre règle explicite, présentée par l'application aux bonnes dates.

Chaque passe conserve des lectures datées des conditions référencées. Ces témoins couvrent aussi les alternatives éventuellement non examinées : ils décrivent le contexte de la passe, pas une affirmation selon laquelle chaque condition a causé le choix. Les décisions et évaluations C05l précisent les candidats effectivement examinés. Les rapports sont jetables et leur conservation par le jeu reste facultative.

Le remplacement d'un justificatif périme une ancienne préparation extérieure, **même si sa valeur booléenne reste identique**. Une nouvelle date périme également les anciennes propositions : l'expiration ne peut pas être contournée par un démarrage préparé auparavant. L'adoption doit être sérialisée par l'application ; il ne s'agit pas d'une transaction distribuée.

### Exemple composé : attente, démarrage puis reprise sans rejeu

```python
from noyau.activities import ActivityDefinition, Stage
from noyau.activity_group import ActivityGroup
from noyau.activity_dispatch import ActivityDispatch, DispatchPolicy
from noyau.assignment_dispatch import AssignmentQueue
from noyau.condition_dispatch import ConditionedAssignments
from noyau.condition_dispatch_state import export_conditioned, restore_conditioned
from noyau.conditions import ConditionEvidence, EvidenceSource
from noyau.contracts import Origin, StableId
from noyau.exclusive import ExclusiveBook, ReusableMeans
from noyau.exclusive_activities import ExclusiveActivityGroup
from noyau.resource_actions import ResourceState
from noyau.temporal import Clock

sid = lambda value: StableId("demo", value)
clock = Clock(sid("clock"), sid("epoch"))
means = sid("means")
group = ExclusiveActivityGroup(ActivityGroup(clock, ResourceState(None, None)),
                               ExclusiveBook([ReusableMeans(means)]))
added = group.prepare_add("task", ActivityDefinition("fixed", clock,
                          [Stage("done", clock.duration(4))]), means=[means])
assert added.accepted
group, handle = group.commit(added), added.handle
owner = ConditionedAssignments(AssignmentQueue(ActivityDispatch(group, DispatchPolicy("fifo", "bypass"))))
queued = owner.prepare_enqueue(handle, gates=["admit"])
owner, waiting_ticket = owner.commit(queued), queued.ticket
assert owner.read(waiting_ticket).conditions[0].status == "missing"
assert owner.prepare_dispatch().decisions[0].outcome == "waiting"
source = EvidenceSource("rule", Origin("input", sid("rule-v1"), sid("evaluation-1")),
                        sid("evaluation-1"), sid("subject"), sid("context"),
                        clock.instant(0), clock.instant(0))
owner = owner.commit(owner.prepare_record(ConditionEvidence("admit", True, source,
                                                            clock.instant(0), clock.instant(2))))
start = owner.prepare_dispatch()
assert start.conditions[0].value is True
owner = owner.commit(start)
owner = owner.commit(owner.prepare_advance(clock.instant(2)))
assert owner.conditions.read("admit").status == "expired"
assert owner.group.read(handle).mode == "running"  # admission, pas contrôle continu
saved = export_conditioned(owner)
restored = restore_conditioned(saved)
owner = restored.owner
owner = owner.commit(owner.prepare_advance(clock.instant(4)))
assert owner.group.read(restored.handles["task"]).mode == "completed"
assert owner.group.means.read(means).available
```

## Relier une information réellement reçue

`NoticeConditionBinding` fixe côté application le nom de condition, le destinataire, le sujet, le type d'assertion, le contexte, la source attribuée attendue et la durée de validité facultative. Le contenu d'un message ne choisit pas son propre nom de condition, sa durée ou une fonction à exécuter.

`evidence_from_received(book, delivery, notice_id, binding)` utilise seulement `NoticeDelivery.received_notice`. Un avis encore en transit, même déjà connu de l'ordonnanceur, n'est pas disponible pour ce destinataire. Une réception située après la date du groupe ne peut pas servir dans son passé. Le raccord vérifie également l'horloge complète et les identités attendues.

Le profil accepte un contenu strictement booléen ou inconnu. Sa validité part de la date d'observation de l'assertion, **pas de la réception ou de la transmission par un relais**. Une durée nulle, négative ou débordant la plage des dates est refusée. Une durée absente signifie absence d'expiration automatique.

Le raccord retourne une proposition de justificatif ; l'application doit encore l'adopter, avec le ticket courant pour un remplacement. La réception C03b et ce jugement sont deux opérations distinctes. Une contradiction reçue ne change pas automatiquement le jugement courant. Ce profil ne classe pas plusieurs sources ni ne conserve une histoire complète des croyances. L'attribution d'une source n'est pas une authentification, et la conformité au schéma n'est pas la véracité du rapport.

## Reprise facultative et choix de conservation

Le registre autonome et la composition possèdent chacun une enveloppe versionnée. La composition conserve le format C05l imbriqué inchangé. Le chargement contrôle les dates, les types, les références locales, les compteurs et l'accord entre les jugements et leurs booléens dérivés. Une projection enregistrée devenue incohérente est refusée, pas silencieusement réparée.

Aucun choix, démarrage, acquisition, réception ou jalon n'est exécuté au chargement. Les tickets de condition, d'attente et les références d'activité sont nouveaux. Un ancien ordre ne peut pas agir sur la nouvelle autorité locale. Les justificatifs courants peuvent être repris sans exporter l'ensemble des messages historiques ; cela conserve une attribution, pas une preuve authentifiée de leur ancienne réception.

`keep_evidence=False` abandonne les jugements **et** leur projection booléenne dans la copie exportée. Les demandes conservées retrouvent alors des conditions inconnues. Ce choix ne rembourse aucune consommation, n'efface aucun produit, n'annule aucune activité et ne libère pas ses moyens. `keep_waiting=False` abandonne la file seulement. Ces choix sont indépendants et ne modifient pas la partie vivante. Une sauvegarde de tous les propriétaires du monde et sa durabilité sur disque restent hors périmètre.

## Coût, budgets et points d'intégration

La lecture autonome consulte une entrée ; l'expiration est une comparaison de dates. Avancer le registre seul partage ses entrées sans parcourir chaque tic. La composition projette les conditions lors des changements d'évidence ou de date ; elle ne recalcule pas chaque activité à chaque image. Des tables de références sont encore copiées lors des modifications, et la projection parcourt les jugements conservés. Une optimisation incrémentale de cette projection pourra être étudiée si un coût cible la justifie ; aucune performance constante du propriétaire composé n'est revendiquée.

Le registre est borné par le programme hôte. Une passe borne aussi le nombre de conditions distinctes à justifier avant l'appel des effets, puis réutilise les budgets de recherche et de jalons C05l. Le recensement des noms a son propre coût borné par les définitions admises. Ces compteurs ne sont pas un chronomètre ni une garantie de temps réel. Aucun benchmark antérieur n'est relancé par le lot.

Les informations extérieures et changements matériels doivent être présentés aux frontières pertinentes. Les effets d'une passe ne recalculent pas secrètement ses conditions en cours de route. Une nouvelle conclusion ou invalidation requiert une nouvelle opération explicite avant un nouvel arbitrage. Les exemples ci-dessus sont des fixtures contractuelles, pas des modèles physiques, médicaux ou sociaux.

Voir le [plan et la suite proposée](PLAN_C05M_ET_SUITES.md) et le [catalogue](../catalogue/c05m.json). Les tests logiciels prouvent les comportements exercés, pas le plaisir humain ni les performances du Chromebook.
