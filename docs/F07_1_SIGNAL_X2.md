# F07.1 — Signal fonctionnel pour X2

[Déc* — LOGICAL_DELEGATION] Front V, convention `spatial-reserve/v1`.
[Contrat F07.1](F07_1_RESERVE_FONCTIONNELLE.md) ·
[Exemple exécutable](../examples/spatial_reserve.py).

## Profil et port X

`noyau.spatial_reserve_profile.make_reserve(reserve_id=…, source_id=…,
clock=…, now=…)` crée une F07.1 de capacité 12, initialisée à 8 points.
Le besoin vaut vrai à 4 points ou moins. Le point `x2.reserve:point` est une
échelle abstraite, avec une dépense de 1 point par tic local pendant le
déplacement et l’attente. Ces nombres sont des conventions de scénario.
Le profil utilise les entiers exacts et les bornes de F07.1. Le déficit à
zéro est rendu par le bilan, sans dette. L’hôte fournit l’horloge, l’échelle
temporelle éventuelle et des identités non réaffectées.

- `reserve.next_due()` est une lecture. Elle annonce le premier seuil
  futur, puis l’épuisement, ou `None` si aucune échéance n’est calculable.
  X choisit une date commune aux propriétaires à partir de ces échéances,
  de la cible et de ses propres rendez-vous. La date de F07 ne progresse
  qu’à la suite d’une avance explicite. Recalculer l’échéance après écriture.
- L’exemple choisit le minimum avec l’arrivée du trajet fourni C04c.4.
  Il prépare d’abord la translation pour détecter un blocage. Sur refus,
  aucun des propriétaires n’avance dans cet exemple. Sur acceptation,
  il règle l’intervalle de V avec la session d’apport, puis publie la pose.
  À égalité, le bilan du seuil et l’arrivée sont visibles au même tic.
  La décision de solliciter un apport reste distincte.
- L’intention, l’arrivée et l’admission avec réservation ne créditent
  aucun point. L’exemple rattache la source `StableId("x1.bin", "source")`
  au bac de F06. Une portion exportée par un jalon vaut 12 points dans ce
  banc. Seul le transit exact de ce débit réalisé, explicitement confirmé,
  peut être appliqué à V. Aucun autre stock n’existe dans F07.
- `prepare_intake` et `apply_intake` restent les ports F07.1. Le raccord
  X employé ici est `IntakeSession`. Un refus garde le débit et le transit
  en attente. L’excédent est perdu pour la fonction, sans compensation de
  stock. La même confirmation ne crédite pas deux fois. Une interruption
  après confirmation libère le reliquat de réservation et conserve le
  prélèvement et le crédit acquis. La protection opère pour la vie de
  l’instance V et de son flux d’occurrences, sans sauvegarde nouvelle.

## Port D

L’hôte conserve la réserve et la décision d’autorisation par destinataire.
`observe_need(source, at=date, disclose=permission)` produit une
observation locale seulement au tic atteint, avec la catégorie
`signal.needed`, la date et la révision F07.1, et une expiration exclusive
au tic suivant. `source` est l’instance qui expose `signal` (réserve
directe ou session X). Sans autorisation, sans observation courante ou
sans expiration représentable, le résultat est `None`.

Avant chaque livraison à D, utiliser
`need_preference(source, observation, at=date, disclose=permission)` sur la
même instance. L’opération recalcule la lecture autorisée et vérifie la
date et la révision. Elle rend 1 pour le besoin, 0 pour son absence
et `None` pour l’inconnu, y compris si l’autorisation est révoquée ou
l’observation est périmée au même tic. Ces deux opérations sont passives.
Une horloge étrangère, si un signal est présent, produit `clock_mismatch`.

D reçoit la préférence et la fenêtre de la vue du fournisseur. Pour un
signal courant à t, l’observation est disponible à t et expire à t + 1.
Le fournisseur garde sa propre révision de vue et fixe le rang et les
candidats sans déduire d’information cachée. Il conserve localement
l’observation, la référence d’instance et la révision V. Il ne communique
ni valeur réelle, ni échéances privées, ni références du fournisseur
F06 à D. Une préférence `None` rend la décision incomplète dans la
politique du banc.

## Preuves et limites

L’exemple appelle le vrai [C04c.4](C04C4_ADMISSION_SPATIALE.md), le
[raccord X/F06](X1_APPORTS_ACTIVITES.md) et la vraie
[décision F09.1](F09_1_DECISION_ET_INTENTION.md).
Les essais ciblés vérifient le seuil au tic 4 pendant une attente avant
l’arrivée au tic 7, puis dans une autre tentative à l’arrivée au tic 4.
Ils vérifient aussi un refus spatial sans avance, la projection inconnue,
la révocation, la péremption, et un crédit de 9 points avec 3 points
d’excédent avant interruption du second jalon. Les chiffres sont des
attendus de test.

| Partenaire utilisé | Révision du contrat |
| --- | --- |
| F00/F01 et socle F06 | `6e9098523bc1e6a8555442a720b3059f8af40c22` |
| F07.1 V | `4636263b8e8c1434b90a070fcf20605235af02bf` |
| Vue et décision F09.1 D | `c3d52ecd23c4609c9dc99819ef43653f0e734b05` |
| Hôte d’apport X | `294493590bbc763f23db27ce38561dc718de7221` |
| Admission du parcours C04c.4 | `37a9c6459c66d8561d2ae392252327da58d4158f` |

La composition éprouvée utilise un trajet fourni, toujours en cours
jusqu’à son arrivée, un hôte sérialisant les appels, une réserve et un
flux d’apport. Recherche d’itinéraire, arbitrage de plusieurs mobiles,
transaction inter-propriétaires et reprise après arrêt du processus
restent hors périmètre. La revue par X et D et le raccord dans leur
propre hôte sont des étapes distinctes. Les moteurs et les contrats
existants sont inchangés.

Depuis le dépôt, avec Python 3.12 ou 3.13.

```sh
python3 -B -S -m examples.spatial_reserve
python3 -B -S -m unittest -v tests.test_spatial_reserve_profile
```

```python
from examples.spatial_reserve import run

assert run() == {
    "arrived_at": 4,
    "points_at_arrival": 4,
    "authorized_preference": 1,
    "effect_at": 5,
    "credited": 9,
    "excess": 3,
    "points_after_interruption": 12,
}
```

**Exemple conceptuel.** Un mobile rejoint une borne d’entretien sur un
trajet fourni. Un opérateur autorisé reçoit la catégorie de besoin. Si le
service est interrompu après un premier résultat confirmé, la réserve
conserve ce résultat et les ressources encore réservées sont libérées.
