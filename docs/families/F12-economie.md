# F12 — Économie, échanges et allocation

**Statut : proposition de conception et plan de développement.** La famille fournit des registres, mécanismes d'allocation et modèles d'échange configurables. Elle ne pose ni marché monétaire obligatoire ni théorie économique universelle.

[C05c](../C05C_RESERVATIONS_LOCALES.md) offre une réservation de quantité réutilisable pour l'échange. Elle ne constitue ni droit de propriété, ni monnaie, ni autorisation de débit. Une couche économique référence la même quantité autoritaire et ajoute ses règles ; elle n'entretient pas un second stock concurrent.

## 1. Responsabilité et arbre des sous-familles

F12 représente qui dispose de quoi, ce qui est promis, réservé, échangé ou dû, et les conditions de ces opérations. Elle doit convenir à une réserve commune, au troc, à une production planifiée, à une simulation de marché ou à un registre abstrait de créances.

- **Ressources économiques** : unités échangeables, lots, qualité, disponibilité et droits de disposition.
- **Propriété et détention** : propriétaire, gardien, utilisateur autorisé, possession contestée et transfert de titre.
- **Réservations et allocation** : demande, priorité, quantité allouée, échéance, libération et rationnement.
- **Offres et transactions** : proposition, acceptation, conditions, réalisation et reçu.
- **Comptes et moyens d'échange** : unité de compte, monnaie éventuelle, soldes et écritures.
- **Obligations et financement** : dette, échéance, paiement, garantie éventuelle et défaut.
- **Prix et échanges collectifs** : prix administré, négociation, carnet d'offres, enchère ou autre mécanisme explicite.
- **Production et logistique économique** : commande, coût, approvisionnement, livraison et disponibilité commerciale.

Le stock matériel peut appartenir à F03 ou à un registre de l'hôte. F12 ne le recopie pas. Le déplacement réel appartient au port de transport choisi ; un achat ne téléporte pas la marchandise. La transformation physique ou abstraite d'une recette appartient à F06.

## 2. Granularité minimale

La primitive est **une opération portant sur une quantité ou un droit précisément identifié**. Elle relie des comptes ou participants et se conclut par un reçu vérifiable. Une unité de ressource peut être indivisible, un lot divisible ou une quantité mesurée ; chaque type déclare sa précision et sa divisibilité.

| Élément | Nécessaire | Extension optionnelle |
| --- | --- | --- |
| Ressource | Identifiant/type, unité, quantité ou référence au registre physique | Qualité, lot, date limite, localisation |
| Droit de disposition | Sujet, ressource ou portée, nature du droit | Contestation, délégation, institution d'origine |
| Réservation | Demandeur, ressource, quantité, état et identifiant | Échéance, priorité, préemption autorisée |
| Transaction | Identifiant, participants, termes, préconditions, état | Moyen de paiement, transport, garantie |
| Compte | Titulaire, unité de compte, politique de solde | Crédit, plafonds, restrictions |
| Obligation | Débiteur, bénéficiaire, contenu, condition de fin | Échéancier, intérêts de jeu, sûreté, pénalité |

La monnaie est optionnelle. Un entrepôt distribuant des matériaux peut utiliser seulement stocks, réservations et reçus. Un simulateur financier abstrait peut utiliser comptes et obligations sans représenter de matière. Des quantités exprimées dans des unités distinctes ne sont pas sommées sans conversion déclarée.

## 3. Registres faisant autorité

Il faut distinguer quatre faits : existence physique d'une ressource, emplacement, droit de la posséder et disponibilité pour une nouvelle réservation. Ils peuvent être servis par des modules différents, mais chacun possède une seule autorité. Une interface d'inventaire les assemble en lecture ; elle ne crée pas un cinquième stock indépendant.

Sans F03, F12 peut héberger un registre de quantités abstraites. Lorsque la représentation physique arrive, la migration transfère cette autorité ou installe un adaptateur vers le même registre. Faire tourner simultanément deux compteurs modifiables n'est pas un mode de transition acceptable.

Les écritures équilibrent les opérations dans leur unité et selon le modèle comptable annoncé. Une création de monnaie ou de ressource est un événement explicite autorisé par le profil, distinct d'un échange. La valeur de marché, elle, n'est pas une quantité conservée. L'évolution d'un prix ne crée ni matière ni solde comptable sans opération correspondante.

Les quantités disponibles ne deviennent pas négatives sauf mécanisme explicitement prévu, par exemple un solde de crédit. Un stock physique négatif n'est pas une représentation de dette. Les reçus répétés ne provoquent pas un deuxième paiement ou une deuxième livraison.

## 4. Contrat d'exécution et temps

Les opérations conceptuelles sont `consulter_disponibilité`, `réserver`, `libérer`, `proposer_échange`, `accepter_termes`, `préparer_transaction`, `confirmer_transaction`, `enregistrer_livraison` et `régler_obligation`. Un résultat comporte l'identifiant de l'opération, l'état, les quantités concernées, les écritures produites et un motif en cas de refus.

Dans le premier profil exécuté dans un seul processus, une opération immédiate portant sur plusieurs domaines utilise le coordinateur commun : préparation sans publication, validation des versions, puis engagement atomique. Une opération métier durable, telle qu'une commande suivie d'une livraison, peut comporter plusieurs transactions distinctes ; leurs états intermédiaires et compensations sont explicitement définis. Une compensation répare un effet réversible ; elle ne prétend pas annuler le temps écoulé ou une ressource déjà détruite. Les états intermédiaires sont sauvegardables et visibles.

Le temps F01 porte les échéances, périssabilité, paiements et rendez-vous de marché. Un registre immédiat n'a pas besoin d'une boucle permanente. La date de commande, la date de transfert du titre et la date de livraison peuvent différer. Le profil indique quelle condition rend la ressource utilisable.

Une accélération temporelle s'arrête aux échéances ayant un effet. Elle ne saute pas un défaut ou une réservation expirée pour aboutir directement à un solde final plausible. Le temps de transport n'est pas remplacé par le calendrier d'affichage.

## 5. Couplages conditionnels

Le mode autonome repose sur participants, quantités et règles d'échange fournis par l'hôte. Il doit fonctionner sans graphique, physique, psychologie ou population simulée.

| Famille | Échange entre domaines | Condition d'activation et limite |
| --- | --- | --- |
| F03 | Disponibilité matérielle, lots et changements d'état | Le registre choisi est unique ; F12 ne déduit pas de matière depuis le seul prix |
| F02 / F05 | Transport et livraison | Un trajet ou un service confirme l'arrivée ; absence de transport exige un profil d'échange abstrait explicite |
| F06 | Commande, production, consommation et produit fini | Réserver puis débiter selon la recette ; temps de travail et pertes déclarés |
| F07 | Demande liée aux besoins et ressources consommées | Apport confirmé ; même nourriture jamais débitée deux fois |
| F08 | Offres connues, prix perçus, reçu communiqué | Prix réel du marché distinct du prix connu d'un acteur |
| F09 | Choix d'achat, allocation et négociation | L'agent propose ; le registre vérifie moyens, quantités et préconditions |
| F10 | Confiance, cadeau ou coopération | Effet relationnel optionnel après événement économique confirmé |
| F11 | Droits, taxes, salaires et règles de contrat | Politique d'autorisation désignée ; infraction simulée distincte d'un contournement technique du registre |

La politique du jeu peut permettre vol, fraude narrative ou marché interdit, mais les événements doivent être modélisés comme tels. Ils ne doivent pas exploiter une incohérence accidentelle des comptes ou un accès non contrôlé aux données.

## 6. Modèles et exécution sur CPU

Un prix peut être fourni par le scénario, une formule, une enchère ou un ensemble d'offres. Le mécanisme est sélectionné par profil et versionné. Des modèles plus fins de négociation ou de marché peuvent être ajoutés sans modifier les interfaces de réservation et de transaction.

Les index portent sur ressource, participant, échéance et état des offres. Les allocations traitent les demandes actives. Une négociation complète de toutes les paires d'acteurs à chaque tic n'est pas nécessaire. Les marchés éloignés peuvent être agrégés si les quantités et obligations revendiquées sont conservées et si l'approximation des prix est documentée.

Les calculs de quantité et de compte utilisent une précision choisie par type. Les règles d'arrondi indiquent à qui revient un reste et empêchent sa disparition répétée. Les conversions monétaires éventuelles portent leur instant et leur taux ; une conversion n'est jamais implicite dans une addition.

Les plafonds concernent offres ouvertes, obligations, lignes d'écriture retenues et temps de rapprochement. L'historique archivé peut être externalisé par F15, sans invalider les références des opérations actives. Les performances sont à mesurer ; aucune taille de marché n'est garantie dans ce plan.

## 7. Plan de développement

| Lot | Livrable | Dépendances d'entrée | Critères de passage |
| --- | --- | --- | --- |
| **F12.1** | Quantités abstraites, droits et réservations | F00 ; contrat F01 si expiration | Unité vérifiée ; allocation sans double dépense ; réserve libérable ; mode sans monnaie |
| **F12.2** | Transactions, reçus et reprise | F12.1 | Échec de validation sans effet partiel dans une transaction ; étapes métier et compensations déclarées ; reçu dupliqué sans effet ; reprise des préparations persistantes sans double engagement |
| **F12.3** | Comptes, obligations et échéances | F12.2 et F01 | Écritures équilibrées dans leur unité ; dette distincte d'un stock négatif ; défaut et règlement partiel |
| **F12.4** | Offres, prix et politiques d'allocation | F12.2–3 selon profil | Prix indépendant de la quantité physique ; règles d'égalité et d'arrondi explicites ; budget borné |
| **F12.5** | Adaptateurs matière, production, transport et institutions | Ports F03/F06/F02 ou F05/F11 selon usage | Autorité unique des stocks ; achat sans téléportation ; retrait d'un port requis refusé proprement |

Les tests couvrent deux réservations concurrentes, un stock détruit après réservation, une livraison partielle, un paiement répété, une échéance pendant une avance accélérée et une migration du registre abstrait vers un inventaire physique. Les profils de troc et de réserve commune doivent passer sans installer de monnaie.

## 8. Usages comparés

Un habitat spatial réserve matériaux et énergie pour un chantier. Un atelier médiéval gère des commandes, du troc ou une unité monétaire selon le scénario. Une simulation abstraite traite créances, comptes et échanges entre organisations sans géométrie.

Ces usages partagent des transactions et des registres. Ils peuvent remplacer progressivement le mécanisme de prix, le transport ou la représentation matérielle, tout en conservant les identifiants, reçus et obligations. Les décisions économiques du client continuent ainsi de fonctionner pendant l'introduction d'un moteur plus détaillé.

## Raccord local disponible — C05d

[C05d](../C05D_TRANSFORMATIONS_ET_EFFETS.md) peut publier un changement de ressources et une charge d’effet dans le même instantané. Une règle économique peut y vérifier des préconditions locales et proposer une écriture ; la signification monétaire, les droits et la contrepartie restent à déclarer. Une frontière nommée ne règle aucun compte extérieur. Le moteur économique de cette fiche reste à développer.
