# X1 — Reprendre l’adoption publiée du rang 3

[Déc* — LOGICAL_DELEGATION] Front X, profil local E. [Première réception](https://github.com/ThomasValbret/noyau-universel/pull/84) · [Lecteur D](F09_2D_REPRISE_PUBLICATION.md).

## Fiche de raccord

[R] Sur une tentative close avec trois rapports et un destinataire,
partir de l’admission et du démarrage acquittés. Conserver l’adresse
d’origine du rang terminal.

1. Présenter le rang 3 au tic F01 14 et arrêter le processus juste après
   le remplacement réussi de `current` qui publie l’adoption.
2. Relire le document désigné par `current`. Le rang 2 reste le dernier
   rang acquitté. Le rang 3 est à la fois le seul en attente, en tête,
   et le dernier fait connu. Sa première réception est au tic 14.
3. Représenter la même adresse au tic 16. Attendre `duplicate`,
   le fait d’origine, la réception à 14 et un seul remplacement de
   `current` vers l’acquittement. Comparer les fichiers et l’état au
   témoin à première réception égale. La file est alors vide.
4. Consulter au tic 17. Attendre `already_acknowledged`, la réception
   à 14 et aucune écriture. Vérifier les acquis V et F06 pour une fin,
   une annulation après un acquis et une fin saturée à crédit nul.
