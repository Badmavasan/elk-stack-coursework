#!/usr/bin/env python3
"""Generate the Lab 1 movies dataset (deterministic, seed=42).

Produces movies.ndjson: one plain JSON document per line (NOT bulk format --
turning this into _bulk format is part of the lab).
Run: python3 generate_movies.py
"""
import json
import random

random.seed(42)
N = 10_000

ADJECTIVES = ["Last", "Dark", "Silent", "Broken", "Hidden", "Lost", "Final",
              "Golden", "Crimson", "Frozen", "Burning", "Endless", "Savage",
              "Gentle", "Electric", "Midnight", "Ancient", "Perfect"]
NOUNS = ["Night", "City", "River", "Sky", "Garden", "Empire", "Road", "Storm",
         "Mirror", "Shadow", "Voyage", "Signal", "Harvest", "Kingdom", "Echo",
         "Machine", "Island", "Train"]
PLACES = ["Tokyo", "Paris", "Mars", "Cairo", "Berlin", "Nowhere", "Atlantis",
          "Brooklyn", "Shanghai", "Lisbon"]

GENRES = ["Action", "Comedy", "Drama", "Horror", "Romance", "Thriller",
          "Science Fiction", "Film Noir", "Documentary", "Animation",
          "Fantasy", "Crime", "Adventure", "Mystery", "Western", "War"]

COUNTRIES = ["US", "FR", "GB", "JP", "DE", "KR", "IN", "IT", "ES", "CA"]

SUBJECTS = ["a detective", "an alien", "a robot", "a vampire", "a soldier",
            "a scientist", "a thief", "a ghost", "an orphan", "a pilot",
            "a hacker", "a queen", "a monster", "a stranger"]
ACTIONS = ["falls in love with", "hunts", "betrays", "rescues", "discovers",
           "escapes from", "teams up with", "loses", "awakens", "confronts"]
OBJECTS = ["a space station", "a lost city", "an ancient curse", "a serial killer",
           "a hidden treasure", "a parallel world", "a war machine",
           "a royal family", "a haunted house", "a secret laboratory",
           "an alien invasion", "a doomed expedition"]
TWISTS = ["before the war ends", "on the edge of space", "in the streets of Paris",
          "during one endless night", "against all odds", "to save humanity",
          "with no memory of the past", "under a blood red moon"]

ACCENTED_TITLES = ["Amélie of Montmartre", "Léon the Quiet", "La Fête Sauvage",
                   "El Niño Perdido", "Château Noir", "Crème de Minuit",
                   "Señorita Cósmica", "Über die Brücke", "Nausicaä Rising",
                   "Fée Électrique", "Alizée in Winter", "Père et Fils",
                   "São Paulo Nights", "Zoë and the Machine", "René's Last Case",
                   "Måns of the North", "Cañon del Diablo", "Été Meurtrier",
                   "Björn the Brave", "Niña of the Storm"]


def make_title(i: int) -> str:
    style = random.random()
    if style < 0.4:
        return f"The {random.choice(ADJECTIVES)} {random.choice(NOUNS)}"
    if style < 0.7:
        return f"{random.choice(NOUNS)} of {random.choice(PLACES)}"
    if style < 0.85:
        return f"{random.choice(ADJECTIVES)} {random.choice(NOUNS)} {random.randint(2, 4)}"
    return f"{random.choice(NOUNS)} {random.choice(ADJECTIVES).lower()} {random.choice(NOUNS)}"


def make_description() -> str:
    return (f"{random.choice(SUBJECTS).capitalize()} {random.choice(ACTIONS)} "
            f"{random.choice(OBJECTS)} {random.choice(TWISTS)}.")


def main() -> None:
    docs = []
    for i in range(N):
        year = int(random.triangular(1950, 2025, 2005))
        month = random.randint(1, 12)
        day = random.randint(1, 28)
        n_genres = random.choices([1, 2, 3], weights=[5, 4, 1])[0]
        genres = random.sample(GENRES, n_genres)
        rating = round(random.triangular(1.0, 9.9, 6.6), 1)
        votes = int(10 ** random.uniform(1, 6))
        revenue = 0 if random.random() < 0.15 else int(10 ** random.uniform(5, 9.35))
        title = (ACCENTED_TITLES[(i // 500) % len(ACCENTED_TITLES)]
                 if i % 500 == 0 else make_title(i))
        docs.append({
            "title": title,
            "description": make_description(),
            "genres": genres,
            "year": year,
            "released": f"{year:04d}-{month:02d}-{day:02d}",
            "rating": rating,
            "votes": votes,
            "revenue": revenue,
            "country": random.choice(COUNTRIES),
            "runtime": int(random.triangular(60, 220, 105)),
        })

    with open("movies.ndjson", "w", encoding="utf-8") as f:
        for d in docs:
            f.write(json.dumps(d, ensure_ascii=False) + "\n")
    print(f"wrote {len(docs)} documents to movies.ndjson")


if __name__ == "__main__":
    main()
