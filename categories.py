"""Festival category names in the supplied Letterboxd list order.

Raw schedule codes remain unchanged. Ambiguous codes are normalized by
film identity where evidence is available; unrecognized codes stay visible.
"""
CATEGORY_NAMES = {
    'IC':'International Competition',
    'ICN':'Indian Cinema Now',
    'FFV':'Festival Favourites',
    'CF':'Country Focus: Vietnam',
    'SC':'Spirit of Cinema',
    'KS':'Kaleidoscope',
    'MCT':'Malayalam Cinema Today',
    'CFF':'Contemporary Filmmaker in Focus: Garin Nugroho',
    'RGR':'Ritwik Ghatak Centenary',
    'SM':'Retrospective - Saeed Mirza',
    'YCF':'Retrospective - Youssef Chahine',
    'AF':'Signatures In Motion',
    'SCF':'The Suvarna Legacy: Suvarna Chakoram',
    'HOM':'Homage',
    'OF':'Opening Film',
    'LTA':"The Global Griot: Sissako's Cinematic Journey",
    'WC':'World Cinema',
    'PF':'Palestine Films',
    'FF':'Female Gaze',
    'SS':'Special Screening',
    'MS':'Midnight Screening',
    'JF':'Jury Films',
    'LA':'Viva el Cine: Latin American Films',
    'PL':'Pablo Larraín',
    'PLF':'Past LTA',
    'CR':'Celebrating Rajeevnath',
    'RC':'Restored Classics',
    'Talk':'Talks',
}
ALIASES = {'WCCT':'WC','ICCT':'IC','MCCTT':'MCT','FCFTV':'FFV',
           'CCFTF':'CFF','CFFV':'CFF','RR':'RGR','LCAT':'LA',
           'LTAE':'LTA','PP':'PF','FG':'FF','PLT':'PLF'}
# The list's first page confirms these festival favourites, despite some
# screenings being printed/extracted as FF. The Girl in the Snow is not
# in that confirmed festival-favourites range.
FILM_OVERRIDES = {'f036':('FFV',), 'f039':('FFV',), 'f150':('FFV',),
                  'f167':('FF',), 'f011':('OF','PF')}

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
