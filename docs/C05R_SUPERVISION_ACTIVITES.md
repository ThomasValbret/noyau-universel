# C05r — Conditions de continuation et contrôle explicite du travail

31 décembre 2026. Base KEEP : `adcc58ecd76c9c9db685745cd5151783a6fd3054` (C05q).
Résultats effectivement exécutés dans le [reçu](../receipts/c05r-2026-12-31.json) ; le présent contrat ne constitue pas une preuve de test.

## Une capacité facultative, pas une surveillance universelle

`noyau.activity_supervision` relie les jugements déjà adoptés de C05m aux contrôles de pause et d'annulation existants. Aucun ancien moteur n'est modifié. Les applications qui n'importent pas ce module gardent exactement leur fonctionnement. Le raccord ne connaît ni vaisseau, ni village, ni machine dangereuse.

Une condition d'admission n'est pas automatiquement une condition de continuation. L'hôte doit déclarer quelles occurrences surveiller et quelles conditions lire. Aucun lien n'est déduit des conditions de la demande initiale ou du nom d'une activité. Une activité non surveillée continue selon ses règles antérieures.

Trois étapes restent distinctes : recevoir une information ; choisir et adopter un jugement dans `ConditionedAssignments` ; demander puis adopter un contrôle. Un avis en transit n'est pas une connaissance, et sa réception n'arrête rien. Le raccord C03b/C05m conserve ses règles de provenance et de dates ; C05r ne choisit pas le rapport à croire.

## Configuration explicite

Une `WorkGuard` désigne un `ActivityHandle` exact, une liste non vide de noms de conditions, une réponse `on_false` et une réponse `on_unknown`. Les deux réponses sont obligatoires et choisies parmi `continue`, `pause`, `cancel`. Une `SupervisionPolicy` conserve une liste immuable de règles, au plus une par occurrence. L'ordre des contrôles suit le rang d'admission des activités, pas leur nom ni l'ordre de la liste de règles.

Les conditions d'une règle forment une conjonction : un faux connu donne `refused`, sinon un inconnu donne `unknown`, sinon `satisfied`. Pour `satisfied`, l'opération est toujours `continue`. Un faux connu domine donc un inconnu dans cette formule ; cela n'est pas une hiérarchie universelle de danger. L'hôte peut choisir des règles différentes dans un autre profil. Les noms responsables de ce résultat sont distingués des autres témoins simplement consultés.

| Lecture | Réponse |
| --- | --- |
| Toutes les conditions sont vraies et valides | `continue` : ne rien changer, sans avancer le travail |
| Au moins une condition est fausse et valide | Réponse `on_false` déclarée |
| Aucun faux, mais une absence, un inconnu, une validité future, une expiration ou une invalidation | Réponse `on_unknown` déclarée |
| Activité prête, suspendue, achevée ou annulée | `not_running` / `none` : aucun contrôle, aucune lecture de ses conditions |

Un travail à taux nul reste en cours et peut être surveillé. Une activité déjà suspendue n'est pas annulée par ce premier profil, même si une règle porte `cancel`. Les commandes directes existantes restent disponibles pour ces autres cas. Une amélioration du jugement ne reprend ni ne réinscrit automatiquement le travail.

## Lire, préparer, adopter

```python
from noyau.activity_supervision import (
    WorkGuard, SupervisionPolicy, inspect_supervision,
    prepare_supervision, adopt_supervision,
)
from examples.supervised_work import make_owner

owner, handle = make_owner()
policy = SupervisionPolicy([
    WorkGuard(handle, ["g"], on_false="cancel", on_unknown="pause"),
])
reading = inspect_supervision(owner, policy, at=owner.now)
# Ici seulement, l'hôte choisit explicitement la prochaine expiration connue.
time = owner.prepare_advance(reading.next_change_at)
assert time.accepted
owner = owner.commit(time)
plan = prepare_supervision(owner, policy, at=owner.now)
assert plan.accepted
owner = adopt_supervision(owner, plan, policy=policy)
assert owner.group.read(handle).mode == "paused"
```

La lecture est passive. Elle propose une réponse et conserve les témoins datés utilisés ; elle n'applique aucune commande. La préparation construit un candidat complet en passant par les chemins C05i/k/l/m. L'adoption retourne ce candidat sans relire les conditions ni rejouer les contrôles. L'hôte doit sérialiser la vérification de sa politique courante, l'adoption et l'installation de la référence retournée avant d'annoncer un résultat.

La source doit rester exactement la même ; un changement de temps, de matière, de file ou de provenance peut périmer le plan. La politique courante doit aussi être le même objet immuable : une politique reconstruite, même de contenu égal, exige une nouvelle préparation. Passer volontairement une ancienne politique comme courante ne protège pas d'un hôte défectueux. Ce contrôle local n'est ni une authentification ni une permission provenant du client.

## Une frontière déjà réglée, jamais un arrêt antidaté

`at` est obligatoire et doit être exactement `owner.now`. C05r ne fait aucune avance temporelle. Les contrôles natifs sont préparés avec un budget de zéro nouvel événement ; ils ne franchissent pas de nouveau jalon. Une activité achevée à la frontière reste achevée : la convention historique de règlement des jalons avant contrôle est conservée.

`next_change_at` ne donne que la première frontière de validité future connue parmi les conditions des activités surveillées en cours. C'est une indication passive, pas une promesse de poursuite sûre. L'hôte doit aussi considérer les jalons, les informations arrivantes, les changements d'environnement et ses propres échéances. Une réponse nécessaire maintenant n'est pas résolue en attendant cette indication future.

Si l'hôte avance au-delà d'une expiration avant de demander un contrôle, les résultats déjà adoptés restent acquis. C05r intervient à la date effectivement atteinte ; il ne réécrit pas le passé. Pour réagir à une frontière intermédiaire, l'hôte doit s'y arrêter explicitement. Les modes de résolution temporelle peuvent rester différents entre activités ; aucun balayage de tous les micro-tics n'est ajouté.

## Matière, moyens et atomicité

Une pause suit la politique de moyens de l'activité : `hold` conserve son ensemble exclusif ; `release` le libère. Dans les deux cas, la matière encore réservée reste engagée. Une annulation libère les reliquats de matière et de moyens, sans remboursement des consommations, destruction des produits ni perte du travail acquis.

La libération d'un moyen ne démarre pas son prochain demandeur. Aucun arbitrage, réessai, changement de taux ou cascade n'est exécuté implicitement. Toutes les réponses d'une passe viennent du même instantané de jugements, non d'une réévaluation après chaque annulation.

Un refus tardif rend toute la passe non adoptable : `result=None`, aucun préfixe dans `controls`. L'inspection peut rester disponible comme diagnostic de réponses proposées, pas comme preuve d'actions effectuées. Une exception native remonte à l'hôte et ne modifie pas la source immuable. Les adoptions antérieures — notamment celle du jugement reçu — ne sont pas annulées par ce refus.

## Bornes et diagnostics

`SupervisionLimits` borne règles, références déclarées, conditions actives distinctes et contrôles modifiants. Les budgets de structure et la validité de toutes les références sont vérifiés avant les lectures de conditions ; le budget des contrôles est vérifié avant le premier contrôle natif. Une condition partagée est lue une seule fois. La lecture peut décrire plus de réponses que le budget d'exécution n'en autorise ; la préparation refuse alors l'ensemble, sans le tronquer.

Le rapport de lecture ne conserve ni propriétaire, handle, ticket ni callback. Il contient cependant des identifiants internes, la provenance et les invalidations : **ce n'est pas une vue publique C05o**. Une application doit définir une divulgation adaptée avant de l'afficher au joueur. Les plans locaux conservent leurs références d'autorité et ne sont ni exportables comme commandes ni persistants.

Les contrôles réutilisent des copies de tables et des validations des couches historiques. Les bornes de structure ne sont ni un chronomètre ni une preuve de coût constant. Aucun benchmark existant n'est relancé, aucune cadence Chromebook/ARM64 n'est qualifiée.

## Conservation choisie et reprise

Le format existant `export_conditioned` reprend les activités, acquis, engagements et jugements après supervision. Aucun schéma de sauvegarde n'est modifié. Le chargement ne rejoue ni pause, ni annulation, ni effet.

La politique est une configuration de l'hôte, absente de ce checkpoint. Après reprise, reconstruire explicitement les règles avec les nouveaux handles retournés et la politique métier choisie. Une ancienne règle ne vise pas une nouvelle occurrence de même nom. Omettre ou modifier une politique au chargement change le comportement futur : l'hôte doit assumer et documenter ce choix, pas prétendre avoir restauré une supervision complète. Un format de politique conservable reste une frontière séparée.

## Exemple technique exécutable

```sh
python -m examples.supervised_work
```

Une activité abstraite a consommé 2 unités et produit 1 pièce au tic 1. Son jugement expire au tic 2. Trois branches indépendantes emploient les réponses à l'inconnu : poursuivre conserve le mode en cours et 4 unités réservées ; suspendre conserve ces réservations et le moyen selon `hold` ; annuler libère les reliquats. Dans les trois branches, les 8 unités de matière présentes et la pièce acquise restent identiques. Ces paramètres sont des conventions de test, pas une productivité empirique.

Le programme n'est ni un scénario de jeu, ni une nouvelle interface de l'atelier C05q, ni une preuve de plaisir humain. La livraison est source, sans changement de version de paquet ou nouvelle wheel. Bibliothèque standard seulement, pas de GPU requis.

Voir le [plan](PLAN_C05R_ET_SUITES.md), le [catalogue](../catalogue/c05r.json), le [reçu](../receipts/c05r-2026-12-31.json) et le [programme autonome](../examples/supervised_work.py).
