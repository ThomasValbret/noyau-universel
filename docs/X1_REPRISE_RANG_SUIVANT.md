# X1 — Reprendre le successeur d’un rang non terminal acquitté

[Déc* — LOGICAL_DELEGATION] Front X, profil E. [Coupure après remplacement](X1_COUPURE_APRES_BASCULE.md) · [Reprise du rang F09.2d](F09_2D_REPRISE_PUBLICATION.md).

## Fiche de raccord

[R] Sur une tentative close avec trois rapports et un destinataire,
partir de l’admission publiée et encore à acquitter.

1. Un premier processus s’arrête pendant l’écriture de `next` pour
   l’acquittement. Vérifier la publication intacte et l’admission en tête.
2. Le deuxième écrivain publie le même acquittement par remplacement
   effectif de `current` et s’arrête avant de rendre la main.
3. À la réouverture, consulter l’admission par son adresse d’origine.
   Vérifier que le démarrage est seul en tête. Demander le rapport terminal
   à ce point doit donner `report_not_head` sans changer les fichiers.
4. Adopter puis acquitter le démarrage avec D. Vérifier le rapport terminal
   comme nouvelle tête encore à présenter, et retrouver l’admission
   historique en lecture seule. Comparer les publications au témoin à
   premières réceptions publiées égales et vérifier les acquis V et F06.
