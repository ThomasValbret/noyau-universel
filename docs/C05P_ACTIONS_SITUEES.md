# C05p — Demandes d’action situées

30 décembre 2026 — API expérimentale. Base KEEP : `a3fdd26abddb09fde620d53a312505ac21b76565`. Les résultats effectivement exécutés sont consignés dans le [reçu](../receipts/c05p-2026-12-30.json). Un guide n’est pas une preuve d’exécution.

## Trois frontières, aucune autorité déduite d’un écran

[C05o](C05O_PRESENTATION_SITUEE.md) décide ce qui est communiqué. C05p décrit ce qui peut être **demandé**, puis applique les permissions d’action courantes fournies par l’hôte. L’admissibilité matérielle reste sous l’autorité des composants existants.

Un choix affiché n’est ni une permission, ni une promesse de faisabilité. Un statut visible n’autorise pas une commande. Réciproquement, l’hôte peut proposer une commande limitée sans divulguer le dossier complet de sa cible. Il assume explicitement la divulgation de l’existence de ce choix, de ses paramètres et de son résultat public.

| Étape | Valeur | Portée |
| --- | --- | --- |
| Décrire | `ActionSpec` et `bind_actions` | Côté hôte : occurrence exacte, propriétaire extérieur, destinataire, commande fixe, budgets. Aucune recherche d’admissibilité. |
| Afficher | `action_menu` et `action_menu_document` | Données publiques seules : contexte opaque, clés et libellés, opération et valeur de priorité proposée. Aucun ticket ou propriétaire. |
| Demander | `ActionIntent` | Sélection non fiable de contexte et de clé. Aucune cible, priorité libre, permission ou fonction exécutable. |
| Préparer | `prepare_action(..., audience=..., allowed=...)` | Vérifie destinataire, contexte, permission exacte et propriétaire courant avant le chemin natif. Préparation et diagnostic restent internes. |
| Adopter | `adopt_action(..., audience=..., allowed=...)` | Revérifie état et permission, puis utilise le commit natif sans rejouer la préparation. L’hôte installe la valeur extérieure retournée. |
| Répondre | `action_feedback_document` | Seulement `adopted` ou `not_adopted`, jamais la raison interne. À transmettre après installation de l’état. |

`allowed` est une liste/tuple de clés publiques du **même binding**, fournie par le programme de confiance. Elle n’est jamais lue dans le JSON du client. Elle est vide par défaut aux deux étapes. Un rôle nommé `administrator` n’a aucun privilège implicite. La bibliothèque ne connaît pas les métiers, institutions, règles de consentement ou relations de délégation du jeu.

## Commandes prises en charge

`priority` fixe la priorité d’une demande existante à l’entier explicitement proposé. Cette valeur est visible dans le menu sous forme de chaîne décimale exacte. Elle ne modifie ni l’ancienneté, ni les conditions, ni le travail déjà engagé et ne lance pas un arbitrage.

`withdraw` retire seulement la demande d’attente. Une activité suspendue reste suspendue avec ses acquis et engagements selon son état existant.

`cancel` retire cette demande et annule son activité par le chemin atomique natif. Les reliquats de matière et moyens sont libérés conformément aux contrats C05i/j/k, sans remboursement des consommations ni disparition des produits acquis.

Les trois propriétaires extérieurs `ActivityDispatch`, `AssignmentQueue` et `ConditionedAssignments` sont pris en charge. C05p remonte les plans par leurs `prepare_update` existants : les alternatives retirées sont nettoyées, les justificatifs conservés et les protections du propriétaire extérieur respectées. Ne pas adopter seulement une file intérieure d’une composition plus riche.

Ce lot ne propose ni démarrage/arbitrage global, ni changement de justificatif, ni libération forcée d’un équipement tiers, ni écriture libre de paramètres. Un ordre collectif aurait une portée plus large qu’une occurrence ; il exige un contrat distinct.

## Péremption et changements de droits

Chaque liaison vise le **même objet propriétaire immuable**, pas seulement un numéro de révision. Changer la source avant préparation ou adoption refuse le contrôle ancien, y compris si un justificatif remplacé garde la même valeur booléenne. Une vraie opération neutre conservant le même propriétaire ne l’invalide pas. Cette règle est volontairement conservatrice : une modification sans lien peut aussi exiger une nouvelle proposition. Aucun nouvel essai silencieux n’est effectué.

Le destinataire effectif doit inclure le contexte pertinent choisi par l’hôte. Les permissions courantes doivent être recalculées à chaque frontière. Retirer une permission entre préparation et adoption empêche l’adoption, même si la source est inchangée. À l’inverse, donner un droit plus tard ne transforme pas une préparation refusée en préparation admise : il faut une nouvelle demande explicite.

Chaque liaison génère un contexte de routage aléatoire de 128 bits, indépendant du générateur de simulation. Une requête d’un ancien menu ne peut pas sélectionner silencieusement une nouvelle occurrence portant la même clé publique. L’unicité est probabiliste, pas un registre mondial d’identités. Ce nonce n’est **pas une authentification** : audience et permissions restent obligatoires. Seule l’enveloppe de routage varie, pas le résultat de simulation. Les tests de données publiques neutralisent cette seule valeur indépendante.

Après chargement, les propriétaires et tickets sont nouveaux : reconstruire les liaisons et les permissions, sans restaurer les anciens menus comme capacités. Aucune sauvegarde de permission ou de préparation n’est introduite.

## Adoption, concurrence et répétition

Comme les autres propriétaires immuables, `adopt_action` retourne une nouvelle valeur ; il n’écrit pas dans un serveur ou une base. L’hôte doit sérialiser **lecture de la source courante, vérification des droits, adoption et installation**. Ne pas envoyer un succès avant d’avoir installé `result.owner`. Pour un environnement concurrent, cette installation exige le mécanisme de verrouillage ou de comparaison-échange de l’application. La bibliothèque ne fournit pas de transaction distribuée.

Une répétition sur la nouvelle source refuse l’ancienne préparation. Une préparation déjà calculée n’exécute pas de nouveau les règles à l’adoption. Une commande réellement neutre peut être répétée sans effet : cela n’est pas une garantie de déduplication persistante de requêtes réseau. Ne pas garder plusieurs autorités vivantes puis choisir arbitrairement leurs résultats. Les reçus durables C01b restent un autre contrat, non raccordé automatiquement ici.

## Retour situé et limites de divulgation

`adopted` signifie que **le contrôle demandé** a été adopté, pas que l’activité démarre ou se termine. `not_adopted` ne précise pas si le droit manque, si le menu est ancien, si la cible manque ou si une règle refuse. Ni raison libre native, ni source, détenteur, révision ou compteur caché ne sont exportés.

Une explication plus détaillée demande un nouveau diagnostic C05n et une projection C05o explicitement autorisée. Les exceptions de contrat ou de programmation restent à l’hôte ; un serveur ne doit pas transmettre leurs messages ou traces au client. Les entrées réseau se décodent avec le codec strict et ses limites ; `ActionIntent.from_wire` contrôle ensuite un schéma fermé et refuse les paramètres injectés.

La non-divulgation ne couvre pas toute déduction depuis un succès autorisé, les effets matériels visibles, le temps de calcul, les autres écrans ou une politique erronée. Les libellés viennent de l’hôte et doivent eux-mêmes être publics. Le module produit des données, pas du HTML : le consommateur doit utiliser l’échappement adapté à son rendu. Aucun booléen automatique « bouton disponible » n’est calculé depuis le monde caché.

## Exemple technique autonome

Fixture de contrat, pas un scénario de jeu. Aucun diagnostic ou droit d’action n’est déduit automatiquement.

```python
from noyau.activities import ActivityDefinition, Stage
from noyau.activity_group import ActivityGroup
from noyau.activity_dispatch import ActivityDispatch, DispatchPolicy
from noyau.contracts import StableId
from noyau.exclusive import ExclusiveBook
from noyau.exclusive_activities import ExclusiveActivityGroup
from noyau.resource_actions import ResourceState
from noyau.temporal import Clock
from noyau.admission_actions import (
    ActionSpec, ActionIntent, bind_actions, action_menu, action_menu_document,
    prepare_action, adopt_action, action_feedback_document,
)

clock = Clock(StableId("demo", "clock"), StableId("demo", "epoch"))
group = ExclusiveActivityGroup(ActivityGroup(clock, ResourceState(None, None)), ExclusiveBook([]))
added = group.prepare_add("private-work", ActivityDefinition("task", clock,
    [Stage("done", clock.duration(4))]), {}, means=[])
group = group.commit(added)
owner = ActivityDispatch(group, DispatchPolicy("priority", "bypass"))
queued = owner.prepare_enqueue(added.handle)
owner = owner.commit(queued)
binding = bind_actions(owner, "role", [ActionSpec(
    "raise", "Proposer la priorité 5", queued.ticket, "priority", 5)])
menu = action_menu_document(action_menu(binding))
assert "private-work" not in str(menu)
intent = ActionIntent.from_wire({"schema": "noyau.action_intent", "version": 1,
    "context": menu["context"], "action": "raise"})
prepared = prepare_action(owner, binding, intent, audience="role", allowed=["raise"])
assert prepared.accepted
assert owner.entries["private-work"].priority == 0
# Les droits ont pu changer pendant que la demande était préparée.
denied = adopt_action(owner, prepared, audience="role", allowed=[])
assert denied.owner is owner and not denied.adopted
assert action_feedback_document(denied)["status"] == "not_adopted"
# Ici l'hôte vérifie explicitement un droit courant puis installe l'état.
result = adopt_action(owner, prepared, audience="role", allowed=["raise"])
assert result.adopted
owner = result.owner
assert owner.entries["private-work"].priority == 5
assert owner.group.read(added.handle).mode == "ready"
assert action_feedback_document(result)["status"] == "adopted"
```

Les bornes `ActionLimits` limitent les choix et les événements de la commande native. Les dépassements ne publient aucun préfixe. Les coûts des copies natives restent ceux des composants existants ; aucune garantie de temps constant ni nouvelle mesure de performance n’est annoncée.

Voir le [plan](PLAN_C05P_ET_SUITES.md) et le [catalogue](../catalogue/c05p.json). L’interface de jeu, les droits métier, l’authentification et l’intérêt ludique restent à composer et à éprouver.
