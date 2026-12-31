# M8 — Pression partielle et admission datée d’une mesure

**[D] M8/v1, contrat et essais hors paquet. Droits en attente.** Le front M
présente à F03, F05, F06 et à la coordination une seule capacité de la
[réserve #43](https://github.com/ThomasValbret/noyau-universel/pull/43),
`atmosphere.partial_pressures`, appelée pour une seule espèce.

## Besoin et périmètre

**Exemple conceptuel, non simulé.** Un banc optique attend un avis récent
sur la pression partielle du gaz d’essai avant de lancer une mesure.
La pression peut se trouver trop près du seuil pour conclure. L’opérateur
doit alors obtenir un constat exploitable avant le prochain démarrage.

[F05.3](families/F05-reseaux.md) prévoit les lois de milieu homogène.
[F03](families/F03-matiere.md) porte la quantité de gaz, lue ici dans
[C05a](C05A_STOCKS_ET_TRANSFERTS.md). [F06](families/F06-processus.md)
utilise les conditions datées de [C05m](C05M_CONDITIONS_DATEES.md).
Le réseau [C05b](F05_1_RESEAUX_A_CAPACITE.md) alloue des quantités.
C05m sait dater et retirer un jugement. Sur la base examinée, ces briques
et l’avis d’usure M4 ne fournissent aucun raccord de la masse d’une espèce
à une condition de pression partielle.

## Provenance

- [Index F05](https://github.com/ThomasValbret/noyau-universel/blob/7787759c2c5a8730c58a19be151f544185358100/inventaire/f05_reseaux/index.json#L75-L96)
  et [opérateur de réserve](https://github.com/ThomasValbret/noyau-universel/blob/7787759c2c5a8730c58a19be151f544185358100/inventaire/f05_reseaux/atmosphere.py#L30-L33)
  à `7787759c2c5a8730c58a19be151f544185358100`, blob
  `1b694c85ef55d717cd5ae20c39089810787a0dd4`. Dépendances locales de la
  comparaison, bibliothèque standard et `inventaire.numeric`.
- [Le Vaisseau, chantier/simulation3d.py](https://github.com/ThomasValbret/Le-vaisseau/blob/9edb7fc67ac38aed5c372ccbd10f91a5c9b2c6fe/chantier/simulation3d.py#L31-L48),
  blob `3793f6ed191870bdc35b8b3b8640f38d3bea0800` identique à la copie
  F06 dans la réserve. La fonction historique `oxygene` est spécialisée
  pour une espèce, une température et un volume de cellule du client.
  La comparaison porte sur l’opérateur réduit, avec des entrées propres au
  banc optique. La pression totale, le mélange, les fuites et
  l’habitabilité restent hors périmètre.
- **[O]** `reserve_not_core`. Droits laissés ouverts par
  [D12](DECISIONS.md). L’[adaptateur](../examples/m8_pressure.py) ne
  distribue que le raccord. Le fournisseur est chargé temporairement par
  l’essai facultatif depuis les objets Git locaux.

## Note de passage — M vers F03, F05, F06 et coordination

**[Déc* — LOGICAL_DELEGATION]** Profil local proposé pour cet exemple.
Les valeurs du banc sont des fixtures.

| Fait | Contrat M8/v1 |
| --- | --- |
| Sens et identités | Un gaz parfait homogène à température uniforme. Volume libre et température de l’enceinte identifiée par `source.subject`. L’hôte lie ce sujet au compte C05a exact. La nature du stock nomme l’espèce. Aucun axe spatial. Une aspiration qui change la masse relève de son propriétaire, pas de l’avis. |
| Unités et numérique | Stock en grammes entiers, de 0 à 2⁵³ inclus avant conversion en kg binaire64 par division par 1 000. Volume en m³, température en K, constante spécifique en J/(kg·K), plafond et marge en Pa. Chaque paramètre positif appartient à [2⁻¹²⁸, 2¹²⁸], bornes numériques locales qui laissent les intermédiaires usuels du gaz parfait dans le domaine normal. Le fournisseur pur renvoie un dictionnaire avec l’espèce demandée et une pression binaire64 finie, positive si la masse est positive, nulle au vide. |
| Décision locale | Pour l’écart binaire64 `pression − plafond`, donner `None` si la valeur absolue ne dépasse pas la marge, sinon `True` si l’écart est négatif ou `False` s’il est positif. Marge positive et inférieure au plafond. L’hôte choisit une marge couvrant les incertitudes qu’il accepte. Comparaison numérique seule à une référence indépendante avec une tolérance relative de 10⁻¹⁴ dans les fixtures. Cette tolérance ne fixe pas la marge d’admission. |
| Horloge et validité | Un constat instantané `observed_at`, disponible à `available_at`. Constats, disponibilité et fin sur la même horloge F01 à époque stable. Validité [constat, fin explicite). C05m exige disponibilité ≤ enregistrement. Une arrivée tardive ne prolonge pas l’avis. Recalcul ou invalidation aux changements pertinents du gaz, du volume, de la température ou de la règle. |
| Autorités et attribution | C05a fournit le contenu du compte, y compris les quantités éventuellement réservées. Une réservation n’enlève pas de matière. L’hôte fournit les paramètres physiques et la règle. `EvidenceSource` de base `rule` lie l’origine du constat unique, le sujet, le contexte et la version de configuration. L’hôte garantit la cohérence du stock et des paramètres à la date du constat. C05m conserve uniquement le jugement, sous `m8/<espace>/<valeur>` dans sa limite de 128 caractères. |
| Publication | `assess` retourne une `ConditionEvidence`. L’hôte valide sa provenance avant d’adopter `prepare_record` via `commit` sur `ConditionedAssignments`. Il passe le ticket courant pour un remplacement. Le démarrage et ses réservations demandent une adoption distincte. L’avis s’applique aux nouvelles admissions. Lire le registre ne lance aucun calcul ni mesure. |
| Erreurs et absence | Stock introuvable ⇒ `KeyError`. Unité, type, domaine, horloge ou sortie incompatibles ⇒ exception. Les erreurs du fournisseur se propagent. Fournisseur absent ⇒ proposition inconnue. Tant que l’hôte n’adopte pas ce remplacement ou n’invalide pas l’avis antérieur, celui-ci garde sa validité. Suspendre les admissions dépendantes si les entrées ont changé et qu’une mise à jour est impossible. |
| Reprise | Aucun état durable M8. Après reprise éventuelle de C05m, vérifier identité, origine, version du réglage et fraîcheur avant toute nouvelle admission. Retirer un avis révolu avec le ticket restauré. L’avis seul ne produit ni arrêt ni reprise d’une activité engagée. |
| Versions éprouvées | F01, C05a et C05m sur `main` à `cfc382fba6e6ca7c3af7754caf36df4891030a63`, paquet expérimental 0.1.0a34. Réserve épinglée ci-dessus. Bibliothèque standard. |

## Vérifications

Le calcul indépendant pour 250 g, 2 m³, 300 K et une constante de
300 J/(kg·K) donne 11 250 Pa. Pour un plafond de 12 000 Pa et une marge de
10 Pa, le jugement est utilisable seulement sur la fenêtre définie.

```python
from examples.m8_pressure import example

assert example() == ("missing", "satisfied", "expired")
```

[Tests indépendants](../tests/test_m8_pressure.py) avec pressions imposées,
stock et file C05m réels.

```sh
python3 -S -m examples.m8_pressure
python3 -S -m unittest discover -s tests -p test_m8_pressure.py -v
python3 -S scripts/check_doc_examples.py docs/M8_PRESSION_PARTIELLE_C05M.md
python3 -m unittest discover -s tests -v
```

[Comparaison facultative](../scripts/check_m8_pressure.py) hors CI. Quatre
fichiers extraits sans changer de branche. Quatre valeurs indépendantes de
pression, dont un cas fractionnaire, puis le vrai fournisseur et la vraie
file C05m ensemble. L’essai inclut le vide, une pression supérieure au
plafond, la zone d’incertitude et l’expiration.

```sh
git fetch origin refs/pull/43/head
git cat-file -e 7787759c2c5a8730c58a19be151f544185358100^{commit}
python3 -I -S scripts/check_m8_pressure.py
python3.13 -I -S scripts/check_m8_pressure.py
```

**[R] Question de revue.** Pour cet exemple, adopter l’inconnu aux deux
bords de la marge et quand le fournisseur est absent ? Aucun blocage pour
les autres fronts. Droits en attente avant admission. Prochaine vérification
bornée, après restauration de la file, retirer l’avis précédent si le
volume de l’enceinte a changé et demander un constat frais.
