# M8 — Retour au même volume avec un nouveau réglage

**[D] M8/v1, preuve hors paquet.** La [tranche du constat tardif](M8_CONSTAT_TARDIF_C05M.md)
fournit le contrôle de l’hôte. Le présent essai exerce ce contrôle
quand deux réglages séparés par un changement ont le même volume.
La référence du réglage courant reste propre à cette occurrence.

**Exemple conceptuel, non simulé.** Dans un banc optique, un insert
réduit le volume libre de 2 m³ à 1 m³. L’opérateur retire ensuite
l’insert, déclare un nouveau réglage à 2 m³ et attend un nouveau constat.
Un avis favorable du premier réglage lui parvient après le retour.

| Tic F01 | Action et résultat vérifiés |
| --- | --- |
| 2 puis 3 | Constat puis adoption au premier réglage à 2 m³. La référence indépendante donne 11 250 Pa avec 250 g, 300 K et une constante de 300 J/(kg·K). Un deuxième constat du même réglage, également favorable, sera disponible à 6. |
| 4 puis 5 | Le volume libre devient 1 m³. L’hôte retire l’ancien avis, puis adopte le constat fait à 4 et disponible à 5. À 22 500 Pa, il est défavorable. |
| 6 puis 7 | La file a été restaurée à 6. L’hôte revient à 2 m³, attribue une nouvelle référence, puis invalide l’avis de 1 m³. À 7, il présente le deuxième constat du premier réglage. Celui-ci est disponible et reste dans sa fenêtre jusqu’à 10 exclu. Le volume et le producteur concordent. L’hôte refuse la référence précédente avant toute préparation C05m. La mesure attend sans réserver ni acquérir. |
| 7 puis 8 | Le constat fait à 7 sous la nouvelle référence est disponible à 8 et donne de nouveau 11 250 Pa. Le banc présente aussi une copie dont seule la référence a été changée. La copie est refusée au même tic, avec les mêmes dates, la même valeur et la même attribution. Le constat avec la référence courante est accepté puis adopté. L’ancien constat reste refusé après cette adoption. |
| 8 | L’adoption distincte du démarrage acquiert le moyen et réserve deux unités du stock de travail. Le compte du gaz reste à 250 g. |

Le plafond de 12 000 Pa et la marge de 10 Pa sont ceux de la fixture.
Le test exige le motif `pressure_configuration` pour chaque refus
et vérifie que les octets du checkpoint restent identiques. La paire
de constats au même tic isole l’effet de la référence de réglage.

## Note de passage — M vers F03, F05, F06 et coordination

**[Déc* — LOGICAL_DELEGATION]** L’hôte identifie chaque réglage du banc.
Il fournit la référence active, le volume en m³ et la provenance
attendue lors d’une présentation. Il ne réattribue pas l’ancienne
référence au retour à un volume déjà utilisé. L’attribution reste
déclarée. C05a garde la masse en grammes et C05m garde le jugement.

- **Unités et temps.** Le profil SI et binaire64 de M8 reste celui de
  l’incrément initial. Les tics F01 marquent le constat, la disponibilité,
  l’enregistrement et l’adoption. L’ancien constat a la fenêtre [2, 10),
  le nouveau [7, 12). Les dates ne prolongent aucun avis.
- **Publication et erreurs.** Comparer la référence avant de demander
  un remplacement dans C05m. Un refus laisse l’avis et la file en
  place. Une observation fraîche doit être disponible. Son adoption
  renouvelle l’avis, puis le démarrage demande une adoption distincte.
- **Reprise.** L’essai utilise la file C05m restaurée depuis le JSON
  canonique en mémoire. L’hôte annonce le réglage de retour après
  chargement. La persistance et la reconstitution de la référence
  du réglage par l’hôte restent hors de cette preuve.
- **Versions.** `main` observée à
  `b2312ecadf742e26d33fec724a8e461cbfcb6d87`. Raccord hôte de la
  [PR #90](https://github.com/ThomasValbret/noyau-universel/pull/90)
  épinglé à `f47bc6c0ca36c66e57d56e6580a27cabdfa8ec3a`.
  [Réserve #43](https://github.com/ThomasValbret/noyau-universel/pull/43)
  testée à `7787759c2c5a8730c58a19be151f544185358100`, droits en attente.

## Reproduction

Le [test indépendant](../tests/test_m8_returned_volume.py) utilise des
pressions calculées à la main. Le [contrôle facultatif](../scripts/check_m8_returned_volume.py)
rejoue le même scénario avec le fournisseur réel et les vrais registres.
Il compare aussi les pressions aux deux valeurs indépendantes avec une
tolérance relative de 10⁻¹⁴.

```sh
python3 -S -m unittest discover -s tests -p test_m8_returned_volume.py -v
python3 -S scripts/check_doc_examples.py docs/M8_RETOUR_VOLUME_C05M.md
git fetch origin refs/pull/43/head
python3 -I -S scripts/check_m8_returned_volume.py
python3.13 -I -S scripts/check_m8_returned_volume.py
```

**[R] Prochaine vérification bornée.** Au chargement, éprouver
l’attente si l’hôte dispose du volume mais ne retrouve pas la référence
active du réglage.
