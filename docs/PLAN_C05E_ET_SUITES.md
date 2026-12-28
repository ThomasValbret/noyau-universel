# Point d’avancement C05e–g et convergences suivantes

28 décembre 2026 — complément du [plan général](PLAN_AVANCEMENT.md), limité à la suite C05/F06/F15. Les descriptions antérieures de C05e, C05f ou C05g comme « prochain lot » désignent les états avant ces livraisons ; le présent point et les guides fixent le périmètre actuel. Aucun autre lot n’est déclaré achevé par ce document.

## État courant : reprise facultative C05g, profil expérimental 0.1.0a25

Le [guide C05g](C05G_REPRISE_RESSOURCES_ACTIVITES.md) et le [complément machine-lisible](../catalogue/c05g.json) ajoutent deux adaptateurs optionnels : ressources seules et groupe local fermé d’activités. Les moteurs C05a–f restent inchangés. Aucun export, stockage ou historique ne devient obligatoire.

| Partie C05g | État disponible | Limite |
| --- | --- | --- |
| Ressources | Types, unités, contenants, quantités, capacités, données et allocations exactes | Le receveur doit rattacher tous les propriétaires aux nouveaux tickets |
| Reprise de groupe | Occurrences, chronologies, définitions/actions partagées et engagements restaurés ensemble | Chaque allocation vivante doit appartenir à une occurrence incluse ; propriétaires extérieurs refusés |
| Règles d’effet | Manifeste identifiant/version/paramètres comparé au registre fourni par l’hôte | Aucun code chargé depuis le fichier ; le manifeste n’authentifie pas l’implémentation |
| Non-rejeu | Curseurs, dates et reliquats contrôlés ; aucun callback appelé à l’import | Cohérence courante et comptable, pas preuve d’un historique absent |
| Abandon choisi | Libération des engagements du groupe sans remboursement ni effacement des acquis | Choix global au niveau de l’export ; une sélection plus fine passe par les commandes explicites sur une branche |
| Budgets | Codec complet et limites du receveur ; caches, tas et disponibilités reconstruits | L’export peut être plus petit que les limites d’exécution ; pas de débit de chargement qualifié |

**Décisions techniques déléguées :** conserver les données déclaratives et fournir les callbacks séparément ; réémettre handles et tickets dans une nouvelle lignée ; contrôler les allocations restantes par rapport aux entrées réservées acquises ; refuser les réservations sans propriétaire inclus ; proposer l’abandon sans toucher à la partie vivante tant que l’hôte ne l’adopte pas. Les formats sont fermés et versionnés. Un fichier arbitrairement modifié qui reste cohérent n’est pas authentifié par ces contrôles.

**Granularité et conservation :** le choix de sauvegarde ne commande ni la précision graphique ni la subdivision matérielle. Un groupe peut contenir des durées et nombres d’étapes différents. Les représentations visibles et les caches restent chez leurs composants ; aucune homogénéité globale n’est requise.

### Traçabilité du découpage C05g

| Étape initialement proposée | État après C05g |
| --- | --- |
| C05g.1 : ressources et engagements | Export/import autonome livré avec allocations réémises, quantités exactes et budgets hôtes |
| C05g.2 : propriétaires et définitions | Reprise locale fermée livrée avec références, actions, manifestes de règles et contrôles croisés |
| C05g.3 : reprendre ou abandonner | Deux choix explicites livrés ; produits et données acquis conservés, reliquats libérés seulement en cas d’abandon |
| C05g.4 : corruption et minimum cohérent | Import préparé isolément, caches reconstruits, refus bornés ; aucune écriture de stockage durable fournie |

## C05h : travail variable, ressources, groupe mixte et reprise

**C05h — progression par quantité de travail**, indépendante d’un univers ou d’un type de machine. C05e à durée fixe reste un profil utile, pas un modèle à remplacer partout.

| Étape proposée | Capacité à éprouver | Critère de passage |
| --- | --- | --- |
| C05h.1 (livré) | Quantité de travail et taux déclaré, distincts du temps affiché | Même état atteint à une date donnée, quelle que soit la fréquence de lecture ; aucun rendement physique implicite |
| C05h.2 (livré) | Modification datée du taux, arrêt et reprise | Le travail acquis avant un changement est conservé ; le nouveau taux n’est jamais appliqué rétroactivement |
| C05h.3 (livré) | Jalons et moyens matériels facultatifs | Conditions, prélèvements et produits aux frontières réellement franchies ; pas de consommation déduite d’une animation |
| C05h.4 (livré) | Coexistence et reprise choisie | Profils fixes et variables peuvent coexister ; un ancien checkpoint ne reçoit pas une nouvelle loi silencieusement |

À examiner avant production : profils numériques exacts ou approximatifs adaptés, convention aux égalités de date, quantités nulles, bornes de travail et effets d’une alimentation insuffisante. Le taux fourni peut être un simple paramètre ludique. Une décision d’agent, un réseau physique ou une simulation biologique ne sont pas des prérequis.

Les outils exclusifs, le raccord au déplacement C04c, les appuis finis, la résistance du stockage aux arrêts brutaux et les migrations restent des tranches distinctes proposées. Le déplacement conserve son propre propriétaire de position. Aucun constituant du Vaisseau ou d’un village n’est requis avant ces contrats génériques.

## Référence C05f : coordination locale livrée en 0.1.0a24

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

**Décisions techniques déléguées C05f :** adopter l’ordre date/rang/étape ; garder le refus intégral d’une requête ; commander à une frontière déjà réglée ; réutiliser les définitions et ne recalculer que les jalons franchis ; retirer explicitement les intentions terminales sans supprimer leurs produits. Les règles d’effet restent pures et les adoptions hôtes sérialisées. Ces décisions sont des conventions d’API révisables, pas des lois d’univers.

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

**Conservation choisie.** Le checkpoint du temps actif n’est pas un raccourci pour simuler une reprise de matière. L’abandon d’une intention ne doit pas abandonner silencieusement les réservations encore retenues. C05g apporte un adaptateur distinct de reprise cohérente au groupe C05f, sans remplacer ce checkpoint temporel autonome.

## Traçabilité de l’ancien découpage C05f

| Étape initialement proposée | État après C05f |
| --- | --- |
| C05f.1 : registre, ressources partagées et ordre | Livré dans le périmètre local, sans arbitrage optimal ou politique de gagnant automatique |
| C05f.2 : échéances et changements d’environnement | Livré avec frontières explicites et budget de jalons, sans productivité variable |
| C05f.3 : pause et annulation ciblées | Livré sans modifier les engagements des autres occurrences |
| C05f.4 : réseau ou déplacement | Réseau exercé comme fournisseur optionnel ; déplacement encore proposé |

## Validation et limites

Les preuves historiques restent inchangées. Le [reçu C05e](../receipts/c05e-2026-12-28.json) et la [PR nº 26](https://github.com/ThomasValbret/noyau-universel/pull/26), puis le [reçu C05f](../receipts/c05f-2026-12-28.json) et la [PR nº 27](https://github.com/ThomasValbret/noyau-universel/pull/27), conservent leurs états datés. Le [reçu C05g](../receipts/c05g-2026-12-28.json) et la [PR nº 28](https://github.com/ThomasValbret/noyau-universel/pull/28) portent les preuves nouvelles, les checkpoints et le dernier contrôle avant fusion.

À qualifier séparément : coût CPU/mémoire sous charge sur matériel cible, second langage, durabilité du stockage et migrations, concurrence d’exécution réelle et effets extérieurs. Le test graphique reste une non-régression de l’atelier existant ; les tests de granularité démontrent une coexistence, pas un moteur de raffinement automatique. Aucune fusion n’est autorisée par le seul nombre de tests écrits ; leurs exécutions et leurs limites doivent être vérifiées.

## État C05h

Voir le [guide](C05H_TRAVAIL_VARIABLE.md) et le [complément au catalogue](../catalogue/c05h.json). Le raccord à ResourceActivity réutilise le traitement existant des jalons et des tickets. L'adoption de la progression, du taux et des ressources est commune. C05h.4 étend le groupe et le checkpoint : v1 conservé pour le profil fixe, v2 pour le mixte.

## Suite proposée après C05h

C05i : moyens exclusifs réutilisables (outil, poste, personne, emplacement selon le profil), attribution et libération sans les confondre avec des matières consommées. Définir d'abord un contrat local autonome ; l'attribution automatique, les déplacements et les compétences restent des raccords. C05h n'impose pas de modèle de productivité ou de granularité uniforme.
