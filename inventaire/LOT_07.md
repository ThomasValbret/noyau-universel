# Lot 07 — Agents incarnés, accès, transport et activités

Base : `7787759c2c5a8730c58a19be151f544185358100`. Lot 06 éprouvé par CI 52985227024 (21/21 tests dédiés et 2082 tests totaux sur Python 3.13, jobs 3.12/3.13 et graphique réussis). KEEP : aucun fichier du noyau ni des profils historiques ne change. Les adaptations de la réserve restent distinctes de l'admission au noyau.

| Unité | Contrat |
|---|---|
| F02 agent_navigation | Domaine de marche explicite, murs, équipements, accès déclarés par face, permissions, fermeture et évitement des cellules occupées ou réservées. BFS local ; Point, SpeedRule, RoutePlan et échantillons de locomotion du noyau pour les segments datés. |
| F09 embodied_actions | Identités et dernières cellules atteintes, objets portables et transport, activités situées, fatigue déclarée, choix ordonné, exclusivité, effets datés, reprise. ResourceState porte les faits ; ActivityDefinition et ExclusiveActivityGroup restent les propriétaires du temps et des moyens. |
| F13 embodied_program_2155 | Six agents (quatre colons, deux robots), sur le bâtiment effectivement construit et réceptionné du lot 06. Accès au laboratoire, échantillon, repos et recherche ; réparation avec présence physique. |

## Temps et espace

Le quantum du profil est de 0,1 s. Une cellule reste de 0,5 m ; à la vitesse maximale déclarée de 1 m/s, un segment cardinal dure 5 ticks (0,5 s), calculé par le noyau. La même horloge porte les durées historiques de construction (200 heures-personne converties en 7 200 000 unités de travail d'un tick) et la fenêtre de service de 3600 s (36000 ticks). Le calcul de service s'effectue à la fenêtre, pas à chaque tick. Les jalons intermédiaires sont datés par le noyau. Aucun tic minimal universel n'est imposé et aucune fréquence graphique n'est confondue avec l'horloge.

La réserve conserve le comportement et l'empreinte par défaut du lot 06 (window_ticks=1). Le profil peut désormais configurer le quantum et conserver l'intervalle de service d'une heure. Le chauffage reste une approximation par fenêtre. Une réparation terminée dans la fenêtre produit son effet pour la suivante, pas pour l'intervalle écoulé.

Dans cette première composition, l'hôte commande et adopte aux frontières d'exploitation. Les passages et effets à l'intérieur de la fenêtre sont exécutés aux dates fines, sans rendre le client interactif à chaque tick. Les positions à une frontière intermédiaire sont échantillonnables en rationnels à partir de la durée active ; le dernier jalon atteint est l'adresse discrète faisant foi. L'annulation au milieu d'un segment abandonne son préfixe visuel non validé, sans rembourser les étapes achevées. C'est une limite du profil par cellules, pas une simulation mécanique continue.

## Actions et accès

- Une tâche propose la totalité de sa route, ses jalons et son ensemble de moyens. Admission et démarrage sont composés en un candidat unique. Les cellules libres traversées, l'agent, le poste et/ou l'objet requis sont des moyens exclusifs du noyau. Un trajet tient toutes ses cellules jusqu'à la fin ou annulation. Aucun passage à travers un autre agent immobile ; aucun croisement de trajets réservés. Ce verrouillage conservateur peut surbloquer des itinéraires pourtant praticables ; ce n'est pas un solveur de foule ni de collision volumique.
- Les permissions sont explicites, par face et par usage. Une fermeture est refusée tant qu'un trajet actif utilise la face ; l'hôte peut annuler le trajet, fermer puis recalculer. Aucun changement de canal gazeux ou géométrie implicite. La fermeture est une règle de passage, pas le mouvement physique d'une porte.
- Un objet unique est soit situé au sol, soit porté par un agent. Le ramassage et le dépôt ont une durée et des conditions de présence. Le transport vérifie la masse emportée et réserve l'identité ; la reprise conserve le porteur. Aucun objet n'est créé par le transport. Le profil ne traite pas de piles, contenants, liaisons de masse à l'inventaire matériel ou de restitution des stocks.
- Un usage exige la position d'approche, une permission éventuelle, un moyen de poste et éventuellement un objet présent ou porté. Le poste est traité comme une seule interaction exclusive même s'il déclare plusieurs couchages. Un usage alimenté est suspendu au début de la fenêtre qui ne lui fournit pas son service entier ; le travail actif est gelé, sans résultat anticipé. La reprise est une décision explicite ; les moyens restent réservés durant la pause.
- Le choix passif teste des demandes fournies dans un ordre explicite, avec portes, occupations, moyens, objet requis et seuil de fatigue. Il réutilise select_assignment, n'acquiert rien et ne promet pas l'acceptation d'un futur démarrage. Fatigue 0–100 modifiée par les usages terminés seulement ; pas de modèle de santé, sommeil circadien, perception, motivation ou décision sociale générale.
- L'intervention située vérifie permission et présence de l'agent au poste d'approche, puis compose admission et démarrage de la réparation du lot 06. Le robot et l'équipement restent gérés par l'exclusivité du noyau. Les API génériques précédentes restent disponibles : l'hôte de ce profil doit passer par l'adaptateur situé pour conserver ses contraintes. Pas de sécurité contre un appelant Python hostile.
- Le checkpoint réutilise le groupe d'activités du noyau ; les règles de construction, réception, maintenance et actions situées sont fournies par les mêmes configurations et empreintes. L'identité de l'objet porté, la route, les durées acquises et les moyens sont conservés. Aucun journal global sans limite : les faits locaux sont soumis aux budgets de document, d'activités et de moyens du noyau.

## Démonstration

```bash
python -S -m inventaire.examples.embodied_2155 --report agents_lot07.json
python -m unittest discover -s tests -p test_inventaire_embodied_actions.py -v
```

Mira transporte un échantillon depuis l'atelier jusqu'au banc, puis libère son accès. Ilya ne peut utiliser le banc occupé, et Ines sans droit ne franchit pas les deux faces du laboratoire. Nao choisit un repos prioritaire en raison de sa fatigue. Ilya entame ensuite une recherche de deux heures. R1 rejoint physiquement le générateur. Pendant la panne, la recherche ne progresse plus ; le robot consomme une pièce et deux heures de travail de réparation. Après réapprovisionnement d'eau, délestage et reprise explicite, la recherche se termine. Le rapport expose les événements de trajet datés, positions, état du sample, choix, interruptions, dates, réserves et expositions. Les six noms, droits, durée de recherche, vitesse, masse de l'échantillon et coefficients de fatigue sont des conventions de démonstration, non des mesures ou des caractéristiques récupérées du catalogue.

18 méthodes de test dédiées, dont cas génériques hors 2155, exactitude de segment, conflits, transport et annulation, fermeture, reprise, choix, panne et scénario complet. Les résultats sont attestés dans la CI séparément du reçu de publication.

## Limites et suite

Aucune animation interactive n'est revendiquée : les positions exactes et jalons peuvent être consommés par une présentation. Pas de navigation continue avec volumes corporels, échelles et vitesses de terrain, circulation de foule, portes mécaniques, transport de quantités de matériaux, tâches autonomes générées, consommation individuelle située ou perception. Les services et l'atmosphère du lot 06 restent une approximation agrégée par fenêtre ; les actions fines ne sont pas un nouveau modèle physique. Les réparations sont encore celles du lot 06 avec contrôle de présence. Aucun test humain, aucune admission au noyau et aucun changement de licence.
