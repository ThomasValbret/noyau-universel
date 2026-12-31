# M4 — Estimation d’usure et jugement daté sur un outil

**[D] M4/v1, contrat et essais hors paquet. Droits en attente.** Le front M
propose à F03, F06 et à la coordination un [exemple](../examples/m4_wear.py)
qui présente à [C05m](C05M_CONDITIONS_DATEES.md) un justificatif pour une
nouvelle admission. Le fournisseur reste dans la [réserve #43](https://github.com/ThomasValbret/noyau-universel/pull/43).

## Besoin et périmètre

**Exemple conceptuel, non simulé.** Dans un atelier de reliure, le responsable
veut vérifier l’état estimé de la lame avant d’engager une nouvelle coupe.
L’avis a pu expirer pendant l’attente. Un avis sur une autre lame ne suffit
pas. Même avec un avis favorable, l’outil peut être occupé.

[F03.G](families/F03-matiere.md) prévoit l’usure. Les propriétés additives
C02b et les stocks C05a ne prédisent aucune perte d’état à l’usage.
[F06](families/F06-processus.md) sait déjà gérer l’exclusivité, l’attente
et les conditions datées. C05m ne connaît ni la loi matérielle ni le seuil.
Sur la base contrôlée, aucun raccord existant ne transforme cette estimation
en condition pour le moyen demandé. M4 conserve le registre, la file,
les tickets et les réservations existants.

## Provenance et limites de réemploi

- [Source historique](https://github.com/ThomasValbret/Le-vaisseau/blob/9edb7fc67ac38aed5c372ccbd10f91a5c9b2c6fe/objets/physique.py#L156-L162)
  `objets/physique.py`, fonction `abime`. Blob amont
  `8046a6a4566fa803de45fabea6c25f63def73013` identique à la copie F03 de
  la réserve. Lecture seule. L’original utilise des jours, une échelle
  entière de 0 à 1000, un arrondi et des sensibilités du contenu 2155.
  Aucune équivalence numérique avec cet original n’est revendiquée.
- [Index F03](https://github.com/ThomasValbret/noyau-universel/blob/764dade8c404430af7ff4dc1efd3a7284f4fdb1f/inventaire/f03_matiere/index.json)
  et [opérateur réduit](https://github.com/ThomasValbret/noyau-universel/blob/764dade8c404430af7ff4dc1efd3a7284f4fdb1f/inventaire/f03_matiere/degradation.py)
  `WearLaw.condition`, blob `0c9fba1990d5107fa08b15c6ad6a618c4152ed3d`.
  La comparaison utilise les dataclasses standard et `inventaire.numeric`.
  Modèle de perte linéaire bornée à zéro. Seul l’usage continu est examiné.
  Le stockage, les expositions et la réparation sont hors périmètre.
- **[O]** Statut `reserve_not_core`. La visibilité publique ne règle pas
  les droits ([D12](DECISIONS.md)). Aucun choix de licence, copie du
  calcul, import de la réserve dans le paquet ou modification de client.

## Note de passage — M vers F03, F06 et coordination

**[Déc* — LOGICAL_DELEGATION] Profil d’exemple soumis à revue.** Les paramètres
sont des fixtures. Aucune durée de vie ni sécurité réelle n’est établie.

| Fait | Contrat M4/v1 |
| --- | --- |
| Objet et autorité | L’hôte identifie le moyen exclusif par son `StableId` non réattribué. Le propriétaire matériel fournit l’état initial et l’intervalle d’usage confirmé. Lui seul peut modifier l’état réel. Ni écriture d’usure, ni cumul de deux estimations sur le même intervalle. |
| Unités et repère | Fraction sans dimension, unité `1`, dans [0, 1]. Aucun axe spatial. Une horloge F01 et son époque, identifiant stable non réutilisé avec une autre échelle. Durée de vie strictement positive en tics de cette horloge. Aucun tic global ni conversion implicite. |
| Calcul | À la fin de l’intervalle [début, constat), éventuellement vide, appeler la fabrique pure avec cette durée de vie. Usage à 100 %, conservation activée, aucune exposition. Refaire le constat après changement. Aucun appel du fournisseur lors d’une lecture du registre. |
| Numérique | Profil N, entiers et flottants finis, booléens exclus. Durées converties en binaire64 jusqu’à 2⁵³ tics inclus. Les dates restent des entiers F01. Comparer directement l’estimation reçue à 0,5 inclus, sans epsilon. Les arrondis du fournisseur peuvent changer le côté du seuil. Le test de 1/3 seul tolère 10⁻¹⁵ en absolu. |
| Sortie | `ConditionEvidence` de base `rule`. Le nom `m4/<espace>/<valeur>` désigne le moyen, dans la limite de 128 caractères C05m. La référence identifie le profil, sa version et la durée de vie. Le contexte identifie l’horloge. L’origine lie les données d’entrée à leur producteur et au constat unique, sous responsabilité de l’hôte. |
| Temps et validité | Constat ≤ disponibilité ≤ enregistrement. Validité [constat, fin explicite). Un retard ne déplace aucune borne. Avant disponibilité, C05m refuse l’enregistrement. Après expiration la valeur utilisable est inconnue, même si l’estimation était favorable. |
| Publication | L’hôte associe le nom à la demande du moyen exact, revalide origine, configuration et fraîcheur, puis adopte explicitement `prepare_record` via `commit`. Le registre détient le jugement. Pour une file composée, passer par `ConditionedAssignments` seul. Seul le démarrage adopté peut réserver. Aucune permission, coupe réalisée ou continuation automatique déduite. |
| Erreurs et absence | Type, domaine, unité, horloge ou fenêtre invalides lèvent `TypeError` ou `ValueError` (dont `ContractError`). Les erreurs du fournisseur se propagent. Fournisseur absent (`None`) ⇒ aucune proposition. Un jugement antérieur reste inchangé. Si le profil cesse de s’appliquer, l’hôte doit l’invalider explicitement avant toute admission. |
| Reprise | Aucun état propre à M4. Reprendre éventuellement la composition C05m et retrouver ses tickets locaux. Vérifier séparément l’identité du moyen, le constat et la version de règle. À défaut, suspendre toute nouvelle admission dépendante et demander un constat frais. Aucun rejeu d’effet matériel. |
| Versions éprouvées | C05m et F01 sur `main` à `fcd7def1021615b405c7d2e442eb6583c3ff99ad`, paquet expérimental 0.1.0a34. Réserve à `764dade8c404430af7ff4dc1efd3a7284f4fdb1f`. |

## Preuves reproductibles

L’exemple autonome donne une lecture manuelle au vrai registre.

```python
from examples.m4_wear import example

assert example() == ("missing", "satisfied", "expired")
```

[Tests indépendants](../tests/test_m4_wear.py) avec estimations imposées,
registre et admission F06 réels. Ils n’attestent pas le fournisseur.

```sh
python3 -S -m examples.m4_wear
python3 -S -m unittest discover -s tests -p test_m4_wear.py -v
python3 -S scripts/check_doc_examples.py docs/M4_USURE_C05M.md
python3 -m unittest discover -s tests -v
```

[Comparaison facultative](../scripts/check_m4_wear.py) hors CI. Avec les
objets Git de la révision indiquée disponibles localement, le script extrait
quatre fichiers dans un répertoire temporaire et exerce le véritable
fournisseur jusqu’à la file C05m. Les valeurs attendues sont des fractions
calculées à la main. Le test sépare la proposition de démarrage, son
adoption, la réservation et le contenu du stock. Aucun changement de branche.

```sh
git fetch origin refs/pull/43/head
git cat-file -e 764dade8c404430af7ff4dc1efd3a7284f4fdb1f^{commit}
python3 -I -S scripts/check_m4_wear.py
python3.13 -I -S scripts/check_m4_wear.py
```

**[R] Question de revue.** Conserver ce seuil inclusif pour l’exemple et
cette validité limitée aux nouvelles admissions ? Les droits bloquent
l’admission du fournisseur. Les essais indépendants restent utilisables.
Prochaine vérification bornée proposée, invalider le jugement lors du
remplacement d’une lame en attente et exiger le nouveau justificatif.
