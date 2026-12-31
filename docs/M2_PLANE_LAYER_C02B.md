# M2 — Masse propre d'une couche plane dans C02b

**[D] Contrat candidat M2/v1, droits en attente.** Le front M livre un
[adaptateur d'exemple](../examples/m2_plane_layer.py) et des essais hors
paquet. Le fournisseur reste dans la réserve. Revue attendue côté F03/C02b
sur le périmètre de masse et la conversion. Fusion réservée au coordinateur.

## Besoin et frontière

Dans un atelier, un panneau percé est visible des deux côtés. Une charnière
peut avoir sa propre identité. On veut connaître la masse déclarée de
l'ensemble même si la sélection désigne aussi la charnière et les deux faces.

[F03.D/E](families/F03-matiere.md) sépare couches et assemblages.
[C02b](C02B_NOMENCLATURE_STATIQUE.md) additionne déjà une part propre
par identité et conserve les manques. Il ignore si la masse d'un parent
inclut physiquement un enfant. [F00](C01A_FONDATIONS.md) exige des quantités
exactes et ne convertit pas implicitement les flottants. Le raccord se limite
à produire un `Component` avec sa propre `Contribution`. Il délègue à C02b
la possession exclusive, les vues, le bilan et la reprise.

## Sources et droits

- [Le Vaisseau, fiche_face](https://github.com/ThomasValbret/Le-vaisseau/blob/9edb7fc67ac38aed5c372ccbd10f91a5c9b2c6fe/chantier/parois.py#L64-L102).
  Blob `2f8faa06a0350e56f6ea04b0b6d050855271f1c4` vérifié identique à la copie
  F02 de la PR 43. Cette fonction dépend des catalogues, des tuiles et des
  règles du chantier. Elle emploie des tonnes, une face de référence et un
  forfait de composants. Lecture historique uniquement, sans essai du jeu.
- [PlaneLayer de la réserve F03](https://github.com/ThomasValbret/noyau-universel/blob/9194b1f6ef55225f1f4153ddf643510cf8f3d757/inventaire/f03_matiere/material_geometry.py),
  blob `811931716bdccd19045112ead6171754956a7da2`. Cette adaptation dépend
  de `numeric.scalar` et de la bibliothèque standard. L'index F03 indique
  `reserve_not_core`. Le code soustrait l'ouverture de `area_m2` une fois.
  Lui fournir une surface déjà nette avec l'ouverture la soustrairait deux fois.
- Le [statut de la réserve](https://github.com/ThomasValbret/noyau-universel/blob/9194b1f6ef55225f1f4153ddf643510cf8f3d757/inventaire/README.md)
  et [D12](DECISIONS.md) laissent les droits en attente. Aucune licence
  choisie, aucune source du fournisseur intégrée ou redistribuée par M2.

## Note de passage

| Champ | Contrat |
| --- | --- |
| Source | Couche plane homogène. Surface brute positive en m², ouverture totale entre zéro et la surface brute incluse, épaisseur positive en m, masse volumique positive en kg/m³, accessoires en kg non négatifs. `PlaneLayer` valide ces entrées et calcule `mass_kg` sur la surface nette, accessoires inclus. Le raccord lit les deux surfaces, les accessoires et le résultat normalisés en flottants finis sur le même instantané. |
| Unités et repère | Masse scalaire, indépendante de l'orientation. Aucun repère spatial ni grille. Unités SI imposées par les champs. L'hôte doit convertir avant l'appel. Le profil de l'exemple définit kg et g. C02b refuse dimension incompatible et échelle contradictoire. |
| Autorité | L'hôte identifie la pièce, son origine et sa configuration. Le fournisseur calcule une proposition. La nomenclature adoptée est la seule déclaration de masse de ce profil. Aucun stock, coût, placement ou fabrication induit. |
| Accessoires | Deux descriptions exclusives. Avec `fittings_kg > 0`, la couche est une feuille. Avec des enfants, `fittings_kg` doit être nul et chaque accessoire a sa propre identité. Refuser toute combinaison ambiguë, sans soustraction estimée. Un enfant sans contribution laisse le total inconnu. |
| Validité | Description statique, sans horloge. Une lecture ne change rien. Après modification de géométrie, de matériau ou de détail, invalider l'ancienne proposition et reconstruire depuis une même configuration identifiée. |
| Publication et reprise | L'hôte valide et remplace la description complète à sa frontière de publication. Ne jamais juxtaposer les deux descriptions de la même pièce. Si la masse doit être conservée lors d'un changement de détail, vérifier deux bilans complets et égaux avant adoption. Reprise facultative par `Nomenclature.from_state`, sans relancer le fournisseur. |
| Absence et erreur | Sans fournisseur, conserver la déclaration existante ou omettre la contribution inconnue. Zéro explicite pour une ouverture complète sans accessoires. Un type invalide lève `TypeError`, une lecture incohérente ou hors profil `ValueError`. Les erreurs du fournisseur et `ContractError` de C02b se propagent sans adoption. |
| Versions éprouvées | Fournisseur PR 43 `9194b1f6ef55225f1f4153ddf643510cf8f3d757`. C02b et F00 v1 à `c44dc2aaa169646f0a9fe956eb101e93cda4937c`, paquet 0.1.0a34. Python 3.12 et 3.13. |

La correspondance entre pièce physique et identité appartient à l'hôte.
Deux identités erronées pour la même pièce, un accessoire déjà compris dans
la densité ou des valeurs mal étiquetées restent indétectables par le bilan.

## Du profil N au profil E

**[Déc* — LOGICAL_DELEGATION]** L'exemple choisit le gramme entier comme
résolution locale. Il lit le flottant en kg exactement avec `Fraction.from_float`,
puis cherche le gramme le plus proche. L'écart absolu admis est au plus
`math.ulp(mass_kg)` kg, sans marge relative supplémentaire. Ce pas du flottant
doit être strictement inférieur à un demi-gramme pour garantir l'unicité.
Une valeur positive ne peut devenir zéro. Une surface nette positive doit
garder une masse supérieure à celle des seuls accessoires avant et après
conversion. Ces contrôles ne certifient pas la précision des entrées.

Ainsi `150.00000000000003` kg donne 150 000 g. Une demi-unité de gramme
est refusée. Une fois la valeur acceptée, la contribution en kg et le bilan
sont exacts, dans les limites rationnelles signées de F00. Le profil
s'applique à la part propre de la couche, sans arrondir ses enfants.

## Preuves reproductibles

Exemple autonome sur valeurs manuelles. Pour une surface brute de 1,5 m²
dont 0,25 m² d'ouverture, 12 mm d'épaisseur et 700 kg/m³, la masse propre
attendue est 10,5 kg. La charnière ajoute 250 g une seule fois.
Ces données illustratives ne sont pas des mesures.

```python
from examples.m2_plane_layer import GRAM, MASS, example, sid

catalogue = example()
faces = tuple(catalogue.resolve_view(sid(side)).id for side in ("front", "back"))
report = catalogue.balance((*faces, sid("hinge")), MASS.id, GRAM)
assert report.complete and report.total.value == 10750
assert len(report.component_ids) == 2
```

```sh
python3 -S -m examples.m2_plane_layer
python3 -S -m unittest tests.test_m2_plane_layer tests.test_assemblies -v
python3 -m unittest discover -s tests -v
```

Les [tests autonomes](../tests/test_m2_plane_layer.py) exercent C02b sur des
lectures fournies. La [comparaison facultative](../scripts/check_m2_plane_layer.py)
charge uniquement les quatre fichiers nécessaires de la réserve depuis Git
dans un répertoire temporaire, hors découverte CI. Elle compare séparément
six résultats attendus à la main au bilan du vrai raccord `PlaneLayer` → C02b
et vérifie les deux descriptions, leurs refus et les limites numériques.
Récupérer l'objet Git seulement s'il manque.

```sh
git fetch origin 9194b1f6ef55225f1f4153ddf643510cf8f3d757
python3 -I -S scripts/check_m2_plane_layer.py
```

**[R] Suite bornée.** Après clarification des droits, revoir la résolution
avec le consommateur et rejouer le même contrat avant toute décision
d'admission. Aucun changement de stockage ou d'interface commune requis.
