# Point d’avancement C05e–f et convergences suivantes

28 décembre 2026 — complément du [plan général](PLAN_AVANCEMENT.md), limité à la suite C05/F06. Les descriptions antérieures de C05e ou C05f comme « prochain lot » désignent les états avant ces livraisons ; le présent point et les guides fixent le périmètre actuel. Aucun autre lot n’est déclaré achevé par ce document.

## État courant : coordination C05f, profil expérimental 0.1.0a24

Le [guide C05f](C05F_COORDINATION_ACTIVITES.md) et le [complément machine-lisible](../catalogue/c05f.json) décrivent une autorité unique de ressources pour plusieurs occurrences. Les activités isolées C05e restent inchangées et utilisables seules.

| Partie C05f | État disponible | Limite |
| --- | --- | --- |
| Registre | Occurrences et rangs d’admission explicites ; handles locaux protégeant la réutilisation d’un nom | Pas d’identités de commandes persistantes ni de déduplication après redémarrage |
| Ressources partagées | Un ResourceState ; réservation au démarrage, consommation aux jalons, protection des allocations des autres | Pas de propriétaire de ressources indépendant par tâche ; pas d’outils exclusifs |
| Échéances | Tas d’échéances actives ; ordre date/rang/étape ; prévalidation du budget total | Copies de références non constantes ; pas d’ordonnanceur global de tous les systèmes |
| Interruptions | Pause, reprise et annulation de l’occurrence choisie à la frontière courante | Pas de suspension ou de sélection du gagnant implicite |
| Refus | Aucune publication partielle de l’avance demandée | L’hôte corrige ou suspend la tâche signalée avant de réessayer |
| Réseau | Proposition de transfert C05b adoptée via la même autorité C05c–d | Pas de débit physique déduit, ni de productivité variable |
| Granularité | Étapes et objets visibles grossiers/fins coexistants, sans uniformisation | Pas de conversion automatique F14 d’une représentation en une autre |

**Décision explicite de Quentin :** le niveau de granularité d’un jeu n’a pas à être homogène, y compris pour ses éléments visibles. Les détails graphiques, matériels, temporels et sauvegardés peuvent être distincts. La cohérence est exigée aux interfaces utiles ; l’homogénéité globale n’est pas un critère d’acceptation. La [fiche F14](families/F14-resolution.md) distingue cette coexistence du futur raffinement.

**Décisions techniques déléguées :** adopter l’ordre date/rang/étape ; garder le refus intégral d’une requête ; commander à une frontière déjà réglée ; réutiliser les définitions et ne recalculer que les jalons franchis ; retirer explicitement les intentions terminales sans supprimer leurs produits. Les règles d’effet restent pures et les adoptions hôtes sérialisées. Ces décisions sont des conventions d’API révisables, pas des lois d’univers.

## Prochaine tranche proposée : reprise commune facultative

Nom de travail **C05g — reprise des ressources et activités**, après C05f. La persistance n’est pas une dépendance obligatoire du fonctionnement. Ce lot doit d’abord fixer le minimum cohérent que choisit de conserver un jeu.

| Étape proposée | Capacité | Critère de passage |
| --- | --- | --- |
| C05g.1 | Export versionné des stocks et engagements retenus | Quantités exactes, allocations valides, aucune réservation créée ou perdue silencieusement |
| C05g.2 | Liaison des occurrences, définitions/actions déclarées et engagements | Reprise sans rejouer les jalons acquis ; correspondance explicite des identités locales ; refus d’un profil absent ou incompatible |
| C05g.3 | Reprise composée ou abandon explicite des intentions | Produits acquis conservés ; engagements abandonnés libérés ; pas de mélange entre une chronologie restaurée et des stocks périmés |
| C05g.4 | Budgets, corruption et conservation minimale | Import atomique ; données dérivées reconstruites ; absence de sauvegarde toujours permise |

Les outils exclusifs, le taux de travail variable et le raccord au déplacement C04c demeurent des tranches distinctes proposées. Le déplacement conserve son propre propriétaire de position. Aucun constituant du Vaisseau ou d’un village n’est requis avant ces contrats génériques.

## Référence C05e : livré initialement dans le profil 0.1.0a23

| Partie | État disponible | Limite |
| --- | --- | --- |
| Temps actif | Définition finie d’étapes et jalons, démarrage, pause, reprise, annulation et fin | Durée fixe dans l’horloge choisie ; pas de productivité variable |
| Progression et échéances | Position temporelle courante, prochaine échéance, date réelle des jalons | C05e seul n’impose pas d’ordonnanceur central ni de boucle par tic |
| Moyens matériels | Allocation explicite au démarrage ou prélèvement sur disponible au jalon | Quantités sources seulement ; pas d’outils, personnes ou emplacements exclusifs |
| Transformation et effet | Coût et données d’effet aux jalons, avec préparation de toute l’avance puis adoption unique | Callbacks purs et appels hôte sérialisés ; pas de transaction distribuée |
| Interruptions | Pause conservant les engagements ; annulation et fin libérant le reliquat | Les opérations déjà acquises ne sont pas remboursées ; compensation distincte |
| Produits intermédiaires | Ressources explicites C05d disponibles pour la recette suivante | Une jauge de progression n’est pas un stock implicite |
| Conservation | État temporaire, lecture passive et checkpoint autonome temporel facultatif | Le checkpoint temporel ne restaure pas seul tickets, ressources et effets |

Le [complément C05e](../catalogue/c05e.json) ajoute ces capacités au catalogue documentaire. Son champ `version` suit la version courante du paquet, et `introduced_in` conserve la version de première livraison. Il ne crée ni famille, ni système de plugins, ni dépendance d’exécution globale. Une action instantanée C05d ne devient pas obligatoirement une activité C05e ; un parcours C04c continue d’avoir son propre propriétaire de position.

## Décisions C05e conservées

**Temps actif et résultats discrets.** Ce premier profil prend les durées des étapes comme conventions explicites. Le temps écoulé pendant une pause ne devient ni travail ni consommation. Les produits apparaissent seulement aux jalons configurés. Une étape de durée nulle peut représenter un prélèvement au démarrage. Aucun modèle social, biologique ou industriel n’est déduit de ces durées.

**Priorité des jalons à une commande datée.** Avancer à une date traite les jalons dus avant d’appliquer la pause ou l’annulation ; une fin déjà atteinte ne redevient pas annulée. Pour abandonner une activité bloquée sans essayer ses prochaines étapes, annuler à la date courante validée. Un refus ne fait pas avancer secrètement l’horloge de l’activité.

**Atomicité de la requête, pas oubli du passé.** Si une avance traverse plusieurs jalons et que le dernier échoue, aucun de ces candidats n’est adopté. Les jalons déjà engagés par une avance précédente restent acquis. L’hôte peut choisir de s’arrêter à chaque prochaine échéance. Cette frontière de publication doit être explicite lors d’un couplage avec d’autres systèmes.

**Une source de quantités.** Le registre composé possède stocks et réservations. La réservation ne devient pas un second stock et la production ne recharge pas le ticket consommé. Les autres écritures passent par un changement d’état explicite ; l’adaptateur refuse que ce changement efface ou altère ses propres engagements.

**Conservation choisie.** Le checkpoint du temps actif n’est pas un raccourci pour simuler une reprise de matière. L’abandon d’une intention ne doit pas abandonner silencieusement les réservations encore retenues. Une reprise complète des ressources et activités sera une capacité distincte.

## Traçabilité de l’ancien découpage C05f

| Étape initialement proposée | État après C05f |
| --- | --- |
| C05f.1 : registre, ressources partagées et ordre | Livré dans le périmètre local, sans arbitrage optimal ou politique de gagnant automatique |
| C05f.2 : échéances et changements d’environnement | Livré avec frontières explicites et budget de jalons, sans productivité variable |
| C05f.3 : pause et annulation ciblées | Livré sans modifier les engagements des autres occurrences |
| C05f.4 : réseau ou déplacement | Réseau exercé comme fournisseur optionnel ; déplacement encore proposé |

## Validation et limites

Les preuves historiques restent inchangées. Le [reçu C05e](../receipts/c05e-2026-12-28.json) et la [PR nº 26](https://github.com/ThomasValbret/noyau-universel/pull/26) conservent leurs états datés. Le [reçu C05f](../receipts/c05f-2026-12-28.json) et la [PR nº 27](https://github.com/ThomasValbret/noyau-universel/pull/27) portent les preuves nouvelles et le dernier contrôle avant fusion.

À qualifier séparément : coût CPU/mémoire sous charge sur matériel cible, second langage, durabilité des tickets et de leurs propriétaires, concurrence d’exécution réelle et effets extérieurs. Le test graphique reste une non-régression de l’atelier existant ; les tests de granularité démontrent une coexistence, pas un moteur de raffinement automatique. Aucune fusion n’est autorisée par le seul nombre de tests écrits ; leurs exécutions et leurs limites doivent être vérifiées.
