# X1 — Retrouver le prochain rapport après arrêt de l’émetteur

[Déc* — LOGICAL_DELEGATION] Fiche de raccord du front X, profil E.
[Émission X1](X1_SUIVI_INTENTION.md) · [Flux D](F09_2B_REPRISE_RAPPORTS.md) ·
[Passage de coordination](https://github.com/ThomasValbret/noyau-universel/pull/53#issuecomment-8248691051).

## Frontière et cas d’acceptation

[R] L’hôte veut livrer un rang manquant après disparition de la session
émettrice. Une seule tentative X1 terminée côté métier, un destinataire.
Une connaissance encore incomplète est normale. La reprise porte sur la
livraison seule. La session, les stocks, la réserve et le transit restent
hors de cette sauvegarde.

- Capter les originaux émis avec la connaissance et la position d’acquittement
  F09.2b au même point. Accepter le refus initial, l’annulation effective et
  la fin confirmée. Refuser toute activité ouverte ou confirmation incertaine.
- Distinguer les lignées même à valeurs identiques. Contrôler la référence
  de la dernière publication fournie par l’hôte. Après rechargement, lier
  chaque rang à un objet local unique. Une copie reste irrecevable.
- Après une lacune au rang 2, retrouver le démarrage puis l’issue à leurs
  dates initiales. Une adoption sans accusé exige d’abord la relivraison
  du même rang. Ne pas avancer en silence sur un accusé ancien.
- Éprouver toutes les coupures avant adoption, avant et après acquittement,
  y compris entre processus. Le chargement ne livre rien. Aucune opération
  métier à la reprise, aucune restauration globale ou reprise de commande.
