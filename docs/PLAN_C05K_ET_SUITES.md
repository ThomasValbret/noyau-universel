# Point d'avancement C05k et suites

29 décembre 2026 — complément du [plan général](PLAN_AVANCEMENT.md) et du [point C05e–j](PLAN_C05E_ET_SUITES.md). Le présent point et le [guide C05k](C05K_AFFECTATION_ET_ATTENTE.md) définissent la nouvelle frontière ; les anciens « prochains lots » sont des propositions datées, pas l'état courant.

## État C05k — profil expérimental 0.1.0a30

Une autorité facultative d'attente et d'arbitrage utilise C05i sans changer ses moteurs. L'application choisit quand arbitrer, selon quelle politique et avec quelles conditions déclarées. Une lecture ne démarre rien, une priorité ne révoque pas un détenteur et une demande ne réserve aucun moyen par elle-même.

| Tranche | Disponible | Limite |
| --- | --- | --- |
| C05k.1 — Demandes | Tickets d'occurrence, dates, priorité, retrait et annulation distincts | Cibles et ensembles de moyens déjà configurés ; aucune substitution automatique |
| C05k.2 — Arbitrage | FIFO, priorité avec ancienneté temporelle optionnelle, date limite ; blocage strict ou contournement | Une passe actuelle, pas de réessai caché, de préemption ou d'optimisation globale |
| C05k.3 — Conditions | Préconditions déclarées vrai/faux/inconnu, prérequis effectivement terminés, fenêtres de démarrage | Aucun fait du monde, consentement, compétence ou trajet inféré |
| C05k.4 — Reprise | Politique, attente, engagements et activités restaurés ensemble, nouveaux tickets et handles | Enveloppe locale fermée ; pas de stockage durable ou code chargé depuis les données |
| C05k.5 — Épreuve concrète | Trois profils exécutables et décisions comparatives, coûts et conséquences calculés | Démonstrateurs techniques, ni jeu complet ni plaisir humain validé |

## Choix techniques délégués

L'ordre départage par rang de mise en attente, distinct de l'admission de l'activité. Le vieillissement dépend du temps, jamais du nombre de lectures. La fenêtre est semi-ouverte et borne le démarrage, non la fin. L'expiration retire la demande sans annuler l'activité. Les prérequis gardent les références d'occurrence, donc un ancien nom réutilisé ne les satisfait pas. Tous les résultats candidats de la passe sont adoptés ensemble ; un refus métier attend, une exception ne retourne aucun préfixe publiable. Les effets restent purs.

Le contrôle des cycles ne garantit pas l'absence de blocage. Une politique stricte peut bloquer son propre prérequis ; une politique de contournement peut désavantager de gros ensembles. Le moteur explique ces situations au lieu de choisir silencieusement une règle supposée juste. La granularité graphique reste indépendante, et les activités fixes ou variables gardent leurs propres contrats.

## Validation

Le [reçu](../receipts/c05k-2026-12-29.json) épingle les exécutions déjà acquises et la [PR nº 34](https://github.com/ThomasValbret/noyau-universel/pull/34) porte le contrôle de la révision finale et de la fusion. L'oracle scalaire indépendant avance tic par tic, avec 32 historiques de huit tâches et 24 frontières, face au moteur analytique et à une branche restaurée après chaque commande. Les tests de source isolée, de deux processus et de scénarios ne remplacent ni un benchmark de matériel cible ni un essai humain.

## Suite proposée C05l — Affectations alternatives compatibles

Décrire plusieurs ensembles candidats pour une même demande, conserver les raisons d'exclusion et préparer un choix borné avant la prise entière. Une demande peut alors signifier « un de ces deux postes et une de ces équipes autorisées », sans confondre cela avec une quantité de matière. L'ordre des préférences, la portée des contraintes, les conflits entre candidats et la conservation de la configuration retenue devront être explicites. Une recherche incomplète ne devra pas annoncer qu'aucune solution n'existe.

Ce contrat n'est pas encore implémenté par C05k. Déplacements, compétences, consentement, droits, capacités partagées et créneaux futurs ne doivent pas être glissés implicitement dans l'exclusivité. La narration d'un scénario doit lire des faits et choix réellement adoptés, pas transformer une intention retenue en action accomplie.

Autres suites indépendantes : raccord d'une information reçue à une condition déclarée avec provenance, présentation lisible des conflits et alternatives, mesure sur Chromebook/ARM64, stockage résistant aux pannes. Aucun univers client n'est un prérequis à ces contrats.
