"""Générateur pseudo-aléatoire reproductible d'une version de Python à l'autre.

Seule `random.Random.random()` est utilisée (algorithme Mersenne Twister, stable) : les méthodes
dérivées de la bibliothèque (`choice`, `shuffle`, `sample`, `randrange`) ont changé entre versions
et ne garantiraient pas les mêmes jeux de données.
"""

import math
import random


class Rand:
    def __init__(self, seed: int):
        self._random = random.Random(seed)

    def u(self) -> float:
        return self._random.random()

    def below(self, n: int) -> int:
        """Entier de 0 à n-1."""
        return int(self.u() * n)

    def between(self, low: int, high: int) -> int:
        """Entier de low à high inclus."""
        return low + self.below(high - low + 1)

    def uniform(self, low: float, high: float) -> float:
        return low + (high - low) * self.u()

    def chance(self, probability: float) -> bool:
        return self.u() < probability

    def pick(self, items):
        return items[self.below(len(items))]

    def weighted(self, pairs):
        """pairs : [(valeur, poids)] ; poids positifs, normalisés ici."""
        total = sum(weight for _, weight in pairs)
        threshold = self.u() * total
        running = 0.0
        for value, weight in pairs:
            running += weight
            if threshold < running:
                return value
        return pairs[-1][0]

    def poisson(self, mean: float) -> int:
        """Loi de Poisson par la méthode de Knuth (moyennes faibles)."""
        limit, product, count = math.exp(-mean), 1.0, 0
        while True:
            product *= self.u()
            if product <= limit:
                return count
            count += 1

    def shuffled(self, items):
        """Copie mélangée (Fisher-Yates)."""
        result = list(items)
        for index in range(len(result) - 1, 0, -1):
            other = self.below(index + 1)
            result[index], result[other] = result[other], result[index]
        return result

    def sample(self, items, count):
        return self.shuffled(items)[:count]
