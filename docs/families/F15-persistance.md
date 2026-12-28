# F15 — Persistance, versions et reprise

**Statut : codec et reprises bornées C01/C03b disponibles ; exports facultatifs de parcours C04c.2 et d’exécution C04c.3 ; reprise locale des ressources et activités C05g ; migrations et stockage durable à développer.** F15 permet de conserver et restaurer une composition sans imposer un stockage unique aux familles. Voir [les contrats](../ARCHITECTURE_ET_CONTRATS.md), [l'intégration](../INTEGRATION_PROGRESSIVE.md) et [les formats portables](../PORTABILITE_ET_DEPENDANCES.md).

**Tranches disponibles :** codec JSON exact borné et export/import versionné d’une file d’échéances dans [C01a](../C01A_FONDATIONS.md), puis état et reçus de commandes d’un propriétaire dans [C01b](../C01B_COMMANDES.md). [C01c](../C01C_LIVRAISON_ET_REPRISE.md) ajoute un point de reprise commun, y compris entre traitement et acquittement, avec contrôles des correspondances entre file et résultats. Cela couvre des parties de F15.1–2 ; la composition de plusieurs propriétaires métier, un journal durable, les migrations et la résistance aux interruptions de stockage restent à développer.

**C01e sépare les caches d’exécution du format sauvegardé :** les index et fragments immuables sont reconstruits en isolation depuis les données importées, et publiés seulement après validation exhaustive de l’ensemble. Les schémas restent en version 1, les exports sont des copies fraîches et les budgets incluent toujours le futur acquittement. Voir [le rapport](../C01E_EXECUTION_ET_BUDGETS.md).

[C03b](../C03B_AVIS_DIFFERES.md) ajoute une reprise cohérente des avis en transit, de leurs réceptions et de l’effet facultatif. Les liens entre la file, l’inbox et les reçus sont vérifiés sans rappeler la règle d’effet. Réception et acquittement sont ici une publication commune. Cet instantané sérialisable ne constitue pas un stockage durable ; le format et les limites sont décrits dans le guide.

**La conservation est un choix de l’application.** Un jeu peut simplifier un mécanisme, garder un état seulement en mémoire, reconstruire une donnée ou choisir de l’abandonner à la reprise. La bibliothèque n’impose ni une sauvegarde à chaque brique ni un historique exhaustif. Les faits et engagements retenus doivent rester cohérents avec les effets que le jeu conserve. Cette précision ne retire aucune garantie aux contrats C01/C03b déjà utilisés.

[C04c.2](../C04C2_PARCOURS_ET_ATTENTES.md) applique ce principe : un parcours peut être construit et consulté sans export global automatique. Son format facultatif ne garde que les entrées ; segments, bornes temporelles et échantillons sont reconstruits. Il ne contient ni journal ni progression engagée dans le monde.

[C04c.3](../C04C3_EXECUTION_ET_INTERRUPTION.md) distingue à son tour le contrôleur en mémoire de son adaptateur de reprise. Le jeu peut garder uniquement la position atteinte et sa date, puis recréer un contrôleur sans consigne. Pour reprendre le même parcours, `export_execution` conserve l’état courant nécessaire et `restore_execution` reconstruit les données dérivées. Ni historique de positions ni propriétaire C01 complet ne sont nécessaires à cette exécution.

## 1. Responsabilité et sous-familles

- **Export et import** : enveloppes versionnées, données des composants, références et définitions.
- **Points de reprise** : instantané cohérent, état temporel et ensemble des propriétaires.
- **Journal** : commandes acceptées, événements et changements de règles utiles à la reprise.
- **Migrations** : conversion de schéma, compatibilité de capacités, rapport de perte et refus.
- **Transport de données** : fichiers, flux locaux et adaptateurs de stockage.
- **Livraison des effets** : boîte de sortie, déduplication et accusés de traitement.
- **Conservation** : rétention, compactage, archivage et validation d'intégrité.

F15 possède les artefacts sauvegardés et leurs métadonnées. Les familles métier restent propriétaires du sens de leurs états et de la validité de leurs migrations. Une base de données ne devient pas l'autorité des règles parce qu'elle contient leurs données.

## 2. Primitive et exigences minimales

La primitive est **un enregistrement versionné des données que l’application choisit de conserver**. Une définition pure peut se limiter à son schéma, sa version et ses entrées. Domaine, révision, identité d’action et date logique s’ajoutent lorsque le contrat de l’état ou du propriétaire les exige. Un ensemble d’états conservés peut former un point de reprise cohérent.

Une fonction pure n’a pas d’état courant à sauvegarder ; sa définition peut être échangée si utile. Un composant avec état fournit un export/import minimal ou une reconstruction vérifiée seulement pour ce que le jeu veut retrouver. Les autres données peuvent rester temporaires ou être abandonnées selon une politique déclarée. Il n’est pas obligé d’importer SQLite, de gérer un fichier ou de conserver un historique illimité.

Le tableau suivant décrit les besoins des capacités qui participent à une reprise durable. Il ne définit pas un enregistrement obligatoire identique pour toutes les familles :

| Donnée | Nécessaire selon le profil de reprise | Optionnel |
| --- | --- | --- |
| Enveloppe | Schéma et version ; domaine, révision et date logique si le contrat les utilise | Métadonnées de diagnostic |
| Composition | Fournisseurs, capacités, règles actives et propriétaires | Informations d'environnement d'exécution |
| État | Tous les faits persistants du domaine | Caches explicitement reconstructibles |
| Identités | Références, correspondances et objets retirés encore cités | Étiquettes de présentation |
| Temps | Horloges, époques, dates atteintes, files et annulations | Historique d'avancement |
| Engagements | Travail, réservations et sorties que le profil veut poursuivre ou honorer | Intentions abandonnables, calculs préparatoires et traces non nécessaires à la reprise |
| Aléatoire | Générateur établi, version et état des flux utilisés | Journal des tirages si nécessaire au diagnostic |

Pour reprendre la même suite de tirages, une graine sans la position des flux ne suffit pas. Si une file d’événements doit être restaurée avec le même comportement, elle conserve son ordre de départage et les annulations ; une liste de dates seule ne restaure pas cet ordonnanceur. Un profil qui reconstruit autrement ces données annonce les différences acceptées.

## 3. Cohérence, import et erreurs

Un point de reprise correspond à une frontière validée commune. Il ne mélange pas le stock avant consommation et le produit après fabrication. L'application suspend brièvement la validation des mutations ou utilise une vue cohérente dont les garanties sont définies.

L'import suit une préparation isolée : lecture bornée, vérification des versions, résolution des références, migration et validation des invariants. L'état importé remplace l'état courant seulement après réussite de l'ensemble concerné. Un fichier incomplet, une capacité indispensable inconnue ou une référence impossible produit un diagnostic sans mutation partielle.

Les champs inconnus peuvent être conservés comme extensions opaques si le contrat le permet. Si leur sens affecte les conséquences de la simulation, leur ignorance impose un refus. Une ancienne sauvegarde sans conduites ne reçoit pas un passé technique inventé : le jeu conserve son abstraction ou enregistre un aménagement conventionnel.

### Reprise locale d’un parcours en cours — C04c.3

Le schéma `noyau.route_execution`, version 1, conserve l’horloge complète, la date courante, la révision, le mode et la position. Un parcours en marche ou suspendu ajoute sa définition initiale et le temps déjà consommé ; un parcours arrivé conserve sa date réelle d’arrivée. La progression et la phase sont recalculées. Segments préparés, index, plans en attente d’engagement et budget de l’hôte sont exclus du format.

L’import vérifie la cohérence du mode, des dates et du parcours avec la position courante, puis crée une nouvelle instance. Les anciennes préparations locales lui sont étrangères, même si les valeurs chargées sont identiques. Ce contrôle établit un état courant cohérent ; il ne reconstitue pas l’historique abandonné et ne fournit pas de preuve de livraison d’effets externes.

Ce point de reprise concerne un contrôleur, sans stockage durable ni transaction entre propriétaires. Pour conserver également une scène, une consommation de stock ou une activité, l’hôte doit définir leur frontière de reprise commune. Pour abandonner l’intention, il peut créer un état `idle` à la position et à la date retenues ; ce choix ne restaure aucune quantité consommée ailleurs.

## 4. API conceptuelle et temps

Les opérations proposées sont `exporter_domaine`, `préparer_import`, `valider_import`, `créer_checkpoint`, `lire_journal`, `migrer`, `compacter` et `décrire_compatibilité`. Les migrations sont des transformations contrôlées d'une version identifiée vers une autre. Leur sortie précise les changements et pertes.

Une sauvegarde périodique n'est pas nécessairement une persistance de chaque événement. Le profil de reprise choisit son niveau : dernier point cohérent seulement, ou point accompagné d'un journal permettant de rejouer les validations suivantes. La perte possible entre deux points doit être annoncée.

Les événements à livrer sont engagés avec l'état lorsqu'ils doivent survivre à une interruption. Le destinataire conserve les identifiants déjà traités selon son contrat. Après reprise, une livraison peut être répétée sans appliquer deux fois l'effet. Un effet externe irréversible demande son propre protocole ; relire un journal ne suffit pas à l'annuler.

## 5. Dépendances, autonomie et stockage

| Famille | Échange | Condition |
| --- | --- | --- |
| F00 | Schémas, identités et erreurs | Types et compatibilités connus |
| F01 | Chronologie, événements et conversions | Frontière cohérente et ordre restaurable |
| F02–F14 | États et migrations par domaine | Chaque propriétaire valide son contenu |
| F16 | Export demandé ou reprise affichée | L'interface ne contourne pas la validation |
| F17 | Relecture et injection de fautes | Artefacts isolés, sans toucher aux parties originales |

F15 peut être utilisé pour sauvegarder un moteur relationnel isolé ou quelques stocks. Il peut aussi être remplacé par le stockage de l'application hôte, si celui-ci respecte les contrats de reprise.

Le premier adaptateur peut manipuler des documents portables ; SQLite reste une option pour regrouper état, journal et boîte de sortie. Le guide de portabilité cite ses garanties techniques. Le mode de sauvegarde et la copie d'une base active doivent utiliser une procédure cohérente adaptée, pas une copie arbitraire de fichiers ouverts.

## 6. Coût et limites

Les exports se font par domaines ou blocs bornés. Les caches reconstruisibles, échantillons et intentions sans effet conservé peuvent être exclus. Une réservation que la reprise garde doit rester cohérente avec les quantités disponibles ; si le jeu choisit de l’annuler, il reprend un état où cette annulation est explicite. L’abandon d’un calcul ne doit pas effacer une consommation ou une conséquence déjà conservée. Un journal n’est nécessaire que si le profil en a besoin ; son compactage et sa rétention suivent alors un contrat annoncé. Une simulation longue ne doit pas imposer un historique infini en mémoire.

Le budget d’exécution peut être différent du budget d’un export. C04c.2 accepte un parcours borné en mémoire sans sérialiser la définition complète à sa construction. Si son export dépasse le budget JSON, il est refusé sans modifier le parcours courant. C04c.3 garde cette séparation : son export facultatif peut échouer sans arrêter le contrôleur, et le module courant n’importe pas automatiquement l’adaptateur de reprise. Le budget d’étapes reste choisi par l’hôte à l’import, et ne provient pas du fichier.

Les données sont limitées en taille et profondeur avant import. Une vérification d'intégrité détecte certaines corruptions ; elle ne prouve pas à elle seule la cohérence métier. Les migrations peuvent être irréversibles : le retour utilise alors l'artefact original conservé. Aucune durée de sauvegarde ni résistance aux interruptions système n'est annoncée sans validation de l'adaptateur concerné.

## 7. Plan de développement

| Lot | Livrable | Dépendances | Critères de passage |
| --- | --- | --- | --- |
| **F15.1** | Enveloppe portable et export/import d'un domaine | F00 | Références stables ; rejet d'un import invalide sans effet |
| **F15.2** | Point de reprise composé et file temporelle | F15.1 ; F01 et deux propriétaires | Reprise au milieu d'un travail identique selon son profil ; aucune consommation répétée |
| **F15.3** | Migrations, journal et boîte de sortie | F15.2 | Versions incompatibles refusées ; livraison répétée dédupliquée ; rapport de migration |
| **F15.4** | Adaptateurs, compactage et recettes d'interruption | F15.3 ; F17 | Point cohérent après interruption injectée ; rétention bornée ; original préservé |

Les cas d'épreuve comprennent un réseau matériel, une relation avec événement futur et une population partiellement agrégée. Ils vérifient la reprise réelle du fonctionnement, au-delà d'une égalité superficielle des écrans.

## Ressources et effets C05d : conservation choisie

Le [coordinateur C05d](../C05D_TRANSFORMATIONS_ET_EFFETS.md) garde seulement les ressources et la charge d’effet courantes. Les plans, tickets, callbacks et identités d’instantanés sont locaux ; C05d seul n’impose aucun codec de reprise. Les adaptateurs facultatifs C05g décrits ci-dessous fournissent cette capacité séparément. Le JSON utilisé pour détacher les charges n’oblige pas le jeu à les sauvegarder.

Si le client choisit une reprise, il conserve ensemble les quantités, allocations et faits d’activité nécessaires, les versions de recettes/règles et les hypothèses de frontière encore pertinentes. Les tickets sont reconstruits et rattachés aux activités ; les anciennes propositions sont abandonnées. Un résultat descriptif dans un plan ne remplace pas un engagement durable envers un propriétaire extérieur.

## Reprise facultative des ressources et groupes d’activités — C05g

Le [guide C05g](../C05G_REPRISE_RESSOURCES_ACTIVITES.md) fournit les schémas versionnés `noyau.resource-state` et `noyau.activity-group`. Le premier restaure quantités, capacités, données et allocations et retourne les nouveaux tickets. Le second y rattache les occurrences et actions d’un groupe local fermé, vérifie les reliquats et la frontière réglée, puis reconstruit les échéances. Aucun jalon passé ni callback n’est rejoué.

Les définitions et recettes sont des données. Les callbacks restent dans un registre de confiance fourni par l’hôte, avec comparaison exacte de leur identifiant, version et paramètres. Aucune fonction ni chemin d’import n’est extrait de la sauvegarde. Ces contrôles ne prouvent ni l’authenticité du fichier ni l’identité du code correspondant au manifeste.

Le choix `keep_intentions=False` abandonne les intentions dans la copie exportée, libère les engagements correspondants et conserve les acquis. L’export ne modifie pas l’exécution vivante. Une réservation dont le propriétaire n’est pas inclus empêche l’export composé ; une reprise partielle ne peut pas faire disparaître silencieusement les engagements d’un autre système.

Le format ne garde ni historique exhaustif, ni plans préparés, ni caches, ni représentations graphiques. Les nouveaux handles et tickets sont locaux à la reprise ; l’hôte remplace son autorité courante avec leurs correspondances. Les budgets viennent du receveur et le codec contrôle le document complet. L’écriture résistante aux pannes, les migrations et la composition de propriétaires extérieurs restent à développer séparément. Le [reçu](../../receipts/c05g-2026-12-28.json) distingue les preuves exécutées et les limites.
