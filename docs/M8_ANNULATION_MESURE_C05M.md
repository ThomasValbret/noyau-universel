# M8 — Annuler une mesure engagée après chargement

**[D] M8/v1, preuve hors paquet.** La [tranche précédente](M8_MESURE_ENGAGEE_C05M.md)
vérifie que la perte de la référence du réglage laisse les engagements
de la mesure en place. Ici, l’hôte annule ensuite explicitement la
mesure avant le dernier jalon.

**Exemple conceptuel, non simulé.** Après avoir rechargé la session d’un
banc optique, l’opérateur choisit d’annuler une mesure dont la première
partie est terminée. Le banc est libéré et l’unité prévue pour la
seconde partie redevient disponible. La pièce produite à la première
partie reste acquise.

| Tic F01 | Action et résultat vérifiés |
| --- | --- |
| 2 puis 3 | Constat puis avis favorable à 11 250 Pa pour 250 g, 2 m³, 300 K et une constante de 300 J/(kg·K). Après adoption du démarrage, la mesure tient le banc et réserve deux unités de travail. |
| 5 puis 6 | Le premier jalon consomme une unité et produit une pièce au tic 5. Au chargement à 6, l’hôte ne retrouve pas la référence active et retire l’avis. Il reste 39 unités en stock, dont une réservée, et une pièce produite. Le banc reste acquis. |
| 7 | L’hôte prépare une annulation avec la référence d’activité restaurée. L’ancienne référence est refusée. Le candidat libère le banc et le reliquat. La file courante reste inchangée jusqu’à l’adoption. |
| 7, adoption | La mesure devient annulée. Les 39 unités en stock sont désormais disponibles, au lieu de 38. La pièce et le premier jalon sont conservés. Une seconde mesure reste en attente d’admission, même avec le banc libre. |
| 7 puis 9 | Un nouveau chargement conserve le résultat. Un ancien plan est périmé et une nouvelle annulation de la même occurrence n’a aucun effet supplémentaire. L’avance au-delà du dernier jalon initialement prévu à 8 conserve les 39 unités et la pièce unique. |

Un témoin annule la même mesure au tic 7 sans chargement. Son groupe
exclusif sérialisé est identique à celui qui a été chargé puis annulé.
Les dates et quantités sont des données de test. L’unité `u` du stock
de travail est distincte de la masse de gaz comptée en grammes.

## Note de passage — M vers F03, F05, F06 et coordination

**[Déc* — LOGICAL_DELEGATION]** L’hôte décide de l’annulation à la
frontière réglée. La perte de référence retire l’avis d’admission via
le chemin de #94. Elle laisse la décision d’annuler à l’hôte.

- **Autorités et temps.** C05a garde les quantités, C05c le reliquat
  réservé, C05i le moyen exclusif, F06 les jalons et C05m l’avis.
  Les constats, jalons, retraits et annulations sont datés en tics F01.
  Le calcul de pression conserve les unités SI et le profil M8/v1.
- **Publication.** L’hôte prépare l’annulation sur le groupe restauré,
  l’enveloppe par les opérations de file puis adopte la proposition
  `ConditionedAssignments` entière. La libération du moyen et de la
  réservation devient effective avec l’annulation au tic 7.
- **Erreurs et reprise.** Utiliser les références locales restituées
  au chargement. Une référence d’activité étrangère et un plan périmé
  sont refusés. L’essai couvre un checkpoint JSON canonique en mémoire
  et un seul jalon déjà acquis. L’annulation physique du banc reste à
  la charge de l’hôte.
- **Versions.** `main` observée à
  `b2312ecadf742e26d33fec724a8e461cbfcb6d87`, fixture M8 de la
  [PR #96](https://github.com/ThomasValbret/noyau-universel/pull/96)
  épinglée à `f817f1faeb7a3e00bfc3d88161887808197d40ee`.
  Le chemin de reprise est celui de #94 à
  `15e60e218dbed8485384f3006142e5278f334615`.
  [Fournisseur de réserve #43](https://github.com/ThomasValbret/noyau-universel/pull/43)
  testé à `7787759c2c5a8730c58a19be151f544185358100`, droits en attente.

## Reproduction

Le [test indépendant](../tests/test_m8_loaded_measurement_cancellation.py)
utilise les vrais registres avec une pression de référence. Le
[rejeu facultatif](../scripts/check_m8_loaded_measurement_cancellation.py)
utilise le fournisseur réel et compare sa pression à 11 250 Pa, avec
une tolérance de 10⁻¹⁴ en relatif.

```sh
python3 -S -m unittest discover -s tests -p test_m8_loaded_measurement_cancellation.py -v
python3 -S scripts/check_doc_examples.py docs/M8_ANNULATION_MESURE_C05M.md
git fetch origin refs/pull/43/head
python3 -I -S scripts/check_m8_loaded_measurement_cancellation.py
python3.13 -I -S scripts/check_m8_loaded_measurement_cancellation.py
```

**[R] Prochaine vérification bornée.** Après annulation, adopter un avis
frais et vérifier que la demande suivante acquiert le moyen libéré en
réservant ses propres unités, avec la première pièce toujours au stock.
