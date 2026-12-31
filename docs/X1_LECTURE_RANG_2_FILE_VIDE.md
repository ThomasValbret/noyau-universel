# X1 — Relire le rang 2 depuis la file vide rouverte

[Déc* — LOGICAL_DELEGATION] Front X, profil local E. [Coupure après acquittement frais du rang 3](https://github.com/ThomasValbret/noyau-universel/pull/91) · [Lecteur D](F09_2D_REPRISE_PUBLICATION.md).

## Fiche de raccord

[R] Sur une tentative close avec trois rapports et un destinataire,
partir de l’admission et du démarrage acquittés. Conserver les adresses
d’origine des rangs 2 et 3.

1. Publier l’adoption du rang 3 au tic F01 14. Représenter le rang
   dans un nouveau processus au tic 16 et couper après le remplacement
   de `current` qui publie l’acquittement frais. À la réouverture,
   le rang 3 est acquitté, dernier fait reçu, et la file est vide.
2. Présenter l’adresse d’origine du rang 2 au tic 17. Attendre
   `already_acknowledged`, le fait de démarrage à son tic d’origine
   et `received_at: null` pour ce rang historique. Interdire toute
   ouverture en écriture dans le répertoire et tout remplacement.
3. Dans un autre processus, consulter le rang 3 au tic 18. Attendre
   `already_acknowledged`, le fait terminal au tic d’origine et la
   première réception à 14. Après chaque lecture, vérifier les octets,
   la clé, la connaissance et la file vide.
4. Comparer les acquis V/F06 au témoin à première réception égale.
   Couvrir la fin, l’annulation après un acquis et la fin à crédit nul.
