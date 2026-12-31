# X1 — Vérifier la première réception publiée du rang 3 après réouverture

[Déc* — LOGICAL_DELEGATION] Front X, profil E. [Coupure sur acquittement du rang 2](https://github.com/ThomasValbret/noyau-universel/pull/82) · [Lecteur D](F09_2D_REPRISE_PUBLICATION.md).

## Fiche de raccord

[R] Sur une tentative close avec trois rapports et un destinataire,
reconstituer la même frontière de coupure que dans la PR 82.

1. Partir du rang 1 acquitté et du rang 2 adopté. Représenter le rang 2
   et couper l’écrivain après publication de l’acquittement frais.
2. Rouvrir la file. Le rang 3 est seul en tête. La simple réouverture
   conserve les fichiers et la connaissance.
3. Demander explicitement le rang 3 à une nouvelle date F01. Vérifier
   `applied` et relire le document d’adoption publié avant l’acquittement.
   Comparer le tic de réception au tic de présentation et conserver
   le fait original avec son propre tic.
4. Après l’acquittement, vérifier la file vide et consulter ce rang à
   une date ultérieure. Exiger `already_acknowledged` avec la première
   réception publiée et sans écriture. Comparer les publications au
   témoin à dates égales et vérifier les acquis V et F06.
