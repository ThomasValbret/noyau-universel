# Réemploi des projets existants et trajectoire de migration

**Date : 26 décembre 2026.** Les constats ci-dessous sont attachés à des instantanés identifiés. Ce lot documentaire ne modifie pas Le Vaisseau, Le Germe ou leur moteur. Les tests historiques cités n’ont pas été réexécutés ici.

## 1. Principe

Le Noyau Universel Indépendant remplace progressivement les services concernés des jeux, en restant indépendant de leurs catalogues et structures internes. Le réemploi peut concerner un algorithme, un cas d’essai, une formule, un format ou un élément de présentation. Il ne consiste pas à renommer le moteur du Vaisseau puis à lui ajouter des options médiévales.

Chaque candidat est examiné selon : responsabilité isolable ; dépendances d’univers ; données nécessaires ; unités/temps ; qualité des tests ; domaine de validité ; coût ; droits et licence. Le noyau ne gagne pas de dépendance vers le jeu d’origine. Un adaptateur du jeu peut dépendre du noyau.

## 2. Inventaire initial vérifié

| Source et instantané | Apport candidat | Frontière à reconstruire |
| --- | --- | --- |
| [Vaisseau — spatial3d.py](https://github.com/ThomasValbret/Le-vaisseau/blob/8482578b7baf291b1247cd67233edb53a3134557/chantier/spatial3d.py) | Vecteurs, poses, champs, rotation, appuis, interfaces et passages | Cellules de 2 m, modèles/budgets/catalogues spécifiques ; distinguer géométrie, matière, vol et règles de jeu |
| [Vaisseau — simulation3d.py](https://github.com/ThomasValbret/Le-vaisseau/blob/8482578b7baf291b1247cd67233edb53a3134557/chantier/simulation3d.py) | Coordination machines, atmosphères, travail, équipage et reprise | Services globaux et modèles simplifiés à transformer en ports et profils ; pas de reprise de toute la boucle |
| [Vaisseau — relations.py](https://github.com/ThomasValbret/Le-vaisseau/blob/8482578b7baf291b1247cd67233edb53a3134557/chantier/relations.py) | Réactions aux actes, évolution de liens, liens entre décision et témoins | Lien scalaire et accès direct à l’équipage/personnes/histoire ; nouvelles relations dirigées et contextuelles sans ces imports |
| [Vaisseau — societe/reseau.py](https://github.com/ThomasValbret/Le-vaisseau/blob/8482578b7baf291b1247cd67233edb53a3134557/societe/reseau.py) | Échanges entre organisations, voyages, nouvelles, savoirs, influences | Initialisation explicitement 2155, lieux/factions/technologies ; répartir F05/F08/F10/F11/F12 et règles de composition |
| [Vaisseau — populations.py](https://github.com/ThomasValbret/Le-vaisseau/blob/8482578b7baf291b1247cd67233edb53a3134557/societe/populations.py) | Indicateurs, évolutions lentes, événements de population | Coefficients et indicateurs synthétiques d’un jeu ; ne pas présenter leurs liens comme lois sociales générales |
| [Vaisseau — recherche et société](https://github.com/ThomasValbret/Le-vaisseau/blob/8482578b7baf291b1247cd67233edb53a3134557/docs/recherche_et_societe.md) | Aller-retour entre conditions sociales et découvertes | Connaissance F08, recette F06, décision F09, financement F12 et institutions F11 séparés |
| [Vaisseau — desktop_3d.py](https://github.com/ThomasValbret/Le-vaisseau/blob/8482578b7baf291b1247cd67233edb53a3134557/vaisseau/desktop_3d.py) | Projection orthographique logicielle, couches, texture et animation | Présentation Qt et vocabulaire du jeu ; n’importe quel noyau compatible peut alimenter les vues |
| [Germe — game.py](https://github.com/ThomasValbret/LeGerme/blob/7a3f1bd412a78ef41dc025dc24463bf0b5d4be24/germe/game.py) et [provenance](https://github.com/ThomasValbret/LeGerme/blob/7a3f1bd412a78ef41dc025dc24463bf0b5d4be24/germe/vendor/PROVENANCE.json) | Assemblages de mission, stocks, ordres, sauvegarde et traces de jeu | Caissons abstraits de 6 m, temps par cycles et extraits spatiaux embarqués avec le jeu |
| [Germe — play.html](https://github.com/ThomasValbret/LeGerme/blob/7a3f1bd412a78ef41dc025dc24463bf0b5d4be24/germe/play.html) | Vue SVG légère, sélection et commandes | Client séparé ; ce n’est ni l’ancien rendu 2D ni le client Qt actuel du Vaisseau |

Les lectures nouvelles de cette intervention portent notamment sur les relations, le réseau social, les premières parties de populations et la documentation recherche/société. L’inventaire complète l’examen spatial antérieur ; il ne revendique pas un audit intégral actuel de chaque sous-module social.

### Relevé complémentaire du 26 décembre

Ce relevé porte sur les imports et la lecture ciblée du [Vaisseau au commit 499c5f4](https://github.com/ThomasValbret/Le-vaisseau/tree/499c5f4ce931f7363c389863659674418258f25b) et de nimGen_pyGen au commit 9307df9. Il ne transfère aucun code : la licence du noyau n’est pas choisie.

Deux modules du Vaisseau retiennent presque tout le reste. `chantier/histoire.py` est importé par 60 modules et mêle des outils généraux (tirage reproductible, dates) au récit de 2155. `chantier/contenu.py`, le catalogue, est importé par 55 modules. Le premier levier proposé : séparer les outils du premier et passer les fiches du second en paramètre.

| État | Source | Ce qui est général | Ce qui reste au jeu |
| --- | --- | --- | --- |
| Presque prêt | [reseaux.py](https://github.com/ThomasValbret/Le-vaisseau/blob/499c5f4ce931f7363c389863659674418258f25b/chantier/reseaux.py) | Ports, liaisons, vannes, connexité | Seuil d’usure, matériaux ; débit à remplacer, voir ci-dessous |
| Presque prêt | [transferts.py](https://github.com/ThomasValbret/Le-vaisseau/blob/499c5f4ce931f7363c389863659674418258f25b/chantier/transferts.py), [spatial3d.py](https://github.com/ThomasValbret/Le-vaisseau/blob/499c5f4ce931f7363c389863659674418258f25b/chantier/spatial3d.py) | Orbites, poussées, repères | Masse du Soleil, année de 360 jours, cellules de 2 m |
| Presque prêt | [kernels.py](https://github.com/ThomasValbret/nimGen_pyGen/blob/9307df9/worldfit/kernels.py) | Retour progressif vers une cible, seuil à deux bornes, choix pondéré | Recettes et données empiriques |
| À séparer | [technologies/catalogue.py](https://github.com/ThomasValbret/Le-vaisseau/blob/499c5f4ce931f7363c389863659674418258f25b/technologies/catalogue.py), [conditions.py](https://github.com/ThomasValbret/Le-vaisseau/blob/499c5f4ce931f7363c389863659674418258f25b/technologies/conditions.py) | Graphe de prérequis, conditions, effets sur des grandeurs | Les technologies, les lois, les lieux |
| À séparer | [sante.py](https://github.com/ThomasValbret/Le-vaisseau/blob/499c5f4ce931f7363c389863659674418258f25b/chantier/sante.py) | Lésions, fonctions, évolution ; n’importe que le tirage | Le corps humain décrit, ses seuils |
| À séparer | [equite.py](https://github.com/ThomasValbret/Le-vaisseau/blob/499c5f4ce931f7363c389863659674418258f25b/chantier/equite.py), [relations.py](https://github.com/ThomasValbret/Le-vaisseau/blob/499c5f4ce931f7363c389863659674418258f25b/chantier/relations.py), [besoins.py](https://github.com/ThomasValbret/Le-vaisseau/blob/499c5f4ce931f7363c389863659674418258f25b/chantier/besoins.py) | Part comparée à celle des autres, réaction des témoins à un acte, besoin qui monte | Grades, couchettes, actes du capitaine, textes |
| Propre au jeu | `carriere.py`, `histoire.py` (récit), `societe/`, écrans | Rien à extraire maintenant | Univers, missions, factions, équilibrage |

**Constat sur les débits du Vaisseau.** `Reseau.transferer` n’applique la limite d’une conduite que si elle relie directement les deux ports. Deux conduites en série limitées à 1 kg laissent passer 50 kg, et deux conduites parallèles n’en laissent passer qu’une. La boucle de jeu n’appelle pas cette fonction : elle demande seulement si deux ports sont reliés. `Simulation3D._alimente` compte alors tout autre port électrique comme une source ; une pompe reliée à une lampe, sans générateur, passe pour alimentée. [F05.1](F05_1_RESEAUX_A_CAPACITE.md) propose une répartition qui traite ces cas. Sur 9 052 paires de ports tirées au hasard, sa connexité est identique à celle du Vaisseau.

## 3. Gravité à préserver et limites à conserver

L’instantané du Vaisseau comprend un champ central newtonien, une translation relativiste spécialisée, des rotations/quaternions et une pesanteur effective tenant compte du référentiel. La fonction de champ apparent comporte des termes de rotation et une vitesse relative ; cette entrée doit réellement être alimentée pour représenter l’effet de Coriolis lors d’un mouvement local. La présence d’une formule ne prouve pas une intégration de tous les corps libres.

Les [tests spatiaux](https://github.com/ThomasValbret/Le-vaisseau/blob/8482578b7baf291b1247cd67233edb53a3134557/tests/test_spatial3d.py) et [de simulation](https://github.com/ThomasValbret/Le-vaisseau/blob/8482578b7baf291b1247cd67233edb53a3134557/tests/test_simulation3d.py), avec le [résultat CI historique 51745053035](https://github.com/ThomasValbret/Le-vaisseau/actions/runs/51745053035), fournissent des cas utiles. Ils ne constituent pas une validation universelle de contacts, de structures, de médecine ou de relativité générale. La référence 2D était ignorée par cette exécution de CI.

Un habitat posé conserve la gravitation et l’appui du sol ; un repère en chute libre retire l’accélération commune et conserve les termes différentiels pertinents. F04 fournit le contrat permettant les deux. Les lois orbitales/relativistes restent des extensions, sans coût ou dépendance obligatoires pour une pièce médiévale.

## 4. Cellules et assemblages

Une subdivision conceptuelle de 2 m vers 0,5 m représente 64 cellules adressables ; de 6 m vers 0,5 m, 1 728. Ce calcul ne prescrit ni autant d’objets en mémoire ni la copie des stocks, gaz ou masses dans chaque enfant. Les parois sont des interfaces uniques ; les objets gardent leurs identifiants et emprises.

Une sauvegarde du Germe ne décrit pas nécessairement ses conduites ou l’aménagement fin. La migration distingue trois cas : détail déjà connu à traduire ; détail conventionnel à créer et identifier ; détail inconnu à conserver abstrait. Elle ne prétend pas retrouver une histoire qui n’a jamais été enregistrée.

Les modes de préparation et de présence des colons consultent une même structure persistante. L’interface choisit le niveau d’action disponible ; la caméra ne reconstruit pas le bâtiment.

## 5. Marches à suivre pour chaque client

1. Choisir une capacité limitée et inventorier ses états et effets.
2. Envelopper le fournisseur existant dans un port sans modifier son comportement.
3. Définir les cas indépendants et les domaines de comparaison historique.
4. Fournir l’export, l’import et le rapport de conversion/perte.
5. Exécuter le nouveau composant en comparaison sur copies, sans effets métier réels.
6. Basculer à une frontière cohérente, sauvegarder et transférer l’autorité d’écriture.
7. Recetter la fonction ; conserver les anciennes sauvegardes et une stratégie de retour compatible.

Le [guide d’intégration progressive](INTEGRATION_PROGRESSIVE.md) détaille les transactions, événements en attente, réservations et sorties déjà livrées. Une migration de relation peut arriver indépendamment d’une migration de physique ; un portage graphique n’est pas un prérequis d’une migration de données.

## 6. Critère de réemploi réussi

Le même service fonctionne dans son jeu d’origine et dans un autre contexte pertinent, sans importer les catalogues ni l’état global du premier jeu. Ses différences numériques ou comportementales sont expliquées. Son domaine de validation et ses limites sont conservés. Une optimisation ou un habillage identique ne suffit pas à démontrer cette généralisation.
