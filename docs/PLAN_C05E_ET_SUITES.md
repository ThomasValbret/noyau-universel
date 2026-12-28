# Point d’avancement C05e et convergences suivantes

28 décembre 2026 — complément du [plan général](PLAN_AVANCEMENT.md), limité à la suite C05/F06. Les descriptions antérieures de C05e comme « prochain lot » désignent l’état avant cette livraison ; le présent point et le [guide](C05E_ACTIVITES_DANS_LE_TEMPS.md) fixent le périmètre actuel. Aucun autre lot n’est déclaré achevé par ce document.

## Livré dans le profil expérimental 0.1.0a23

| Partie | État disponible | Limite |
| --- | --- | --- |
| Temps actif | Définition finie d’étapes et jalons, démarrage, pause, reprise, annulation et fin | Durée fixe dans l’horloge choisie ; pas de productivité variable |
| Progression et échéances | Position temporelle courante, prochaine échéance, date réelle des jalons | Pas d’ordonnanceur central, aucune boucle par tic imposée |
| Moyens matériels | Allocation explicite au démarrage ou prélèvement sur disponible au jalon | Quantités sources seulement ; pas d’outils, personnes ou emplacements exclusifs |
| Transformation et effet | Coût et données d’effet aux jalons, avec préparation de toute l’avance puis adoption unique | Callbacks purs et appels hôte sérialisés ; pas de transaction distribuée |
| Interruptions | Pause conservant les engagements ; annulation et fin libérant le reliquat | Les opérations déjà acquises ne sont pas remboursées ; compensation distincte |
| Produits intermédiaires | Ressources explicites C05d disponibles pour la recette suivante | Une jauge de progression n’est pas un stock implicite |
| Conservation | État temporaire, lecture passive et checkpoint autonome temporel facultatif | Le checkpoint temporel ne restaure pas seul tickets, ressources et effets |

Le [complément machine-lisible](../catalogue/c05e.json) ajoute ces capacités au catalogue documentaire. Il ne crée ni famille, ni système de plugins, ni dépendance d’exécution globale. Les définitions précédentes restent utiles : une action instantanée C05d ne devient pas obligatoirement une activité C05e ; un parcours C04c continue d’avoir son propre propriétaire de position.

## Décisions techniques dans le périmètre délégué

**Temps actif et résultats discrets.** Ce premier profil prend les durées des étapes comme conventions explicites. Le temps écoulé pendant une pause ne devient ni travail ni consommation. Les produits apparaissent seulement aux jalons configurés. Une étape de durée nulle peut représenter un prélèvement au démarrage. Aucun modèle social, biologique ou industriel n’est déduit de ces durées.

**Priorité des jalons à une commande datée.** Avancer à une date traite les jalons dus avant d’appliquer la pause ou l’annulation ; une fin déjà atteinte ne redevient pas annulée. Pour abandonner une activité bloquée sans essayer ses prochaines étapes, annuler à la date courante validée. Un refus ne fait pas avancer secrètement l’horloge de l’activité.

**Atomicité de la requête, pas oubli du passé.** Si une avance traverse plusieurs jalons et que le dernier échoue, aucun de ces candidats n’est adopté. Les jalons déjà engagés par une avance précédente restent acquis. L’hôte peut choisir de s’arrêter à chaque prochaine échéance. Cette frontière de publication doit être explicite lors d’un couplage avec d’autres systèmes.

**Une source de quantités.** Le registre composé possède stocks et réservations. La réservation ne devient pas un second stock et la production ne recharge pas le ticket consommé. Les autres écritures passent par un changement d’état explicite ; l’adaptateur refuse que ce changement efface ou altère ses propres engagements.

**Conservation choisie.** Le checkpoint du temps actif n’est pas un raccourci pour simuler une reprise de matière. L’abandon d’une intention ne doit pas abandonner silencieusement les réservations encore retenues. Une reprise complète des ressources et activités sera une capacité distincte.

## Prochaine tranche proposée : coordination de plusieurs activités

Le besoin commun suivant est une autorité de ressources partagée par plusieurs activités, sans recopier l’ensemble des stocks dans un propriétaire autonome par tâche. Nom de travail : **C05f — coordination locale d’activités**. Ce nom n’introduit pas de nouvelle famille ; il prolonge F06/F01/F05.

| Étape | Capacité à éprouver | Critère de passage |
| --- | --- | --- |
| C05f.1 | Registre d’occurrences, ressources partagées et ordre explicite des demandes | Deux activités concurrentes ne réservent ni ne dépensent les mêmes unités ; aucun gagnant choisi par hasard d’ordonnancement |
| C05f.2 | Prochaines échéances et changements d’environnement | Ne visiter que les activités touchées ; ne pas passer une panne ou une libération pertinente ; limites de travail explicites |
| C05f.3 | Pause/annulation d’une activité dans l’ensemble | Préserver les engagements et résultats des autres ; ticket périmé refusé ; pas d’état partiellement adopté |
| C05f.4 | Raccord optionnel réseau ou déplacement | C05b reste fournisseur sans second stock ; C04c conserve la position unique ; les jalons attendent des faits réellement admis |

Cette prochaine tranche ne doit pas devenir un moteur d’agents ni un planificateur optimal. Une liste de tâches commandées par un joueur ou un script suffit à la preuve. Les outils exclusifs, le taux de travail variable et une sauvegarde durable composée peuvent être découpés ensuite selon leur intérêt réel. Leur absence ne bloque pas l’usage d’une activité isolée.

## Validation de cette livraison

Les preuves historiques restent inchangées. Le [reçu C05e](../receipts/c05e-2026-12-28.json) épingle la base, le premier SHA réellement testé et ses jobs. La [PR nº 26](https://github.com/ThomasValbret/noyau-universel/pull/26) porte les contrôles du dernier SHA avant fusion. Les tests exercent temps, conservation facultative, ressources et bilans par des oracles scalaires ; les étapes intermédiaires ne sont pas une preuve de performance Chromebook. Le test graphique reste une non-régression de l’atelier existant.

À qualifier séparément : coût CPU/mémoire sous charge sur matériel cible, second langage, durabilité des tickets et de leurs propriétaires, concurrence d’exécution réelle et effets extérieurs. Aucune fusion n’est autorisée par le seul nombre de tests écrits ; leurs exécutions et leurs limites doivent être vérifiées.
