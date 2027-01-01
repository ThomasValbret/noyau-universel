# X2 — Parcours fourni et apport au point d’accès

[Déc* — LOGICAL_DELEGATION] Front X, premier profil local. [Coordination](FRONTS_ET_CONVERGENCES.md) · [X1](X1_APPORTS_ACTIVITES.md) · [Projection C00 proposée](https://github.com/ThomasValbret/noyau-universel/blob/fdceb7bbc50b6b4b70e3a1d01e28898c7eb97508/docs/X2_POSITION_ET_PROJECTION.md).

## Fiche de raccord

[R] Un acteur, un point d’accès et un parcours fourni. C04c.4 exécute
et contrôle les portions via C04c.3. X1 fournit l’activité d’apport
F06, son destinataire V et l’option F09.1. Le poste garde le stock
en portions. Le trajet ne transporte aucune quantité.

| Échange | Contrat proposé |
| --- | --- |
| Parcours et position | Étapes C04c.2 fournies par l’hôte. Même horloge F01, repère et unité métrique déclarés. La pose C04c.3 exécutée fait autorité. |
| Accès et admission | L’hôte déclare l’ouverture et le mandat. Arriver ne démarre pas le travail. Devant le poste, une commande autorisée peut réserver via F06. |
| Temps | Avance bornée par la cible, la date d’information extérieure, la fin réelle du trajet, le seuil V ou le jalon F06. Une avance spatiale refusée conserve sa date de départ. |
| Égalité | V règle l’intervalle. Ensuite, publier l’arrivée ou le jalon de travail selon la phase. Confirmer tout apport acquis avant d’appliquer un changement extérieur à ce tic. Le démarrage reste une commande distincte. |
| Publication | C04c prépare la portion avant toute évolution. X1 conserve sa publication du débit avec le transit et confirme ensuite chez V. Le profil publie la projection après adoption de la frontière, sans réémission d’un effet. |
| Passage à P | Projection datée en lecture seule. Position exécutée, dernière portion de déplacement validée, mode, action en cours et dernier apport confirmé. Les rapports de collision, ressources, propositions et diagnostics restent privés. |

## Cas d’acceptation

- Franchir une portion libre, puis bloquer la suivante. Vérifier la
  date atteinte, la pose, l’absence d’effet local et la reprise explicite.
- Annuler en route et conserver la position réellement atteinte.
- Changer l’accès avant l’arrivée, puis vérifier que présence, accès,
  permission et démarrage restent quatre faits distincts.
- Faire coïncider seuil V, arrivée et rendez-vous. Vérifier le départ du
  travail sur commande et la date du premier effet.
- Interrompre après un effet acquis. Confirmer le jalon inclusif avant
  fermeture au même tic, puis préserver l’acquis et libérer le reliquat.
- Exécuter script et agent avec les mêmes transitions physiques. Lire
  la projection sans faire avancer le monde.

## Exemple et contrat fourni à P

[O] Le [consommateur](../examples/x2_route_intake.py) est un hôte privé
sérialisé, sans rendu, avec un parcours actif à la fois et une tentative de travail.
`python3 -S -m examples.x2_route_intake` émet un document JSON projeté
pour les modes script et agent. Dans la fixture, les deux modes utilisent
le même parcours et le même stock local. Le trajet atteint le poste
au tic F01 4, où V entre dans le besoin. La commande démarre alors
l’activité. Les deux apports sont confirmés aux tics 5 et 8. Les tics,
mètres, portions et points sont des conventions d’essai. L’horloge
de la fixture identifie explicitement l’époque `x2:epoch`. Ses durées
s’expriment en tics, sans conversion en secondes.

**Exemple conceptuel.** Un opérateur suit un trajet fourni jusqu’au poste
d’apport. Le trajet peut rester bloqué au dernier point atteint. Lorsque
l’accès est ouvert et son mandat vérifié, l’opérateur peut lancer le
travail au poste. Si le premier apport est déjà confirmé lors d’une
fermeture, ce résultat reste consultable.

L’hôte autorise la lecture par P et transmet `Projection.to_wire()`
(`schema = "x2.projection"`, `version = 1`). Le contrat est celui de
l’exemple, avec un flux lié à cet acteur. Le point, son unité et son
repère sont des valeurs [C02a](C02A_ADRESSES_ET_INTERFACES.md). Les dates
sont des `Instant` F01, avec tics entiers sur l’horloge de l’hôte.
Le JSON suit les représentations exactes de ces valeurs.

| Champ | Sens et validité |
| --- | --- |
| `at` | Date logique effectivement atteinte. Une demande refusée peut rendre un changement de mode à la même date. |
| `position` | Point exécuté par C04c.3 sous admission C04c.4 à `at`. L’occupation est dérivée par C04c.4. |
| `portion` | Dernière portion mobile de la dernière avance de temps publiée, ou `null`. `start`, `finish`, `origin` et `destination` décrivent une seule portion linéaire effectivement contrôlée. P peut interpoler à l’intérieur de cet intervalle, fins comprises. Cette portion ne remplace ni la pose publiée ni les autres segments et n’autorise aucune extrapolation. |
| `mode` | `idle`, `travelling`, `blocked`, `arrived`, `working`, `completed`, `stopped` ou `cancelled`. `completed` attend la confirmation du dernier apport. |
| `action` | `travel` pendant un trajet actif ou bloqué, `intake` pendant le travail ou l’attente de confirmation, sinon `null`. |
| `result` | Dernier apport confirmé. `occurrence` est le `StableId` d’activité du transit F06 confirmé, `at` est la date F01 de son jalon et `credited_points` est le crédit en points fonctionnels, encodé en texte. `null` avant la première confirmation. Une annulation conserve le dernier résultat confirmé. |

Lire la projection n’avance aucun propriétaire. Elle exclut les contacts,
les identités d’obstacle, l’état d’accès et du mandat, le stock, le
transit et les diagnostics privés. La scène P associe l’identité de
l’acteur et le poste à ce flux local. Le port de commande distinct expose
`spatial_revision` à l’hôte. Un `expected_revision` périmé rend
`revision_conflict` avant tout démarrage. La révision décrit l’état
C04c.4 et le monde spatial. L’accès logique et le mandat sont relus à la
commande. P peut s’appuyer sur les données projetées
pour une présentation passive et obtenir les commandes autorisées
auprès de son propre raccord.

`stop_route(expected_revision=…)` arrête un trajet actif à la date
atteinte et publie le mode `stopped` avec une nouvelle révision spatiale.
La pose, le tic, la dernière portion parcourue et l’éventuel résultat
confirmé sont conservés. Le travail F06 et la réserve V gardent leurs
états. L’hôte refuse une révision obsolète (`revision_conflict`), un
arrêt hors trajet actif (`invalid_transition`) ou un transit en attente
(`pending_intake`). La commande ferme le trajet courant.
`cancel()` reste la commande qui publie `cancelled`.

Après `stopped`, l’hôte peut soumettre un nouveau parcours fourni avec
`depart_after_stop(steps, rule, expected_revision=…)`. Le port réutilise
l’admission C04c.4 depuis la pose et le tic courants. Le parcours doit
aboutir au même accès. Une révision obsolète, une destination étrangère,
un transit à confirmer ou un état autre que `stopped` empêchent la
publication. Une annulation reste définitive pour cette tentative.
L’adoption réussie publie le nouveau mode sans portion et conserve la
pose au tic de départ. Seule une avance ultérieure peut produire une
nouvelle portion validée. La tentative de travail reste distincte.

Le lecteur effectif [P #104](https://github.com/ThomasValbret/noyau-universel/pull/104)
attend aussi le contexte de sa scène. L’hôte peut lui fournir
`project_for_scene(access_id=…)`. La commande de démonstration accepte
`--scene-context` pour produire les mêmes vues avec les identités
`actor` et `access_id`, le point `access`, le `movement_mode` public,
`arrived_at` et la `revision` spatiale de lecture. La configuration
désigne l’accès. Cet export lit le même état déjà publié et n’exécute
aucun rendu. La révision seule n’autorise aucune commande.

## Note de passage aux propriétaires et à la coordination

- **Trajet et accès.** M5 adapte un chemin par canal vers un plan C04c.2
  prévisionnel. X2 accepte les étapes C04c.2 de l’hôte et engage le
  déplacement avec C04c.4 depuis la pose courante. Dans le
  [lot 07](https://github.com/ThomasValbret/noyau-universel/blob/221a6071108b2efb9f3c98cbb3e02f99791878bc/inventaire/LOT_07.md),
  les cellules de tout le trajet sont verrouillées et l’annulation
  conserve le dernier jalon discret. X2 réutilise le contrôle continu
  des portions C04c.4 sans verrouiller le trajet ni retenir une deuxième
  pose. Un arrêt en route conserve le point effectivement contrôlé.
  L’accès est un état local au poste, distinct des obstacles de trajet
  et de la permission de travailler. Les modules de réserve restent
  hors des dépendances d’exécution.
- **Commande.** L’hôte fournit les mêmes étapes de déplacement en script
  et en mode agent. Arriver au point valide la présence. La commande
  `start_work` vérifie l’accès et le mandat. Le script appelle X1
  directement. En mode agent, la politique F09.1 de X1 doit proposer à
  partir du signal V courant et divulgué. Les deux modes utilisent la
  même admission F06, avec réservation au poste. Une fermeture pendant
  un travail commencé annule le reliquat. Rouvrir l’accès ne relance
  pas une tentative close.
- **Dates et publication.** L’hôte utilise `advance(target, external=...)`
  pour s’arrêter à un rendez-vous. La date retournée fait foi. Sur un
  refus C04c.4, la portion n’est pas adoptée et V et F06 restent à la
  dernière date atteinte. L’hôte peut corriger l’environnement à cette
  date via `set_world` et demander une nouvelle avance ou annuler.
  Sur une portion possible, le plan spatial reste privé pendant la
  progression X1. La plus proche échéance V ou F06 est comprise dans
  la date préparée. À la frontière, V règle l’intervalle et le seuil,
  puis l’hôte publie l’arrivée en phase de trajet ou traite le jalon
  inclusif en phase de travail. Cette distinction exclut un jalon de
  travail pendant un déplacement. Le plan spatial est adopté par son
  propriétaire et l’occupation suit sa pose. Aucun gel ou préfixe
  implicite pour atteindre une date refusée.
- **Effet et reprise locale.** Le débit F06 et le transit sont publiés
  ensemble par X1. La confirmation explicite rend l’apport visible
  chez V et dans la projection. Un refus de confirmation conserve le
  transit et le coût acquis, avec le budget de réessai X1. Le profil
  exige cette confirmation avant la fermeture, l’annulation ou
  l’information extérieure à date égale. L’annulation libère le solde
  réservé, avec les acquis confirmés intacts. L’hôte sérialise chaque
  commande et la projection se lit entre commandes. Les erreurs des
  partenaires remontent à l’hôte. Aucun rechargement X2 ni garantie de
  transaction distribuée, d’écrivains concurrents ou de panne matérielle.

## Vérification et périmètre

[Reçu et SHAs partenaires](../receipts/x2-parcours-et-apport-2027-01-01.json).
Les cas d’acceptation emploient les vrais propriétaires. Aucun changement
dans le paquet X1 ni dans ses reçus. La [remise des variantes X1](https://github.com/ThomasValbret/noyau-universel/pull/100)
identifie les PR ouvertes et leurs preuves pour revue par la coordination.

Depuis la racine du dépôt, Linux et Python 3.12 ou 3.13.

```bash
set -eo pipefail
for py in python3.12 python3.13; do
  "$py" -S -m examples.x2_route_intake
  PYTHONPATH=tests "$py" -S -m unittest tests/test_x2_route_intake.py \
    tests/test_route*.py tests/test_locomotion*.py tests/test_intake*.py \
    tests/test_functional_reserve.py tests/test_decisions*.py tests/test_resource_activities.py
done
```

Suite complète par version avec `python -m unittest discover -s tests -v`.
La CI du dépôt vérifie aussi la fenêtre native et l’export SVG.
En archive composée avec P #104, ce passage utilise le producteur
réel et le lecteur P. Le montage épinglé est décrit dans le reçu.

```bash
python3 -S -m examples.x2_route_intake --scene-context > /tmp/x2-views.json
python3 -S -c 'import json,sys; print(json.dumps(json.load(sys.stdin)["script"][0]))' \
  < /tmp/x2-views.json > /tmp/x2-arrival.json
python3 -S -m applications.front_p --projection /tmp/x2-arrival.json --svg /tmp/x2-arrival.svg
```

Le prochain contrôle borné est la lecture en continu des portions
validées par P sans émission de commandes métier.
