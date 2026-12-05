"""Best-effort film artwork and links; never assign an ambiguous IMDb ID."""
import json
import re
import unicodedata
from urllib.parse import quote, urlencode, urlparse
from urllib.request import Request, urlopen

def normalize(value):
    return ''.join(c for c in unicodedata.normalize('NFKD', value.casefold()) if c.isalnum() and not unicodedata.combining(c))

def resolve(title, year):
    names=[x.strip() for x in title.split('/') if x.strip()]
    primary=names[0] if names else title
    query=primary+(' '+year if year else '')
    fallback={'imdb':'https://www.imdb.com/find/?'+urlencode({'q':query,'s':'tt'}),
              'letterboxd':'https://letterboxd.com/search/films/'+quote(query,safe='')+'/',
              'poster':'','matched':False}
    if not year: return fallback
    aliases={normalize(n) for n in names}
    for name in names[:2]:
        try:
            url='https://v3.sg.media-imdb.com/suggestion/x/'+quote(name,safe='')+'.json'
            with urlopen(Request(url,headers={'User-Agent':'IFFKPlanner/1.0','Accept':'application/json'}),timeout=3) as response:
                candidates=json.load(response).get('d',[])
        except (OSError, ValueError, TypeError):
            continue
        matches={item['id']:item for item in candidates
                 if re.fullmatch(r'tt\d+',str(item.get('id','')))
                 and str(item.get('y',''))==year
                 and normalize(str(item.get('l',''))) in aliases
                 and item.get('qid','') not in ('tvSeries','tvEpisode','tvMiniSeries','videoGame')}
        if len(matches)!=1: continue
        ident,item=next(iter(matches.items()))
        poster=item.get('i',{}).get('imageUrl','')
        parsed=urlparse(poster)
        if parsed.scheme!='https' or parsed.hostname not in ('m.media-amazon.com','ia.media-imdb.com'): poster=''
        return {'imdb':'https://www.imdb.com/title/'+ident+'/',
                'letterboxd':'https://letterboxd.com/imdb/'+ident+'/',
                'poster':poster,'matched':True}
    return fallback
