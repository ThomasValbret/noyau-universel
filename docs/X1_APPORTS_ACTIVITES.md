# X1 — Apport par activité, sans carte

[Déc* — LOGICAL_DELEGATION] Front X, implémentation et essais croisés.
Relecture attendue des consommateurs V (confirmation) et D (vue et occurrence),
puis du coordinateur (compatibilité et fusion). Aucun changement de leurs interfaces.
[Reçu](../receipts/x1-2026-12-31.json) · [coordination](FRONTS_ET_CONVERGENCES.md).

## Fiche de raccord, profil E v1

Une réserve, une source, un destinataire, une activité à la fois. L'hôte
sérialise les appels. Unité de stock discrète, point fonctionnel abstrait
et tic de la même horloge F01 sont distincts. Aucune calibration biologique.

- V possède la dépense et le besoin. L'hôte ne communique à D que la
  préférence dérivée du signal autorisé, à sa date et révision courantes.
  Un signal caché reste inconnu. Une lecture ne fait pas avancer le temps.
- D propose pour cette occurrence ou s'abstient. Une commande scriptée
  utilise la même admission. L'hôte contrôle séparément le mandat.
- F06 (C05e) réserve au départ, puis transforme une unité par jalon
  confirmé. Le registre de ressources est seul propriétaire du stock.
  Deux jalons positifs permettent une interruption après un premier acquis.
- X publie ensemble le débit F06 et le transit, puis demande
  la confirmation explicite chez V. Un refus laisse le transit en attente
  et bloque la suite. Aucun remboursement, aucun nouveau débit au réessai.
- Arrêt au premier changement utile. À égalité, régler l'intervalle de V
  et constater le seuil, traiter le jalon inclusif, confirmer l'apport,
  puis rendre la main pour l'information extérieure. Ce choix appartient
  à X1. C05s règle les jalons natifs avant la remise à l'hôte et ne
  coordonne pas V. Un rendez-vous ne vaut pas connaissance.
- Reprise en mémoire seulement. Ni sauvegarde commune, ni reprise implicite,
  ni planification F09.2, déplacement X2 ou présentation X3.

## Cas d’acceptation

1. V évolue, le signal accessible motive une intention D. Le script aboutit
   au même bilan. Admission seule et lecture répétée ne donnent aucun point.
2. Source épuisée ou réservée ailleurs, mandat absent, vue périmée ou cible
   remplacée empêchent l'admission sans changer les engagements.
3. Interrompre après un jalon conserve son coût et son apport et libère le solde.
4. Refus tardif ou panne de V conserve le transit. Un retour répété ou
   d'une autre occurrence ne crédite rien et ne clôt pas la suivante.
5. Seuil, fin et rendez-vous simultanés donnent les mêmes acquis par petites
   et grandes demandes. Respecter les dates d'arrêt intermédiaires.
6. Budget incomplet, réessais bornés, D facultatif en mode script, panne
   d'un partenaire requis et limites de reprise restent observables.

## Note de passage au coordinateur

[O] La composition locale est éprouvée sur les versions ci-dessous.
Les pannes injectées testent les chemins d'erreur. Le déroulement nominal,
les refus métier et les deux modes utilisent les implémentations réelles.
La revue de compatibilité reste à faire. Les suites complètes, le statut
de fusion et la CI de tête se lisent dans la [PR 46](https://github.com/ThomasValbret/noyau-universel/pull/46).

| Partenaire | Révision éprouvée | Contrat consommé |
| --- | --- | --- |
| KEEP et F06 | `6e9098523bc1e6a8555442a720b3059f8af40c22` | [C05e](C05E_ACTIVITES_DANS_LE_TEMPS.md), C05a/c/d, valeurs F00 et temps F01 |
| [V, PR 45](https://github.com/ThomasValbret/noyau-universel/pull/45) | `4636263b8e8c1434b90a070fcf20605235af02bf` | [F07.1 v1](https://github.com/ThomasValbret/noyau-universel/blob/4636263b8e8c1434b90a070fcf20605235af02bf/docs/F07_1_RESERVE_FONCTIONNELLE.md), instance unique, signal, échéances et confirmation |
| [D, PR 47](https://github.com/ThomasValbret/noyau-universel/pull/47) | `c3d52ecd23c4609c9dc99819ef43653f0e734b05` | [F09.1 v1](https://github.com/ThomasValbret/noyau-universel/blob/c3d52ecd23c4609c9dc99819ef43653f0e734b05/docs/F09_1_DECISION_ET_INTENTION.md), vue, politique, contrôle et proposition |
| X | `23e9b3972b99b6d45d66b3976d51ed57eaa2a7a3` | [Activité](../noyau/intake_activity.py), [session](../noyau/intake_session.py) et [banc](../examples/intake_session.py) |

Seule `portion_activity` fonctionne avec la base seule. Elle construit une
occurrence C05e prête, dont chaque export est à livrer par son hôte.
`IntakeSession` requiert V. Le mode agent requiert en plus D. Importer D
échoue s'il manque en mode agent. Toute panne remonte sans bascule de mode.
[O] Les deux dépendances sont entrées dans `main` aux révisions éprouvées
par les fusions `540eae9a4a042e4913ee596c48c8805c476698e3` (V) puis
`c44dc2aaa169646f0a9fe956eb101e93cda4937c` (D). La branche X garde
sa base propre. Rejouer les essais sur toute nouvelle combinaison.

### Autorités, données et durée de validité

L'hôte confie à la session l'usage exclusif d'une instance V et d'un
`ResourceState` avec `ReservationBook`. Ne pas continuer à écrire par les
références d'entrée. `read()`, `work`, `pending`, `Step` et les diagnostics
D sont privés. Seul l'hôte vérifie le destinataire, la divulgation et le
mandat. Aucun F08 ni F11 obligatoire.

1. `choose(disclose=..., budget=...)` construit une seule action de rang 0
   pour le service X1, opération `start` sans paramètre. Le besoin autorisé
   vaut 1, son absence 0, l'inconnu `None`. Minimum 1. Le rang et la liste
   ne révèlent rien de plus. Observation et disponibilité au tic t,
   expiration exclusive à t + 1, refus si non représentable. Une seule
   projection adoptée par agent et date, révision locale t. Le signal
   original et sa révision Python restent chez l'hôte. Le contrôle F09
   est installé même en attente ou si le budget est insuffisant.
2. `submit(proposal, permitted=..., disclose=...)` revalide l'objet exact,
   sa date, son occurrence et le signal courant, y compris la révocation.
   Une vue changée exige une nouvelle décision à une date ultérieure.
   En mode sans agent, `script(permitted=...)` commande directement.
   Les deux chemins demandent la même réservation de deux portions,
   au plus une demande d'admission par date, même en cas de refus.
   `allowed` atteste le démarrage. `permission_denied` et les motifs
   natifs comme `insufficient_available` ne prélèvent rien.
3. Le bac nommé par `source` doit correspondre au flux V
   `StableId("x1.bin", source)`. Une unité indivisible `x1.portion`
   (`item`) exportée par jalon vaut `points` unités de l'échelle déclarée
   de V. Les deux durées positives sont des tics actifs supplémentaires.
   Entiers F00 hors booléens, dates et quantités non négatives. Excédent
   perdu selon V, même à crédit nul. Aucune équivalence physique.
4. `advance(target, external=..., max_events=...)` traite au plus une
   frontière parmi cible, prochain jalon, seuil ou épuisement et rendez-vous.
   Lire `reached_at`, `balance`, `transit` et `external_due` ensemble.
   Zéro événement autorisé peut arrêter la demande avec
   `event_budget_exhausted`, sans préfixe. Si V s'arrête plus tôt,
   X écarte le jalon futur et réduit l'avance F06. Aucun pas global.
   Un rendez-vous reste à fournir à chaque appel jusqu'à son traitement.
   L'hôte doit confirmer tout transit avant de traiter cette entrée.
   `change_rate` applique une vraie commande au présent. Ni [C05r](C05R_SUPERVISION_ACTIVITES.md)
   ni [C05s](C05S_PROGRESSION_SUPERVISEE.md) ne sont invoqués pour ce cas.
5. Le candidat F06 n'est installé qu'avec le `Transit` dérivé de l'export.
   `confirm(transit, accepted=True)` atteste le résultat de ce jalon précis.
   Le transit associe l'occurrence au jalon F06 (index et date), à la
   quantité exportée en items et à la conversion `x1.portion-to-points/v1`.
   Le reçu `Delivery` rapporte crédit et excédent calculés par V, y compris
   en cas de saturation ou d'accusé perdu.
   Les références de transit, d'annulation et de proposition sont locales
   à la session, vérifiées par identité. Un retour copié, répété ou
   étranger ne ferme rien. X prend le numéro suivant du curseur V.
   Après perte de l'accusé, X vérifie son curseur et clôt le transit exact
   avec `already_applied` sans appeler à nouveau l'effet.
6. `accepted=False` produit `intake_refused`. Panne ou refus laisse le
   débit et le transit visibles. `pending_intake` interdit de poursuivre.
   Deux essais de livraison au maximum, chacun sur appel explicite.
   Après deux échecs sans publication, `confirmation_budget` laisse la
   session bloquée pour diagnostic. Aucun abandon ou remboursement inventé.
   `cancel(session.occurrence)` conserve les acquis et libère seulement le
   solde. `renew()` recrée explicitement une activité prête après clôture,
   avec le stock restant. Aucune réactivation cachée.

Aucun rechargement X1. La réconciliation couvre seulement une instance
vivante et son flux exclusif. Les checkpoints F06 isolés ne reconstituent
ni le transit, ni V, ni le contrôle D. Aucune garantie de persistance,
d'authentification, de concurrence ou d'atomicité distribuée.

## Reproduire les essais

Depuis le dépôt, avec les objets Git des trois PR disponibles. Si nécessaire,
`git fetch origin refs/pull/45/head refs/pull/46/head refs/pull/47/head`
les récupère sans toucher aux branches. Ce bloc Bash ajoute à X les fichiers
d'exécution et de test des partenaires dans un répertoire neuf. Aucun accès réseau à l'exécution.

```bash
set -eo pipefail
X=23e9b3972b99b6d45d66b3976d51ed57eaa2a7a3
V=4636263b8e8c1434b90a070fcf20605235af02bf
D=c3d52ecd23c4609c9dc99819ef43653f0e734b05
dest=$(mktemp -d)
echo "$dest"
git archive "$X" | tar -x -C "$dest"
git archive "$V" noyau/functional_reserve.py tests/test_functional_reserve.py examples/functional_reserve.py | tar -x -C "$dest"
git archive "$D" noyau/decisions.py tests/test_decisions.py tests/test_decisions_dispatch.py examples/limited_decision.py | tar -x -C "$dest"
cd "$dest"
for py in python3.12 python3.13; do
  "$py" -S -m examples.intake_session
  "$py" -m unittest discover -s tests -p 'test_intake*.py'
  "$py" -m unittest discover -s tests -v > "$py.log" 2>&1 || { tail -80 "$py.log"; exit 1; }
  grep -E "Ran [0-9]+ tests|^OK|C05S_PROGRESS_ORACLE_CASES" "$py.log"
done
```

Sur une arborescence déjà réunie, lancer directement les commandes Python.
La CI standard de X sans V garde les quatre essais [F06](../tests/test_intake_activity.py)
et signale explicitement le module [croisé](../tests/test_intake_session.py)
ignoré. Sans D, ses cas agent sont ignorés. Exiger le banc et les 23 tests
X1 sans omission pour la combinaison. Sur la base intégrant V et D,
aucun de ces sauts n'est attendu. Les injections de panne et d'arrêt
anticipé complètent les cas réels. Le contrôle indépendant par tic emploie
36 configurations dans une méthode. Il reste limité au test.

[O] Les deux suites complètes sur les archives ci-dessus donnent chacune
1 862 tests réussis sans omission (Python 3.12.14 et 3.13.5). Elles
précèdent les ajouts M1 et coordination des PR 49 et 48. Les 23 tests X1
et les 10 tests de ces deux ajouts ont aussi réussi ensemble sur la base
intégrant ces ajouts avec les mêmes partenaires.

Dans le banc, le besoin apparaît au tic 2. Les portions réalisées aux tics 3
et 6 font passer la valeur de 3 à 7 puis de 4 à 8. Le second jalon coïncide
avec le seuil et le rendez-vous. Ces chiffres décrivent la fixture.

**Exemple conceptuel, non simulé.** Une colonie suivie sans carte pourrait
signaler un besoin d'entretien. Un automate ou un script demanderait deux
apports successifs. Une interruption après le premier laisserait le reste
disponible pour une autre opération. Aucun résultat ludique ou empirique
n'en découle.

[R] Prochaine tranche bornée, si F09.2 fournit un suivi d'intention,
lier une proposition à son résultat final ou à son interruption et vérifier
les retours tardifs entre deux occurrences. Aucun préalable X2 ou X3.
