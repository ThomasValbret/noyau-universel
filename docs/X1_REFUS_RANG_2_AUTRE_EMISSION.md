# X1 — Refuser un rang 2 d’une autre émission depuis la file vide

[Déc* — LOGICAL_DELEGATION] Front X, profil local E. [Tranche après refus hors lignée](https://github.com/ThomasValbret/noyau-universel/pull/95) · [Lecteur D](F09_2D_REPRISE_PUBLICATION.md).

## Fiche de raccord

[R] Sur une tentative close avec trois rapports et un destinataire,
rouvrir la file vide après l’arrêt qui suit la publication de
l’acquittement frais du rang 3.

1. Publier l’adoption au tic F01 14. Représenter l’adresse locale du
   rang 3 dans un nouveau processus au tic 16 et arrêter l’écrivain
   après le remplacement réussi de `current` qui publie l’acquittement.
2. Produire les rapports d’une seconde tentative avec les mêmes
   données jusqu’au démarrage et une autre issue terminale. Construire
   avec l’index D une référence du rang 2 de cette émission dans la
   même lignée de test. Vérifier qu’elle est résoluble dans cet index
   et que seule l’empreinte diffère de la référence locale.
3. Présenter cette adresse au répertoire rouvert au tic 17. Attendre
   le code de sortie 2, le diagnostic `unknown_report` et une sortie
   standard vide. Interdire les ouvertures en écriture et les remplacements.
4. Dans un autre processus, consulter l’adresse locale du rang 3 au
   tic 18. Attendre `already_acknowledged`, le fait à sa date d’origine
   et la première réception à 14. Après chaque demande, vérifier les
   fichiers, la clé, la connaissance et la file vide. Comparer les
   acquis V/F06 au témoin pour la fin, l’annulation après un acquis et
   la fin à crédit nul.
