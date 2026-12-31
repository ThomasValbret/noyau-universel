# X1 et F09.2 — Suivre une intention d’apport

[Déc* — LOGICAL_DELEGATION] Front X, relecture D, V, F06 et coordination.
[Décision de coordination](https://github.com/ThomasValbret/noyau-universel/pull/50#issuecomment-8248222395) · [X1](X1_APPORTS_ACTIVITES.md) · [reçu](../receipts/x1-suivi-2026-12-31.json).

## Fiche de raccord et cas d’acceptation

[R] L’intention porte sur la livraison de deux portions. Une session X1
locale, un agent, une tentative à la fois. L’hôte sérialise les appels.
Aucune modification de X1, F06, V ou D.

- Soumettre uniquement la proposition F09.1 exacte. X1 revalide signal,
  date, mandat et occurrence. En cas de refus initial, publier un refus
  sans liaison. Après admission, publier acceptation puis démarrage.
- Lier un alias d’admission local à l’occurrence native. Le ticket de matière
  reste chez F06. Aucun ticket C05k dans ce profil.
- Si le travail est terminé mais le transit reste ouvert, retenir la fin.
  Aucun état de pause inventé. Pour publier la fin, exiger le reçu X du
  dernier jalon exact, son curseur V acquis et l’absence de transit.
  Vérifier refus, réessai, perte d’accusé et saturation à crédit nul.
- Une interruption après le premier apport conserve l’acquis et libère
  le solde. Seule l’annulation effective produit le rapport d’interruption.
- Même horloge F01, profil E. Dater le fait et sa réception séparément.
  Vérifier réception différée, lacune, relivraison, répétition, rapport
  étranger et ancienne occurrence. Une lecture ne fait avancer aucun état.
- La confirmation X distingue crédit et excédent en points. L’accusé D
  décrit seulement le traitement du rapport. Aucune sauvegarde commune.

## Note de passage de X à D, V, F06 et coordination

[O] Raccord local implémenté et éprouvé avec les partenaires réels.
[Adaptateur](../noyau/intake_followup.py) · [banc](../examples/intake_followup.py) ·
[tests](../tests/test_intake_followup.py) · [revue et CI de tête, PR 52](https://github.com/ThomasValbret/noyau-universel/pull/52).
La fusion relève de la coordination.

### Responsabilités et publication

[Déc*] Le demandeur peut vouloir savoir si les deux portions demandées
ont été livrées ou si l'activité a été interrompue après la première.
Il consulte la dernière connaissance autorisée de l'agent. L'hôte garde
le détail des mouvements et des points effectivement crédités.

1. Construire une seule fois `IntakeFollowup(session)` sur une
   `IntakeSession` prête en mode agent. Garder `choose`, `advance`,
   `change_rate` et les lectures sur la session. Réserver **toutes**
   les soumissions, confirmations, annulations et renouvellements à cet
   adaptateur jusqu'à la fin du flux. Le script X1 demeure indépendant.
2. Appeler `submit(proposal, permitted=..., disclose=...)` sur la proposition
   courante, valide au tic de décision et expirée au suivant. Une erreur
   de validation ou une abstention n'ouvre aucune tentative. Le retour
   métier de X1 installe `submitted`. Un refus initial donne seulement
   `refused` au rang 1. Sinon F06 réserve deux unités et démarre.
   X conserve `accepted` et `running` aux rangs 1 et 2, au même tic.
   La liaison associe l'alias local `x1.admission` du tic de soumission
   (une demande par date) à l'occurrence X1 exacte. Ces identifiants
   restent dans le flux de cet agent et de cette session.
3. À chaque jalon, X1 publie ensemble un débit F06 d'une unité
   `x1.portion` et un transit. Seul V applique l'apport, en points
   entiers de son échelle. Passer le transit original à
   `confirm(transit, accepted=...)`. La fin de travail avec transit
   ouvert ne produit aucun nouveau rapport. La connaissance reste
   `running` si l'agent a reçu le démarrage.
4. X exige le dernier jalon à la date de fin, son occurrence, le reçu
   `intake_session.Delivery` du transit exact (`applied` ou
   `already_applied`), le curseur V acquis et le transit fermé.
   Alors seulement il conserve ce reçu dans `completion` et émet au
   rang 3 `completed` avec `x1.confirmation` et le numéro d'apport V.
   La livraison peut laisser un besoin ou produire un crédit nul.
   Autre issue, `cancel(session.occurrence)` hors transit émet
   `cancelled` au rang 3 après l'annulation native, sans résultat.
   F06 libère le reliquat. Les effets acquis restent acquis.
5. Seul l'hôte voit `reports` et `completion`. Après autorisation, il
   livre chaque original par `receive(report, at=...)`. Seul l'accusé
   `intentions.Delivery` avec `applied` change `intention`, la connaissance
   F09.2. Aucune livraison de rapport ne déplace le monde.

### Dates, erreurs et reprise

Même horloge F01, tics entiers locaux. X1 s'arrête à la première date
utile atteinte. À égalité, constater le seuil V, traiter le jalon inclusif
et confirmer avant de traiter l'information extérieure. X1 fixe cet ordre.
Le rang ordonne les rapports simultanés. La date de réception peut dépasser
celle du fait et celle du monde. Conserver la date du fait même après avance.

- Jusqu'à la soumission suivante, relivrer les originaux conservés (trois
  au plus). Sur `gap`, livrer le rang manquant puis représenter le suivant.
  Aucun tampon implicite. `duplicate`, `stale` et `foreign_proposal`
  n'adoptent rien. Une copie de la tentative courante donne
  `unissued_report`. Une réception antidatée donne `receipt_time`.
- En cas de refus tardif de V ou de perte de son accusé, représenter le
  même transit encore ouvert. Deux essais d'application au plus par
  transit. Le curseur déjà acquis permet de récupérer le reçu sans
  recrédit. Budget épuisé sans acquis, le transit reste bloqué. Un reçu
  incohérent après publication donne `unverified_intake`. Arrêter et
  examiner les états publiés, sans compensation ni clôture déduite.
- Après annulation ou fin, `renew()` exige la clôture reçue et la date
  de réception atteinte par X1 (`intention_open`, `receipt_pending`).
  Après refus initial, la session est encore prête. Dans les deux cas
  F09.2 exige une nouvelle décision plus tardive et au moins à la date
  de réception. Une panne remonte sans bascule vers le script.
- Reprise en mémoire seulement. Le point de reprise D2 restitue la
  connaissance seule. Il ne restitue ni la provenance des rapports,
  ni la session X1, ni le transit. Aucun protocole de pause ou de
  sauvegarde conjointe. [R] Avant toute extension à la reprise durable,
  spécifier comment retrouver l'original d'un rang après redémarrage.

### Versions éprouvées et reproduction

[O] Base de branche `294493590bbc763f23db27ce38561dc718de7221`.
La [PR 50](https://github.com/ThomasValbret/noyau-universel/pull/50) a
depuis intégré [F09.2](F09_2_SUIVI_INTENTION.md) à `main`. Les essais
exigent ce partenaire. Sur la branche isolée sans D2, le module de tests
signale une omission et le banc est indisponible.

| Contrat consommé | SHA |
| --- | --- |
| F00, F01 et F06 C05e via X1 | `6e9098523bc1e6a8555442a720b3059f8af40c22` |
| F07.1 | `4636263b8e8c1434b90a070fcf20605235af02bf` |
| F09.1 | `c3d52ecd23c4609c9dc99819ef43653f0e734b05` |
| X1 | `92b5d0907fdb918482187bad8fda9b6f2da0e33b` |
| F09.2 ordered-intention-reports/v1 | `7a552fceac2317cdf705144630bf808a3cded33c` |

Depuis un clone disposant des deux commits, reconstituer les sources
testées sans changer de branche. Le reçu identifie aussi l'arbre complet.

```bash
set -eo pipefail
m=ab2733ce3bedd32f5df320c9f923d5ebd56cd141
x=83f8d0fc65dd1ade7a2805f4ecb46a239e63cea3
d=$(mktemp -d)
git archive "$m" | tar -xf - -C "$d"
git archive "$x" noyau/intake_followup.py examples/intake_followup.py tests/test_intake_followup.py | tar -xf - -C "$d"
cd "$d"
for py in python3.12 python3.13; do
  "$py" -S -m examples.intake_followup
  for p in 'test_intake*.py' 'test_intentions*.py' 'test_decisions*.py' test_functional_reserve.py; do
    "$py" -S -m unittest discover -s tests -p "$p"
  done
done
```

[O] Sur chaque version, 87 tests ciblés dont 17 du raccord, sans omission.
Les pannes injectées concernent les accusés et le routage des reçus.
La suite complète se lance avec `python -m unittest discover -s tests -v`.
Dans le banc, la fin au tic 6 suit deux apports, l'annulation au tic 3
en conserve un. L'agent apprend l'issue au tic 9 dans les deux cas.
Ce sont des conventions d'essai.
