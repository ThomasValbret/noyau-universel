# M8 — Charger une mesure engagée sans référence active

**[D] M8/v1, preuve hors paquet.** La [reprise à référence absente](M8_REFERENCE_ABSENTE_C05M.md)
retire l’avis de pression à la réouverture de la file. Le présent essai
vérifie la conservation du moyen et du reliquat réservé d’une mesure
déjà engagée. Il réutilise le chemin hôte de la
[PR #94](https://github.com/ThomasValbret/noyau-universel/pull/94).

**Exemple conceptuel, non simulé.** Un banc optique a terminé la première
partie d’une mesure. Une seconde mesure attend le même moyen. L’hôte
recharge la file avec le volume de l’enceinte, mais la référence du
réglage actif est introuvable. Il retire l’avis utilisé à l’admission.
Le moyen et les unités déjà engagés restent attachés à la mesure en cours.

| Tic F01 | Action et résultat vérifiés |
| --- | --- |
| 2 puis 3 | Constat puis avis favorable à 11 250 Pa pour 250 g, 2 m³, 300 K et une constante de 300 J/(kg·K). Après adoption du démarrage, la première mesure tient le banc et réserve deux unités de travail. La seconde attend. |
| 5 puis 6 | Le premier jalon consomme une unité et produit une pièce au tic 5. Au tic 6 le groupe détient 39 unités en stock, dont une réservée à la première mesure. Le moyen reste attribué à cette même mesure. Le checkpoint est sérialisé à cette frontière. |
| 6 | L’hôte recharge le checkpoint alors que la référence active manque. Il retire l’avis qui serait encore valide jusqu’au tic 10 exclu. La première mesure reste en cours avec trois tics acquis, un jalon réalisé, un moyen et une unité réservée. Le document du groupe exclusif est identique avant et après le retrait. La demande suivante attend. |
| 6, second chargement | Le retrait reste publié à 6 et la file reste identique octet pour octet après le nouveau chargement. |
| 8 | Une avance explicite réalise le dernier jalon. Le résultat rejoint le témoin sans chargement. Il reste 38 unités de travail, deux pièces produites, zéro unité réservée et le moyen est libre. La seconde mesure attend toujours un avis utilisable. |

Les pressions, masses, dates, consommations et pièces sont des données de
test. Les deux unités de travail portent l’unité `u` du registre d’essai.
Elles sont distinctes des 250 g du compte de gaz.

## Note de passage — M vers F03, F05, F06 et coordination

**[Déc* — LOGICAL_DELEGATION]** L’hôte utilise le chemin de #94 si le
volume est connu et la référence du réglage actif introuvable. L’avis
reste une condition d’admission. Le retrait ne change pas les conditions
d’exécution d’une mesure déjà engagée.

- **Autorités et temps.** L’hôte porte le volume en m³ et la référence
  du réglage. C05a garde les quantités, C05c le reliquat de réservation,
  C05i le moyen exclusif et F06 les jalons. C05m garde l’avis. Les
  dates et l’avancement sont exprimés en tics F01, sans fréquence
  imposée. L’avis de pression suit le profil SI et binaire64 de M8/v1.
- **Publication et reprise.** Le chargement restitue les références locales
  d’activité, de moyen et de réservation. Les identités et engagements
  publiés sont conservés avec de nouveaux tickets locaux. L’hôte adopte le
  retrait seul, à la date du groupe. Seule une avance ultérieure et
  adoptée règle un jalon de la mesure. L’avance à 8 est comparée à un
  témoin issu du groupe avant chargement.
- **Erreurs et limites.** Le chemin de #94 transmet un refus de
  restauration ou de retrait à l’appelant. Le banc couvre un checkpoint
  JSON canonique en mémoire et une demande suivante qui reste en file.
  La reprise physique du banc et un contrôle continu de pression
  restent hors périmètre.
- **Versions.** `main` observée à
  `b2312ecadf742e26d33fec724a8e461cbfcb6d87`, reprise hôte épinglée à
  `15e60e218dbed8485384f3006142e5278f334615` (#94) et contrôle hôte
  de #90 à `f47bc6c0ca36c66e57d56e6580a27cabdfa8ec3a`.
  [Réserve #43](https://github.com/ThomasValbret/noyau-universel/pull/43)
  testée à `7787759c2c5a8730c58a19be151f544185358100`, droits en attente.

## Reproduction

Le [test indépendant](../tests/test_m8_running_measurement_recovery.py)
utilise les vrais registres avec une pression de référence. Le
[rejeu facultatif](../scripts/check_m8_running_measurement_recovery.py)
utilise le fournisseur réel et compare la pression à 11 250 Pa, avec
une tolérance de 10⁻¹⁴ en relatif.

```sh
python3 -S -m unittest discover -s tests -p test_m8_running_measurement_recovery.py -v
python3 -S scripts/check_doc_examples.py docs/M8_MESURE_ENGAGEE_C05M.md
git fetch origin refs/pull/43/head
python3 -I -S scripts/check_m8_running_measurement_recovery.py
python3.13 -I -S scripts/check_m8_running_measurement_recovery.py
```

**[R] Prochaine vérification bornée.** Après ce même chargement, annuler
explicitement la première mesure avant le dernier jalon et vérifier la
libération du reliquat, sans remboursement du premier jalon.
