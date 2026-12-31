# Point C05r — Contrôler explicitement la continuation

31 décembre 2026. Suite de [C05q](PLAN_C05Q_ET_SUITES.md). Base KEEP `adcc58ecd76c9c9db685745cd5151783a6fd3054`.
Contrat : [guide](C05R_SUPERVISION_ACTIVITES.md). Exécutions : [reçu](../receipts/c05r-2026-12-31.json).

[Mandat] Quentin autorise la poursuite après C05q. Développer le raccord généraliste proposé, avec exemple d'utilisation conceptuel, tests indépendants, branche dédiée et fusion après validation. Aucun changement de canon ni de jeu client.

[Déc* — LOGICAL_DELEGATION] Une passe facultative au-dessus de ConditionedAssignments, pas un nouveau propriétaire de ressources ou un ordonnanceur global. Les réponses au faux et à l'inconnu sont déclarées séparément. Les contrôles existants restent les seuls responsables des acquis et engagements.

| Tranche | Sortie | Critère de sortie |
| --- | --- | --- |
| C05r.1 | Règles par occurrence et inspection passive | Références exactes, jugements adoptés, inconnus distincts des faux, origine inspectable |
| C05r.2 | Préparation et adoption des contrôles | Frontière courante, pas de préfixe sur refus, politique/source recontrôlées, aucun démarrage implicite |
| C05r.3 | Reprise et utilisation autonome | Ancien format conservé, règles reconstruites explicitement, exemple et source isolée exécutables |
| C05r.4 | Vérification de composition | Matériel fixe/variable et hold/release, rapport reçu puis jugement adopté, budgets, refus tardif, oracle indépendant |

[O] La présence du code ne clôt pas la validation. Le reçu épingle les commandes exécutées et leurs résultats ; la PR consigne les vérifications de sa tête finale et du commit de fusion.

## Prochaine frontière proposée : avancer jusqu'au prochain contrôle utile

[R] Éprouver une orchestration hôte bornée qui s'arrête à la première frontière pertinente parmi jalon, changement de validité connu et événement extérieur fourni. Traiter explicitement l'ordre des événements de même date et le nombre maximal de frontières. Ne pas convertir C05r en surveillance omnisciente, ne pas inventer les événements extérieurs ni reprendre automatiquement un travail.

[R] Commencer par une composition consommatrice, pas une réécriture des moteurs. Un résultat partiel temporel doit indiquer la date réellement atteinte et sa cause, sans annoncer que la cible finale a été atteinte. La conservation des règles de supervision et leur divulgation située restent des capacités distinctes à justifier par les clients.

[O] Pas de sûreté physique, de perception, de transport, de panne ou de modèle de productivité déduit d'un booléen. Aucun scénario métier, essai humain, benchmark matériel cible ou transaction distribuée acquis par ce lot.

## Passage à C05s

La suite autorisée est développée dans le [plan C05s](PLAN_C05S_ET_SUITES.md) et son [guide de progression supervisée](C05S_PROGRESSION_SUPERVISEE.md). Les exécutions restent consignées séparément dans son reçu et sa PR ; ce lien ne réécrit pas la validation de C05r.
