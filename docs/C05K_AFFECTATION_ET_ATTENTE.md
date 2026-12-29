# C05k — Affectation explicite, attentes et situations de scénario

29 décembre 2026 — profil expérimental `0.1.0a30`.

## Finalité et frontière

Une réparation urgente, un chantier déjà engagé et un outil rare peuvent former une situation de jeu sans qu'un générateur écrive une histoire. Les demandes, décisions, délais et conséquences doivent toutefois être de vrais états, et non une narration qui annonce des actions non accomplies. Quentin a demandé d'approfondir C05k comme support de scénarios ; ce lot fournit le mécanisme générique d'arbitrage et des profils exécutables, pas une preuve de plaisir ludique.

`noyau.activity_dispatch` ajoute un propriétaire facultatif de demandes de démarrage ou de reprise au-dessus de [C05i](C05I_MOYENS_EXCLUSIFS.md). `noyau.activity_dispatch_state` ajoute sa reprise cohérente au-dessus de [C05j](C05J_REPRISE_MOYENS_ACTIVITES.md). Les moteurs C05a–j, leurs contrats et leurs formats restent inchangés. Aucun univers, personnage, physique, interface, stockage ou moteur de décision global n'est requis.

**Affecter signifie ici choisir quelles activités déjà configurées démarrent avec leurs ensembles de moyens nommés.** Cela ne choisit pas encore entre plusieurs ouvriers ou outils interchangeables. Les exigences C05i restent fixées à l'admission. Ni compétence, ni consentement, ni accessibilité, ni droit ne sont inférés de la disponibilité d'un moyen.

## Trois objets à ne pas confondre

| Objet | Ce qu'il signifie | Ce qu'il ne garantit pas |
| --- | --- | --- |
| Activité admise | Travail et moyens requis définis dans le groupe | Ni autorisation de démarrer, ni réservation acquise |
| Demande en attente | Intention explicite de démarrer une activité prête ou reprendre une activité en pause | Aucun nouveau stock ou moyen immobilisé par l'attente |
| Démarrage adopté | Progression, acquisitions, réservations et éventuels jalons initiaux publiés ensemble | Aucune réussite future de tous les jalons |

Une demande reçoit un `DispatchTicket` local d'occurrence. Son rang est celui de la mise en attente, pas le rang d'admission de l'activité, son nom ou l'ordre lexical des objets. Retirer puis remettre une activité en attente crée un autre ticket, un autre rang et une autre date d'attente. Modifier sa priorité ou sa fenêtre conserve son ancienneté.

## Politique choisie par l'hôte

`DispatchPolicy(order, blocked, aging_ticks=None)` exige une politique explicite.

| Ordre | Comparaison |
| --- | --- |
| `fifo` | Rang de mise en attente croissant ; le champ priorité n'intervient pas |
| `priority` | Priorité effective décroissante, puis rang croissant |
| `deadline` | Date limite de démarrage la plus proche ; une date finie précède l'absence de limite ; priorité déclarée décroissante puis rang pour les égalités |

Avec `priority`, `aging_ticks=k` ajoute `floor((maintenant - mise_en_attente) / k)` à la priorité déclarée. Seul le temps logique écoulé compte. Lire ou retenter une demande vingt fois ne l'avantage pas. Le calcul d'ordre dérivé reste exact même s'il dépasse la plage d'un entier enregistré ; les entrées et valeurs sauvegardées restent bornées. L'ancienneté inclut les périodes où des conditions étaient bloquées ou une fenêtre pas encore ouverte.

Le second choix est indépendant : `blocked="strict"` fait attendre les demandes suivantes après le premier blocage, tandis que `blocked="bypass"` les examine chacune dans leur ordre. Les demandes expirées sont retirées même derrière une barrière stricte ; une expiration n'empêche donc pas à elle seule le traitement des suivantes.

**Aucune garantie générale d'équité ou d'optimalité.** Le contournement peut désavantager longtemps un ensemble de moyens difficile à réunir. L'ordre strict peut immobiliser des moyens inutilisés et bloquer un prérequis placé après son consommateur, même dans un graphe sans cycle. Le vieillissement ne libère pas un outil occupé et ne rend pas vraie une condition. Le moteur expose ces situations ; il ne modifie pas secrètement la politique pour les résoudre.

## Conditions, prérequis et fenêtres

`prepare_enqueue(handle, priority=0, not_before=None, start_before=None, after=(), gates=())` prépare une demande. L'opération est capturée à cet instant : `start` pour une activité prête, `resume` pour une activité suspendue. Une activité active, terminée ou annulée ne peut pas être mise dans cette file. Une seule demande est retenue par occurrence.

Les prérequis `after` portent les **références exactes des activités**, pas seulement leurs noms. Tous doivent être effectivement terminés. Une activité annulée produit `dependency_failed`, jamais un succès ; une activité prête, active ou suspendue produit `dependency_pending`. Les cycles entre demandes en attente sont refusés par une vérification itérative. Ce contrôle n'est pas un solveur de tous les blocages possibles entre ressources ou règles.

Les `gates` sont des conditions nommées, déclarées explicitement par l'hôte via `prepare_gate` : `True` permet, `False` bloque, `None` ou l'absence de déclaration reste inconnue. Les codes `gate_closed` et `gate_unknown` les distinguent. Aucun prédicat Python ni code provenant d'un fichier n'est exécuté pour inspecter ces conditions. Un client peut les relier à une information réellement reçue, mais C05k ne donne pas une connaissance omnisciente aux agents et ne possède pas un second exemplaire de leur monde. La déclaration, sa provenance éventuelle et son actualisation relèvent du profil hôte.

La fenêtre est **semi-ouverte** : `not_before <= maintenant < start_before`. Sans borne supérieure, elle reste ouverte. `not_before=None` prend la frontière actuelle. Une date explicitement antérieure est admise, mais ne provoque jamais de démarrage rétroactif. `start_before` est une limite de **démarrage ou reprise**, pas un délai d'achèvement. Une activité démarrée dans la fenêtre peut finir après celle-ci. Le noyau ne fabrique aucune pénalité de retard.

Une condition est testée à l'admission, pas comme une garantie continue : fermer une condition après un démarrage n'arrête pas l'activité. Le jeu doit commander une pause ou une annulation s'il veut cette conséquence.

## Lire, proposer, adopter

`read(ticket)` et `inspect()` sont des lectures passives : aucun effet, acquisition, réservation, calcul de stock candidat ou sérialisation d'état. Elles indiquent `waiting`, `eligible` ou `expired`, l'ancienneté et les obstacles déclaratifs connus. Les conflits de moyens nomment leur détenteur courant.

**`eligible` n'est pas une promesse de démarrage.** Deux demandes peuvent être éligibles pour le même outil actuellement libre. Les disponibilités matérielles et règles d'effet sont vérifiées par la commande réelle, jamais par un callback caché dans une lecture. `inspect()` n'est pas un arbitrage simulé et n'anticipe pas les conséquences des autres lignes.

`prepare_dispatch(max_requests=4096, max_events=256)` effectue **une seule passe** à la frontière déjà réglée du groupe, sans avancer le temps. Chaque demande est évaluée sur le candidat laissé par les succès précédents de cette passe. Un jalon instantané peut donc terminer un prérequis ou produire une ressource utile à une ligne suivante. Une ligne déjà bloquée n'est pas réexaminée si un succès ultérieur la débloque : le prochain essai est une nouvelle commande explicite. Aucun calcul de point fixe ou boucle de réessai n'est caché.

Le rapport `decisions` donne, pour chaque demande, son ticket, l'activité, l'opération, la date, le résultat (`started`, `resumed`, `waiting`, `expired`), le motif, les obstacles et l'éventuel jalon refusé. Sous une barrière stricte, `ordered_wait` nomme la demande bloquante ; les obstacles propres restent consultables séparément. `steps`, `events` et `effects` décrivent les opérations candidates réussies. Les rapports sont éphémères : les conserver est un choix de l'application.

La proposition est ensuite adoptée une seule fois par `dispatch = dispatch.commit(plan)`. Une proposition acceptée ne signifie pas que toutes les demandes ont démarré ; une passe ne trouvant que des attentes peut être un succès sans changement d'état. Les tickets refusés restent en attente. Le `commit` ne relance aucun callback. Une proposition périmée ou issue d'une autre autorité est refusée.

### Refus métier et échec technique

Un refus métier de réservation ou d'effet concerne une demande. Il ne prélève pas son coût, n'acquiert pas partiellement ses moyens et laisse la demande inspectable. La politique stricte ou de contournement décide du traitement des suivantes. Les succès de la passe ne deviennent visibles qu'avec **l'adoption commune du candidat complet**.

Une exception inattendue interrompt la préparation : aucun candidat complet n'est retourné, l'état source reste intact. Les callbacks doivent être purs et bornés ; un effet extérieur effectué illégalement par un callback ne peut pas être annulé par ce protocole. Les effets ne sont pas un mécanisme d'envoi de courriels, d'écriture disque ou de mutation d'un autre propriétaire.

## Frontière temporelle et commande d'environnement

Les changements du groupe passent par `prepare_group(group_plan)` : avance, pause, modification du taux, admission d'une nouvelle activité, ressources ou disponibilité des moyens. Ils ne déclenchent jamais un arbitrage automatiquement. Une activité cible en attente doit conserver son mode capturé et toutes ses références doivent rester présentes. Démarrer ou annuler cette cible en dehors du moteur exige donc le retrait préalable de sa demande, ou la commande composée `prepare_cancel`. Un prérequis peut finir ou être annulé, mais il ne peut pas être oublié tant qu'une demande le référence.

L'hôte est l'unique adoptant du **propriétaire extérieur**. Il ne publie pas indépendamment le groupe intérieur, les stocks ou le registre de moyens. Préparer une commande intérieure peut déjà évaluer une règle pure ; la validation extérieure peut encore refuser son adoption.

`next_check_at` est un indice : prochaine échéance d'activité ou prochaine borne future de fenêtre. Il ne contient pas les futurs changements extérieurs ni les seuils de vieillissement, ne programme rien et ne promet pas qu'une tâche deviendra admissible. L'hôte doit choisir ses frontières de décision. Sauter directement à 100 puis arbitrer démarre à 100, pas à une date passée où un outil aurait été libre. Deux cadences d'arbitrage peuvent donc produire des choix différents : ce sont des entrées différentes du scénario, pas une dépendance à la cadence d'affichage.

**Aucune préemption implicite.** Une priorité élevée ne prend pas l'outil d'une activité en cours. Suspendre cette activité, appliquer sa politique de conservation/libération, puis demander une reprise sont des actes séparés et explicites. Un rendement nul n'est toujours pas une pause.

## Retrait, expiration et annulation

| Opération | Demande | Activité et engagements |
| --- | --- | --- |
| `prepare_withdraw(ticket)` | Retirée | Inchangés, y compris les engagements d'une activité suspendue |
| `prepare_clear()` | Toutes les demandes retirées | Toutes les activités et leurs acquis conservés |
| Expiration lors de `prepare_dispatch()` | Demande retirée, résultat `expired` | Activité inchangée, pas de remboursement ou libération cachée |
| `prepare_cancel(ticket)` | Retirée | Activité annulée, reliquats et moyens libérés, produits antérieurs conservés |

Une lecture peut constater l'expiration sans la publier. Il faut une commande pour retirer la demande. Pour un abandon global d'intentions, construire une branche sans demandes puis y appliquer l'abandon C05j ; l'hôte peut choisir de n'adopter que le résultat final. `prepare_clear()` seul n'est pas cet abandon.

## Exemple autonome exécutable

```python
from noyau.activities import ActivityDefinition, Stage
from noyau.activity_group import ActivityGroup
from noyau.activity_dispatch import ActivityDispatch, DispatchPolicy
from noyau.activity_dispatch_state import export_dispatch, restore_dispatch
from noyau.contracts import StableId
from noyau.exclusive import ExclusiveBook, ReusableMeans
from noyau.exclusive_activities import ExclusiveActivityGroup
from noyau.resource_actions import ResourceState
from noyau.temporal import Clock

clock = Clock(StableId("demo", "clock"), StableId("demo", "epoch"))
tool = StableId("demo", "shared-tool")
group = ExclusiveActivityGroup(ActivityGroup(clock, ResourceState(None, None)),
                               ExclusiveBook([ReusableMeans(tool)]))
handles = {}
for name in ("ordinary", "urgent"):
    definition = ActivityDefinition(name, clock, [Stage("done", clock.duration(2))])
    proposal = group.prepare_add(name, definition, means=[tool])
    assert proposal.accepted
    handles[name] = proposal.handle
    group = group.commit(proposal)

dispatch = ActivityDispatch(group, DispatchPolicy("priority", "bypass"))
for name, priority in (("ordinary", 0), ("urgent", 10)):
    proposal = dispatch.prepare_enqueue(handles[name], priority=priority)
    assert proposal.accepted
    dispatch = dispatch.commit(proposal)
assert [row.status for row in dispatch.inspect()] == ["eligible", "eligible"]
proposal = dispatch.prepare_dispatch()
assert [(row.handle.id, row.outcome) for row in proposal.decisions] == [
    ("urgent", "started"), ("ordinary", "waiting")]
assert dispatch.group.read(handles["urgent"]).mode == "ready"  # pas encore adopté
dispatch = dispatch.commit(proposal)

restored = restore_dispatch(export_dispatch(dispatch))
dispatch, handles = restored.dispatch, restored.handles
advance = dispatch.group.prepare_advance(clock.instant(2))
dispatch = dispatch.commit(dispatch.prepare_group(advance))
assert dispatch.group.read(handles["ordinary"]).mode == "ready"  # pas d'essai caché
dispatch = dispatch.commit(dispatch.prepare_dispatch())
assert dispatch.group.read(handles["ordinary"]).started_at.ticks == 2
```

## Trois profils de situations exécutables

Depuis la racine du dépôt, avec Python 3.12 ou ultérieur :

```bash
python -m examples.c05k_scenarios --case all --restart
python -m examples.c05k_scenarios --case treuil --choice urgence --restart
python -m examples.c05k_scenarios --case priorites
python -m examples.c05k_scenarios --case prerequis
```

Le [client de démonstration](../examples/c05k_scenarios.py) produit des états et rapports JSON issus du moteur. Il ne s'agit pas de textes inventés après coup ni d'une interface jouable. Toutes les valeurs ci-dessous sont des conventions de démonstration, pas des données physiques. Les noms de jeu et leurs règles restent dans `examples/`, hors du noyau.

### Un treuil entre chantier et réparation

Au tic 1, le chantier a déjà produit une section et consommé deux unités de bois. Une alerte reçue explicitement ouvre une réparation de deux tics, à démarrer avant 3, utilisant le même treuil. Le chantier avance à deux unités de travail par tic. Le joueur peut le laisser continuer, ou le suspendre avec libération du treuil et mettre sa reprise derrière l'urgence.

| Conséquence du profil | Continuer le chantier | Donner le treuil à l'urgence |
| --- | --- | --- |
| Première section acquise | Tic 1, conservée | Tic 1, conservée |
| Fin du chantier | Tic 6 | Tic 8 |
| Fin de la réparation | Non démarrée ; demande expirée à 3 | Tic 3 |
| Bois restant sur les 10 initiaux | 6 | 4 |
| Sections effectivement produites | 2 | 2 |
| Interventions de réparation produites | 0 | 1 |
| Reliquat réservé final | 0 | 0 |
| Treuil final | Libre | Libre |

La réparation vaut ici un effet déclaré `moulin_repare`, pas un modèle physique de moulin. Le retard du chantier et la consommation supplémentaire sont réels dans le profil. Aucune pénurie alimentaire ou réaction sociale n'est simulée implicitement. La même frontière de décision peut servir à une maintenance spatiale ou un atelier abstrait, sans modifier le noyau.

### Une politique fait manquer ou respecter une occasion

Deux travaux de deux tics utilisent un poste. La demande ordinaire est enregistrée avant l'urgence, qui doit démarrer avant 2. FIFO choisit l'ordinaire : l'urgence expire. La priorité déclarée ou la date limite choisissent l'urgence à 0, puis l'ordinaire à 2. Il ne s'agit pas d'une comparaison de bonnes et mauvaises politiques : les conséquences visibles permettent au jeu de donner un sens à ses propres priorités.

### Information inconnue et prérequis réel

Une inspection attend un rapport reçu ; l'ouverture attend la fin de l'inspection ; une tâche indépendante peut avancer entre-temps. Le rapport est explicitement déclaré reçu au tic 1. L'inspection commence à 1, finit à 3, puis l'ouverture démarre à 3 et finit à 4. Une priorité élevée ne contourne ni l'information inconnue ni le prérequis. Une assertion reçue n'est pas transformée par C05k en vérité universelle : le profil choisit la déclaration qu'il en tire.

Les [tests de scénarios](../tests/test_dispatch_scenarios.py) comparent les deux choix, les politiques et les dates calculées. Ils reprennent aussi une branche dans un autre processus à partir d'un fichier, sans dupliquer les acquis. Cela prouve l'exécution de ces profils, pas leur intérêt pour un joueur humain.

## Reprise facultative et données minimales

`export_dispatch(dispatch)` conserve politique, conditions déclarées, demandes, ancienneté, fenêtres et liens avec le groupe C05j complet. Les références locales sont réémises dans une nouvelle lignée par `restore_dispatch(saved, rules=..., limits=...)`, qui retourne `RestoredDispatch(dispatch, handles, tickets)`. Aucun démarrage, acquisition, callback ou arbitrage n'est rejoué. Les règles d'effet exécutables et les plafonds viennent de l'hôte, jamais du fichier.

Les listes sont canoniques, les formes fermées et les schémas versionnés. Les modes, références d'occurrences, rangs et dates utiles sont contrôlés, notamment l'ordre des dates de mise en attente et l'impossibilité d'attendre une reprise avant le démarrage de l'activité. Les caches, index, réponses d'inspection et histoires de refus ne sont pas sauvegardés. Ces contrôles établissent une cohérence courante, pas l'authenticité d'une histoire absente.

`export_dispatch(dispatch, keep_waiting=False)` enlève les demandes **dans la copie exportée seulement**. Les activités, y compris celles suspendues avec rétention des moyens, sont conservées. Les mots `keep_waiting` évitent de confondre ce choix avec `keep_intentions=False` de C05j, qui a une autre portée.

Un document expiré ou bloqué reste expiré ou bloqué. Modifier librement les données peut créer une autre situation cohérente ; le format n'est pas une signature. Aucune écriture résistante aux pannes, migration automatique, transaction distribuée ou déduplication persistante de commande n'est ajoutée.

## Budgets et coût

`DispatchLimits` borne les demandes (défaut 1 024, maximum 4 096), le total des références prérequis/conditions (maximum 65 536) et les conditions déclarées (maximum 4 096). Une demande contient au plus 64 références combinées. Les moyens restent soumis au budget C05i par ensemble. Retirer les demandes ou déclarations récupère la capacité, sans conserver un journal de tickets terminés.

Le budget d'une passe couvre toute la file, pas seulement les gagnants. Un `max_requests` insuffisant refuse la passe entière. Avant toute évaluation d'effet, le moteur compte une borne conservatrice des jalons initiaux de durée ou travail nul de tous les démarrages dans leur fenêtre ouverte, **y compris ceux actuellement bloqués**. Si `max_events` est insuffisant, aucun callback n'est appelé. Une demande future ou expirée n'ajoute pas de jalon à cette borne. `event_bound` n'est donc ni le nombre de tâches démarrées ni le nombre d'événements effectivement produits.

L'inspection trie les demandes et parcourt leurs prérequis, conditions et moyens. La vérification des cycles est itérative. Les mutations copient des conteneurs de références immuables ; une passe qui démarre beaucoup d'activités provoque plusieurs copies dans les propriétaires sous-jacents. **Le coût peut être quadratique en nombre de démarrages et d'entrées retenues.** Le lot ne revendique ni écritures O(1), ni millions de tâches en temps réel. Pas de calcul par tic dans le moteur, mais un callback fourni par le client doit avoir son propre coût borné.

La sauvegarde applique les plafonds du receveur et le budget codec sur **l'enveloppe entière**. Un groupe exécutable peut être trop grand pour ce profil d'export ; l'échec de l'export ne modifie pas la partie. Le [banc de coût](../benchmarks/c05k_dispatch.py) sépare lecture, préparation et reprise pour des files bloquées, disputées et indépendantes. Les mesures de CI ne qualifient pas un Chromebook ou Linux ARM64.

## Validation, sources et suites

Les [contrats](../tests/test_activity_dispatch.py), [frontières adversariales](../tests/test_dispatch_boundaries.py), [reprises et corruptions](../tests/test_dispatch_checkpoint.py), [oracle scalaire](../tests/test_dispatch_oracle.py), [scénarios](../tests/test_dispatch_scenarios.py) et [distribution documentaire](../tests/test_dispatch_docs.py) accompagnent ce lot. L'oracle indépendant confronte 32 historiques de huit tâches à 24 frontières, avec une branche restaurée après chaque commande. Ses sous-cas ne sont pas autant de méthodes supplémentaires. Les références d'exécution exactes figurent dans le [reçu](../receipts/c05k-2026-12-29.json) et la [PR nº 34](https://github.com/ThomasValbret/noyau-universel/pull/34).

**Suite proposée C05l : choix explicite entre affectations compatibles.** Autoriser plusieurs ensembles candidats pour une demande, avec contraintes déclarées, ordre de préférence, budget de recherche et explication du choix, avant toute règle spécialisée de compétence ou de déplacement. C05k ne déclare pas ce contrat livré. Capacités partagées, créneaux futurs, déplacements, droits, effets sociaux et narration restent des raccords distincts. Aucune nouvelle famille de composants n'est créée.
