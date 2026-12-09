"""One-time Letterboxd metadata and poster importer. Run from the repository root.
Install dependencies: python -m pip install requests beautifulsoup4 pillow
Then: python fetch_letterboxd_metadata.py
No network requests are made by the Streamlit application.
"""
import csv
import io
import re
import time
from pathlib import Path
from urllib.parse import urljoin, urlparse

import requests
from bs4 import BeautifulSoup
from PIL import Image

ROOT = Path(__file__).resolve().parent
CATALOGUE = ROOT / 'data' / 'films_2026.csv'
POSTERS = ROOT / 'data' / 'posters_2026'
POSTERS.mkdir(parents=True, exist_ok=True)
session = requests.Session()
session.headers['User-Agent'] = 'IFFKPlanner/1.0 (personal festival catalogue)'
with CATALOGUE.open(encoding='utf-8-sig', newline='') as f:
    reader = csv.DictReader(f)
    fields = reader.fieldnames
    rows = list(reader)

def save():
    temporary = CATALOGUE.with_suffix('.tmp')
    with temporary.open('w', encoding='utf-8', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)
    temporary.replace(CATALOGUE)

for n, row in enumerate(rows, 1):
    local = POSTERS / (row['film_id'] + '.jpg')
    if row['imdb_url'] and row['poster_path'] and (ROOT / row['poster_path']).is_file():
        continue
    print(f"{n}/{len(rows)} {row['title']}", flush=True)
    try:
        url = row['letterboxd_url']
        if urlparse(url).hostname != 'letterboxd.com':
            raise ValueError('Missing or invalid Letterboxd link')
        page = session.get(url, timeout=30)
        if page.status_code in (403, 429):
            print(f'Letterboxd returned {page.status_code}; stopping without bypassing restrictions.')
            break
        page.raise_for_status()
        soup = BeautifulSoup(page.text, 'html.parser')
        canonical = soup.select_one('link[rel=canonical]')
        if canonical and '/film/' not in canonical.get('href', ''):
            raise ValueError('Response is not a film page')
        # Check the page title against the imported film rather than accepting redirects blindly.
        title = soup.select_one('meta[property="og:title"]')
        def norm(s):
            return ''.join(c for c in s.casefold() if c.isalnum())
        if not title or norm(row['title']) not in norm(title.get('content','')):
            raise ValueError('Film title mismatch; inspect manually')
        if row['year'] and row['year'] not in title.get('content',''):
            raise ValueError('Film year mismatch; inspect manually')
        for a in soup.select('a[href]'):
            link = a['href']
            match = re.search(r'https?://(?:www\\.)?imdb\\.com/title/(tt\\d+)', link)
            if match:
                row['imdb_url'] = 'https://www.imdb.com/title/' + match.group(1) + '/'
                break
        poster = soup.select_one('meta[property="og:image"]')
        if poster:
            image_url = urljoin(page.url, poster.get('content',''))
            host = urlparse(image_url).hostname or ''
            if host.endswith('.ltrbxd.com') and 'film-poster' in image_url:
                response = session.get(image_url, timeout=30)
                response.raise_for_status()
                if len(response.content) > 10_000_000:
                    raise ValueError('Poster exceeds 10 MB')
                with Image.open(io.BytesIO(response.content)) as image:
                    if image.height <= image.width:
                        raise ValueError('Not a portrait poster')
                    image.thumbnail((300, 450))
                    image.convert('RGB').save(local, 'JPEG', quality=85, optimize=True)
                row['poster_path'] = local.relative_to(ROOT).as_posix()
        save()
        print('  IMDb:', bool(row['imdb_url']), 'Poster:', bool(row['poster_path']), flush=True)
    except (requests.RequestException, ValueError, OSError) as exc:
        save()
        print('  Skipped:', exc, flush=True)
    time.sleep(2)

save()
print('IMDb links:', sum(bool(r['imdb_url']) for r in rows))
print('Local posters:', sum(bool(r['poster_path']) and (ROOT/r['poster_path']).is_file() for r in rows))
