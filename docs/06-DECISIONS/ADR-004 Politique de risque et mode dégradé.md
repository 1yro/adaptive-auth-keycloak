# ADR-004 Politique de risque et mode dégradé

- Statut : **Acceptée** par l'étudiant (2026-12-01) ; les poids et seuils restent des hypothèses
- Décision : score additif explicable à quatre niveaux ; blocage seulement avec un indice d'attaque (S7 ou S8) ; pas d'enrôlement MFA pendant une connexion risquée ; moteur indisponible => niveau « élevé ».
- Alternatives au repli : laisser passer (disponible mais contournable en saturant le moteur) ; tout refuser (sûr mais une panne bloque tout le monde). Exiger la MFA est le compromis ; les comptes sans second facteur sont alors refusés.
- Alternative au score : modèle statistique ou apprentissage (voir [[État de l'art]]), écarté d'abord faute de données réelles et pour l'explicabilité.
- Conséquences : poids arbitraires au départ, donc à évaluer.

Détail : [[Moteur de risque]].
