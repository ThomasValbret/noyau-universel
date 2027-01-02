# Passage X2/P · transport local

Intégrateur X/P pour la composition et la fenêtre existante. Base
`9fbb473ede6fcd3e095743feb439ab23c9f4259f`, fusion de la livraison
[#132](https://github.com/ThomasValbret/noyau-universel/pull/132). Le module
`examples/x2_local_transport.py` possède l’ordre et le colis.
`applications/front_p/x2_transport.py` envoie les commandes et affiche les
publications dans le lecteur X2/P. Les adresses de fichiers hors du lot,
notamment F06, V et F09, restent sous la responsabilité de leurs fronts.

| Frontière | Sens, autorité et validité |
| --- | --- |
| Fenêtre → hôte | `start(item, destination, expected_revision=...)` réserve une identité et choisit un emplacement préparé. `stop(expected_revision=...)` libère l’ordre à la date courante. Une révision périmée ou un ordre invalide est refusé avant tout effet. |
| Hôte → spatial | C04c.3 dans C04c.4 possède la position et l’occupation de l’acteur. Le profil fournit une destination XY, une durée et des frontières locales. L’admission vérifie le balayage de la portion avant sa publication. Un segment refusé termine l’ordre à la dernière pose validée et libère la réservation. |
| Spatial → matière | La présence réelle sur le `Point` du site et la location courante autorisent la manutention. L’hôte publie le passage de `Placed(site)` à `Carried(actor)` et le dépôt inverse. Le colis porté emprunte sa position à l’acteur. Il a toujours la même identité. |
| Hôte → lecteur | `read()` donne un instantané immuable en mémoire. La pose et la dernière portion traversée gardent le format `x2.projection` v1. Le raccord Python local ajoute la location du colis, sa position dérivée, le tic de manutention, l’engagement, le refus et le dernier dépôt. L’affichage C10a projette un seul colis. En relecture le dessin du colis porté suit celui de l’acteur. Au sol, le dessin est décalé à côté du point d’accès pour rester visible quand l’acteur est présent. |

Les points sont en mètres dans le repère `x2/room` de la composition X2.
Les instants suivent F01 sur `x2/clock`. Ce profil de recette fournit
quatre tics pour un trajet non nul, une publication intermédiaire et un
tic pour le ramassage ou le dépôt. Le minuteur Tk cadence la demande de
frontière suivante. La date de publication est celle atteinte par l’hôte,
indépendamment du délai de rendu. Le dernier dépôt reste lisible à son
tic de fait, même lorsque le même colis est porté à nouveau. Le champ
`location` décrit alors son état actuel. L’arrêt ou le refus coupe toute
relecture et conserve les faits matériels acquis.

Les commandes et l’avancement sont sérialisés par l’hôte. Après un
refus ou un arrêt, relire la publication puis envoyer un ordre avec sa
révision. Le colis posé doit être rejoint. Le colis déjà porté repart
depuis la pose atteinte. Après un dépôt, la réservation est libérée et le
colis peut prendre un nouvel ordre dans le même monde. Les snapshots sont
des lectures. Le monde de ce profil reste en mémoire pendant la fenêtre.

## Réemploi

Le cas réduit du lot 07 a été examiné à la tête
[`073fca2c412813e44a0b75c844237a8a6677a09a`](https://github.com/ThomasValbret/noyau-universel/pull/43/commits/073fca2c412813e44a0b75c844237a8a6677a09a).
La pièce de transport y est qualifiée depuis
`221a6071108b2efb9f3c98cbb3e02f99791878bc`. Les fichiers
`inventaire/f09_agents/embodied_actions.py` et
`inventaire/examples/passage_transport.py` éclairent le découplage entre
engagement, présence, ramassage et dépôt pour une identité stable.
Le [passage du lot 07](https://github.com/ThomasValbret/noyau-universel/pull/43#issuecomment-8269844550)
et sa [revue](https://github.com/ThomasValbret/noyau-universel/pull/43#issuecomment-8269954850)
laissent ouverts les droits de reprise du code et du banc. Une admission
de ces fichiers demanderait l’autorisation de copier, modifier et
redistribuer les extraits correspondants dans ce dépôt. La livraison
implémente ce comportement avec les briques déjà admises dans X2 et la
pose métrique de C04c.4. Aucune source du lot 07, dépendance au scénario
2155 ou autorité de position discrète n’entre dans cette composition.

## Usage et recette

Exemple conceptuel. Un opérateur désigne le colis et l’Étagère. Si
l’ordre est arrêté alors que le colis est porté, il peut demander la
Table. L’hôte conserve le colis dans la main de l’acteur à la pose
atteinte et vérifie le parcours de cette pose à la nouvelle destination.

```bash
python3 -S -m applications.front_p --x2-transport
python3 -S -m applications.front_p --x2-transport --obstacle
python3 -B -S -m unittest tests.test_x2_local_transport -v
xvfb-run -a python3 -B -S -m unittest tests.cross.test_front_p_x2_transport -v
```

Le cas nominal permet de déposer à l’Étagère, de donner un deuxième
ordre vers la Table, de l’arrêter en déplacement avec le colis porté,
puis de redonner l’ordre vers la Table. Le profil avec obstacle refuse
la direction Étagère après le ramassage. Dans la même fenêtre l’ordre
vers la Table reste possible à partir de la pose publiée. Le test
natif compare ces commandes et leurs frontières à une seconde
exécution sans rendu. Le profil est borné à un acteur et un colis non
bloquant, avec trois sites et des trajets directs. Le
[reçu de livraison](../receipts/x2-p-transport-local.json) agrège les essais.
Les corrections demandées en revue restent dans la PR de ce lot.
