"""Moteur de risque : calcule un niveau de risque explicable pour une tentative de connexion.

Le score est une somme heuristique de signaux pondérés, pas une probabilité (ADR-004).
Le cœur (policy, model, signals, engine, geo, reputation, useragent, pseudonym, store)
n'utilise que la bibliothèque standard.
"""
