"""Festival category names in the supplied Letterboxd list order.

Raw schedule codes remain unchanged. Ambiguous codes are normalized by
film identity where evidence is available; unrecognized codes stay visible.
"""
CATEGORY_NAMES = {
    "IC": "International Competition",
    "MCT": "Malayalam Cinema Today",
    "CD": "Critics Discovery",
    "ICN": "Indian Cinema Now",
    "SC": "Spirit of Cinema Award: Shahrbanoo Sadat",
    "PA": "Retrospective - Pedro Almodóvar",
    "AW": "The Year of Andrzej Wajda",
    "BK": "Centenary Screening: Buster Keaton's The General",
    "RC": "Restored Classics",
    "FW": "Festival Winners",
    "LTA": "Lifetime Achievement Award : Mohsen Makhmalbaf - The Metamorphoses of a Defiant Gaze",
    "SHE": "She Cinema: The Mnemonics of Liminality",
    "AFR": "Africa: Whispers of the Continent",
    "KS": "Kaleidoscope",
    "LA": "Latin America: Multiplicities in Flux",
    "MM": "The Makhmalbafs: A River of Images, A Sea of Dreams",
    "CFF": "Contemporary Filmmakers in Focus: Dan Wolman & Mahnaz Mohammadi",
    "ASS": "Aribam Shyam Sharma: The Alchemy of Light, Life and Melody",
    "ASEAN": "ASEAN: An Archipelago of Stories",
    "CF": "Country Focus : China",
    "PLUS": "IFFK+ : The NEXT Wave",
    "NE": "Films From North East – Curated by Parthajit Baruah",
    "AIC": "American Independent Cinema",
    "CS": "The Gaze of Becoming: Céline Sciamma",
    "WC": "World Cinema",
    "HOM": "Homage",
    "SS": "Special Screening",
    "RUS": "Russian Classics: The Eternal Within the Ephemeral",
    "AF": "Kinetic Reveries: Dreams Set in Animated Worlds",
    "HF": "Horror Flicks: Darkly Entertaining",
    "PN": "Birth Centernary Retrospective: An Era Called Prem Nazir",
    "AT": "Arabian Tales",
    "MK": "The Unfading Image of Her: Miss Kumari Retrospective",
    "JR": "Jury Films",
    "OF": "Opening Film",
    "Talk": "Talks"
}
ALIASES = {'WCCT':'WC','ICCT':'IC','MCCTT':'MCT','FCFTV':'FFV',
           'CCFTF':'CFF','CFFV':'CFF','RR':'RGR','LCAT':'LA',
           'LTAE':'LTA','PP':'PF','FG':'FF','PLT':'PLF'}
# The list's first page confirms these festival favourites, despite some
# screenings being printed/extracted as FF. The Girl in the Snow is not
# in that confirmed festival-favourites range.
FILM_OVERRIDES = {}

def codes_for(row):
    raw=row['category'].strip()
    if raw.casefold()=='talk': return ('Talk',)
    if row['film_id'] in FILM_OVERRIDES: return FILM_OVERRIDES[row['film_id']]
    code=ALIASES.get(raw.upper(),raw.upper())
    return (code,)

def assign_categories(records):
    memberships={}
    for row in records:
        memberships.setdefault(row['film_id'],set()).update(codes_for(row))
    order={code:i for i,code in enumerate(CATEGORY_NAMES)}
    for row in records:
        row['category_codes']=tuple(sorted(memberships[row['film_id']],key=lambda c:(order.get(c,999),c)))
        row['category_names']=tuple(CATEGORY_NAMES.get(c,'Unclassified ('+c+')') for c in row['category_codes'])
    return records

def matches(row, selected):
    return not selected or bool(set(selected).intersection(row['category_names']))
