"""Build a persistent film metadata catalogue and audit report.
Run: python audit_metadata.py
Existing confirmed matches are retained; use --refresh to recheck all films.
"""
import argparse
import csv
import os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from film_metadata import resolve

ROOT=Path(__file__).resolve().parent
FIELDS=['film_id','title','year','imdb_id','imdb_url','letterboxd_url','poster_url','match_status']
def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--refresh',action='store_true')
    args=parser.parse_args()
    catalogue=ROOT/'data/film_metadata.csv'
    films={}
    with (ROOT/'data/screenings.csv').open(encoding='utf-8',newline='') as f:
        for r in csv.DictReader(f):
            if r['category']!='Talk':
                films.setdefault(r['film_id'],[]).append(r)
    old={}
    if catalogue.exists():
        with catalogue.open(encoding='utf-8',newline='') as f:
            old={r['film_id']:r for r in csv.DictReader(f)}
    def audit(item):
        fid,group=item
        r=group[0]
        year=r['year'].split('.')[0]
        previous=old.get(fid,{})
        if not args.refresh and previous.get('match_status')=='matched' and previous.get('poster_url'):
            return previous
        result={}
        for title in dict.fromkeys(x['title'] for x in group):
            try: candidate=resolve(title,year)
            except Exception: continue
            if candidate.get('matched'):
                result=candidate
                if result.get('poster'): break
        if not result.get('matched') and previous.get('match_status')=='matched':
            return previous
        matched=bool(result.get('matched'))
        imdb=result.get('imdb','') if matched else ''
        return dict(film_id=fid,title=r['title'],year=year,
                    imdb_id=imdb.rstrip('/').split('/')[-1] if imdb else '',
                    imdb_url=imdb,letterboxd_url=result.get('letterboxd','') if matched else '',
                    poster_url=result.get('poster','') if matched else '',
                    match_status='matched' if matched else 'unmatched')
    with ThreadPoolExecutor(max_workers=4) as pool:
        rows=list(pool.map(audit,sorted(films.items())))
    def write(path,records,fields):
        tmp=path.with_suffix('.tmp')
        with tmp.open('w',encoding='utf-8',newline='') as f:
            writer=csv.DictWriter(f,fieldnames=fields)
            writer.writeheader();writer.writerows(records)
        os.replace(tmp,path)
    write(catalogue,rows,FIELDS)
    missing=[dict(r,missing_fields='; '.join(k for k in ('imdb_url','letterboxd_url','poster_url') if not r[k]))
             for r in rows if not all(r[k] for k in ('imdb_url','letterboxd_url','poster_url'))]
    write(ROOT/'data/metadata_audit.csv',missing,FIELDS+['missing_fields'])
    print(f'{len(rows)} films; {len(missing)} missing metadata; {sum(not r["poster_url"] for r in rows)} missing posters; {sum(not r["imdb_url"] for r in rows)} missing IMDb links; {sum(not r["letterboxd_url"] for r in rows)} missing Letterboxd links')
if __name__=='__main__':main()
