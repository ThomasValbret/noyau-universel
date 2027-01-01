# Front P · Atelier spatial

[Déc* — LOGICAL_DELEGATION] Application source F16 hors du paquet
`noyau`. Un acteur sélectionnable circule dans une scène métrique préparée
avec un obstacle fixe. Les commandes humaines appellent C04c.3 et C04c.4.
Le client projette leurs positions avec le moteur logiciel C10a.

## Lancer la scène

Depuis la racine du dépôt, avec Python ≥ 3.12 et Tk installé pour cet
interpréteur.

```bash
python3 -m applications.front_p
```

1. Sélectionner le bloc bleu dans le plan.
2. Choisir **Direct vers (15, 2)**, puis **Lancer le trajet**. Le bloc reste
   au départ et le panneau indique le refus du segment par l’obstacle.
3. Choisir **Contour par y = 8 m**, lancer, puis utiliser **Pause** et
   **Reprendre** pendant le déplacement. L’arrivée se fait à (15, 2) m.
4. Cliquer sur le sol après l’arrivée pour fournir une nouvelle destination.
   Le glisser du bouton droit déplace la vue. **Recentrer la vue** rétablit
   le cadrage. La sélection, le tracé proposé et la caméra sont propres à
   la présentation.

Le module `movement` peut aussi recevoir directement une suite de
destinations XY par appel Python. Les chemins fournis contiennent au plus
huit segments. Le contour prédéfini est un jeu de points de passage fourni
pour la scène initiale. Un chemin fourni après un autre déplacement est
soumis aux mêmes contrôles spatiaux.

## Lire une projection X2

Ce mode conserve uniquement le rôle de présentation. Depuis une
projection JSON publiée par X2, exporter la pose, le tic et le mode public.
Un refus s’affiche à partir de `blocked`, avec la dernière pose publiée.
Pour afficher l’accès, fournir un document `Point` F02 dans le même
repère et la même unité que la pose, ou utiliser la sortie X enrichie par
son contexte de scène. Si les deux accès sont présents, ils doivent
coïncider. La révision de commande reste chez l’hôte X2.

```bash
python3 -S -m applications.front_p --projection projection.json --access acces.json --svg position.svg
```

Le paramètre `--access` est facultatif. Le rendu statique de cette lecture et l’animation Tk de la scène locale
utilisent tous deux C10a. Le premier consomme un document `x2.projection`
v1 et fonctionne sans fenêtre ni producteur X2 chargé dans le processus.

## Note de passage P → X, coordination et lot 07

**reçu**. Le [cadrage de coordination #101](https://github.com/ThomasValbret/noyau-universel/pull/101)
et la [projection X2 #100](https://github.com/ThomasValbret/noyau-universel/pull/100)
choisissent la position publiée par C04c.3 dans C04c.4. Le [guide des fronts](../../docs/FRONTS_ET_CONVERGENCES.md) décrit un
parcours facultatif et distingue arrivée, accessibilité et autorisation.
Le [lot 07](https://github.com/ThomasValbret/noyau-universel/blob/221a6071108b2efb9f3c98cbb3e02f99791878bc/inventaire/LOT_07.md)
possède ses cellules, ses accès et son transport. Sa fiche réserve
l’animation interactive à un consommateur.

**compatible**. La scène Tk conserve le mode direct pour exercer les
commandes locales de mouvement. P consomme
`SpatialRouteExecution.state.position`, la position C04c.3 publiée avec
l’occupation C04c.4. Le point est l’ancre de l’acteur dans le repère XY du
plan, en mètres. L’occupation garde son épaisseur Z. Le profil de scène
déclare une horloge F01 d’un tic par milliseconde et une vitesse maximale
de 3 m/s. Ces paramètres appartiennent à cette scène préparée.

| Frontière | Responsabilité |
| --- | --- |
| Départ | L’hôte transmet les points fournis à C04c.3. C04c.4 prépare et contrôle chaque portion à parcourir jusqu’au prochain jalon. |
| Affichage | Une lecture de C04c.2 se borne à la portion validée et à son dernier tic. Le flottant n’existe qu’à la projection C10a. Le panneau distingue la pose affichée et le tic publié. |
| Publication | Une commande datée ou l’échéance d’une portion validée publie l’état C04c. La position et l’occupation viennent du même état. L’hôte sérialise les appels. |
| Pause et reprise | La pause publie la position atteinte et gèle ce parcours et son horloge locale. La reprise conserve sa progression et vérifie à nouveau la portion restante. Le temps monotone mural pilote uniquement les échéances de déplacement. |
| Refus | Un refus tel que `blocked_contact` abandonne la portion préparée et garde la dernière pose et le dernier tic publiés. Le client affiche le diagnostic et accepte une autre consigne explicite. |
| Lecture | Sélection, rendu, caméra et choix de destination en brouillon ne publient aucun état C04c. La cadence de rafraîchissement est propre à l’interface. |

La lecture v1 a été vérifiée sur de vraies projections X2 de refus et
d’arrivée, avec vue minimale et contexte de scène, à la tête `7d974b0e6cdf3198b9e0493cfc86eba888e33348`.
Les champs d’activité et les diagnostics privés restent chez leurs
producteurs. **À vérifier avec X** dans la tranche suivante. Relier une
vue native en lecture seule aux portions validées publiées par X2 et à
leurs révocations. Le client direct reste utilisable pendant ce raccord.
La preuve couvre une scène statique et un acteur avec des obstacles stationnaires.
Navigation, transport, arbitrages d’activité et reprise durable relèvent
de leurs fournisseurs respectifs.

**Exemple conceptuel.** Un opérateur fournit trois jalons autour d’un
volume fixe. Après une pause entre deux jalons, le même parcours reprend
depuis le point publié. La vue peut être déplacée pendant cette pause.

## Vérification

```bash
python3 -S -m unittest tests.test_front_p tests.test_front_p_projection -v
python3 -m unittest discover -s tests -v
```

Le test de parité compare révisions, positions, occupations, modes et dates
sur les mêmes ordres et échéances logiques sans rendu et avec deux cadences
de projection C10a. La recette interactive en fenêtre est consignée dans
le [reçu](../../receipts/f16-consommateur-spatial-2027-01-01.json).
