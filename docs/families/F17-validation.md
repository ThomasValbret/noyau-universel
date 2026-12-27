# F17 — Validation, conformité et observabilité

**Statut : contrôles Python disponibles, outillage complémentaire en développement.** F17 accompagne le développement des composants. Ce n'est pas une dépendance d'exécution obligatoire de chaque jeu. Les mesures disponibles portent sur le socle abstrait indiqué ci-dessous, sans qualifier les futurs moteurs de domaine.

**Tranches disponibles :** tests standard `unittest` des fondations C01a–e, des adresses C02a, des bilans C02b et des relations C03a. C10a ajoute les tests de géométrie, de cache et de sélection. C02c ajoute un oracle exhaustif d’occupation, des vecteurs de conformité et des refus sans effet dans la composition graphique. Une recette native distincte couvre les manipulations et refus ; voir le [plan](../PLAN_AVANCEMENT.md) et la [convention graphique](../C10A_BRIQUES_GRAPHIQUES.md). Le harnais multilangage, les scènes composées et les campagnes Chromebook restent futurs. Les tests ne sont pas une dépendance d’exécution du paquet `noyau`.

[C02d](../C02D_INTERACTIONS_ET_MOUVEMENT.md) ajoute les trajets continus par oracle indépendant, les profils d'interaction, les formules spécialisées et la publication préparée de plusieurs objets. Les [vecteurs](../../tests/fixtures/c02d-vectors.json), le [banc](../../benchmarks/c02d_interactions.py) et le [reçu](../../receipts/c02d-2026-12-26.json) distinguent conformité, calcul ciblé, coût observé et limites de l'hôte.

**C01b complète cette tranche** par des cas de commandes chez un propriétaire : répétition exacte, refus, isolation, reprise, modèles incompatibles et rétention bornée. Voir [le contrat exercé](../C01B_COMMANDES.md). Ces preuves restent attachées au protocole ; elles ne valident aucun modèle physique ou social.

**C01c exerce une composition minimale** : reprise entre effet et acquittement, refus conservé, contrôles croisés des instantanés, absence de saut temporel, relectures sans exécution et limites du document commun. Voir [le contrat exercé](../C01C_LIVRAISON_ET_REPRISE.md). Ces essais étendent F17.2 ; ils ne constituent ni une campagne de durabilité disque ni un benchmark Chromebook.

**C01d–e étendent les preuves :** critique indépendante, oracle de parcours, référence C01d figée, comparaison des résultats/diagnostics/sauvegardes et mesures CPU/mémoire séparées. La livraison historique C01e comptait 194 tests. Le banc historique 0/8/32/128 concerne l’hôte x86-64 ; aucune qualification Chromebook. Voir [C01e](../C01E_EXECUTION_ET_BUDGETS.md).

Les tranches [C04a](../C04A_MECANIQUE_ELEMENTAIRE.md), [C04b](../C04B_APPUI_ET_DEPLACEMENT.md) et [C05a](../C05A_STOCKS_ET_TRANSFERTS.md) ajoutent calcul mécanique, appui et bilans de stocks. [C03b](../C03B_AVIS_DIFFERES.md) vérifie ensuite les dates distinctes, l’absence de révélation anticipée, les refus/erreurs d’effet, les contrôles croisés de reprise et les budgets composés. Les [12 vecteurs C03b](../../tests/fixtures/c03b-vectors.json) sont comparés à un oracle indépendant. Le [reçu C03b](../../receipts/c03b-2026-12-26.json) donne le compte exécuté de la suite à cette livraison ; les reçus précédents restent des preuves de leurs versions.

[C04c.1](../C04C1_DEPLACEMENTS_DATES.md) ajoute les règles de segment daté, les échantillons exacts et leurs limites : durée, vitesse plafonnée, horloges, repères, absence de dérive accumulée et refus des valeurs non représentables. Le [reçu C04c.1](../../receipts/c04c1-2026-12-26.json) conserve les preuves de cette tranche.

## Réseaux C05b

La référence est confrontée à une énumération indépendante de flux entiers et de vecteurs de service sur 500 petits graphes, plus 300 graphes du témoin PR #20 et 200 compositions réseau/stocks. Les scénarios contrôlent la conservation, la priorité, les sens et fermetures, l’attribution de chaque transfert à un chemin positif et l’épuisement exact du budget partagé. Les nombres de cas sont distincts du nombre de méthodes unittest. Les résultats, le périmètre et les limites sont consignés dans le [reçu C05b](../../receipts/c05b-2026-12-27.json). La comparaison au Vaisseau annoncée dans la PR source n’est pas reproduite ni certifiée par cette livraison.

## Réservations C05c

Un oracle à dictionnaires simples recalcule les allocations, les disponibilités et les bilans après 8 192 opérations (256 séquences de 32). Les tests de contrat couvrent les conflits, cycles intermédiaires, tickets d'anciennes occurrences, annulations sans remboursement et budgets actifs. Le raccord réseau est testé sans second propriétaire des quantités, et les trois exemples du guide sont exécutés. Le [reçu C05c](../../receipts/c05c-2026-12-27.json) distingue méthodes unittest, sous-cas, paquet isolé et coûts observés ; aucun test sur ARM64 n'est revendiqué.

## 1. Responsabilité et sous-familles

- **Conformité de contrat** : unités, domaines, erreurs, capacités et propriété des états.
- **Vérification d'invariants** : conservation, causalité, unicité et intégrité des références.
- **Scénarios et vecteurs** : entrées connues, transitions attendues et cas limites.
- **Relecture et comparaison** : reprise, différences entre fournisseurs et profils numériques.
- **Injection de fautes** : interruptions, événements répétés, erreurs de dépendance et données invalides.
- **Mesures de coût** : durées, mémoire, taille des files, activité et charge de présentation.
- **Traçabilité** : versions, environnement, protocole, résultats et limites.
- **Inspection** : diagnostics locaux, explication d'une décision et suivi des couplages.

Une assertion légère peut être intégrée à un module pour protéger un invariant. Le harnais, les visualisations et les campagnes restent dans l'outillage. Installer un composant ne doit pas obliger à installer tous ses outils d'analyse.

## 2. Primitive et données

La primitive est **un cas de conformité : entrées et préconditions identifiées, comportement attendu et règle de comparaison**. Le résultat est un constat lié à une version et un environnement, pas une appréciation générale de qualité.

| Élément | Nécessaire | Optionnel |
| --- | --- | --- |
| Cas | Identifiant, objectif, entrées et versions | Catégorie, graine, jeu de données généré |
| Oracle | Invariant, valeur attendue ou règle indépendante | Solution analytique, référence extérieure |
| Comparaison | Profil E/N/S et critères avant exécution | Analyse de sensibilité |
| Exécution | Fournisseur, configuration et résultat | Trace complète ou diagnostic réduit |
| Mesure | Grandeur, unité, protocole et échantillons | Visualisation et budget cible |
| Reçu | Artefacts, environnement et limites connues | Historique de comparaison entre versions |

La référence n'est pas automatiquement la première implémentation. Comparer deux programmes qui reproduisent la même erreur ne suffit pas. Les invariants indépendants, petits cas calculables et tests de transformation complètent les comparaisons entre versions.

## 3. Autorité et neutralité

F17 possède les cas, mesures et diagnostics. Il observe des compositions isolées ou des vues explicitement autorisées. Une sonde ne consomme pas le flux aléatoire du monde, ne vide pas une file métier et ne transforme pas une lecture en commande.

Les outils de faute peuvent modifier une instance d'essai, jamais une partie originale par défaut. Un résultat comprend les commandes injectées et le point de départ. Le rapport distingue échec, refus attendu, test non exécuté et résultat inconclusif. Une condition non testée ne devient pas vraie parce que la suite existante est verte.

## 4. Contrat, temps et profils

Les opérations conceptuelles sont `exécuter_cas`, `vérifier_invariants`, `comparer_traces`, `rejouer`, `injecter_faute`, `mesurer` et `produire_reçu`. Les sources observées sont des snapshots, événements, commandes et métriques, avec leurs versions.

Les trois profils du [guide de portabilité](../PORTABILITE_ET_DEPENDANCES.md) définissent la comparaison : **E**, exact discret ; **N**, numérique à tolérances ; **S**, statistique. Les tolérances et critères statistiques sont choisis avant d'observer les résultats, avec une justification. Le profil N examine les événements aux seuils, pas seulement une erreur finale de position. Le profil S n'autorise pas une consommation doublée ou une identité perdue.

Les mesures de temps réel sont distinctes des dates simulées. Une campagne compare notamment avance directe et avance interrompue, reprise avant une échéance, plusieurs cadences de présentation et ordre de soumission défini. Elle ne réclame une invariance au découpage des pas que lorsque le contrat du modèle la garantit ; sinon, elle mesure l'erreur attendue.

## 5. Couplages et autonomie

| Famille | Recette prioritaire | Condition |
| --- | --- | --- |
| F00 / F01 | Versions, unités, ordre, annulations et horizons | Contrats et erreurs documentés |
| F03–F06 | Bilans, réservations, interruption et transformation | Sources, puits et pertes explicites |
| F07 / F11 / F14 | Effectifs et changements d'échelle | Population comptée une fois ; identités protégées |
| F08–F10 | Portée des observations et causalité des relations | Aucun effet fondé sur une information non reçue dans le profil |
| F12 / F15 | Écritures, engagements, reprise et déduplication | Une seule application des effets acceptés |
| F16 | Neutralité du rendu et refus d'une vue périmée | Simulation comparable sans interface |

F17 peut tester un opérateur pur sans installer aucune autre famille. Un composant peut être vérifié par le harnais de l'application hôte au moyen des mêmes vecteurs. Le format des cas doit permettre une deuxième implémentation dans un autre langage.

## 6. Mesures CPU et limites des conclusions

La campagne sépare initialisation, calcul, sauvegarde et rendu. Elle consigne architecture, versions, configuration et taille des états. Les métriques utiles comprennent durée totale, médiane, percentile élevé lorsque l'échantillon le justifie, maximum de mémoire et longueur des files. Les mesures sur une station de travail sont distinctes des mesures sur Chromebook ARM64.

Le jeu d'essai doit comprendre densité et creux, périodes calmes et pics d'activité, réseau local et réseau fortement connecté. Un seul exemple favorable ne définit pas la capacité générale de la bibliothèque. Aucune population maximale ni cadence garantie sur Chromebook n'est annoncée avant mesure.

Les traces sont filtrées et bornées. L'instrumentation détaillée peut coûter cher : son surcoût est mesuré et le mode utilisé est déclaré. Réduire les traces ne doit pas modifier l'ordre des événements ou les résultats. Les récits synthétiques, données fictives et artefacts réels restent identifiés distinctement.

Une validation de cohérence ludique n'établit pas le réalisme scientifique d'un matériau, d'un comportement social ou d'un organisme. Une telle prétention nécessiterait des données et une validation adaptées au domaine, hors du simple succès des tests logiciels.

## 7. Plan de développement

| Lot | Livrable | Dépendances | Critères de passage |
| --- | --- | --- | --- |
| **F17.1** | Format de cas et vérificateurs de contrats | F00 | Succès et refus attendus distingués ; résultat ancré dans une version |
| **F17.2** | Invariants, relecture et tests de faute | F17.1 ; premiers composants F01/F03 ou équivalents | Aucun effet répété à la reprise ; défauts volontairement injectés effectivement détectés |
| **F17.3** | Conformité multilangage E/N/S | F17.2 ; second fournisseur choisi | Vecteurs communs ; différences explicables ; seuils testés |
| **F17.4** | Campagnes CPU et reçus reproductibles | F17.2 ; scénarios composés | Environnements séparés, protocole complet, artefacts vérifiables et aucune extrapolation sans données |

L'acceptation d'une famille comprend un cas autonome, un couplage utile et un cas de dépendance absente. La matrice s'élargit pour résoudre des risques concrets, sans multiplier des tests qui ne font que recopier l'implémentation.

## Parcours et conservation facultative — C04c.2

[C04c.2](../C04C2_PARCOURS_ET_ATTENTES.md) ajoute les parcours fournis et les attentes : les tests vérifient les coins, les frontières temporelles, les règles communes et particulières, les parcours vides, les budgets et l’absence de progression causée par une lecture. Les [vecteurs](../../tests/fixtures/c04c2-vectors.json) sont confrontés à un oracle cumulatif distinct de la recherche binaire utilisée par le moteur.

La conservation est un choix de l’application. La préparation et les lectures fonctionnent sans export global ; un échec d’export n’altère pas le parcours en mémoire. La définition exportée permet de reconstruire les segments et l’index sans garder de positions consultées ni d’historique. Ce choix n’efface aucune conséquence autoritaire : le parcours pur n’en publie pas. L’exécution interruptible est désormais disponible en C04c.3 ; le contrôle spatial reste C04c.4.

Le [banc](../../benchmarks/c04c2_routes.py) distingue construction, consultations, export explicite, encodage et reconstruction. Les validations des segments C04c.1 restent présentes à la construction. Une consultation active évalue une seule étape après une recherche temporelle ; le nombre d’étapes et la taille des valeurs ont néanmoins un coût en préparation et en mémoire. Les [mesures](../../receipts/c04c2-costs-2026-12-26.json), le [paquet isolé](../../receipts/c04c2-package-2026-12-26.json) et le [reçu C04c.2](../../receipts/c04c2-2026-12-26.json) conservent les preuves de cette tranche. Les reçus précédents restent historiques ; aucune cadence Chromebook ou qualification ARM64 n’est déduite des mesures x86-64.

## Exécution et interruptions — C04c.3

[C04c.3](../C04C3_EXECUTION_ET_INTERRUPTION.md) vérifie séparément le temps courant, le temps consommé dans le parcours et la date réelle d’arrivée. Les [tests du contrôleur](../../tests/test_route_execution.py) couvrent les commandes datées, les pauses dans un déplacement ou une attente, la reprise du même parcours, la libération de la route à l’arrêt ou à l’arrivée, les changements de consigne et les limites numériques. Une proposition refusée ne publie ni la progression préparée ni sa nouvelle date. La répétition locale immédiate d’un plan, son obsolescence et son appartenance à une instance sont testées sans prétention de déduplication réseau.

Les [vecteurs](../../tests/fixtures/c04c3-vectors.json) sont évalués par un [oracle indépendant](../../tests/test_route_execution_vectors.py) qui cumule le temps actif et parcourt les étapes sans utiliser l’échantillonnage du moteur. Il compare les faits courants après chaque commande et après reconstruction facultative. Les comparaisons entre avances denses et espacées portent sur les instants représentables ; une position intermédiaire hors du domaine rationnel reste un refus explicite.

Les [tests de reprise](../../tests/test_route_execution_state.py) contrôlent les champs croisés, le schéma versionné, les horloges complètes, le budget de l’hôte et les anciennes propositions étrangères à l’instance restaurée. L’état courant cohérent est validé sans inventer la preuve d’un historique absent. Le [banc](../../benchmarks/c04c3_execution.py) et ses [mesures](../../receipts/c04c3-costs-2026-12-26.json) distinguent lecture passive, progression, interruption et export, après préparation du parcours hors chronométrage ; le coût de construction dispose du relevé C04c.2. Le [paquet isolé](../../receipts/c04c3-package-2026-12-26.json), les [exemples exécutés](../../receipts/c04c3-docs-2026-12-26.json) et le [reçu courant](../../receipts/c04c3-2026-12-26.json) complètent ces preuves ; aucune performance ARM64 ni admission d’obstacles n’est revendiquée.

## Admission spatiale — C04c.4

Les [tests](../../tests/test_route_admission.py) vérifient les portions traversées et non la corde d’un parcours, les refus intégraux, le budget partagé, l’absence de dérive des projections et la réutilisation des couvertures. Le [contrôle indépendant](../../tests/test_route_admission_oracle.py) compare l’admission à des recouvrements échantillonnés aux temps critiques et entre ceux-ci, avec avances denses et espacées en 2D/3D ; coordonnées dyadiques pour séparer géométrie et élargissement conservatif flottant. Il vérifie également la disparition de l’acteur et une rencontre tardive fractionnaire. Le [reçu](../../receipts/c04c4-2026-12-26.json) conserve le premier résultat CI ; les contrôles finaux sont attachés à la PR. Aucun temps CPU sur Chromebook ni raccord Tk de l’admission n’est revendiqué.

## Transformations et effets C05d

L’oracle indépendant compare 512 conversions fermées, 128 cas de frontières, 128 admissions de bilans et 128 séquences de 16 opérations de réservation/libération/conversion. Il recalcule les totaux et engagements depuis des dictionnaires, sans utiliser les préparateurs ni caches de production pour l’attendu. Les cas de contrat couvrent les entrées brutes, alias de ports, bilans nommés, grandes valeurs exactes, tickets, erreurs d’effet, alias mutables et publication sur le seul instantané courant.

Les [vecteurs lisibles par un autre langage](../../tests/fixtures/c05d-vectors.json) sont des cas de conformité, pas un format de sauvegarde. Le [reçu C05d](../../receipts/c05d-2026-12-27.json) distingue méthodes, sous-cas, exemples, paquet installé isolément et mesures CPU/mémoire. Un callback fourni par un client n’est ni sandboxé ni borné en temps par la validation de ses documents.
