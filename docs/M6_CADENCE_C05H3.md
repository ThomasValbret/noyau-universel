# M6 — Cadence déclarée et changement de taux avec C05h.3

**[D] M6/v1, contrat et essais hors paquet. Droits en attente.** Le front M
propose à F03, F06 et à la coordination de vérifier une seule opération de
la [réserve #43](https://github.com/ThomasValbret/noyau-universel/pull/43),
`capability_fields.resolve`. Le fournisseur reste dans la réserve.

## Besoin et périmètre

**Exemple conceptuel, non simulé.** Dans un atelier de tissage, une machine
fonctionne à cadence réduite en attendant une intervention. Le responsable
peut aussi déclarer une cadence nulle. Remettre ensuite le réglage nominal
demande une nouvelle décision datée. Les rangs déjà tissés restent acquis.

Le cas [U09](https://app.notion.com/p/44470f92670b81d9963fe09480589e62)
demande de poursuivre un travail à rendement réduit. [F03.C](families/F03-matiere.md)
distingue définition et capacités individuelles. [F06](families/F06-processus.md)
dispose déjà du [changement de taux C05h.3](C05H_TRAVAIL_VARIABLE.md).
Il reçoit un taux entier choisi par l’hôte et ne départage aucune fiche
nominale et locale. Dans la réserve, les locaux constructibles emploient
des champs déclarés, les travaux et réparations reçoivent un taux lors
de leur création. Aucun de ces raccords ne prépare ce changement daté
sur une activité en cours.

L’[adaptateur](../examples/m6_rate.py) relie les deux contrats sans
diagnostiquer de panne. Il ne traduit pas l’estimation d’usure de
[M4](M4_USURE_C05M.md) en rendement. Seul l’hôte choisit le réglage,
l’occurrence et la date. Aucune modification du paquet ni des clients.

## Provenance

- [Source historique](https://github.com/ThomasValbret/Le-vaisseau/blob/9edb7fc67ac38aed5c372ccbd10f91a5c9b2c6fe/chantier/capacites3d.py#L50-L109),
  `chantier/capacites3d.py`, fonctions `valider` et `fiche`. Blob amont
  `52d394536282d2afaf36b1516222c7144d4e602a` identique à la copie F03.
  Lecture seule. La fiche historique incorpore rôles, équipements,
  modifications et effets propres au client. Aucune équivalence avec
  l’ensemble de cette fiche n’est revendiquée.
- [Index F03](https://github.com/ThomasValbret/noyau-universel/blob/7787759c2c5a8730c58a19be151f544185358100/inventaire/f03_matiere/index.json#L94-L115)
  et [opérateur réduit](https://github.com/ThomasValbret/noyau-universel/blob/7787759c2c5a8730c58a19be151f544185358100/inventaire/f03_matiere/capability_fields.py#L55-L65)
  à `7787759c2c5a8730c58a19be151f544185358100`, blob
  `09eeb48e7ea2279c3cbd788c4c689dbc069c2fa5`. La comparaison locale utilise
  `Field` pour déclarer le schéma de `resolve`, `inventaire.numeric`
  et la bibliothèque standard. Seul le champ numérique `rate` est étudié.
- **[O]** Statut `reserve_not_core`. [D12](DECISIONS.md) laisse les droits
  ouverts. Aucun choix de licence ni reprise du calcul dans M6.

## Note de passage — M vers F03, F06 et coordination

**[Déc* — LOGICAL_DELEGATION]** Profil local proposé pour l’exemple.
Les valeurs illustratives ne sont pas des mesures de productivité.

| Objet | Contrat M6/v1 |
| --- | --- |
| Sens | `Rate(amount, unit, clock)` décrit des quanta de travail par tic. L’hôte fournit la base et un éventuel réglage de l’instance pour la même occurrence. Le fournisseur résout le champ. Zéro explicite l’emporte. L’absence de réglage dans une demande explicite sélectionne la base. Sans demande, rien ne change. |
| Unité et repère | Même unité nommée que `WorkDefinition.unit`, même horloge F01, époque et quantum compris. La date appartient à cette horloge. Aucun repère spatial ni conversion en secondes. Le libellé de champ ne convertit aucune grandeur. |
| Numérique | Entiers de 0 à 2⁵³ inclus avant toute conversion, y compris pour la base masquée. Au-delà, deux entiers consécutifs peuvent se confondre en binaire64. Sortie attendue, un flottant entier fini de ce domaine. Tolérance nulle, aucun arrondi, booléens exclus. Les bornes de dates et de travail de C05h restent applicables. |
| Temps et validité | À la frontière demandée, C05h règle les jalons dus sous l’ancien taux dans l’ordre des étapes. La fin du travail prime. Sinon le taux adopté vaut pour la suite, jusqu’au prochain changement. Une cadence nulle laisse le mode actif sans échéance et conserve le reliquat réservé. Aucune fréquence imposée. |
| Autorité | L’hôte lie la déclaration au bon équipement et revalide sa fraîcheur avant publication. Le moteur `WorkActivity` suit le travail. Seul le propriétaire composé `ResourceActivity` publie ensemble activité, ressources et effets par adoption explicite de `commit(plan)`. M6 renvoie un `ResourceActivityPlan`, sans engagement. Les règles d’effet fournies doivent rester pures. |
| Refus | Fournisseur absent ⇒ `LookupError`, sans repli sur la base. Type, unité, domaine, horloge ou date invalides ⇒ exception. Les erreurs du fournisseur remontent. Un refus de budget ou de jalon laisse le propriétaire intact, sans date, taux ou débit partiel. Une proposition issue d’un ancien état est rejetée. |
| Reprise | Aucun état durable M6. Après restauration par l’hôte, repartir du propriétaire cohérent courant, retrouver l’occurrence et la déclaration valide, puis préparer à nouveau si nécessaire. Ne pas rejouer un coût acquis ni réutiliser un ancien plan. Aucune reprise durable composée testée ici. |
| Versions éprouvées | C05h.3 sur `main` à `88e768e52acc430ee102102300060f9a76f1b38b`, paquet expérimental 0.1.0a34. Réserve épinglée ci-dessus. Aucun besoin de groupe C05h.4, de M4 ou de rapport X/D. |

## Vérifications

Une lecture manuelle et le vrai consommateur, sans stock. À trois rangs
par tic pendant deux tics, six rangs sont acquis. À un rang par tic ensuite,
le douzième est prévu au tic huit.

```python
from examples.m6_rate import example

owner = example()
assert owner.activity.acquired == 6
assert owner.activity.rate == 1
assert owner.activity.next_event_at.ticks == 8
```

[Tests indépendants](../tests/test_m6_rate.py) avec doubles de la source,
travail, recettes et réservations réels. Les contrôles suivent aussi le
premier jalon au tic 3, le taux nul, le retour au nominal au tic 9 et le
dernier jalon au tic 12.

```sh
python3 -S -m examples.m6_rate
python3 -S -m unittest discover -s tests -p test_m6_rate.py -v
python3 -S scripts/check_doc_examples.py docs/M6_CADENCE_C05H3.md
python3 -m unittest discover -s tests -v
```

[Comparaison facultative hors CI](../scripts/check_m6_rate.py) avec les
quatre fichiers extraits temporairement des objets Git locaux. Cinq cas
littéraux indépendants sont confrontés à la résolution de la réserve,
puis au taux préparé dans C05h.3. Les autres contrôles couvrent les effets
acquis, le refus tardif et les limites numériques.

```sh
git fetch origin refs/pull/43/head
git cat-file -e 7787759c2c5a8730c58a19be151f544185358100^{commit}
python3 -I -S scripts/check_m6_rate.py
python3.13 -I -S scripts/check_m6_rate.py
```

**[R] Question de revue.** Conserver la limite exacte de 2⁵³ et le retour
au nominal uniquement sur demande explicite sans réglage local ? Aucun
blocage pour les autres fronts. Droits en attente avant admission du
fournisseur. Prochaine vérification proposée, écarter un réglage devenu
obsolète après remplacement du moyen avant adoption.
