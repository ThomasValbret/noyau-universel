# M1 — Contribution de Coriolis à un pas C04a

**[D] Source de référence uniquement. Droits en attente.** Le front M livre un
contrat candidat, un [adaptateur d'exemple](../examples/m1_coriolis.py) et
des essais indépendants. Aucun fournisseur ajouté à `noyau`, aucune bascule
de client. Revue attendue côté F04/C04a sur le sens de la vitesse et la
validité du pas. Fusion réservée au coordinateur.

## Besoin et périmètre

Sur une table tournante, on veut isoler la contribution transverse liée à
la vitesse d'un coulisseau par rapport à la table. À vitesse nulle elle
disparaît. Inverser le mouvement inverse cette contribution. Cela permet
d'examiner un pas proposé avant toute décision de déplacement.

La [fiche F04, §5](families/F04-dynamique.md) spécifie déjà le terme
`a = −2 ω × v_rel`. [C04a](C04A_MECANIQUE_ELEMENTAIRE.md) sait sommer
et intégrer des contributions constantes nommées. Il ne prélève aucun
champ dépendant de la vitesse. C04b traite l'appui, C04c un parcours
prescrit et la [PR 24](https://github.com/ThomasValbret/noyau-universel/pull/24)
les orbites et trajets. Aucun fournisseur de ce terme trouvé dans leur code
ou dans le paquet de base. La réserve possède déjà un champ composé et
`mechanical_load` pour emballer un vecteur. L'essai porte sur la frontière
manquante entre vitesse effective, rotation déclarée et pas C04a.

## Provenance et droits

- [Le Vaisseau, chantier/spatial3d.py, lignes 351–368](https://github.com/ThomasValbret/Le-vaisseau/blob/9edb7fc67ac38aed5c372ccbd10f91a5c9b2c6fe/chantier/spatial3d.py#L351-L368).
  Le blob Git `9082aaafc81dc97562453b8e232ddb02eeb3f61a` de la source
  correspond à la copie F02 de la [PR 43](https://github.com/ThomasValbret/noyau-universel/pull/43).
  `pesanteur` utilise `Vol3D`. Les imports historiques requièrent aussi
  `chantier.reseaux` et `objets.configurations`.
- [Réserve, moving_frames.py](https://github.com/ThomasValbret/noyau-universel/blob/aaba340f533ca92b476cc6053e6bfd61e662efc1/inventaire/f04_dynamique/moving_frames.py),
  blob `8ad0df9cce34c97bbf0588da60b2f208341e38f9`. L'adaptation
  `apparent_acceleration` importe `vector3`, `rotation3` et indirectement
  `numeric`. Les deux fonctions acceptent une vitesse omise. M1 fournit
  toujours explicitement la vitesse relative du corps.
- Le [README de la réserve](https://github.com/ThomasValbret/noyau-universel/blob/aaba340f533ca92b476cc6053e6bfd61e662efc1/inventaire/README.md)
  maintient les droits à clarifier avant admission. Aucune autorisation
  couvrant l'intégration et la redistribution identifiée dans les sources
  consultées. La visibilité publique ne règle pas ce point ([D12](DECISIONS.md)).
  Aucune licence choisie. Le calcul reste hors paquet et hors de ce différentiel.

## Note de passage — contrat candidat M1/v1

| Champ | Garantie ou obligation |
| --- | --- |
| Sens | Repère local orthonormé direct en rotation classique, vitesses non relativistes. `sample(omega, body.velocity)` pur, rotation du repère en rad/s, vitesse relative en m/s, contribution seule en m/s². Unité de sortie imposée par le schéma. Même nom de repère requis, axes et sens garantis par l'hôte. |
| Autorités | Le fournisseur du repère donne sa rotation. L'hôte fournit un seul instantané mécanique C04a avec masse en kg et vitesse. Aucun registre M1 de position, masse ou stock. L'exemple ne lit aucun autre état du monde. |
| Temps et validité | Même instant initial sur l'horloge de simulation de l'hôte, synchronisation à sa charge. Après les changements au départ, échantillon figé pour une seule proposition de durée explicite en secondes, dans la borne locale C04a par défaut `0 < h ≤ 1/60`. Aucune impulsion simultanée dans ce profil. Scinder avant une discontinuité et rééchantillonner après tout changement de vitesse ou de rotation. |
| Publication | Une seule `UniformAcceleration("coriolis", …)` vers `integrate`, modèle `semi-implicit-euler/v1`. Ne pas ajouter un champ contenant déjà ce terme. `StepResult` propose vitesse et déplacement. Seul l'hôte peut valider la vue encore courante et publier ensemble vitesse et pose admise. Une lecture, un refus ou une vue périmée ne publie rien. |
| Absence et erreur | Profil désactivé par appel direct à C04a sans cette charge. Si activé, absence du fournisseur ou types invalides → `TypeError`, incohérence d'unité ou de repère, durée ou nombre hors domaine → `ValueError`. Erreur du fournisseur propagée. Aucune substitution par zéro. |
| Reprise | Aucun cache, événement ou engagement M1. Abandonner la proposition, relire les entrées autorisées au même instant et recalculer. Sauvegarde facultative des seuls faits chez leurs propriétaires. |
| Compatibilité | Base et consommateur réels `6e9098523bc1e6a8555442a720b3059f8af40c22` (0.1.0a34). Python ≥ 3.12, stdlib. Comparaison séparée sur la PR 43 à `aaba340f533ca92b476cc6053e6bfd61e662efc1`. Aucun import de la réserve dans l'exemple ni dans la suite courante. |

**[Déc* — LOGICAL_DELEGATION]** Profil N. Trois composantes chacune,
`int` ou `float` convertible en flottant fini, booléens exclus. Le test
compare chaque composante d'accélération par `math.isclose` avec tolérance
relative `1e-12` et absolue `1e-14 m/s²` près de zéro. Les cas binaires
exacts du pas ont des assertions exactes. Ces tolérances qualifient les
vecteurs testés. Aucun engagement de précision pour des échelles arbitraires
ou une accumulation de pas. La contribution instantanée est orthogonale
à la vitesse. Le pas d'Euler à charge figée peut augmenter sa norme.

**Limites.** Ni centrifugation, ni accélération de l'origine, gravitation,
chute libre, rotation imbriquée, réaction de guidage ou déplacement validé.
La table sert à isoler un terme. Aucun calcul de trajectoire complète,
seuil d'équipement, convention de coque, grille ou cadence globale.

## Vérification reproductible

Depuis la racine, sans la PR 43 ni fournisseur externe, l'exemple emploie
une unique valeur à la main. Pour ω = (0, 0, 0.5) rad/s et v = (3, 0, 0)
m/s, on attend −3 m/s² suivant Y. Les nombres sont des paramètres d'essai.

```python
from examples.m1_coriolis import example

step = example()
assert step.acceleration == (0, -3, 0)
assert step.after.velocity == (3, -3/128, 0)
assert step.delta == (3/128, -3/16384, 0)
```

```sh
python3 -S -m examples.m1_coriolis
python3 -S -m unittest tests.test_m1_coriolis tests.test_mechanics -v
python3 -m unittest discover -s tests -v
```

Les [neuf vecteurs](../tests/test_m1_coriolis.py) dérivent de F04, avec
axes inversés, vecteurs colinéaires, obliques et presque parallèles.
La table de réponses vérifie le câblage et les deux orthogonalités.
Ce double ne prouve aucune fonction source.

La [comparaison facultative](../scripts/check_m1_coriolis.py) nécessite
Git et les objets de la révision indiquée. Elle exécute les modules de
référence depuis un répertoire temporaire, hors de la découverte CI.
Si l'objet manque, le récupérer explicitement avant la comparaison.

```sh
git fetch origin aaba340f533ca92b476cc6053e6bfd61e662efc1
python3 -I -S scripts/check_m1_coriolis.py
```

À l'origine, sans champ externe, tambour, accélération d'origine ou
accélération angulaire, chaque fonction réelle est comparée séparément
aux mêmes attentes via C04a. Au dépassement de capacité numérique, la
réserve refuse le scalaire. Le code historique laisse passer une valeur
non finie, refusée par `UniformAcceleration`. Cette limite purement
numérique sort du domaine physique. Aucun client historique exécuté en entier.

**[R] Suite bornée.** Documenter l'autorisation du titulaire et son
périmètre. Si elle couvre le réemploi, examiner un seul fournisseur de
ce terme sur les mêmes cas et exiger le refus du dépassement dès le calcul.
