"""Canned Wikipedia/Wikidata answers so tests and simulations never touch the network."""

PAGES = {
    "dog": {"title": "Dog", "url": "https://en.wikipedia.org/wiki/Dog", "description": "domesticated canine",
            "extract": "The dog is a domesticated descendant of the gray wolf. It is a mammal that barks.",
            "links": ["Gray wolf", "List of dog breeds", "Category:Dogs", "1758", "Cat", "Horse"],
            "wikidata": {"id": "Q144", "isa": ["domesticated animal", "mammal", "animal"], "country": []}},
    "horse": {"title": "Horse", "url": "https://en.wikipedia.org/wiki/Horse", "description": "domesticated four-legged mammal",
              "extract": "The horse is a domesticated, one-toed, hoofed mammal.",
              "wikidata": {"id": "Q726", "isa": ["mammal", "animal"]}},
    "cat": {"title": "Cat", "url": "https://en.wikipedia.org/wiki/Cat", "description": "small domesticated carnivorous mammal",
            "extract": "The cat is a small domesticated carnivorous mammal. Cats purr and have whiskers.",
            "wikidata": {"id": "Q146", "isa": ["mammal", "animal"]}},
    "paris": {"title": "Paris", "url": "https://en.wikipedia.org/wiki/Paris", "description": "capital city of France",
              "extract": "Paris is the capital and largest city of France. It is on the river Seine.",
              "wikidata": {"id": "Q90", "isa": ["city", "capital"], "country": ["france"], "capital_of": ["france"]}},
    "sun": {"title": "Sun", "url": "https://en.wikipedia.org/wiki/Sun", "description": "star at the centre of the Solar System",
            "extract": "The Sun is the star at the center of the Solar System. It is a hot ball of plasma.",
            "links": ["Mars", "Water", "Star"],
            "wikidata": {"id": "Q525", "isa": ["G-type main-sequence star", "star"]}},
    "beatles": {"title": "The Beatles", "url": "https://en.wikipedia.org/wiki/The_Beatles", "description": "English rock band",
                "extract": "The Beatles were an English rock band formed in Liverpool in 1960. They played guitar music.",
                "wikidata": {"id": "Q1299", "isa": ["musical group", "band"], "country": ["united kingdom"]}},
    "albert einstein": {"title": "Albert Einstein", "url": "https://en.wikipedia.org/wiki/Albert_Einstein",
                        "description": "German-born theoretical physicist",
                        "extract": "Albert Einstein was a German-born theoretical physicist.",
                        "wikidata": {"id": "Q937", "isa": ["human"], "birth_year": 1879, "birthplace": ["ulm"],
                                     "citizenship": ["germany", "switzerland"]}},
    "michael jackson": {"title": "Michael Jackson", "url": "https://en.wikipedia.org/wiki/Michael_Jackson",
                        "description": "American singer, songwriter and dancer (1958-2009)",
                        "extract": "Michael Jackson was an American singer, songwriter and dancer.",
                        "wikidata": {"id": "Q2831", "isa": ["human"], "birth_year": 1958}},
    "mars": {"title": "Mars", "url": "https://en.wikipedia.org/wiki/Mars", "description": "fourth planet from the Sun",
             "extract": "Mars is the fourth planet from the Sun. It is a dusty, cold desert world with Olympus Mons.",
             "links": ["Olympus Mons", "Sun", "Planet"]},
    "olympus mons": {"title": "Olympus Mons", "url": "https://en.wikipedia.org/wiki/Olympus_Mons",
                     "description": "large shield volcano on Mars",
                     "extract": "Olympus Mons is a very large shield volcano on the planet Mars.",
                     "links": ["Mars", "Volcano"]},
    "water": {"title": "Water", "url": "https://en.wikipedia.org/wiki/Water", "description": "chemical compound",
              "extract": "Water is an inorganic compound. At sea level water boils at 100 degrees Celsius.",
              "wikidata": {"id": "Q283", "isa": ["chemical compound"]}},
    "liverpool": {"title": "Liverpool", "url": "https://en.wikipedia.org/wiki/Liverpool", "description": "city in England",
                  "extract": "Liverpool is a port city in Merseyside, England.",
                  "wikidata": {"id": "Q24826", "isa": ["city"], "country": ["united kingdom"]}},
}

# a large synthetic encyclopedia for simulations: topic0 .. topicN
def synthetic(n=5000):
    pages = dict(PAGES)
    kinds = ["animal", "city", "planet", "song", "tree", "machine", "river", "book", "food", "star"]
    for i in range(n):
        k = kinds[i % len(kinds)]
        pages["thing%d" % i] = {"title": "Thing%d" % i, "url": "https://en.wikipedia.org/wiki/Thing%d" % i,
                                "description": "a kind of %s" % k,
                                "extract": "Thing%d is a %s. It is red and very old." % (i, k),
                                "wikidata": {"id": "Q%d" % (100000 + i), "isa": [k]},
                                "links": ["Thing%d" % ((i + 1) % n), "Thing%d" % ((i * 7 + 3) % n)]}
    return pages
