# X2 / P — Position publiée et présentation du déplacement

**[Déc* — LOGICAL_DELEGATION, contrat local v1 proposé]** Base commune [`59c2da6`](https://github.com/ThomasValbret/noyau-universel/commit/59c2da634af242c1da49e9ddc2114cc45d4bbb61). Le jalon est un personnage qui rejoint un point d’accès, réalise sur place une activité sur demande, puis rend son résultat visible. Le déplacement commandé et l’affichage peuvent commencer en parallèle.

## Un propriétaire pour la position

Le premier profil utilise un mobile, des obstacles stationnaires et un parcours fourni. X compose [C04c.3](C04C3_EXECUTION_ET_INTERRUPTION.md) et [C04c.4](C04C4_ADMISSION_SPATIALE.md). Le contrôleur interne de `SpatialRouteExecution` fait autorité pour la pose effectivement publiée. X lit `state.position` et les dates de `state.execution`. La forme d’occupation de `state.world` est une projection dérivée qui accompagne la pose acceptée dans la même publication locale. L’hôte sérialise les commandes. Une préparation et un échantillon de plan n’engagent aucun mouvement.

| Donnée | Sens et validité |
| --- | --- |
| Personnage et accès | Identités stables distinctes. La configuration hôte associe l’accès à un point d’approche et à une règle d’autorisation explicite. X associe le mobile à son occupant C04c.4. |
| Position publiée | `Point` du mobile dans un repère de scène et une unité de longueur déclarés. Le premier profil choisit le plan XY et le mètre. L’hôte aligne le repère du point et celui de l’index d’occupation. La vue dérive sa pose en pixels à partir de ce repère. |
| Date et révision | Instant F01 effectivement engagé, avec horloge, époque et quantum définis par le profil. Le `now` publié peut dépasser `arrived_at`, date réelle de fin du parcours. La révision spatiale C04c.4 couvre le mouvement et les changements de monde. Elle est locale au propriétaire. |
| Projection vers P/F16 | Brouillon [#100](https://github.com/ThomasValbret/noyau-universel/pull/100), `x2.projection` v1. P lit `at`, `position`, `portion` validée et facultative, `mode`, `action` et `result` confirmé. La configuration de scène associe l’identité du mobile, le repère et l’accès à cette lecture locale. L’activité et sa date d’effet proviennent de X1/F06. |

[F16](families/F16-presentation.md) possède caméra, sélection, rendu et interpolation cosmétique. Une pose dessinée, même au point d’accès, n’ouvre aucun droit. La consultation, l’interpolation et le rafraîchissement ne changent aucune date ni révision métier. P peut afficher le mode de déplacement bloqué. Les diagnostics détaillés restent chez l’hôte. Pour la future interaction par clic, X et P conviennent séparément du port hôte qui fournit la cible et la révision attendue. La vue v1 du brouillon ne fournit ni cette révision ni `arrived_at`. P affiche le mode et la date de vue disponibles. Un conflit de révision demande un rafraîchissement puis une nouvelle demande explicite.

Sur la tête X `229fc4aa50e2c9619f10e7d55dd1dd6c67e8315f`, `python3.12 -S -m examples.x2_route_intake` fournit des vues réelles pour amorcer la fixture P. Dans cette trace, `arrived` à 4 précède le démarrage distinct, et le résultat apparaît après confirmation d’un jalon. Le test de refus de #100 montre `blocked` à la dernière position acceptée. Réutiliser ces états pour l’affichage autonome, puis vérifier le raccord à la tête effectivement livrée.

## Déplacement, présence et activité

1. **Déplacement commandé.** X fournit un parcours court, puis adopte et avance explicitement C04c.4 à des dates F01 choisies par le banc. P affiche point d’accès, pose engagée et états de départ, d’arrivée ou de refus. Tester une arrivée et un obstacle. Une avance bloquée ou de budget épuisé conserve pose, occupation, progression et date. Le diagnostic reste visible et la prochaine commande part de cet état. La projection ne redemande pas le calcul du parcours.
2. **Présence puis résultat.** Sur une demande d’activité séparée, X vérifie que le mobile en mode arrivé occupe le point d’approche publié. X vérifie aussi l’autorisation hôte courante et la révision avant le démarrage, à la même frontière locale. Arrivée, droit et disponibilité du poste restent trois conditions distinctes. [F06 et C05i](C05I_MOYENS_EXCLUSIFS.md) admettent le démarrage, tiennent le poste et publient l’issue. Un refus spatial, un droit absent ou un poste indisponible ne démarre aucun travail et ne produit aucun effet. Le résultat visible est issu de l’occurrence terminée. Il peut être un état de poste confirmé.
3. **Autonomie après la recette à commande.** D compose les [signaux V](F07_1_RESERVE_FONCTIONNELLE.md) avec [l’intention F09](F09_1_DECISION_ET_INTENTION.md) et le [suivi des résultats](F09_2_SUIVI_INTENTION.md). D soumet les mêmes commandes que l’utilisateur ou le script. Les résultats tardifs concernent leur occurrence d’origine. V garde ses signaux et effets confirmés. X réutilise les frontières de présence et d’activité de la recette commandée.

La recette démarre en un processus local et se rejoue sans sauvegarde. Un arrêt volontaire publie la position effectivement atteinte selon C04c.3 et C04c.4. Repartir de l’état publié après refus ou interruption. Toute conservation persistante éventuelle relèvera du contrat déjà disponible et d’un besoin déclaré.

## Passage du lot 07

[Lot 07 de la réserve](https://github.com/ThomasValbret/noyau-universel/blob/221a6071108b2efb9f3c98cbb3e02f99791878bc/inventaire/LOT_07.md) à `221a6071108b2efb9f3c98cbb3e02f99791878bc`. Son dernier jalon ou sa dernière cellule atteinte fait autorité pour ce profil discret. La coordonnée intermédiaire est échantillonnée pour la représentation. Une annulation entre deux jalons peut abandonner ce préfixe visuel et conserver la dernière cellule. Le profil de déplacement C04c.4 publie une autre sémantique de pose. Une adaptation du lot doit déclarer le profil source avant de fournir une vue ou une proposition de parcours.

La [carte du front expérimental](https://github.com/ThomasValbret/noyau-universel/blob/073fca2c412813e44a0b75c844237a8a6677a09a/inventaire/PASSAGE_LOT_07.md) transmet le guide, les cas et les pièces de navigation, d’accès et de présence. M instruit une seule admission utile au consommateur. Le parcours fourni pour le premier jalon et le travail autonome de P démarrent avec les briques déjà fusionnées.

**Exemple conceptuel.** Un personnage contourne une cloison sur un parcours fourni et rejoint le repère d’accès d’un banc. La vue affiche son arrivée. Une demande séparée démarre une opération au banc si la présence, le droit et le moyen sont confirmés. Le banc affiche ensuite l’état terminé publié par F06.
