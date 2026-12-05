"""Best-effort film artwork and links using ranked approximate IMDb matches."""
import json
import re
import unicodedata
from difflib import SequenceMatcher
from urllib.parse import quote, urlencode, urlparse
from urllib.request import Request, urlopen

def normalize(value):
    value=unicodedata.normalize('NFKD',value.casefold())
    return ''.join(c for c in value if c.isalnum() and not unicodedata.combining(c))

def similarity(a,b):
    a,b=normalize(a),normalize(b)
    if not a or not b: return 0.0
    if a==b: return 1.0
    return SequenceMatcher(None,a,b,autojunk=False).ratio()

def resolve(title, year):
    names=[x.strip() for x in title.split('/') if x.strip()] or [title]
    # Parentheses frequently contain an alternate title or festival label.
    aliases=list(dict.fromkeys(names+[re.sub(r'\s*\([^)]*\)','',n).strip() for n in names]))
    query=names[0]+(' '+year if year else '')
    fallback={'imdb':'https://www.imdb.com/find/?'+urlencode({'q':query,'s':'tt'}),
              'letterboxd':'https://letterboxd.com/search/films/'+quote(query,safe='')+'/',
              'poster':'','matched':False}
    expected=int(year) if str(year).isdigit() else None
    matches={}
    for name in aliases[:4]:
        if not name: continue
        for term in dict.fromkeys([name+(' '+year if year else ''),name]):
            try:
                url='https://v3.sg.media-imdb.com/suggestion/x/'+quote(term,safe='')+'.json'
                with urlopen(Request(url,headers={'User-Agent':'IFFKPlanner/1.0','Accept':'application/json'}),timeout=3) as response:
                    candidates=json.load(response).get('d',[])
            except (OSError,ValueError,TypeError):
                continue
            for item in candidates:
                ident=str(item.get('id',''))
                if not re.fullmatch(r'tt\d+',ident) or item.get('qid','') in ('tvSeries','tvEpisode','tvMiniSeries','videoGame','tvSpecial'): continue
                actual=item.get('y')
                delta=abs(expected-actual) if expected is not None and isinstance(actual,int) else None
                sim=max(similarity(n,str(item.get('l',''))) for n in aliases)
                # Allow spelling/title variants and up to two years of festival/release discrepancy.
                if delta is not None and delta>2: continue
                if sim < (0.80 if delta==0 else 0.90): continue
                if len(normalize(name))<=4 and sim<1: continue
                score=sim*0.75+(0.25 if delta==0 else 0.16 if delta==1 else 0.10 if delta==2 else 0.03)
                if ident not in matches or score>matches[ident][0]:
                    matches[ident]=(score,item)
            # A unique exact title/year result is strong enough to stop.
            strong=[v for v in matches.values() if v[0]>=0.999]
            if len(strong)==1: break
        if len([v for v in matches.values() if v[0]>=0.999])==1: break
    if not matches: return fallback
    ranked=sorted(matches.items(),key=lambda x:x[1][0],reverse=True)
    ident,(score,item)=ranked[0]
    # Similarity is sufficient; genuinely ambiguous near-ties retain search links.
    if len(ranked)>1 and score-ranked[1][1][0]<0.035: return fallback
    poster=(item.get('i') or {}).get('imageUrl','')
    parsed=urlparse(poster)
    if parsed.scheme!='https' or parsed.hostname not in ('m.media-amazon.com','ia.media-imdb.com'): poster=''
    return {'imdb':'https://www.imdb.com/title/'+ident+'/',
            'letterboxd':'https://letterboxd.com/imdb/'+ident+'/',
            'poster':poster,'matched':True}
