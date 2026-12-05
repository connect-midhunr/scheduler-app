import json,csv,os
from pathlib import Path
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor
from html import escape
from film_metadata import resolve
from categories import CATEGORY_NAMES, assign_categories, matches
import streamlit as st
from planner import add_screening, festival_date, festival_day
st.set_page_config(page_title='IFFK Planner',page_icon='🎬',layout='centered')
ROOT=Path(__file__).parent
@st.cache_data
def load():
    with (ROOT/'data/screenings.csv').open(encoding='utf-8') as f:
        records=list(csv.DictReader(f))
    for r in records:
        r['date']=festival_date(r['start'])
        r['day']=str(festival_day(r['start']))
    return assign_categories(records)
rows=load(); by_id={r['id']:r for r in rows}; films={}
for r in rows:films.setdefault(r['film_id'],[]).append(r)
for group in films.values():group.sort(key=lambda r:r['start'])
def blank():return {'watchlist':{},'schedule':[],'watched':[]}
if 'plan' not in st.session_state:st.session_state.plan=blank()
# Optional persistent, authenticated cross-device storage.
client=None; uid=None
try: cfg=st.secrets.get('supabase',{})
except Exception:cfg={}
if cfg:
    from supabase import create_client
    if 'db' not in st.session_state:st.session_state.db=create_client(cfg['url'],cfg['key'])
    client=st.session_state.db
    with st.sidebar:
        st.header('Account')
        if 'uid' not in st.session_state:
            with st.form('login'):
                email=st.text_input('Email'); password=st.text_input('Password',type='password'); login=st.form_submit_button('Sign in'); signup=st.form_submit_button('Create account')
            if login or signup:
                try:
                    result=(client.auth.sign_in_with_password if login else client.auth.sign_up)({'email':email,'password':password})
                    if result.session:
                        st.session_state.uid=result.user.id
                        saved=client.table('festival_plans').select('data').eq('user_id',result.user.id).execute().data
                        st.session_state.plan=saved[0]['data'] if saved else blank();st.rerun()
                    else:st.info('Check your email to confirm your account, then sign in.')
                except Exception as e:st.error(str(e))
        else:
            uid=st.session_state.uid
            if st.button('Sign out'):
                client.auth.sign_out();del st.session_state.uid;st.session_state.plan=blank();st.session_state.pop('undo',None);st.rerun()
state=st.session_state.plan

def save():
    if uid:
        try:client.table('festival_plans').upsert({'user_id':uid,'data':state}).execute()
        except Exception as e:st.error(f'Cloud save failed. Export a backup: {e}')
def fmt(v):return datetime.fromisoformat(v).strftime('%I:%M %p').lstrip('0')
def label(r):return f"{fmt(r['start'])} – {fmt(r['end'])} · {r['venue']} · {r['runtime']} min"
def act(r):
    st.session_state.undo=list(state['schedule']); removed=add_screening(state,r,by_id);save()
    st.session_state.notice=('Replaced: '+', '.join(by_id[i]['title'] for i in removed) if removed else 'Added: '+r['title'])
    st.rerun()
@st.cache_data(ttl=86400, show_spinner=False)
def fetch_batch(keys):
    with ThreadPoolExecutor(max_workers=6) as pool:
        return dict(zip(keys,pool.map(lambda k: resolve(*k),keys)))

def preload(records):
    if 'film_metadata' not in st.session_state: st.session_state.film_metadata={}
    cache=st.session_state.film_metadata
    keys=tuple(sorted({(r['title'],r['year'].split('.')[0]) for r in records if r['category']!='Talk'}-cache.keys()))
    if keys:
        with st.spinner('Loading film artwork...'):
            cache.update(fetch_batch(keys))
    return cache

def metadata(title, year):
    return fetch_batch(((title,year),))[(title,year)]

def film_card(r, year, caption):
    info=film_info.get((r['title'],year)) or metadata(r['title'],year)
    title=escape(r['title']+(' ('+year+')' if year else ''))
    imdb=escape(info['imdb'],quote=True)
    letterboxd=escape(info['letterboxd'],quote=True)
    poster=escape(info['poster'],quote=True)
    artwork=(f'<img src="{poster}" alt="{title} poster" loading="lazy" style="width:76px;height:112px;object-fit:cover;border-radius:6px;display:block;background:#444" />'
             if poster else '<span style="display:flex;width:76px;height:112px;align-items:center;justify-content:center;border:1px solid #888;border-radius:6px;font-size:27px">🎬</span>')
    category_text=escape(' · '.join(r['category_names']))
    hint='' if info['matched'] else '<div style="font-size:.75em;opacity:.7">Exact match unavailable · links open search</div>'
    st.markdown(f'<div style="display:flex;gap:12px;align-items:flex-start;margin:4px 0 10px"><a href="{letterboxd}" target="_blank" rel="noopener noreferrer" title="Open Letterboxd">{artwork}</a><div style="min-width:0;flex:1"><a href="{imdb}" target="_blank" rel="noopener noreferrer" style="font-weight:650;text-decoration:none;overflow-wrap:anywhere">{title}</a><div style="font-size:.85em;opacity:.8;margin-top:5px">{escape(caption)}</div><div style="font-size:.8em;margin-top:4px;opacity:.85">{category_text}</div>{hint}</div></div>',unsafe_allow_html=True)

category_options=list(CATEGORY_NAMES.values())
category_options+=sorted({name for r in rows for name in r['category_names']}-set(category_options))
def category_filter(key):
    return st.multiselect('Categories',category_options,key=key,placeholder='All categories')

film_info={}
def screening(r,prefix):
    year=r['year'].split('.')[0] if r['year'] and r['category']!='Talk' else ''
    caption=f"Festival Dec {int(r['date'][-2:])} · {label(r)}"
    if r['category']=='Talk':
        st.markdown('**'+r['title']+'** · Talk');st.caption(caption)
    else:
        film_card(r,year,caption)
    a,b=st.columns(2)
    inwatch=r['film_id'] in state['watchlist']
    if a.button('Remove bookmark' if inwatch else '♡ Watchlist',key=prefix+'w'+r['id'],use_container_width=True):
        if inwatch:state['watchlist'].pop(r['film_id'],None)
        else:state['watchlist'][r['film_id']]='Medium'
        save();st.rerun()
    planned=r['id'] in state['schedule']
    if b.button('Remove screening' if planned else '+ My schedule',key=prefix+'s'+r['id'],use_container_width=True):
        if planned:state['schedule'].remove(r['id']);save();st.rerun()
        else:act(r)
    st.divider()
st.title('🎬 IFFK Planner');st.caption('30th IFFK · 12–19 December 2025 · Thiruvananthapuram · Festival days: 7 AM to 6:59 AM')
if not uid:st.caption('Guest mode: changes stay in this browser session. Export a backup to retain or transfer them.')
if st.session_state.get('notice'):
    st.info(st.session_state.pop('notice'))
if 'undo' in st.session_state and st.button('Undo last addition'):
    state['schedule']=st.session_state.pop('undo');save();st.rerun()
page=st.radio('View',['Festival','Watchlist','My schedule','Data & backup'],horizontal=True,label_visibility='collapsed')
if page=='Festival':
    day=st.selectbox('Festival day',['All days']+list(range(1,9)),index=1,format_func=lambda d:d if isinstance(d,str) else f'Day {d} · Dec {d+11}')
    chosen=category_filter('festival_categories')
    venue=st.selectbox('Venue',['All venues']+sorted({r['venue'] for r in rows}))
    kind=st.selectbox('Programme type',['All programmes','Films','Talks']); query=st.text_input('Search film, talk or director'); only=st.checkbox('Watchlist only')
    subset=[r for r in rows if (day=='All days' or int(r['day'])==day) and matches(r,chosen) and (venue=='All venues' or r['venue']==venue) and query.casefold() in (r['title']+' '+r['director']).casefold() and (not only or r['film_id'] in state['watchlist']) and (kind=='All programmes' or (r['category']=='Talk')==(kind=='Talks'))]
    st.caption(f'{len(subset)} programmes')
    film_info=preload(subset)
    for r in sorted(subset,key=lambda r:(r['start'],r['venue'])):screening(r,'festival')
elif page=='Watchlist':
    chosen=category_filter('watch_categories')
    visible=[fid for fid in state['watchlist'] if fid in films and matches(films[fid][0],chosen)]
    st.caption(f"{len(visible)} shortlisted programmes")
    film_info=preload([r for fid in visible for r in films[fid]])
    for fid in sorted(visible,key=lambda k:films[k][0]['title'].casefold()):
        group=films[fid]; title=group[0]['title']; year=group[0]['year'].split('.')[0] if group[0]['year'] and group[0]['category']!='Talk' else ''; title+=(' ('+year+')' if year else '');scheduled=any(r['id'] in state['schedule'] for r in group)
        with st.expander(title+(' · Scheduled' if scheduled else ''),expanded=False):
            st.caption(' · '.join(group[0]['category_names']))
            opts=['Must watch','High','Medium','Low']; val=st.selectbox('Priority',opts,index=opts.index(state['watchlist'][fid]),key='priority'+fid)
            watched=st.checkbox('Attended' if group[0]['category']=='Talk' else 'Watched',value=fid in state['watched'],key='watched'+fid)
            if val!=state['watchlist'][fid] or watched!=(fid in state['watched']):
                state['watchlist'][fid]=val
                if watched:state['watched'].append(fid)
                else:state['watched'].remove(fid)
                save()
            if st.button('Remove film',key='remove'+fid):state['watchlist'].pop(fid);save();st.rerun()
            for r in group:screening(r,'watch')
    if not state['watchlist']:st.info('Bookmark films or talks from the Festival view.')
    elif not visible:st.info('No shortlisted programmes match the selected categories.')
elif page=='My schedule':
    selected=sorted([by_id[i] for i in state['schedule']],key=lambda r:r['start']);st.caption(f'{len(selected)} screenings · {sum(int(r["runtime"]) for r in selected)} minutes')
    day=st.selectbox('Day',['All days']+list(range(1,9)),format_func=lambda d:d if isinstance(d,str) else f'Day {d} · Dec {d+11}')
    chosen=category_filter('plan_categories')
    film_info=preload([r for r in selected if (day=='All days' or int(r['day'])==day) and matches(r,chosen)])
    prev=None
    for r in selected:
        if day!='All days' and int(r['day'])!=day:continue
        if matches(r,chosen) and prev and prev['date']==r['date']:
            gap=int((datetime.fromisoformat(r['start'])-datetime.fromisoformat(prev['end'])).total_seconds()/60)
            st.caption(f'Break: {gap} min'+(' · Check travel time between venues' if prev['venue']!=r['venue'] and gap<30 else ''))
        if matches(r,chosen):screening(r,'plan')
        prev=r
    if not selected:st.info('Add screenings from Festival or Watchlist. New selections automatically replace overlapping screenings.')
else:
    st.subheader('Backup and restore');st.download_button('Export my plan',json.dumps(state,ensure_ascii=False,indent=2),'iffk-plan.json','application/json')
    uploaded=st.file_uploader('Restore a saved plan',type='json')
    if uploaded and st.button('Restore'):
        try:
            data=json.load(uploaded); new=blank();new['watchlist']={k:v for k,v in data['watchlist'].items() if k in films and v in ['Must watch','High','Medium','Low']};new['watched']=[k for k in data.get('watched',[]) if k in films]
            for i in data['schedule']:
                if i in by_id:add_screening(new,by_id[i],by_id)
            state.clear();state.update(new);save();st.rerun()
        except Exception as e:st.error(f'Invalid backup: {e}')
    st.subheader('Source data and exceptions');st.download_button('Screening data CSV',(ROOT/'data/screenings.csv').read_bytes(),'screenings.csv');st.download_button('Review exceptions CSV',(ROOT/'data/review.csv').read_bytes(),'review.csv');st.dataframe(list(csv.DictReader((ROOT/'data/review.csv').open(encoding='utf-8'))),hide_index=True)
