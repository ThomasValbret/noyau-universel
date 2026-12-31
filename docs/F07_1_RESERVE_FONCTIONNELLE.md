# F07.1 — Réserve fonctionnelle et besoin

Front V · contrat expérimental v1 de `noyau.functional_reserve` · [reçu et statut](../receipts/f07-1-2026-12-31.json).
[Déc* — LOGICAL_DELEGATION] Règle de jeu paramétrable sans calibration biologique.
F07 possède une seule variable interne. Le profil hôte fournit l'horloge, les
identités non réaffectées et, éventuellement, une source simplifiée déclarative.
Il garde toute responsabilité sur les autorisations, les conversions et le stock.

## Valeurs et temps

`ReserveProfile(reserve_id, source_id, unit, clock, capacity, threshold)` fixe
trois `StableId` F00 (cible, flux admis, échelle abstraite) et une `Clock` F01
unique par identifiant. `FunctionalReserve(profile, *, now, value, rate)` reçoit
un `Instant` de cette horloge. Profil E discret exact, entrées entières de 0 à
2⁶³−1 hors booléens, capacité positive, seuil strictement inférieur à la capacité.
La valeur appartient à [0, capacité]. Besoin si valeur ≤ seuil.
Le taux est une dépense en points de cette échelle par tic local.

- `read()` donne un état immuable interne. `next_due()` donne le premier tic futur
  atteignant ou franchissant le seuil, puis zéro, par division arrondie au supérieur.
  `None` si aucun dans le domaine de l'horloge. Toute écriture impose de relire.
- `advance(target)` s'arrête à la première échéance ou à la cible. Examiner
  `after.now`, `entered_need` et `emptied` (possiblement ensemble) avant de poursuivre.
  Sur Δ tics, dépense demandée = ancien taux × Δ, `spent` = part disponible,
  `deficit` = demande non servie, signalée sans dette. Produits et bilans en entiers
  Python exacts. À commandes identiques, fractionner préserve valeurs, cumuls et
  dates des transitions. La révision locale compte les publications en entier
  Python. Une avance nulle sans changement de taux conserve l'état exact.
- `change_rate(at, rate)` rend le même bilan et installe le taux après règlement
  à cette date. Une échéance strictement antérieure impose une avance préalable.
  À date égale, régler d'abord l'intervalle échu puis les commandes ponctuelles
  dans l'ordre explicite des appels sérialisés par l'hôte. Aucun ordre F06 implicite.

## Passage à D

`signal(disclose=True)` fournit seulement `NeedSignal(reserve_id, at, revision, needed)`.
Sans permission explicite, `signal()` rend `None` (inconnu). Le fournisseur hôte
ou F08 vérifie le destinataire et la permission avant chaque divulgation.
Validité immédiate à la date du fait et pour cette seule révision de cette instance.
Revalider à la livraison, y compris au même tic. Une observation différée conserve
sa date propre chez le fournisseur. Ce signal ne transmet ni quantité, ni droit,
ni décision. Aucune lecture ne règle le temps.

## Passage à X

1. À la date courante, `prepare_intake(Intake(reserve_id, source_id, occurrence, at, unit, amount))`
   vérifie la destination, le flux, la date, l'échelle et la quantité positive.
   Le plan indique `credited` (place disponible au plus) et `excess`. Aucun effet.
2. `apply_intake(plan, confirmation=IntakeConfirmation(intake, accepted=True))`
   exige la réalisation déclarée du même apport complet et l'état exact préparé.
   Ici `accepted=True` atteste le résultat obtenu, jamais une intention, une
   permission ou une réservation. `False` refuse sans fermer l'occurrence.
   L'hôte doit vérifier l'effet externe. Une référence seule ne l'authentifie pas.
   En cas de réalisation partielle, préparer à nouveau la quantité réellement obtenue.
3. Une seule publication locale installe valeur, révision et dernière occurrence.
   L'excédent est perdu pour la fonction, sans remboursement implicite. Même un
   crédit nul à saturation clôt l'occurrence. Récupération si la valeur dépasse le seuil.
   Occurrences positives strictement croissantes pour cet unique flux vers cette cible.
   Tout numéro inférieur ou égal au dernier acquis est fermé, trous compris.
   Garantie en mémoire pour la vie de l'instance, sans journal ni reprise F15.
   L'hôte maintient une instance unique, sans clonage ni réaffectation du flux.
   Un plan concurrent devient périmé après publication, même au même tic.

`ContractError.code` distingue notamment `past_time`, `boundary_pending`,
`foreign_intake`, `stale_intake`, `replayed_intake`, `stale_plan`, `intake_refused`,
`invalid_plan` et `confirmation_mismatch`. Un type de plan, de confirmation ou
de permission incorrect lève `TypeError`. Aucun refus ne publie de préfixe. Si la source a déjà
débité, X doit suivre l'effet en attente et résoudre le refus. Ni transaction
inter-propriétaires, ni reprise automatique, ni raccord F06/F08/F09 éprouvé.
Seuls F00/F01 de la base KEEP du reçu sont requis. Une opération calcule au plus
une frontière sans balayage. Seuls le profil et l'état courant sont conservés.

## Utilisation

Exécuter `python3 -m examples.functional_reserve` depuis le dépôt pour
[l'exemple autonome](../examples/functional_reserve.py).
Exemple conceptuel non simulé : dans une colonie abstraite, un fournisseur
autorisé peut signaler le besoin d'entretien à un opérateur. Une intervention
prévue puis interrompue sans effet laisse la réserve inchangée à cet instant.
Seul un résultat effectivement obtenu permet de créditer des points.
