# X1 — Apport par activité, sans carte

[Déc* — LOGICAL_DELEGATION] Front X, implémentation et essais croisés.
Relecture attendue des consommateurs V (confirmation) et D (vue et occurrence),
puis du coordinateur (compatibilité et fusion). Aucun changement de leurs interfaces.
[Reçu](../receipts/x1-2026-12-31.json) · [coordination](FRONTS_ET_CONVERGENCES.md).

## Fiche de raccord proposée, profil E v1

Une réserve, une source, un destinataire, une activité à la fois. L'hôte
sérialise les appels. Unité de stock discrète, point fonctionnel abstrait
et tic de la même horloge F01 sont distincts. Aucune calibration biologique.

- V possède la dépense et le besoin. L'hôte ne communique à D que la
  préférence dérivée du signal autorisé, à sa date et révision courantes.
  Un signal caché reste inconnu. Une lecture ne fait pas avancer le temps.
- D propose pour cette occurrence ou s'abstient. Une commande scriptée
  utilise la même admission. L'hôte contrôle séparément le mandat.
- F06 (C05e) réserve au départ, puis transforme une unité par jalon
  confirmé. Le registre de ressources est seul propriétaire du stock.
  Deux jalons positifs permettent une interruption après un premier acquis.
- Publication choisie pour la première version : débit et transit ensemble,
  puis confirmation explicite chez V. Un refus laisse le transit en attente
  et bloque la suite. Aucun remboursement, aucun nouveau débit au réessai.
- Arrêt au premier changement utile. À égalité, régler l'intervalle de V
  et constater le seuil, traiter le jalon inclusif, confirmer l'apport,
  puis rendre la main pour l'information extérieure. Ce choix appartient
  à X1. C05s règle les jalons natifs avant la remise à l'hôte et ne
  coordonne pas V. Un rendez-vous ne vaut pas connaissance.
- Reprise en mémoire seulement. Ni sauvegarde commune, ni reprise implicite,
  ni planification F09.2, déplacement X2 ou présentation X3.

## Cas d'acceptation avant qualification

1. V évolue, le signal accessible motive une intention D. Le script aboutit
   au même bilan. Admission seule et lecture répétée ne donnent aucun point.
2. Source épuisée ou réservée ailleurs, mandat absent, vue périmée ou cible
   remplacée empêchent l'admission sans changer les engagements.
3. Interrompre après un jalon conserve son coût et son apport et libère le solde.
4. Refus tardif ou panne de V conserve le transit. Un retour répété ou
   d'une autre occurrence ne crédite rien et ne clôt pas la suivante.
5. Seuil, fin et rendez-vous simultanés donnent les mêmes acquis par petites
   et grandes demandes. Respecter les dates d'arrêt intermédiaires.
6. Budget incomplet, réessais bornés, D facultatif en mode script, panne
   d'un partenaire requis et limites de reprise restent observables.

[R] Les contrats seuls ne qualifient aucun raccord. Exiger les essais sur
les implémentations épinglées avant de changer ce statut.
