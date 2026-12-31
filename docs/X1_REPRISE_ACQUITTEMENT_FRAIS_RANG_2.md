# X1 — Relire le rang 2 après une coupure suivant son acquittement frais

[Déc* — LOGICAL_DELEGATION] Front X, profil E. [Tranche après adoption](X1_REPRISE_ADOPTION_RANG_2.md) · [Lecteur D](F09_2D_REPRISE_PUBLICATION.md).

## Fiche de raccord

[R] Sur une tentative close avec trois rapports et un destinataire,
partir de l’admission déjà acquittée et du démarrage en tête.

1. Publier l’adoption du rang 2. Couper l’écrivain avant son acquittement
   et vérifier que le rang 2 reste en tête à la réouverture.
2. Sur la même lignée, représenter le rang 2 et vérifier que D obtient
   `duplicate` avec la première réception publiée. Laisser réussir
   l’unique remplacement qui publie l’acquittement frais, puis couper
   l’écrivain avant qu’il rende la main.
3. À la réouverture, consulter le rang 2 par son adresse d’origine.
   Exiger `already_acknowledged` avec le fait et la réception conservés,
   sans ouverture en écriture ni remplacement.
4. Vérifier que le rang 3 est l’unique tête en attente après cette
   consultation. Le comparer au témoin à première réception publiée
   égale et vérifier les acquis V et F06.
