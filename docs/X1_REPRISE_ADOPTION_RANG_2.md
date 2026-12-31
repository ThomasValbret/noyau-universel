# X1 — Reprendre le rang 2 adopté après une coupure

[Déc* — LOGICAL_DELEGATION] Front X, profil E. [Tranche du rang suivant](X1_REPRISE_RANG_SUIVANT.md) · [Critère de coordination](https://github.com/ThomasValbret/noyau-universel/pull/76#issuecomment-8266578166) · [Lecteur D](F09_2D_REPRISE_PUBLICATION.md).

## Fiche de raccord

[R] Sur une tentative close avec trois rapports et un destinataire,
partir de l’admission déjà acquittée et du démarrage en tête.

1. Interrompre la préparation de l’adoption du rang 2 après un préfixe de
   `next`. Vérifier que la publication précédente fait toujours foi.
2. Représenter le rang 2. Interrompre le second écrivain juste après le
   remplacement réel qui a publié l’adoption, avant l’acquittement.
3. Vérifier que le rang 2 est connu et reste en tête. Demander le rang 3
   doit produire `report_not_head` sans écriture. Un accusé détaché même
   égal en valeur doit produire `wrong_ack`.
4. Représenter le rang 2. Exiger `duplicate` et la première réception
   publiée intacte. Seul l’acquittement frais publie à cette reprise.
5. Vérifier que le rang 3 devient alors la tête. Une demande distincte
   peut le prendre en charge. Comparer les publications au témoin à
   mêmes premières réceptions publiées et vérifier les acquis V et F06.
