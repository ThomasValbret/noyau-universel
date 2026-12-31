# X1 — Réutiliser la référence préparée après une écriture partielle

[Déc* — LOGICAL_DELEGATION] Front X, profil E.
[Hôte local](X1_PUBLICATION_ACQUITTEMENT.md) · [Coupure du document](X1_ECRITURE_PARTIELLE.md)
· [Critères de coordination](https://github.com/ThomasValbret/noyau-universel/pull/63#issuecomment-8260116858).

## Fiche de raccord et cas d’acceptation

[R] Sur une tentative close avec une publication valide et un destinataire,
interrompre plusieurs fois l’écriture de `next` sur le même chemin.

1. Constater le document inactif complet et vérifié, un préfixe strict
   non vide de la référence préparée, et la publication précédente intacte.
   La réouverture et la résolution du rang ne changent aucun fichier.
2. Distinguer une adoption restée privée et un acquittement interrompu
   après adoption publiée. Conserver la tête et l’adresse du rang de D.
   Rejeter une réponse détachée après rechargement.
3. Dans un autre processus, observer `next` intégralement réécrit avant
   chaque remplacement réel de `current`. Contrôler la référence
   intermédiaire d’adoption, puis la publication de l’acquittement.
4. Comparer fin, annulation et refus aux témoins sans arrêt à première
   réception publiée égale. Préserver les acquis V et F06. Éprouver les
   deux sens entre Python 3.12 et 3.13 sans charger le monde à la reprise.
