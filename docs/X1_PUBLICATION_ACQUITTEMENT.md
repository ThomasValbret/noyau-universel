# X1 — Interrompre la publication du dernier acquittement

[Déc* — LOGICAL_DELEGATION] Front X, hôte local de test, profil E.
[Décision interfronts](https://github.com/ThomasValbret/noyau-universel/pull/60#issuecomment-8253398829)
· [Reprise X](X1_REPRISE_RAPPORT.md) · [Flux D](F09_2B_REPRISE_RAPPORTS.md)
· [Adresses D](F09_2C_REFERENCES_RAPPORTS.md).

## Fiche de raccord et cas d’acceptation

[R] Sur une tentative close déjà publiée, conserver la connaissance d’un
destinataire quand le processus disparaît pendant l’acquittement terminal.
Un hôte sérialise toutes les opérations. Deux emplacements bornés conservent
la version courante et la candidate du même document X. Seule la référence
courante désigne l’état publié.

- Après adoption publiée, écrire l’acquittement dans l’emplacement inactif.
  Arrêter le processus immédiatement avant ou après le remplacement de la
  référence. Charger dans un autre processus sans le monde.
- Avant remplacement, la tête est adoptée, encore à acquitter. Sa nouvelle
  présentation donne un doublon et garde la première réception publiée.
  Après remplacement, la file est vide. Le rang reste lisible par son
  adresse D dans les deux cas.
- Comparer chaque résultat final au passage sans arrêt. Vérifier la fin,
  l’annulation après un acquis et le refus. Vérifier les points V, le
  curseur, le stock et les réservations F06. Aucun effet à la relecture.
- Distinguer une interruption pendant l’adoption. Une réception restée
  privée ne peut pas devenir la première réception publiée.
- Sur référence absente, périmée ou incohérente, ne choisir aucun autre
  fichier par déduction. Écarter les anciennes réponses après rechargement.
  Aucun engagement sur les pannes de machine ou la durabilité physique.
