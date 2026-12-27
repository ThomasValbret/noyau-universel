# F04.H — Orbites et trajets simplifiés

**API Python expérimentale, modèle `single-parent-ellipse/v1`.** Cette brique répond à deux questions : où se trouve chaque astre à une date donnée, et quelle poussée faut-il pour aller de l’un à l’autre en une durée donnée ?

**Ce n’est pas un problème à N corps.** Chaque corps suit une ellipse fixe autour d’un seul parent. Sa position est une formule de la date : aucun pas de simulation, aucune attraction mutuelle, aucune erreur qui s’accumule.

[`noyau.orbits`](../noyau/orbits.py) n’importe aucune autre brique. [`noyau.trips`](../noyau/trips.py) n’importe que `noyau.orbits`. Les deux sont facultatifs et relèvent de [F04.H](families/F04-dynamique.md). Ils ne fournissent ni astre, ni moteur, ni calendrier : l’hôte apporte ces valeurs.

## 1. Les valeurs

Les unités sont le mètre, la seconde, le radian et le m³/s² pour `mu` (constante de gravitation × masse). Une date est un nombre de secondes depuis une origine choisie par l’hôte.

| Valeur | Champs | Sens |
| --- | --- | --- |
| `Orbit` | `radius`, `phase`, `eccentricity`, `inclination`, `node`, `periapsis` | Ellipse en trois dimensions ; seul `radius` (demi-grand axe) est obligatoire |
| `Body` | `id`, `mu`, `parent`, `orbit` | Étoile, planète, lune, station ; `mu` vaut zéro pour ce qui n’attire rien |
| `OrbitalSystem` | `bodies` | Arbre immuable avec une seule racine ; il ne contient pas de date courante |
| `State` | `position`, `velocity` | Vecteurs à trois composantes |
| `Trip` | durées, vitesses à fournir, `push_seconds`, `feasible`, … | Proposition de trajet ; elle ne déplace rien et ne consomme rien |

## 2. Lire une position

```python
from noyau.orbits import Body, Orbit, OrbitalSystem

DAY = 86_400
system = OrbitalSystem((
    Body("star", 1.327e20),
    Body("home", 3.986e14, "star", Orbit(1.496e11)),
    Body("red", 4.283e13, "star", Orbit(2.279e11, phase=0.773)),
    Body("moon", 4.90e12, "home", Orbit(3.844e8, phase=2.0)),
    Body("home port", 0, "home", Orbit(6.778e6)),
    Body("moon port", 0, "moon", Orbit(1.84e6)),
))
assert round(system.period("home") / DAY) == 365
assert system.state("moon", 40 * DAY) == system.state("moon", 40 * DAY)
assert abs(system.distance("home", "moon", 40 * DAY) - 3.844e8) < 1e4
```

La position d’une lune est celle de sa planète plus la sienne autour d’elle. `state(..., around="home")` donne la position relative à un ancêtre.

## 3. Prévoir un trajet

`plan_trip` reçoit la date de départ, la durée voulue et l’accélération du vaisseau. Trois modèles sont proposés :

| Modèle | Ce qu’il calcule | Quand l’utiliser |
| --- | --- | --- |
| `arc` (par défaut) | Un vol sans moteur autour du seul astre commun, entre deux poussées instantanées. Sortir d’un puits de gravité ou y entrer est ajouté au prix. | Poussées courtes devant le trajet |
| `continuous` | Moteur allumé **tout le voyage** : une poussée constante pendant la première moitié, une autre pendant la seconde, sous l’attraction du seul astre commun. | Moteur faible et endurant, comme un ionique |
| `straight` | Poussée constante, élan conservé, puis poussée d’arrivée. **L’attraction est ignorée.** | Accélération bien plus forte que l’attraction de l’astre commun |

```python
from noyau.orbits import Body, Orbit, OrbitalSystem
from noyau.trips import fastest_trip, plan_trip, propellant

DAY = 86_400
system = OrbitalSystem((
    Body("star", 1.327e20),
    Body("home", 3.986e14, "star", Orbit(1.496e11)),
    Body("red", 4.283e13, "star", Orbit(2.279e11, phase=0.773)),
    Body("moon", 4.90e12, "home", Orbit(3.844e8, phase=2.0)),
    Body("home port", 0, "home", Orbit(6.778e6)),
    Body("moon port", 0, "moon", Orbit(1.84e6)),
))
trip = plan_trip(system, "home port", "moon port", 0, 5 * DAY, 5.0)
assert trip.around == "home" and trip.feasible
assert 3_000 < trip.departure_speed < 3_300

slow = plan_trip(system, "home", "red", 0, 259 * DAY, 0.01)
assert 5_500 < slow.total_speed < 5_700
assert not plan_trip(system, "home", "red", 0, 30 * DAY, 0.001).feasible

ion = fastest_trip(system, "home", "red", 0, 0.005, 60_000, shortest=50 * DAY,
                   longest=300 * DAY, trials=40, model="continuous")
assert 110 < ion.duration / DAY < 113 and ion.push_seconds == ion.duration

quick = fastest_trip(system, "home", "red", 0, 0.01, 12_000, shortest=20 * DAY, longest=400 * DAY)
assert quick.duration < slow.duration
assert 90 < propellant(100, 12_000, 18_000) < 100
```

- `departure_speed` et `arrival_speed` sont les changements de vitesse à fournir, en m/s.
- `push_seconds` est le temps de poussée à l’accélération donnée. `feasible` indique seulement qu’il tient dans la durée du trajet. En `continuous`, le moteur pousse pendant toute la durée, à la puissance juste nécessaire dans chaque moitié ; `feasible` indique qu’aucune moitié ne demande plus que l’accélération donnée. Le carburant, l’équipage et l’autorisation de partir appartiennent à l’hôte.
- `fastest_trip` essaie des durées dans l’intervalle fourni et rend la plus courte trouvée, ou `None`. Une fenêtre plus étroite que l’écart entre deux essais peut lui échapper ; `trials` resserre cet écart.
- `trip_state` donne la place du vaisseau pendant le trajet, pour l’afficher sur une carte. `coast` prolonge un vol sans moteur autour d’un astre.
- Un trajet relie deux corps qui tournent autour d’un astre commun. Pour partir d’une planète vers sa lune, il faut partir d’un corps placé en orbite autour de cette planète.

## 4. Ce que le modèle ne fait pas

- Pas de perturbation, de marée, de résonance, de point de Lagrange ni d’élan pris au passage d’une planète.
- En `arc`, moins d’un tour autour de l’astre commun, toujours dans le sens de déplacement du départ. Une destination qui tourne à l’envers coûte donc très cher.
- En `arc`, une orbite basse est comptée comme un cercle, et l’orientation de son plan est ignorée. Le passage de la planète à l’espace libre se fait en un point : `trip_state` part du centre de la planète, pas du port.
- En `continuous`, la direction de poussée est fixe dans chaque moitié. L’accélération demandée dépasse de moins de 5 % celle du meilleur vol dans les cas vérifiés. L’attraction de la planète de départ ou d’arrivée est ignorée : ce modèle convient à un vaisseau déjà dans l’espace, loin de sa planète. Pour certaines dates très défavorables, le calcul ne trouve rien et lève `NoTrip`.
- En `arc`, un moteur faible est jugé avec optimisme : une longue spirale coûte plus cher que deux poussées brèves. Plus `push_seconds` approche la durée, moins le prix est fiable.
- Aucun contrôle ne vérifie que le vol évite l’étoile ou une planète. L’hôte peut le faire avec `trip_state`.
- En face exacte de l’astre commun (demi-tour), un écart d’inclinaison entre les deux orbites rend l’`arc` très cher. C’est une propriété réelle d’un trajet en deux poussées ; quelques jours d’écart suffisent à l’éviter.
- Nombres flottants ordinaires : même résultat sur une même machine, sans promesse au dernier chiffre d’une plateforme à l’autre.

## 5. Preuves

[`tests/test_orbits.py`](../tests/test_orbits.py) compare la brique à des calculs indépendants :

- périodes de la Terre, de Mars et de la Lune ;
- transfert Terre-Mars de 259 jours, comparé à la formule classique (2,94 puis 2,65 km/s) ;
- orbite terrestre basse vers orbite lunaire basse : environ 3,1 puis 0,8 km/s ;
- orbites et 40 trajets tirés au hasard, en trois dimensions, face à une intégration numérique écrite dans les tests ; les passages très proches de l’astre n’y sont vérifiés que par la formule ;
- énergie conservée, y compris pour des ellipses très allongées ;
- poussée continue : Terre-Mars de 64 à 258 jours, comparé au vol le plus rapide possible calculé à part, et arrivée vérifiée par une autre méthode d’intégration ;
- poussée constante : vitesse = accélération × temps, et arrivée à la vitesse de l’astre visé.
