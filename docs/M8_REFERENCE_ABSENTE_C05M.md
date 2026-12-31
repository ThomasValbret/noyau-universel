# M8 — Attente au chargement sans référence du réglage

**[D] M8/v1, chemin de reprise dans l’exemple hôte.** Le
[contrôle d’attribution M8](M8_CONSTAT_TARDIF_C05M.md) exige la référence
du réglage actif. Le [rejeu du retour à 2 m³](https://github.com/ThomasValbret/noyau-universel/pull/92)
montre que deux réglages peuvent partager le même volume. Ici, l’hôte
retrouve 2 m³ au chargement mais ne retrouve pas la référence active.

**Exemple conceptuel, non simulé.** Un banc optique a enregistré un avis
favorable et une demande de mesure. Après la réouverture de la session,
le volume libre de l’enceinte est connu, mais le registre de réglage
de l’hôte est indisponible. L’ancienne référence reste lisible sur
l’avis conservé. Elle décrit le constat passé. La mesure attend.

| Tic F01 | Action et résultat vérifiés |
| --- | --- |
| 2 puis 3 | Constat puis adoption de l’avis à 11 250 Pa pour 250 g, 2 m³, 300 K et une constante de 300 J/(kg·K). Le plafond est de 12 000 Pa, la marge de 10 Pa et l’avis est valable jusqu’à 10 exclu. La demande est encore en file. |
| 3 | La restauration C05m seule conserve l’avis favorable. Un plan témoin suggère un démarrage et reste privé. Dans le chemin hôte pour référence absente, l’avis est invalidé via le ticket restauré avant que la file soit rendue disponible. La passe donne `waiting`. |
| 4 | Après un second chargement, l’avis reste invalidé à la date initiale. La mesure attend sans stock réservé ni moyen acquis. |
| 5 puis 6 | L’hôte retrouve le réglage par sa propre source et reçoit un constat frais, disponible à 6. Il adopte l’avis associé. L’adoption séparée du démarrage acquiert le moyen et réserve deux unités du stock de travail. Le compte du gaz reste à 250 g. |

Un essai distinct vérifie que le chargement conserve l’avis relatif à
une autre enceinte.

## Note de passage — M vers F03, F05, F06 et coordination

**[Déc* — LOGICAL_DELEGATION]** L’hôte emprunte
[`restore_without_active_reference`](../examples/m8_pressure_recovery.py)
lorsque la recherche du réglage actif échoue. Il donne l’identité de
l’enceinte, le volume en m³ retrouvé et l’origine de ce constat de
perte. Le volume est validé selon le profil M8. La référence de l’avis
conservé n’est jamais promue en réglage actif.

- **Autorités et temps.** Le volume et l’état du réglage relèvent de
  l’hôte. C05a garde la masse en grammes et C05m garde le jugement
  attribué. L’horloge F01 garde les dates d’observation, de disponibilité
  et de retrait. Le retrait à 3 précède l’expiration de l’avis à 10.
- **Publication.** L’hôte reçoit la file composée après adoption
  du retrait pour cette seule enceinte, via le ticket issu de
  `restore_conditioned`. Si l’avis est déjà absent ou invalidé, l’état
  restauré suffit. Le chargement ne démarre aucune activité.
- **Erreurs et reprise.** Un volume invalide, un checkpoint refusé ou
  un retrait refusé remonte à l’appelant et la file n’est pas remise
  en service. Le contrôle utilise le JSON canonique en mémoire. La
  récupération physique ou le stockage durable du réglage reste à
  l’hôte. Le cas couvert est une demande qui attend une admission.
- **Versions.** `main` observée à
  `b2312ecadf742e26d33fec724a8e461cbfcb6d87`. Raccord hôte utilisé
  depuis la [PR #90](https://github.com/ThomasValbret/noyau-universel/pull/90)
  à `f47bc6c0ca36c66e57d56e6580a27cabdfa8ec3a`.
  [Réserve #43](https://github.com/ThomasValbret/noyau-universel/pull/43)
  testée à `7787759c2c5a8730c58a19be151f544185358100`, droits en attente.

## Reproduction

Les [tests autonomes](../tests/test_m8_missing_setting_reference.py)
utilisent une pression calculée à la main. Le [rejeu facultatif](../scripts/check_m8_missing_setting_reference.py)
vérifie la même reprise avec le vrai fournisseur et les vrais registres,
ainsi que la valeur indépendante à 10⁻¹⁴ près en relatif.

```sh
python3 -S -m unittest discover -s tests -p test_m8_missing_setting_reference.py -v
python3 -S scripts/check_doc_examples.py docs/M8_REFERENCE_ABSENTE_C05M.md
git fetch origin refs/pull/43/head
python3 -I -S scripts/check_m8_missing_setting_reference.py
python3.13 -I -S scripts/check_m8_missing_setting_reference.py
```

**[R] Prochaine vérification bornée.** Sur un chargement avec une mesure
déjà engagée, éprouver la conservation du moyen et de la réservation
lorsque la référence devient introuvable.
