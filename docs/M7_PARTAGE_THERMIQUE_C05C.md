# M7 — Répartition d’une puissance thermique et transfert de joules

**[D] M7/v1, contrat et essais hors paquet. Droits en attente.** Le front M
propose à F05, F03 et à la coordination de vérifier une seule opération de
la [réserve #43](https://github.com/ThomasValbret/noyau-universel/pull/43),
`thermal_exchange.split_power`. Le fournisseur reste dans la réserve.

## Besoin et périmètre

**Exemple conceptuel, non simulé.** Dans une poterie, une partie de la chaleur
récupérée d’un four reste dans l’atelier et le reste rejoint un circuit de
séchage. Avant de retenir ce partage, le responsable doit savoir si les deux
destinations ont assez de place et quelle énergie est déjà engagée.

[F05.E et F05.F](families/F05-reseaux.md) distinguent puissance, énergie et
répartiteur. [F03](families/F03-matiere.md) fournit le registre quantitatif.
[C05a](C05A_STOCKS_ET_TRANSFERTS.md) transfère des unités entières,
[C05c](C05C_RESERVATIONS_LOCALES.md) en contrôle la disponibilité.
[C05b](F05_1_RESEAUX_A_CAPACITE.md) alloue des quantités sur un réseau.
Aucun de ces contrats ne convertit un partage de watts en deux demandes
pour un intervalle donné. L’[adaptateur](../examples/m7_heat.py) prépare
un seul lot C05c depuis une source déjà créditée. Il ne modélise ni la
production, ni la température, ni les pertes d’un circuit.

## Provenance

- [Index F05](https://github.com/ThomasValbret/noyau-universel/blob/7787759c2c5a8730c58a19be151f544185358100/inventaire/f05_reseaux/index.json#L99-L119)
  et [opération de réserve](https://github.com/ThomasValbret/noyau-universel/blob/7787759c2c5a8730c58a19be151f544185358100/inventaire/f05_reseaux/thermal_exchange.py#L18-L22)
  à `7787759c2c5a8730c58a19be151f544185358100`, blob
  `1e100539d854d48bc3a716c8855b24174aca2d98`. Dépendances locales de la
  comparaison, bibliothèque standard et `inventaire.numeric`.
  La fonction voisine `exchange` est hors périmètre.
- [Le Vaisseau, chantier/climat.py](https://github.com/ThomasValbret/Le-vaisseau/blob/9edb7fc67ac38aed5c372ccbd10f91a5c9b2c6fe/chantier/climat.py#L139-L152),
  blob `125f7a65fdbec6bf459985daac7740d4f395d7cf`. Le bilan historique
  répartit des apports selon les équipements et le régime du client.
  L’index du module cite aussi [fiches/equilibre.py](https://github.com/ThomasValbret/Le-vaisseau/blob/9edb7fc67ac38aed5c372ccbd10f91a5c9b2c6fe/fiches/equilibre.py#L25-L42),
  blob `8f208a10301acadd9c878db55ebb154e4f37e0eb`, pour le modèle thermique.
  Blobs amont identiques aux copies de la réserve, lus uniquement.
  Aucune équivalence avec l’ensemble de ces calculs n’est revendiquée.
- **[O]** Statut `reserve_not_core`. [D12](DECISIONS.md) laisse les droits
  ouverts. Aucun choix de licence, portage du fournisseur ou changement de
  client, du paquet ou de la branche de collecte.

## Note de passage — M vers F05, F03 et coordination

**[Déc* — LOGICAL_DELEGATION]** Profil local de comptabilité proposé pour
cet exemple. Les valeurs sont des données d’essai, sans calibration physique.

| Objet | Contrat M7/v1 |
| --- | --- |
| Sens et repère | L’hôte désigne trois comptes distincts de la même ressource thermique dans le registre courant, même pour une part nulle. Ordre des sorties du fournisseur et des transferts, local puis circuit. Aucun repère spatial ni déduction de raccord physique. |
| Unités | Puissance totale entière en W, part locale sans dimension et deux puissances en W. Pour chaque branche, énergie en J = puissance en W × durée en s. Unité de stock `J` obligatoire. Aucun crédit sans débit de la source. |
| Temps et validité | Intervalle [début, fin) sur une même horloge F01 à échelle en secondes. L’hôte garantit l’époque, l’unicité de l’identifiant d’horloge et la constance du réglage. Recalculer aux changements utiles. Aucune cadence imposée. L’hôte lie la proposition à l’intervalle et à la révision du réglage et les revalide avant adoption. |
| Numérique | De 0 à 2⁵³ W inclus avant conversion. Part locale flottante binaire64 de 0 à 1. Deux résultats flottants finis non négatifs. Contrôler exactement leur somme et, pour une puissance non nulle, la proportion locale en lisant les valeurs binaires comme des rationnels. Aucun epsilon. Les deux énergies doivent être entières et le total tenir dans un stock C05a (2⁶³−1 J au plus). |
| Limite | Ce profil strict peut refuser un partage physiquement plausible. À 10 W, la valeur binaire64 `0.1` diffère de la proportion exacte 1/10 des sorties 1 W et 9 W. Un intervalle entier admissible peut aussi comporter des sous-intervalles non représentables. Aucun arrondi ni reliquat caché. |
| Autorités | Le fournisseur propose les puissances. C05a porte les quantités dans le `ReservationBook` C05c, seul propriétaire publié. Sans ticket, seule la part libre est mobilisable. Avec ticket, l’allocation doit couvrir tout le lot. Aucun repli sur le disponible. |
| Publication | M7 rend un `ReservationPlan`. Seul l’hôte adopte le résultat complet de `book.commit(plan)` à la frontière convenue. La lecture ne déplace aucune énergie. Les parts nulles sont omises. Un intervalle vide ou une puissance nulle donne un lot vide sans changement de révision. |
| Erreurs | Fournisseur absent ⇒ `LookupError`. Compte inconnu ⇒ `KeyError`. Entrée incompatible ou sortie non représentable ⇒ exception. Les erreurs du fournisseur se propagent. Capacité, disponibilité ou ticket insuffisants ⇒ plan refusé sans préfixe publié, y compris au second transfert. |
| Reprise | Aucun état durable M7. Un plan d’une autre révision est périmé. Après interruption, retrouver le registre courant et la dernière frontière adoptée avant toute nouvelle préparation. La déduplication d’un intervalle reste à l’hôte. Un plan C05c ne contient aucune date. |
| Versions éprouvées | C05a, C05c et F01 à `45351dac0d29ef8565e744d9a58255e869160dfd`, paquet expérimental 0.1.0a34. Réserve épinglée ci-dessus. Aucun besoin de réseau, d’activité, de M6, d’habitat ou de rapport X/D. |

## Vérifications

Lecture manuelle de 2 W et 6 W pendant trois demi-secondes. Sur les 20 J
initiaux, 3 J rejoignent l’atelier, 9 J le circuit et 8 J restent en réserve.

```python
from examples.m7_heat import example

result = example()
assert tuple(result.stock.bin(name).quantity for name in ("buffer", "room", "loop")) == (8, 3, 9)
assert result.stock.total("heat") == 20
```

[Tests indépendants](../tests/test_m7_heat.py) avec puissances imposées et
les vrais registres, puis suite de non-régression.

```sh
python3 -S -m examples.m7_heat
python3 -S -m unittest discover -s tests -p test_m7_heat.py -v
python3 -S scripts/check_doc_examples.py docs/M7_PARTAGE_THERMIQUE_C05C.md
python3 -m unittest discover -s tests -v
```

[Comparaison facultative hors CI](../scripts/check_m7_heat.py) avec quatre
fichiers extraits temporairement des objets Git locaux. Six cas chiffrés
à la main confrontent les puissances et les soldes au fournisseur de réserve
et aux vrais consommateurs. Les autres contrôles exercent une coupure
représentable, une réservation et les refus.

```sh
git fetch origin refs/pull/43/head
git cat-file -e 7787759c2c5a8730c58a19be151f544185358100^{commit}
python3 -I -S scripts/check_m7_heat.py
python3.13 -I -S scripts/check_m7_heat.py
```

**[R] Question de revue.** Conserver pour ce seul exemple le refus intégral
si le partage ou les joules de l’une des branches ne sont pas représentables ?
Aucun blocage pour les autres fronts. Droits en attente avant admission du
fournisseur. Prochaine vérification proposée, rejeter un intervalle déjà
adopté lorsqu’un hôte prépare à nouveau une demande après interruption.
