# X1 — Vérifier la tête après une coupure suivant le remplacement

[Déc* — LOGICAL_DELEGATION] Front X, profil E. [Coupure avant remplacement](X1_SECONDE_COUPURE.md) · [Reprise du rang F09.2d](F09_2D_REPRISE_PUBLICATION.md).

## Fiche de raccord

[R] Sur une tentative close avec une publication valide et un destinataire,
réutiliser la lignée après une première écriture partielle de `next`.

1. Vérifier que la première coupure laisse le rang en attente et la
   publication courante identique.
2. Présenter le même rang au tic F01 11 dans un autre processus. Laisser
   le remplacement réel de `current` réussir, puis arrêter le processus
   avant le retour de l’appel à l’hôte.
3. Rouvrir dans un troisième processus au tic 12. Si le remplacement a
   publié l’adoption, retrouver le rang connu en tête et publier uniquement
   son acquittement. Si le remplacement a publié l’acquittement, retrouver
   la file vide et résoudre le rang en lecture seule.
4. Comparer les publications au témoin à première réception publiée égale.
   Vérifier fin, annulation et refus, les acquis V et F06 et les deux
   séquences croisées entre Python 3.12 et 3.13.
