# C05q — Atelier situé : consommer les briques avant de les étendre

31 décembre 2026. Base KEEP : `e2cabc972233f87b9c3d66195b109ff83de67d54` (C05p). Statut des exécutions dans le [reçu](../receipts/c05q-2026-12-31.json), et non déduit de ce guide.

## Lancer l'application locale

Depuis une copie source du dépôt, avec Python standard :

```sh
python -m examples.situated_workbench
python -m examples.situated_workbench --role observer
python -m examples.situated_workbench --once
```

La console propose `retirer`, `annuler`, `voir` et `quitter`. Les deux premières commandes sont les seuls contrôles métier. `voir` renouvelle une lecture ; ce n'est ni une passe d'arbitrage ni une avance de temps. Aucun navigateur, GPU, serveur, dépendance tierce ou installation du paquet n'est nécessaire. L'application est livrée dans `examples/`, hors du noyau ; sa présence dans une wheel n'est pas revendiquée.

Un autre processus peut recevoir uniquement la sortie publique :

```sh
python -m examples.situated_workbench --json > public.json
python -m examples.situated_client < public.json
```

Le client importe seulement la bibliothèque standard. Il ne reçoit ni propriétaire, ticket, diagnostic brut, politique, exception interne ou fonction d'effet. Il ne transmet qu'un contexte de menu et une clé proposés. Les opérations du noyau restent les seuls calculs du travail, des ressources et des engagements.

## Une fixture technique explicite, pas un scénario

L'activité abstraite A a franchi un premier jalon, puis a été suspendue avec conservation de son moyen exclusif. Une demande de reprise de A et une demande de démarrage de B attendent dans la file. B nécessite le même moyen. La fixture utilise une réserve de matière, une recette et des durées déclarées dans `make_owner`. Ces valeurs sont des conventions de test, ni des mesures, ni une vérité physique, ni un modèle de productivité.

Le profil local autorise la lecture des deux demandes et de quelques faits fixes : mode de A, quantité du stock de matière connu, produits acquis et matière encore réservée. Cet encart est une décision de l'application, pas une permission générique de lire tous les stocks. Les autres activités ne sont pas déclarées visibles. Les contraintes temporelles, spatiales et les fonctions d'un véritable atelier restent hors de ce banc.

| Contrôle | Effet attendu |
| --- | --- |
| Retirer la demande de reprise | La demande disparaît ; A reste suspendue et conserve ses engagements. B reste en attente du moyen. |
| Annuler le travail de cette demande | La demande disparaît ; A est annulée, les reliquats sont libérés. Les produits et consommations acquis restent présents. B peut devenir éligible. |
| Consulter ou rafraîchir | Aucun travail, aucune réservation, aucun arbitrage ni tic supplémentaire. |

Éligible ne signifie pas démarré. L'application ne relance pas une passe pour donner artificiellement une conséquence spectaculaire au bouton. Après retrait, le menu local devient vide : une autre commande pour retrouver la tâche suspendue nécessiterait un périmètre explicite. Ce petit banc ne remplace donc pas une interface de gestion complète.

## Séquence d'intégration

`Workbench` est un hôte d'exemple local, pas une nouvelle abstraction universelle. Il conserve une seule autorité immuable et un seul contexte de menu courant. Un verrou sérialise consultation, réception du choix, contrôle des droits et installation de la nouvelle autorité. Les écritures externes de l'hôte vérifient également la source attendue pour ne pas écraser un changement concurrent.

Le profil `WorkbenchPolicy` ferme la divulgation et les actions par défaut. `readable`, `offered` et `allowed` sont distincts : une information visible n'est pas un droit d'action ; une proposition conservée dans un ancien menu ne dispense pas de relire le droit courant. Les profils `operator` et `observer` du lanceur sont des fixtures, pas une hiérarchie universelle ou une authentification. Le client ne choisit pas son rôle dans sa demande.

À la sélection, l'hôte ne rafraîchit pas d'abord le menu et ne remappe pas la clé vers une nouvelle cible. Il présente le contexte reçu à C05p, qui contrôle l'occurrence, la source et les permissions à la préparation puis à l'adoption. Un refus est retourné sans détail privé. Une nouvelle vue est ensuite construite avec la politique courante ; elle n'est pas une nouvelle tentative de la commande refusée.

Le résultat public est préparé avant l'installation de la valeur retournée, et n'est communiqué qu'après celle-ci. Le rafraîchissement est une étape séparée : son échec ne permet pas de déclarer qu'un contrôle installé a été annulé. Le retour peut donc contenir `adopted` avec `refresh=unavailable`. Le client indique de consulter à nouveau, sans renvoyer automatiquement l'ordre.

Les exceptions restent côté hôte sous une information diagnostique bornée. Aucun message d'exception n'est repris dans le retour public. Une erreur de vue abandonne le contexte précédent. Une lecture réussie en émet un nouveau ; l'ancien contexte n'est pas un identifiant persistant de requête. Cette politique est volontairement conservatrice et borne la mémoire de routage, mais ne constitue pas un registre durable de répétitions réseau.

## Frontières et coûts

L'hôte est de confiance et local. Ses méthodes `owner`, `replace_owner` et `set_policy` ne sont pas des routes client. Le verrou ne protège pas un serveur distant, un processus partagé ou un autre moteur. L'exemple ne fournit ni authentification, ni transport, ni journal durable, ni reprise des menus. Après chargement du monde, reconstruire une liaison sur l'autorité restaurée.

Les listes et libellés restent soumis à C05o, y compris les alias de détenteurs. Le profil de cette application divulgue certaines conséquences matérielles ; leur lecture peut permettre des inférences. Cela ne remet pas en cause la nécessité de contrôler explicitement les autres faits. Aucun indicateur public de révision interne ou compteur de tâches cachées n'est ajouté.

L'inspection sélectionne les demandes connues, mais peut encore trier la file entière par le chemin historique C05n. La limite de sortie porte sur la page publique construite ; elle n'est pas une garantie de temps CPU constant ou de faible mémoire avant construction. Il n'y a pas de rafraîchissement par image, de recalcul périodique ni de benchmark automatique. Aucun résultat Chromebook/ARM64 n'est annoncé.

Les tests exercent les deux choix, les droits révoqués, les anciens menus, la restauration, les entrées forgées, une double sélection concurrente, les erreurs avant et après installation, le client isolé et les variantes de file cachée. Les attendus matériels de l'oracle sont écrits séparément des contrôles de production. Une exécution réussie de ces contrats n'est pas un playtest humain.

Voir le [plan et la prochaine frontière](PLAN_C05Q_ET_SUITES.md) et le [catalogue](../catalogue/c05q.json).
