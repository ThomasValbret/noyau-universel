# Profil technologique — Lost Humanity 2155

Genre : science-fiction spatiale. Univers : lost_humanity_2155. Activation volontaire.

Le sous-arbre `technologies/` est conservé intégralement, sans modification : 53 fichiers, 35 fichiers de données thématiques, configurations, catalogue, génération, conditions, recherche, monde et présentation. Source : ThomasValbret/Le-vaisseau @ 9edb7fc67ac38aed5c372ccbd10f91a5c9b2c6fe, arbre Git cfc20b60bc782e57f914e13a73128fd2a3fa84fb. L'arbre de destination a la même empreinte. Les règles et nombres sont les conventions du jeu d'origine, non des lois générales.

Exemple de consultation du catalogue depuis la racine du dépôt :

```python
from inventaire.f08_information.profils.lost_humanity_2155.technologies.catalogue import TECHNOS
from inventaire.f08_information.profils.lost_humanity_2155.technologies.partie import Arbre
arbre = Arbre("exemple")
print(len(TECHNOS), len(arbre.requis))
```

Le module générique `prerequisites` est séparé et ne charge jamais ce catalogue. L'ensemble historique n'est pas encore adapté à toutes les interfaces du noyau ; les imports des écrans et de la carrière restent à examiner. Aucun arbre médiéval n'est inventé dans ce lot.
