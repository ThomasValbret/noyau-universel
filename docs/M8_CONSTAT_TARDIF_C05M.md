# M8 — Refuser le constat tardif d’une autre configuration

**[D] M8/v1, politique de l’exemple hôte et preuve hors paquet.** La
[fiche M8 initiale](M8_PRESSION_PARTIELLE_C05M.md) produit un avis de pression
partielle. La [tranche précédente](https://github.com/ThomasValbret/noyau-universel/pull/87)
éprouve le retrait d’un avis après restauration. Ici, l’hôte refuse un
constat de l’ancien volume reçu après le renouvellement de l’avis.

**Exemple conceptuel, non simulé.** Un banc optique dispose d’un constat
favorable pour une enceinte de 2 m³. Un changement de configuration
réduit le volume libre à 1 m³. Après un nouveau constat défavorable, un
second constat favorable établi dans la configuration précédente arrive
en retard. L’hôte maintient l’attente.

## Cas éprouvé

| Tic F01 | Fait et réaction |
| --- | --- |
| 2 | Deux constats pour 2 m³ et 250 g du gaz d’essai, à 300 K et avec une constante de 300 J/(kg·K). La référence indépendante donne 11 250 Pa. Les deux avis sont favorables pour un plafond de 12 000 Pa et une marge de 10 Pa. |
| 3 | Le premier avis devient disponible et l’hôte l’adopte. |
| 4 puis 5 | Le volume libre devient 1 m³. L’hôte retire l’ancien avis, puis adopte le constat fait à 4 et disponible à 5. À 22 500 Pa, il est défavorable. |
| 6 | L’hôte reconstitue la file à partir d’un checkpoint JSON canonique. Le second constat établi à 2 est désormais disponible et sa fenêtre reste ouverte jusqu’à 10 exclu. Le volume rend le constat incompatible avec le réglage courant. L’hôte le refuse deux fois avant toute préparation de remplacement. |

Le test présente aussi le constat directement à `prepare_record`, avec
le ticket courant. C05m prépare alors un remplacement favorable. Ce
témoin reste privé et établit que le ticket et les dates seuls
n’écartent pas le constat. L’hôte préserve l’avis défavorable enregistré
à 5, le ticket, la file, les ressources et les octets du checkpoint.

## Note de passage — M vers F03, F05, F06 et coordination

**[Déc* — LOGICAL_DELEGATION]** Le [raccord hôte](../examples/m8_pressure_host.py)
utilise la configuration courante déclarée par l’hôte. Un constat porte
le volume libre en m³ employé lors du calcul initial et son justificatif
M8. L’hôte contrôle le producteur attribué et la nature de l’origine,
le sujet, le contexte, le nom de la condition, la référence de règle et
le volume. Le volume attendu est un paramètre binaire64 du profil M8,
comparé exactement à la déclaration du constat. Cette égalité compare
deux réglages, elle ne fixe aucune tolérance de mesure physique.

- **Attribution et autorité.** L’origine identifie le producteur et le
  constat. L’hôte fournit l’association fiable entre le constat et
  le volume déclaré, ainsi que l’identifiant de la configuration active
  qui couvre les paramètres du calcul. Les identifiants sont des
  attributions déclarées. C05a reste propriétaire de la masse en
  grammes, C05m du jugement enregistré et l’hôte du réglage.
- **Temps et unités.** Les dates de constat, disponibilité et adoption
  sont distinctes et utilisent la même horloge F01 à époque stable.
  Validité [constat, fin). À réglage et provenance compatibles, un
  constat plus ancien que celui déjà enregistré est aussi refusé. Les
  observations au même tic gardent les opérations de remplacement
  C05m. Les conversions SI, le profil binaire64 et le traitement de la
  marge suivent M8/v1. Aucun axe spatial.
- **Publication et erreurs.** Un écart de provenance, volume,
  configuration ou ordre donne un `ContractError` de l’exemple hôte.
  Un rapport compatible entre dans `prepare_record` avec le ticket
  courant. C05m vérifie notamment sa disponibilité. L’adoption de
  l’avis et celle du démarrage sont distinctes. Les refus laissent
  l’attente sans réservation ni acquisition de moyen.
- **Reprise.** La file restaurée contient l’avis et ses nouveaux
  tickets locaux. L’hôte fournit séparément le réglage actif et le
  constat. L’essai couvre un checkpoint en mémoire et une demande
  encore en attente. L’état physique, l’authentification du producteur
  et un transport de rapports restent hors de cette preuve.
- **Versions.** F01, C05a, C05m et M8 à
  `b2312ecadf742e26d33fec724a8e461cbfcb6d87`, paquet 0.1.0a34.
  [Fournisseur de réserve #43](https://github.com/ThomasValbret/noyau-universel/blob/7787759c2c5a8730c58a19be151f544185358100/inventaire/f05_reseaux/atmosphere.py)
  à `7787759c2c5a8730c58a19be151f544185358100`, droits en attente.

## Reproduction

Les [tests autonomes](../tests/test_m8_late_pressure_report.py) utilisent
des pressions calculées à la main et isolent les contrôles de provenance,
de volume, de configuration et d’ancienneté. L’[essai de référence](../scripts/check_m8_late_pressure_report.py)
rejoue le cas de bout en bout avec le vrai fournisseur et les vrais
consommateurs. Il vérifie d’abord les deux pressions indépendantes à
10⁻¹⁴ près en relatif.

```sh
python3 -S -m unittest discover -s tests -p test_m8_late_pressure_report.py -v
python3 -S scripts/check_doc_examples.py docs/M8_CONSTAT_TARDIF_C05M.md
git fetch origin refs/pull/43/head
python3 -I -S scripts/check_m8_late_pressure_report.py
python3.13 -I -S scripts/check_m8_late_pressure_report.py
```

**[R] Prochaine vérification bornée.** Éprouver une configuration qui
revient à 2 m³ avec une nouvelle référence, pour vérifier qu’un ancien
constat de 2 m³ ne redevient pas applicable.
