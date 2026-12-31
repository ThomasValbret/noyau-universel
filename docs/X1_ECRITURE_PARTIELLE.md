# X1 — Réutiliser l’emplacement inactif après une écriture interrompue

[Déc* — LOGICAL_DELEGATION] Front X, profil E. [Hôte de publication](X1_PUBLICATION_ACQUITTEMENT.md)
· [Clôture de la PR 61](https://github.com/ThomasValbret/noyau-universel/pull/61#issuecomment-8256983513)
· [Passage de coordination](https://github.com/ThomasValbret/noyau-universel/pull/62#issuecomment-8257106967).

## Fiche de raccord et cas d’acceptation

[R] Sur le même hôte local sérialisé, une tentative close, un destinataire
et une première publication valide. Garder les contrats de X, D, V et F06.

1. Arrêter réellement le processus après écriture d’un préfixe strict
   du document candidat, fichier encore ouvert. Constater les octets
   laissés dans l’emplacement inactif et la conservation de la référence
   courante et de son document. Aucune réparation par la lecture.
2. Interrompre plusieurs tentatives successives sur le même emplacement.
   Après reprise, le réécrire en entier puis le retrouver comme emplacement
   courant. Vérifier la réutilisation des deux emplacements.
3. Distinguer une adoption restée privée d’un acquittement interrompu
   après adoption publiée. D garde la tête, l’adresse et la première
   réception publiée. Un ancien accusé reste irrecevable.
4. Comparer fin, annulation et refus aux témoins sans arrêt, à même date
   de première réception publiée. Contrôler la connaissance, les octets,
   la clé X, les points et le curseur V, les stocks et réservations F06.
   Aucune reprise du monde, aucune garantie de panne machine.
