# Point C05s — Progression supervisée bornée

31 décembre 2026. Suite autorisée de [C05r](PLAN_C05R_ET_SUITES.md). Base KEEP `4144eadbbe87dd8e592874e9115594f728ff4f34`, arbre `c162870baf70f0066aadaafecb8460f89baa4ab0`.

[Mandat] Quentin demande « Lance la suite ». Développer une composition utilisable, avec exemple, vérifications indépendantes, branche dédiée et fusion après validation exacte ; suivre dans Notion sans modifier le canon ou les jeux clients.

[Déc* — LOGICAL_DELEGATION] Le consommateur choisit les prochaines frontières et réutilise les propriétaires existants. Jalons avant contrôle ; entrée extérieure avant supervision, mais après règlement natif des jalons. Les opérations externes restent chez l’hôte, sans callback arbitraire de monde ni nouveau propriétaire global.

| Tranche | Sortie | Critère |
| --- | --- | --- |
| C05s.1 | Demande immuable et inspection passive | Horizon, frontière externe, horloge et ordre explicites |
| C05s.2 | Préparation et adoption bornées | Source/politique/demande courantes ; budget d’événements partagé ; refus sans préfixe |
| C05s.3 | Retour à l’hôte et conservation | Arrêt partiel daté ; marqueur non consommé ; état repris sans répétition des produits |
| C05s.4 | Exemples et contrôle indépendant | Profils fixe/variable, pauses, simultanéités, pannes de préparation, oracle et processus isolés |

[O] La présence des fichiers ne valide pas les tests. Le [reçu](../receipts/c05s-2026-12-31.json) distingue exécutions et limites ; la PR épingle la tête finale, l’arbre réellement testé et la fusion éventuelle.

Contrat : [guide](C05S_PROGRESSION_SUPERVISEE.md). Programme : [exemple](../examples/bounded_supervision.py). Inventaire : [catalogue](../catalogue/c05s.json).

## Frontière suivante proposée

[R] Éprouver le retour de contrôle dans un consommateur concret : présenter au joueur un état autorisé, lui laisser traiter l’entrée ou décider d’une reprise explicite, puis demander une nouvelle progression. Réutiliser les frontières d’affichage C05o/p/q au lieu de publier les diagnostics privés. Un essai humain demeure distinct d’une réussite technique.

[R] La conservation de la configuration hôte (politique, horizon, rendez-vous extérieur) et la coordination atomique avec une réception appartenant à un autre propriétaire sont des capacités séparées. Ne pas les prétendre acquises par la sauvegarde C05m ou par le marqueur extérieur.

## Ouverture multifront après C05s

[Déc* — AUTHOR_EXPLICIT] Quentin autorise plusieurs fronts à condition de conserver leur communication et l'adéquation des mécanismes. Le [point commun des fronts et convergences](FRONTS_ET_CONVERGENCES.md) fixe le premier découpage : F07.1, F09.1, réemploi matériel et tests de composition distincts. La consultation proposée ci-dessus reste un microprojet indépendant, pas un préalable aux deux nouvelles familles. Les raccords futurs ne sont pas déclarés livrés.
