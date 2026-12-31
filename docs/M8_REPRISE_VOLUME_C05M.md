# M8 — Retirer un avis de pression après restauration

**[D] M8/v1, preuve de reprise hors paquet.** La [tranche initiale](M8_PRESSION_PARTIELLE_C05M.md)
fournit l’avis de pression partielle. Ici, le banc éprouve la restauration
de l’avis et de la demande d’admission, puis le retrait de l’avis quand
l’hôte apprend que le volume libre a changé.

## Cas d’usage

**Exemple conceptuel, non simulé.** Un banc optique conserve une demande
de mesure en attente. En rouvrant la session, l’opérateur apprend qu’un
insert a été déplacé et que le volume libre de l’enceinte a changé. Il
retire l’avis issu de l’ancien réglage et attend un nouveau constat.
Même une modification qui rend finalement le nouvel avis favorable
demande ce nouveau constat dans le profil M8.

## Déroulement vérifié

| Tic F01 | Action de l’hôte et résultat attendu |
| --- | --- |
| 2 puis 3 | Constat puis disponibilité et enregistrement. Pour 250 g, 2 m³, 300 K et une constante de 300 J/(kg·K), la référence indépendante est 11 250 Pa. Le plafond de 12 000 Pa et la marge de 10 Pa donnent un avis favorable valide jusqu’au tic 10 exclu. La demande reste en attente d’adoption du démarrage. |
| 3 | Exporter la file C05m avec les justificatifs et les demandes, encoder le document en JSON canonique, puis restaurer. Le contenu sérialisé est identique. Un plan préparé par l’ancien propriétaire est refusé. |
| 4 | L’hôte constate le changement de volume. Il invalide l’ancien avis avec le ticket restauré, puis adopte la proposition. Le ticket d’avant sauvegarde est étranger. Un démarrage préparé à la même date avant invalidation devient périmé. Recharger à nouveau conserve le retrait, son motif et sa date. La demande attend sans réservation ni acquisition de moyen. |
| 4 puis 5 | Le nouveau constat date de 4. C05m refuse son enregistrement avant disponibilité à 5. À 5, l’hôte peut l’adopter en remplacement avec le ticket courant. L’ancien ticket ne peut plus invalider le nouvel avis. |
| 5 | Avec 3 m³, la référence donne 7 500 Pa et l’avis est favorable. Seule l’adoption du démarrage prend le moyen et réserve deux unités du stock de travail. Avec 1 m³, à 22 500 Pa, le nouvel avis est défavorable et la demande attend sans engagement. Les 250 g restent dans le compte de l’enceinte dans les deux cas. |

## Note de passage — M vers F03, F05, F06 et coordination

**[Déc* — LOGICAL_DELEGATION]** Le banc éprouve le retrait par l’hôte sur
un changement de volume. Chaque réglage est identifié par la référence du
justificatif M8, chaque constat par son origine. Le sujet reste l’enceinte
et l’horloge F01 garde son époque. Les tics ordonnent les constats et leur
disponibilité. Le nouveau constat est valable sur [4, 8). Les valeurs
sont des données d’essai, sans repère spatial ni calibration.

- **Autorités.** C05a garde la masse en grammes. Le volume en m³, la
  température en K et l’identification du compte de gaz viennent de
  l’hôte. L’estimation binaire64 de pression partielle en Pa et ses
  limites suivent M8/v1. La tolérance de comparaison aux valeurs
  indépendantes est de 10⁻¹⁴ en relatif. La marge de 10 Pa ne sert qu’à
  la décision de la fixture.
- **Publication.** L’hôte contrôle la configuration après chargement et
  adopte le retrait avant de présenter la demande. Le justificatif et
  le démarrage ont chacun leur adoption, via `ConditionedAssignments`.
  Le volume et l’état physique de l’enceinte restent hors du checkpoint.
  La file restitue le dernier avis publié sans en réévaluer la vérité.
- **Erreurs et reprise.** Utiliser les tickets locaux fournis par
  `restore_conditioned`. Un ticket étranger, une correction visant
  l’occurrence remplacée, une proposition périmée ou un avis encore
  indisponible sont refusés. Sans nouveau constat favorable, la demande
  reste en attente. Une lecture ou une restauration ne reprogramme
  aucune mesure. L’essai utilise le checkpoint canonique en mémoire et
  garde une seule demande non démarrée. La persistance sur disque,
  l’arrêt de processus et la reprise d’une activité déjà lancée restent
  hors de cette preuve.
- **Versions.** [C05m](C05M_CONDITIONS_DATEES.md), F01, C05a et M8
  à `c5e7af7ac1170b4e29fb284d6bbe753d6c59e197`, paquet 0.1.0a34.
  [Fournisseur de référence #43](https://github.com/ThomasValbret/noyau-universel/blob/7787759c2c5a8730c58a19be151f544185358100/inventaire/f05_reseaux/atmosphere.py)
  à `7787759c2c5a8730c58a19be151f544185358100`. La provenance et le statut
  des droits restent ceux de la [fiche initiale](M8_PRESSION_PARTIELLE_C05M.md).

## Reproduction

Les [deux essais autonomes](../tests/test_m8_pressure_recovery.py) imposent
des pressions calculées à la main. Le [script facultatif](../scripts/check_m8_pressure.py)
exerce les mêmes deux reprises avec le vrai fournisseur et les vrais
consommateurs. L’essai de reprise s’ajoute aux quatre vérifications M8
existantes du script.

```sh
python3 -S -m unittest discover -s tests -p 'test_m8_pressure*.py' -v
python3 -S scripts/check_doc_examples.py docs/M8_REPRISE_VOLUME_C05M.md
git fetch origin refs/pull/43/head
python3 -I -S scripts/check_m8_pressure.py
python3.13 -I -S scripts/check_m8_pressure.py
```

**[R] Prochaine vérification bornée.** Présenter après le remplacement une
ancienne observation favorable arrivée en retard. Éprouver le contrôle
de provenance et de configuration par l’hôte avant l’adoption C05m.
