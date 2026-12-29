"""Mesure la pertinence de la recherche vectorielle sur des questions dont on connaît la réponse.

    python -m scripts.evaluate_rag

Aucune question ne contient le nom de l'ouverture : la recherche doit s'appuyer sur le contenu.
"""

from app.services.rag import search

QUESTIONS = [
    ("Pourquoi attaquer le cavalier c6 qui défend le pion e5 ?", "Partie espagnole"),
    ("Quelle ouverture vise la case f7 avec le fou en c4 ?", "Partie italienne"),
    ("Comment les noirs utilisent-ils la colonne c semi-ouverte ?", "Défense sicilienne"),
    ("Pourquoi le fou c8 est-il enfermé derrière le pion e6 ?", "Défense française"),
    ("Comment attaquer la base de la chaîne de pions en d4 ?", "Défense française"),
    ("Quelle défense prépare d5 avec c6 contre 1.e4 ?", "Défense Caro-Kann"),
    ("Est-ce grave de sortir la dame dès le deuxième coup ?", "Défense scandinave"),
    ("Peut-on garder le pion c4 après l'avoir pris ?", "Gambit dame"),
    ("Qu'est-ce que l'attaque de minorité ?", "Gambit dame"),
    ("Laisser le centre aux blancs puis attaquer leur roi avec f5 et g5", "Défense est-indienne"),
    ("Clouer le cavalier c3 pour contrôler la case e4", "Défense nimzo-indienne"),
    ("Contrôler d5 depuis l'aile avec g3 et Fg2", "Partie anglaise"),
    ("Jouer Ff4 avant e3 et former un triangle de pions", "Système de Londres"),
]


def main() -> None:
    first = top3 = 0
    for question, expected in QUESTIONS:
        found = [hit["opening"] for hit in search(question, k=3)]
        first += found[:1] == [expected]
        top3 += expected in found
        mark = "OK " if found[:1] == [expected] else ("~  " if expected in found else "NON")
        print(f"{mark} {question}\n      attendu : {expected} | trouvé : {', '.join(found)}")
    total = len(QUESTIONS)
    print(
        f"\nBonne ouverture en premier : {first}/{total}. Dans les trois premiers : {top3}/{total}."
    )


if __name__ == "__main__":
    main()
