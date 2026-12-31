# M3 — Sens d'un raccord entre deux ports et proposition C05b

**[D] Contrat M3/v1 et essais hors paquet, droits en attente.** Le front M
propose à la revue F05 un [adaptateur d'exemple](../examples/m3_ports.py).
Une seule capacité de la réserve est évaluée, le prédicat orienté
`connection_geometry.compatible`. Aucun fournisseur admis dans `noyau`.

## Besoin et frontière

Dans un moulin, une trémie alimente un silo par convoyeur. Une offre au silo
ne doit pas permettre de remonter du grain vers la trémie. Les ports peuvent
restreindre le sens de transport même si l'hôte a demandé une liaison
réversible. Dans ce cas M3 refuse la proposition entière.

[F05.A](families/F05-reseaux.md) prévoit des extrémités typées.
[C05b](F05_1_RESEAUX_A_CAPACITE.md) vérifie les identités et applique
le sens déclaré de `Link`. Il ne reçoit ni les repères ni les sens permis
par les ports. Dans la [réserve, lot 04](https://github.com/ThomasValbret/noyau-universel/blob/f52fdb9126c4661080767ae91a6580c1d2a2fa03/inventaire/LOT_04.md),
le raccordement nominal d'équipements dépend d'une implantation et de
routes. Aucun de ces services ne traduit ce contrôle orienté en proposition
C05b. M3 réutilise le solveur et limite l'exemple à deux ports et un lien.

## Provenance

- [Le Vaisseau, chantier/reseaux.py](https://github.com/ThomasValbret/Le-vaisseau/blob/9edb7fc67ac38aed5c372ccbd10f91a5c9b2c6fe/chantier/reseaux.py#L33-L83).
  Blob `8578463b6bf2c365d4504cf7d252c47b1fde225c` identique à la copie F05
  de la PR 43. Lecture historique uniquement. `Reseau.ajouter_port` enregistre
  un sens. `ajouter_segment` contrôle les domaines sans imposer cette
  matrice de sens. Aucune équivalence avec le transport historique revendiquée.
- [Adaptation de réserve](https://github.com/ThomasValbret/noyau-universel/blob/f52fdb9126c4661080767ae91a6580c1d2a2fa03/inventaire/f05_reseaux/connection_geometry.py#L17-L40),
  blob `40ba55e3be8ad488c7fb57563004201e6c8ddfdf`. `Port` normalise les vecteurs
  avec `vector3` et `numeric`. Le prédicat lit deux instantanés. Il ne vérifie
  ni trajet, ni alignement, ni distance, ni capacité.
- [Réserve PR 43](https://github.com/ThomasValbret/noyau-universel/pull/43)
  à `f52fdb9126c4661080767ae91a6580c1d2a2fa03`, statut `reserve_not_core`.
  [D12](DECISIONS.md) et les réserves de droits restent applicables.
  Aucun code du fournisseur repris ni licence choisie.

## Note de passage — M vers F05 et coordination

| Objet | Contrat candidat |
| --- | --- |
| Entrées | L'hôte choisit explicitement une liaison C05b et deux ports validés dans l'ordre `a, b`. Identités distinctes. Les positions en m et les directions spatiales sans dimension restent chez leur propriétaire. Même repère nommé, axes garantis par l'hôte. Aucune conversion automatique. |
| Ressource et unité | Chaque port est associé à un `ResourceKind` C05a. **[Déc* — LOGICAL_DELEGATION]** Pour cet exemple, son identifiant sert aussi de domaine. Les deux déclarations doivent être identiques, unité comprise. Un domaine générique comme « liquide » ne suffit pas à identifier un fluide. La capacité est un compte entier de cette unité par allocation, entre 0 et 2⁶³−1. |
| Sens | Pour `one_way=True`, exiger une réponse positive de a vers b. Pour un lien réversible, exiger aussi b vers a. Garder un seul lien et son flux net signé. Deux ports réversibles ne changent pas le choix d'un lien à sens unique. Identité, ouverture et capacité du lien sont conservées. |
| Sortie | Proposition de `Network` immuable, modèle `ordered-capacity-network/v1`. Une réponse positive ne crée aucun lien dans le monde, autorisation, réservation, contenu ou livraison. L'hôte reste responsable du raccord physique. |
| Horloge et validité | Même configuration initiale pour les deux ports et la liaison. Refaire le contrôle si elle change, avant adoption. L'hôte déclare l'intervalle de l'allocation et rassemble les demandes qui partagent le plafond, dans leur ordre de priorité. Une consultation répétée ne consomme aucune capacité. Aucune fréquence imposée. |
| Publication | L'hôte adopte la topologie. `allocate` rend une proposition. Avec le [registre C05a](C05A_STOCKS_ET_TRANSFERTS.md) facultatif, `prepare_delivery` prépare un plan, seul le registre adopté après `commit` porte les quantités. L'hôte doit garantir la même unité dans ce registre, car `Network` ne garde que l'identifiant de ressource. Aucune transaction entre propriétaires promise. |
| Absence et erreur | Sans registre, la répartition sur offres fournies reste disponible. Fournisseur manquant ou réponse non booléenne → `TypeError`. Refus de compatibilité ou données incohérentes → `ValueError`. Erreur du fournisseur propagée. `NetworkBudgetExceeded` indique un calcul incomplet. Aucun repli implicite. |
| Reprise et versions | Pas d'état propre. Reconstruire la proposition à partir des entrées courantes, sans rejouer un transfert acquis. C05a/C05b réels à `ab2733ce3bedd32f5df320c9f923d5ebd56cd141`, paquet 0.1.0a34, Python 3.12 et 3.13, bibliothèque standard. |

## Exemple et attentes indépendantes

Paramètres illustratifs pour une allocation. Neuf kg disponibles, six kg
de capacité et huit demandés. La lecture utilise une réponse manuelle pour
cette seule paire. Aucun stock ni moteur spatial requis.

```python
from examples.m3_ports import example
from noyau.networks import Demand

network = example()
plan = network.allocate({"hopper": 9}, (Demand("fill", "silo", 8),))
assert plan.delivered["fill"] == 6 and plan.missing["fill"] == 2
reverse = network.allocate({"silo": 9}, (Demand("back", "hopper", 8),))
assert reverse.delivered["back"] == 0
```

Table attendue pour une demande a → b, en supposant les autres conditions
satisfaites. Une demande réversible exige les deux sens de la table.

| a vers b | input | output | both |
| --- | --- | --- | --- |
| input | non | non | non |
| output | oui | non | oui |
| both | oui | non | oui |

[Tests autonomes](../tests/test_m3_ports.py) avec réponses fournies et
vrais consommateurs. [Comparaison facultative](../scripts/check_m3_ports.py)
avec les six fichiers nécessaires de la réserve lus depuis Git dans un
répertoire temporaire. Hors découverte CI, elle exerce les 18 combinaisons,
les refus, l'allocation et une préparation puis adoption C05a sur fixture.
Les décisions et quantités se comparent exactement, tolérance nulle.
Aucune précision géométrique ou performance matérielle revendiquée.

```sh
python3 -S -m examples.m3_ports
python3 -S -m unittest tests.test_m3_ports tests.test_networks tests.test_networks_oracle -v
python3 -m unittest discover -s tests -v
# Uniquement si la révision de référence manque localement
git fetch origin f52fdb9126c4661080767ae91a6580c1d2a2fa03
python3 -I -S scripts/check_m3_ports.py
```

**[R] Suite bornée.** Après clarification des droits, réexaminer ce seul
prédicat avec la même matrice et la même liaison. La généralisation à
plusieurs domaines, les pertes et les routes restent hors périmètre.
