# Front P · Atelier spatial

[Déc* — LOGICAL_DELEGATION] Application source F16 hors du paquet
`noyau`. Un acteur sélectionnable circule dans une scène métrique préparée
avec un obstacle fixe. Les commandes humaines appellent C04c.3 et C04c.4.
Le client projette leurs positions avec le moteur logiciel C10a.

## Transporter un colis

Depuis la racine du dépôt, avec Python ≥ 3.12 et Tk.

```bash
python3 -S -m applications.front_p --x2-transport
```

Sélectionner le **colis** et un emplacement, puis cliquer sur
**Transporter le colis**. Le même ordre réserve le colis, rejoint son
emplacement, le ramasse, rejoint la destination et le dépose. Le panneau
indique l’état matériel du colis, sa réservation et le dernier dépôt
acquis avec son tic. On peut enchaîner des ordres dans cette fenêtre.

**Arrêter l’ordre** libère la réservation à la pose publiée. Avant le
ramassage le colis reste posé. Une fois ramassé il reste porté. Choisir
une destination et soumettre un nouvel ordre pour l’y déposer.
Avec `--obstacle`, le trajet vers l’**Étagère** est refusé sur le
segment bloqué. Depuis la pose atteinte par cet ordre, la **Table**
permet de poursuivre avec le même colis.

Le profil fournit un acteur, un colis non bloquant et trois points
préparés. Chaque trajet est direct et soumis au balayage C04c.4.
Le parcours et la manutention s’exécutent aussi sans Tk via
`examples.x2_local_transport.make_transport()`. Le
[contrat de passage](../../docs/X2_P_TRANSPORT_LOCAL.md) décrit les ports,
les responsabilités et la recette avec et sans rendu.

## Lancer l’ordre X2 au poste

Depuis la racine du dépôt, avec Python ≥ 3.12 et Tk.

```bash
python3 -S -m applications.front_p --x2-order
```

Cliquer une fois sur **Rejoindre le poste et travailler**. L’hôte X2 suit
le parcours fourni, contrôle l’arrivée et l’accès, puis soumet l’activité
F06 avec l’autorisation du profil local. Il confirme à V le transit
effectivement publié à chaque jalon. Dans la recette nominale, le panneau
montre deux portions prélevées et huit points crédités. Le résultat
conserve le tic et l’occurrence du dernier apport confirmé.

**Arrêter l’ordre** fige le trajet à la pose atteinte. Si l’activité a
déjà commencé, l’arrêt annule la suite de l’activité et libère le
reliquat réservé. Les prélèvements et crédits déjà confirmés restent
acquis. **Relire la projection** rafraîchit la vue sans avancer X2.

Pour exercer le passage refusé, lancer la même scène avec l’obstacle
configuré par l’hôte.

```bash
python3 -S -m applications.front_p --x2-order --obstacle
```

L’ordre cale à la pose publiée, avec un coût et un crédit à zéro. Ce
profil local exerce un acteur, un trajet fourni et une activité. Chaque
fenêtre ouvre une tentative. La présentation cadence les publications du
banc et le rendu échantillonne les portions déjà validées. Les dates de
travail, les prélèvements et les confirmations restent des publications
de X2, F06 et V. Une confirmation refusée laisse le transit en attente
avec son coût prélevé et aucun nouveau crédit.

Le [reçu de livraison](../../receipts/x2-p-livraison-consommateur.json)
consigne les preuves du parcours nominal, de l’obstacle et de l’arrêt.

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
Quand `result` est renseigné, le panneau affiche le tic F01 du jalon
confirmé, son crédit en points et l’occurrence publiée quand elle est
fournie. La date du résultat peut précéder le tic de la vue, notamment
après interruption. Un crédit nul confirmé reste visible. Le panneau
apparaît uniquement quand le producteur publie un résultat confirmé.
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

## Ouvrir la recette native sur X2

```bash
python3 -m applications.front_p --x2-native
```

Utiliser **Envoyer cette commande** pour exercer la frontière indiquée,
du refus de travail hors du poste à la dernière confirmation. Chaque
commande va au vrai hôte du banc `examples.x2_route_intake`. La recette
enchaîne les commandes à la demande dans une tentative locale. Elle
transmet au port du banc la révision spatiale de la dernière projection
affichée. Si cette révision a changé chez X, le port refuse la commande
avant tout effet et conserve l’étape à envoyer.

**Relire la projection** affiche la publication X2 courante sans lui
envoyer de commande. Après un conflit, cette lecture réactive l’envoi.
Un nouveau clic soumet la même demande depuis la nouvelle révision.
Le lecteur reçoit la projection v1 et le contexte de scène. Il utilise
le même décodage de l’état et du résultat que l’export SVG.

| Tic de la vue dans le banc | Publication visible |
| --- | --- |
| 4, arrivée au point d’accès | L’arrivée précède le démarrage distinct de F06. |
| 5, confirmation refusée | Le premier transit reste en attente, sans résultat confirmé. |
| 5, premier apport confirmé | `x1.activity/1`, tic du fait 5, 4 points. |
| 8, second transit en attente | Même résultat confirmé au tic 5. |
| 9, vue après la dernière confirmation | `x1.activity/1`, tic du fait 8, 4 points. |

C04c.3 dans C04c.4 porte la pose en mètres dans le repère du banc. X
publie la projection à la date atteinte sur son horloge F01. F06 porte
l’occurrence et le tic du jalon, et V le crédit en points fonctionnels.
Le lecteur affiche le résultat publié et peut rejouer une portion déjà
parcourue. Le minuteur de présentation ne renouvelle aucune révision
observée. Une erreur inattendue interrompt les commandes de la recette.
Ce banc qualifie une fenêtre à frontières explicites.

Depuis le dépôt, avec Tk et un affichage disponible :

```bash
python3 -S -m unittest tests.test_front_p_x2_recipe -v
python3 -S -m unittest tests.cross.test_front_p_x2_native -v
python3 -S -m unittest tests.cross.test_x2_p_command_revision -v
```

Le test natif actionne les boutons Tk, vérifie les libellés, puis relit la
projection terminée. Les têtes X et P, les captures et les tests sont
épinglés dans le [reçu natif](../../receipts/f16-x2-recette-native-2027-01-01.json).
Le [reçu de livraison](../../receipts/x2-p-livraison-consommateur.json)
décrit le conflit de révision au même tic et le rejeu après lecture.

## Animer les portions X2 en fenêtre

```bash
python3 -S -m applications.front_p --x2-native --scenario refus
python3 -S -m applications.front_p --x2-native --scenario interruption
python3 -S -m applications.front_p --x2-native --scenario arret
```

Dans chaque scénario, envoyer les trois premières commandes jusqu’à
« En déplacement · tic 2 ». La dernière commande exerce un passage
refusé, l’annulation de la tentative ou l’arrêt du déplacement.
L’envoyer pendant la relecture, puis cliquer sur **Relire la projection**. La légende
revient à « position publiée » et l’acteur reste à la pose du tic 2.
`arret` affiche « Arrêté » à partir de la publication `stopped` de
la commande X2 `stop_route()`. Le scénario `interruption` affiche
« Annulé » à partir de `cancelled`. Le scénario par défaut poursuit
vers l’arrivée et le résultat F06.

La vue Tk rejoue la dernière portion parcourue et validée que X2 publie
en mode `travelling`. Les deux points ont le même repère XY et la même
unité que la pose. La fin de la portion coïncide avec la pose et le tic
F01 publiés. Le banc exprime les positions en mètres. Tk interpole
entre ces deux points pendant 2,4 secondes de son horloge monotone
locale, indépendamment de la durée F01. Les coordonnées restent bornées
aux extrémités de la portion. Le cadrage automatique dépend de la pose
publiée et du point d’accès, comme dans la vue fixe.

Une arrivée, un refus, une pause, un arrêt ou une annulation interrompt
la relecture et affiche immédiatement la pose publiée. Une portion
absente, incohérente ou déjà lue laisse la même pose. Une relecture
identique pendant l’animation conserve son échéance initiale. Un retour
à l’animation nécessite une nouvelle portion valide à un tic ultérieur
de l’horloge de cette tentative. L’export SVG affiche la pose publiée.
Le compte rendu F06 garde son occurrence et le tic du fait confirmé.
La cadence Tk et la consultation ne publient aucun état chez X, F06 ou V.

```bash
python3 -S -m unittest tests.test_front_p_x2_animation tests.test_front_p_x2_recipe -v
python3 -S -m unittest tests.cross.test_front_p_x2_native -v
```

Le [reçu des portions validées](../../receipts/f16-x2-portions-validees-2027-01-01.json)
épingle les producteurs et les preuves de l’arrêt en fenêtre.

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
X2 publie le dernier résultat confirmé par le raccord X1/F06/V.
`result.at` est le tic F01 du jalon, sur la même horloge que le tic de
vue `at`. `result.credited_points` est un entier canonique non négatif
encodé en texte, en points de la réserve fonctionnelle.
`result.occurrence` est, quand elle est publiée, le `StableId` d’activité
porté par le transit F06 confirmé. Il identifie l’occurrence locale du
travail suivi par cette projection. Les vues v1 historiques fournissent
le tic et le crédit, qui restent affichables.

F06 possède l’occurrence et le jalon du transit. V confirme le crédit.
X publie ces données ensemble après confirmation. P lit cette publication
et garde le mode de l’activité indépendant du résultat. Un résultat
invalide, d’une autre horloge ou daté après la vue est refusé. Présenter
un autre document valide après correction à la source. **À vérifier avec X** dans la tranche
native. Relier la vue en lecture seule aux portions validées et à leurs
révocations.
La preuve couvre une scène statique et un acteur avec des obstacles stationnaires.
Navigation, transport, arbitrages d’activité et reprise durable relèvent
de leurs fournisseurs respectifs.

**Exemple conceptuel.** Un opérateur fournit trois jalons autour d’un
volume fixe. Après une pause entre deux jalons, le même parcours reprend
depuis le point publié. La vue peut être déplacée pendant cette pause.
Au poste, une demande autorisée démarre l’activité. Si le premier apport
est confirmé avant une fermeture, la projection de l’activité annulée
continue d’afficher l’occurrence, le tic et le crédit de ce résultat.

## Vérification

```bash
python3 -S -m unittest tests.test_front_p tests.test_front_p_projection -v
python3 -m unittest discover -s tests -v
```

Le test de parité compare révisions, positions, occupations, modes et dates
sur les mêmes ordres et échéances logiques sans rendu et avec deux cadences
de projection C10a. La recette interactive en fenêtre est consignée dans
le [reçu](../../receipts/f16-consommateur-spatial-2027-01-01.json).

## Rejouer le résultat confirmé X2/P

Depuis la branche P, récupérer le commit du complément producteur #108.
La commande extrait un arbre combiné dans un répertoire temporaire. [Reçu du raccord](../../receipts/f16-x2-resultat-f06-2027-01-01.json)

```bash
set -eo pipefail
x_head=3e5c73d432eba871972c0ba15807395e1335cac4
tree=$(git merge-tree --write-tree HEAD "$x_head")
work=$(mktemp -d)
git archive "$tree" | tar -xf - -C "$work"
cd "$work"
for py in python3.12 python3.13; do
  "$py" -S -m unittest -v tests.test_front_p tests.test_front_p_projection \
    tests.test_x2_route_intake tests.cross.test_x2_p_confirmed_intake
done
```

Le croisement appelle le vrai hôte X2 et le vrai consommateur P. Il
vérifie l’absence de légende avant confirmation, sa présence après
confirmation en script et en agent, puis la conservation de l’occurrence
et du tic du jalon après interruption. La commande d’export SVG vérifie
aussi le dernier jalon dans une vue ultérieure.
