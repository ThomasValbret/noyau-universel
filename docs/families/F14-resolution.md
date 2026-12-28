# F14 — Résolution, agrégation et changement d'échelle

**Statut : proposition de conception et plan.** Cette famille organise les représentations d'un même domaine et leurs transformations. Elle ne promet pas une reconstruction exacte de détails perdus. Voir [les contrats](../ARCHITECTURE_ET_CONTRATS.md), [le temps](../TEMPS_ET_CAUSALITE.md) et [l'intégration progressive](../INTEGRATION_PROGRESSIVE.md).

**Précision de Quentin, 28 décembre 2026 — granularités hétérogènes, y compris visibles.** Un même jeu peut conserver côte à côte un objet monobloc, un assemblage détaillé et un élément fin, tous visibles. La résolution graphique, la collision, la composition matérielle, le temps de calcul et la conservation ne doivent pas être uniformisés par défaut. La visibilité ne force pas l'activation d'une simulation détaillée. Les interactions exigent des interfaces compatibles et des bilans explicites, pas un découpage identique de tous les objets.

La coexistence de représentations différentes est distincte de leur conversion en cours de jeu. [C05f](../C05F_COORDINATION_ACTIVITES.md) exerce des activités de granularités différentes et leur association à des objets graphiques grossiers/fins existants ; il ne livre pas le moteur de raffinement F14 décrit ci-dessous. Une représentation agrégée n'est pas nécessairement invisible, et un détail visible n'est pas nécessairement un objet autonome simulé.

## 1. Responsabilité et sous-familles

- **Partitions et niveaux** : zone, cohorte, sous-ensemble suivi, frontière entre représentations.
- **Agrégation** : sommes, distributions, moments, graphes réduits et variables suffisantes pour un modèle déclaré.
- **Raffinement** : subdivision avec contraintes, détail conservé, détail conventionnel et inconnues explicites.
- **Transferts de représentation** : changement de propriétaire, correspondance d'identités et reprise des événements.
- **Couplages de frontières** : flux entre régions de résolution différente et bilans communs.
- **Politiques de détail** : conditions d'activation, identité protégée, durée minimale de maintien et budget.
- **Diagnostics de perte** : information supprimée, erreur admise et capacité de retour.

F14 propose une transformation. Les familles métier définissent les invariants qu'elle doit conserver et valident le nouvel état. F14 ne possède ni un second monde physique ni une seconde population active.

## 2. Primitive et données

La primitive est **une correspondance versionnée entre deux représentations d'un domaine identifié**, accompagnée d'un contrat de conservation et de perte. Une moyenne seule ne décrit pas la distribution qui l'a produite. Une population moyenne ne permet pas de retrouver les liens de parenté ou dettes individuelles.

| Élément | Nécessaire | Optionnel |
| --- | --- | --- |
| Domaine | Identité, frontière, propriétaire actif, date et révision | Géométrie, catégorie, critères de cohorte |
| Représentation | Schéma, niveau de détail, variables effectivement conservées | Modèle d'incertitude et historique |
| Correspondance | Identités source/cible, couverture, exclusions | Résidus détaillés et données auxiliaires |
| Contrat | Quantités conservées, erreurs, pertes, critères de refus | Méthode de reconstruction conventionnelle |
| Politique | Déclencheur et condition de retour déclarés | Hystérésis, priorité de suivi, coût estimé |

Les personnes nommées, engagements et objets singuliers peuvent être protégés contre l'agrégation. Si une cohorte compte 100 personnes dont 3 sont suivies individuellement, sa convention précise si l'effectif agrégé vaut 97 ou si les 3 sont inclus mais exclus des mises à jour collectives. Une partition disjointe est privilégiée ; le calcul ne doit jamais compter 103 personnes par erreur.

## 3. Autorité et invariants

Une seule représentation possède chaque fait à un instant donné. Une représentation détaillée conservée hors activité est un auxiliaire, pas une source concurrente. Elle peut devenir périmée pendant l'évolution agrégée : la réactiver exige une réconciliation explicitement valide, pas une simple restauration de ses anciennes valeurs.

La transformation conserve les bilans spécifiés : masse, énergie selon le modèle, effectifs, monnaie, réservations, droits et identités protégées. Elle doit également examiner la connectivité et les seuils. Préserver la quantité moyenne d'eau ne suffit pas si l'agrégation supprime une vanne fermée qui isolait un quartier.

Chaque frontière entre représentations utilise un seul registre des transferts. Une sortie du modèle fin et une entrée du modèle grossier sont les deux faces du même transfert identifié. Une perte de précision est rapportée ; un écart de conservation interdit par le contrat est un refus.

## 4. Contrat et temporalité

Les opérations conceptuelles sont `décrire_représentation`, `préparer_agrégation`, `préparer_raffinement`, `évaluer_pertes`, `valider_transfert` et `interroger_couverture`. La préparation retourne un nouvel état candidat, une correspondance d'identités, un bilan et les événements à convertir. Elle n'efface pas immédiatement la source.

La bascule se produit à une frontière temporelle commune. Les travaux engagés, événements planifiés et réservations sont transférés ou empêchent la bascule. Un changement de pas ne déplace pas une échéance déjà acceptée. Le résultat indique sa date de validité et son domaine.

La caméra ne commande pas directement cette transformation. Un profil de jeu peut demander plus de détail dans une zone d'intérêt, mais cette demande devient une décision de simulation datée et reproductible. Une autre fréquence d'affichage, une lecture d'inspection ou un déplacement visuel ne doivent pas changer l'histoire.

## 5. Couplages et autonomie

| Famille | Couplage | Condition |
| --- | --- | --- |
| F02–F05 | Régions, champs et réseaux à résolutions différentes | Bilans, topologie utile et flux de frontière définis |
| F07 / F11 | Individus, cohortes et populations | Partition comptable et identités protégées explicites |
| F08 / F10 | Souvenirs et relations agrégés | Détails perdus déclarés ; aucun lien personnel présenté comme retrouvé |
| F06 / F12 | Travail, engagements, réservations | Obligations conservées ou changement refusé |
| F13 | Génération d'un détail initial | Provenance conventionnelle, contraintes et version enregistrées |
| F15 | Sauvegarde des niveaux et correspondances | Reprise du propriétaire actif et des données auxiliaires |

Les contrats F00 et temporels F01 suffisent pour traiter un exemple abstrait de partition. Aucun monde spatial ni ordonnanceur global n'est obligatoire. Les modèles métier fournissent les opérateurs de réduction et leurs critères ; F14 ne les invente pas.

## 6. Coût CPU et limites

Les partitions creuses et les données auxiliaires bornées évitent d'allouer tous les détails possibles. Le coût d'une transformation peut lui-même être élevé ; elle est préparée par tranches, puis engagée en bloc. L'hystérésis empêche des allers-retours coûteux autour d'un seuil de détail.

Trois niveaux de retour sont distingués : retour exact avec données suffisantes conservées ; retour approché sous contraintes ; retour impossible. Un échantillonnage compatible avec une distribution est une nouvelle réalisation conventionnelle, jamais la récupération d'un passé individuel. Certaines interactions rendent l'agrégation inadmissible : elles doivent conserver le détail ou utiliser un modèle différent annoncé.

## 7. Plan de développement

| Lot | Livrable | Dépendances | Critères de passage |
| --- | --- | --- | --- |
| **F14.1** | Partitions, couverture et correspondances d'identité | F00, temps F01 | Aucun chevauchement compté deux fois ; identités protégées respectées |
| **F14.2** | Réduction et raffinement avec bilan de pertes | F14.1 ; un fournisseur métier | Conservation exigée ; refus d'une reconstruction impossible ; provenance du détail généré |
| **F14.3** | Bascule transactionnelle et événements en cours | F14.2 ; ports F01/F15 ou hôte | Reprise à la frontière sans événement perdu ou répété ; un seul propriétaire actif |
| **F14.4** | Couplage de frontières et politiques de détail | F14.3 ; second domaine métier | Flux comptés une fois ; caméra neutre ; coût et erreurs mesurés |

La recette compare un atelier spatial subdivisé et une population avec quelques membres nommés. Le succès est la conservation des contrats annoncés, pas l'identité supposée de toutes les trajectoires entre modèles de précisions différentes.
