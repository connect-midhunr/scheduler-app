import json,csv,os,hmac
from copy import deepcopy
from urllib.error import HTTPError, URLError
from github_storage import GitHubPlanStore, StorageConflict
from pathlib import Path
from datetime import datetime
from html import escape
from urllib.parse import quote, urlencode
from concurrent.futures import ThreadPoolExecutor
from film_metadata import resolve
from schedule_export import html_schedule, pdf_schedule
import streamlit.components.v1 as components
from categories import CATEGORY_NAMES, assign_categories, matches
import streamlit as st
from planner import add_screening, festival_date, festival_day
st.set_page_config(page_title='IFFK Planner',page_icon='🎬',layout='centered')
ROOT=Path(__file__).parent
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
# A single shared plan. Public repository data is readable by everyone,
# but the deployed application requires a password before granting write access.
try: cfg=st.secrets.get('github',{})
except Exception: cfg={}
store=None
if cfg.get('token'):
    if not cfg.get('app_password'):
        st.error('Set github.app_password in Streamlit Secrets before enabling repository writes.')
        st.stop()
    if not st.session_state.get('planner_authenticated'):
        st.title('🎬 IFFK Planner')
        with st.form('planner_login'):
            password=st.text_input('Planner password',type='password')
            submitted=st.form_submit_button('Unlock planner')
        if submitted:
            if hmac.compare_digest(password.encode('utf-8'),str(cfg['app_password']).encode('utf-8')):
                st.session_state.planner_authenticated=True
                st.rerun()
            else: st.error('Incorrect password.')
        st.stop()
    store=GitHubPlanStore(cfg['token'],cfg.get('repository','connect-midhunr/scheduler-app'),
                          cfg.get('branch','main'),cfg.get('file_path','data/personal_plan.json'))

def load_remote():
    plan,sha=store.load()
    # Preserve the stored IDs; ignore only obsolete IDs when rendering.
    plan['schedule']=[i for i in plan['schedule'] if i in by_id]
    plan['watchlist']={k:v for k,v in plan['watchlist'].items() if k in films and v in ('Must watch','High','Medium','Low')}
    plan['watched']=[k for k in plan['watched'] if k in films]
    st.session_state.plan=plan
    st.session_state.remote_sha=sha
    st.session_state.saved_plan=deepcopy(plan)
    st.session_state.pop('save_error',None)
    st.session_state.pop('undo',None)
    for k in list(st.session_state):
        if k.startswith(('priority','watched')): del st.session_state[k]

if store and 'remote_sha' not in st.session_state:
    try: load_remote()
    except Exception:
        st.error('Could not load the GitHub plan. Check the token, branch and file path, then refresh. No data has been overwritten.')
        st.stop()
state=st.session_state.plan

def save():
    if not store: return
    if state==st.session_state.saved_plan:
        st.session_state.pop('save_error',None)
        return
    try:
        st.session_state.remote_sha=store.save(state,st.session_state.remote_sha)
        st.session_state.saved_plan=deepcopy(state)
        st.session_state.pop('save_error',None)
        st.session_state.save_notice='Saved to GitHub.'
    except StorageConflict:
        st.session_state.save_error='The GitHub plan changed or the write was rejected. Export your unsaved plan before reloading the latest version.'
    except HTTPError as exc:
        hints={401:'Token invalid or expired. Replace it in Streamlit Secrets.',
               403:'Write forbidden. Check token Contents: Read and write permission, repository access, and branch rules.',
               404:'Repository or file not accessible for writing. Check token repository access.',
               429:'GitHub rate limit reached. Retry later.'}
        hint=hints.get(exc.code,'GitHub rejected the request. Retry or check repository settings.')
        st.session_state.save_error=f'GitHub save failed (HTTP {exc.code}). {hint} Your changes remain in this session; export a backup.'
    except (URLError, TimeoutError):
        st.session_state.save_error='GitHub network request failed or timed out. Retry or export a backup.'
    except Exception as exc:
        st.session_state.save_error=f'GitHub save failed ({type(exc).__name__}). Your changes remain in this session; retry or export a backup.'

def fmt(v):return datetime.fromisoformat(v).strftime('%I:%M %p').lstrip('0')
def label(r):return f"{fmt(r['start'])} – {fmt(r['end'])} · {r['venue']} · {r['runtime']} min"
def act(r):
    st.session_state.undo=list(state['schedule']); removed=add_screening(state,r,by_id);save()
    st.session_state.notice=('Replaced: '+', '.join(by_id[i]['title'] for i in removed) if removed else 'Added: '+r['title'])
    st.rerun()
def load_metadata():
    path=ROOT/'data/film_metadata.csv'
    if not path.exists(): return {}
    with path.open(encoding='utf-8',newline='') as f:
        return {r['film_id']:r for r in csv.DictReader(f)}

catalogue=load_metadata()

@st.cache_data(ttl=86400,show_spinner=False)
def resolve_batch(keys):
    with ThreadPoolExecutor(max_workers=6) as pool:
        return dict(zip((k[0] for k in keys),pool.map(lambda k: resolve(k[1],k[2]),keys)))

def preload(records):
    cache=st.session_state.setdefault('live_film_metadata',{})
    pending={}
    for r in records:
        if r['category']=='Talk': continue
        fid=r['film_id']
        row=catalogue.get(fid,{})
        if fid not in cache and not all(row.get(k) for k in ('imdb_url','letterboxd_url','poster_url')):
            pending.setdefault(fid,(fid,r['title'],r['year'].split('.')[0]))
    if pending:
        with st.spinner('Loading film artwork...'):
            cache.update(resolve_batch(tuple(sorted(pending.values()))))
    return cache

def metadata(r, year):
    row=catalogue.get(r['film_id'],{})
    live=st.session_state.get('live_film_metadata',{}).get(r['film_id'],{})
    query=r['title'].split('/')[0].strip()+(' '+year if year else '')
    imdb=row.get('imdb_url') or (live.get('imdb') if live.get('matched') else '')
    letterboxd=row.get('letterboxd_url') or (live.get('letterboxd') if live.get('matched') else '')
    # Do not combine a known stored IMDb identity with unrelated live artwork.
    consistent=not row.get('imdb_url') or row['imdb_url']==live.get('imdb')
    if not consistent:
        imdb=row.get('imdb_url')
        letterboxd=row.get('letterboxd_url')
    return {'imdb':imdb or 'https://www.imdb.com/find/?'+urlencode({'q':query,'s':'tt'}),
            'letterboxd':letterboxd or 'https://letterboxd.com/search/films/'+quote(query,safe='')+'/',
            'poster':row.get('poster_url') or (live.get('poster','') if consistent else ''),
            'matched':bool(imdb and letterboxd)}

def film_card(r, year, caption):
    info=metadata(r,year)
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

def schedule_view(records,name,key):
    mode=st.radio('Schedule view',['List','HTML timeline'],horizontal=True,key=key+'_view')
    if not records:
        if mode=='HTML timeline': st.info('No screenings match the selected filters.')
        return mode=='List'
    if mode=='HTML timeline':
        html=html_schedule(records,name)
        components.html(html,height=650,scrolling=True)
        a,b=st.columns(2)
        a.download_button('Download HTML',html,file_name=key+'_schedule.html',mime='text/html',key=key+'_html')
        b.download_button('Download PDF',pdf_schedule(records,name),file_name=key+'_schedule.pdf',mime='application/pdf',key=key+'_pdf')
        return False
    st.download_button('Download PDF',pdf_schedule(records,name),file_name=key+'_schedule.pdf',mime='application/pdf',key=key+'_pdf_list')
    return True

film_info={}
def screening(r,prefix):
    year=r['year'].split('.')[0] if r['year'] and r['category']!='Talk' else ''
    caption=f"Dec {int(r['date'][-2:])} · {label(r)}"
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
st.title('🎬 IFFK Planner');st.caption('30th IFFK · 12–19 December 2025 · Thiruvananthapuram')
if not store:
    st.warning('Guest mode: configure GitHub Secrets to retain your plan. Export a backup before leaving.')
else:
    if st.session_state.get('save_notice'):
        st.success(st.session_state.pop('save_notice'))
    if st.session_state.get('save_error'):
        st.error(st.session_state.save_error)
        if st.button('Retry save'): save();st.rerun()
        st.download_button('Export unsaved plan',json.dumps(state,ensure_ascii=False,indent=2),'iffk-unsaved.json','application/json')
    with st.sidebar:
        st.caption('GitHub storage')
        dirty=state!=st.session_state.saved_plan
        if st.button('Reload saved plan'+(' (discard unsaved changes)' if dirty else '')):
            try: load_remote();st.rerun()
            except Exception: st.error('Reload failed. Local changes have been retained.')
        if st.button('Lock planner',disabled=dirty):
            for k in list(st.session_state): del st.session_state[k]
            st.rerun()
if st.session_state.get('notice'):
    st.info(st.session_state.pop('notice'))
if 'undo' in st.session_state and st.button('Undo last addition'):
    state['schedule']=st.session_state.pop('undo');save();st.rerun()
page=st.radio('View',['Festival','Films','Watchlist','My schedule','Data & backup'],horizontal=True,label_visibility='collapsed')
if page=='Festival':
    day=st.selectbox('Day',['All days']+list(range(1,9)),index=1,format_func=lambda d:d if isinstance(d,str) else f'Day {d} · Dec {d+11}')
    chosen=category_filter('festival_categories')
    venue=st.selectbox('Venue',['All venues']+sorted({r['venue'] for r in rows}))
    kind=st.selectbox('Programme type',['All programmes','Films','Talks']); query=st.text_input('Search film, talk or director'); only=st.checkbox('Watchlist only')
    subset=[r for r in rows if (day=='All days' or int(r['day'])==day) and matches(r,chosen) and (venue=='All venues' or r['venue']==venue) and query.casefold() in (r['title']+' '+r['director']).casefold() and (not only or r['film_id'] in state['watchlist']) and (kind=='All programmes' or (r['category']=='Talk')==(kind=='Talks'))]
    st.caption(f'{len(subset)} programmes')
    if schedule_view(subset,'Festival Schedule','festival'):
        film_info=preload(subset)
        for r in sorted(subset,key=lambda r:(r['start'],r['venue'])):screening(r,'festival')
elif page=='Films':
    chosen=category_filter('films_categories')
    query=st.text_input('Search film or director',key='films_query')
    a,b=st.columns(2)
    day=a.selectbox('Day',['All days']+sorted({int(r['day']) for r in rows}),format_func=lambda d:d if isinstance(d,str) else f'Day {d} · Dec {d+11}',key='films_day')
    venue=b.selectbox('Venue',['All venues']+sorted({r['venue'] for r in rows if r['category']!='Talk'}),key='films_venue')
    a,b=st.columns(2)
    watch_status=a.selectbox('Watchlist status',['All','In Watchlist','Not in Watchlist'],key='films_watch_status')
    schedule_status=b.selectbox('Schedule status',['All','Added to Schedule','Yet to Add to Schedule'],key='films_schedule_status')
    scheduled_films={by_id[i]['film_id'] for i in state['schedule'] if i in by_id}
    visible=[]
    for fid,group in films.items():
        first=group[0]
        if first['category']=='Talk' or not matches(first,chosen): continue
        if query.strip().casefold() not in (first['title']+' '+first['director']).casefold(): continue
        if watch_status!='All' and (fid in state['watchlist'])!=(watch_status=='In Watchlist'): continue
        if schedule_status!='All' and (fid in scheduled_films)!=(schedule_status=='Added to Schedule'): continue
        showtimes=[r for r in group if (day=='All days' or int(r['day'])==day) and (venue=='All venues' or r['venue']==venue)]
        if showtimes: visible.append((fid,first,showtimes))
    category_rank={code:i for i,code in enumerate(CATEGORY_NAMES)}
    def film_group(first):
        codes=first['category_codes']
        eligible=[code for code in codes if not chosen or CATEGORY_NAMES.get(code,'Unclassified ('+code+')') in chosen]
        return min(eligible or codes,key=lambda code:(category_rank.get(code,len(category_rank)),code))
    visible.sort(key=lambda item:(category_rank.get(film_group(item[1]),len(category_rank)),film_group(item[1]),item[1]['title'].casefold()))
    st.caption(f'{len(visible)} films')
    if not visible: st.info('No films match the selected filters.')
    else:
        page_size=20
        page_count=(len(visible)+page_size-1)//page_size
        page_number=st.selectbox('Results page',list(range(1,page_count+1)),key='films_results_page') if page_count>1 else 1
        displayed=visible[(page_number-1)*page_size:page_number*page_size]
        preload([first for _,first,_ in displayed])
        previous_group=None
        for fid,first,showtimes in displayed:
            group_code=film_group(first)
            if group_code!=previous_group:
                st.subheader(CATEGORY_NAMES.get(group_code,'Unclassified ('+group_code+')'))
                previous_group=group_code
            year=first['year'].split('.')[0]
            film_card(first,year,f"{first['runtime']} min"+(' · '+first['director'] if first['director'] else ''))
            def showtime_label(sid):
                r=by_id[sid]
                return f"Dec {int(r['date'][-2:])} · {fmt(r['start'])} – {fmt(r['end'])} · {r['venue']}"+(' · Added' if sid in state['schedule'] else '')
            options=[r['id'] for r in showtimes]
            selected_id=st.radio('Showtimes',options,format_func=showtime_label,key='films_showtime_'+fid)
            inwatch=fid in state['watchlist']
            planned=selected_id in state['schedule']
            a,b=st.columns(2)
            if a.button('Remove bookmark' if inwatch else '♡ Watchlist',key='films_watch_'+fid,use_container_width=True):
                if inwatch: state['watchlist'].pop(fid,None)
                else: state['watchlist'][fid]='Medium'
                save();st.rerun()
            if b.button('Remove screening' if planned else '+ My schedule',key='films_schedule_'+fid,use_container_width=True):
                if planned: state['schedule'].remove(selected_id);save();st.rerun()
                else: act(by_id[selected_id])
            st.divider()
elif page=='Watchlist':
    chosen=category_filter('watch_categories')
    status=st.radio('Schedule status',['All','Added to Schedule','Yet to Add to Schedule'],horizontal=True,key='watch_schedule_status')
    scheduled_films={by_id[i]['film_id'] for i in state['schedule'] if i in by_id}
    visible=[fid for fid in state['watchlist'] if fid in films and matches(films[fid][0],chosen) and (status=='All' or (fid in scheduled_films)==(status=='Added to Schedule'))]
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
    elif not visible:st.info('No shortlisted programmes match the selected filters.')
elif page=='My schedule':
    selected=sorted([by_id[i] for i in state['schedule']],key=lambda r:r['start']);st.caption(f'{len(selected)} screenings · {sum(int(r["runtime"]) for r in selected)} minutes')
    day=st.selectbox('Day',['All days']+list(range(1,9)),format_func=lambda d:d if isinstance(d,str) else f'Day {d} · Dec {d+11}')
    chosen=category_filter('plan_categories')
    filtered=[r for r in selected if (day=='All days' or int(r['day'])==day) and matches(r,chosen)]
    if schedule_view(filtered,'My Schedule','personal'):
        film_info=preload([r for r in selected if (day=='All days' or int(r['day'])==day) and matches(r,chosen)])
        prev=None
        for r in selected:
            if day!='All days' and int(r['day'])!=day:continue
            if matches(r,chosen) and prev and prev['date']==r['date']:
                gap=int((datetime.fromisoformat(r['start'])-datetime.fromisoformat(prev['end'])).total_seconds()/60)
                st.caption(f'Break: {gap} min'+(' · Check travel time between venues' if prev['venue']!=r['venue'] and gap<30 else ''))
            if matches(r,chosen):screening(r,'plan')
            prev=r
    if not selected:st.info('Add screenings from Festival, Films or Watchlist. New selections automatically replace overlapping screenings.')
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
    st.subheader('Film metadata audit')
    st.caption('Checks the same lookup results used by the film cards. Talks are excluded.')
    representatives=[group[0] for group in films.values() if group[0]['category']!='Talk']
    if st.button('Audit all films'):
        preload(representatives)
    live=st.session_state.get('live_film_metadata',{})
    audit=[]
    pending=0
    complete=0
    for r in representatives:
        fid=r['film_id']
        stored=catalogue.get(fid,{})
        if fid not in live and not all(stored.get(k) for k in ('imdb_url','letterboxd_url','poster_url')):
            if stored.get('match_status') in (None,'pending'):
                pending+=1
                continue
        info=metadata(r,r['year'].split('.')[0])
        missing=[]
        if not info['poster']: missing.append('Thumbnail')
        if '/find/?' in info['imdb']: missing.append('IMDb direct link')
        if '/search/films/' in info['letterboxd']: missing.append('Letterboxd direct link')
        if missing:
            audit.append({'film_id':fid,'title':r['title'],'year':r['year'].split('.')[0],
                          'missing_fields':', '.join(missing),'imdb_url':info['imdb'],
                          'letterboxd_url':info['letterboxd'],'poster_url':info['poster']})
        else: complete+=1
    st.caption(f'{len(representatives)} films · {complete} complete · {len(audit)} incomplete · {pending} not checked')
    if audit:
        audit.sort(key=lambda r:r['title'].casefold())
        st.dataframe([{k:r[k] for k in ('title','year','missing_fields')} for r in audit],hide_index=True)
        import io
        output=io.StringIO()
        writer=csv.DictWriter(output,fieldnames=list(audit[0]))
        writer.writeheader();writer.writerows(audit)
        st.download_button('Download missing metadata report',output.getvalue(),'metadata_audit.csv','text/csv')
    elif not pending: st.success('Every film has a poster URL and direct links.')
    st.caption('A found URL does not guarantee the external website or image will load. Temporary lookup failures may also appear as incomplete.')
    st.subheader('Source data and exceptions');st.download_button('Screening data CSV',(ROOT/'data/screenings.csv').read_bytes(),'screenings.csv');st.download_button('Review exceptions CSV',(ROOT/'data/review.csv').read_bytes(),'review.csv');st.dataframe(list(csv.DictReader((ROOT/'data/review.csv').open(encoding='utf-8'))),hide_index=True)
