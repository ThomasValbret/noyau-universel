# X1 — Refuser un rang 2 hors lignée depuis la file vide

[Déc* — LOGICAL_DELEGATION] Front X, profil local E. [Lecture du rang 2 historique](https://github.com/ThomasValbret/noyau-universel/pull/93) · [Lecteur D](F09_2D_REPRISE_PUBLICATION.md).

## Fiche de raccord

[R] Sur une tentative close avec trois rapports et un destinataire,
rouvrir la file vide après l’arrêt qui suit la publication de
l’acquittement frais du rang 3.

1. Publier l’adoption du rang 3 au tic F01 14. Représenter l’adresse
   d’origine dans un nouveau processus au tic 16 et arrêter l’écrivain
   après le remplacement réussi de `current` qui publie l’acquittement.
2. Construire via l’index D une adresse du rang 2 dans une autre lignée.
   Vérifier qu’elle est résoluble dans cet index et que seule la lignée
   diffère de l’adresse locale, avec le même rang et la même empreinte
   d’émission. La présenter au répertoire rouvert au tic 17. Attendre
   le code de sortie 2, le diagnostic `foreign_lineage` et une sortie
   standard vide. Interdire les ouvertures en écriture et les remplacements.
3. Dans un autre processus, consulter l’adresse locale du rang 3 au
   tic 18. Attendre `already_acknowledged`, le fait à sa date d’origine
   et la première réception à 14. Après chaque demande, vérifier les
   fichiers, la clé, la connaissance et la file vide.
4. Comparer les acquis V/F06 au témoin à première réception égale.
   Couvrir la fin, l’annulation après un acquis et la fin à crédit nul.
