"""Shared HTML and A4 landscape PDF schedule timelines."""
from collections import defaultdict
from datetime import datetime,timedelta
from html import escape
from io import BytesIO

VENUES=['Kairali','Sree','Nila','Kalabhavan','Tagore','Tagore Premises','Nishagandhi','Ariesplex 1','Ariesplex 4','Ariesplex 6','New Theatre 1','New Theatre 2','New Theatre 3','Ajantha','Sree Padmanabha','Kripa 1']
GROUPS=[
('IC','#f4c7cf',{'IC'}),
('ICN / MCT / KS','#d7e8c1',{'ICN','MCT','KS'}),
('FFV','#f6d6a8',{'FFV'}),
('WC','#cfe4fb',{'WC'}),
('Country / regional focus','#dfd2f6',{'CF','PF','LA'}),
('Filmmaker-focused','#bfe8de',{'CFF','LTA','SM','YCF','RGR','PL','JF'}),
('Awards / legacy / tributes','#f2cfe5',{'SC','SCF','PLF','HOM','RC','CR'}),
('FF','#ffe89a',{'FF'}),
('AF','#ffd0b9',{'AF'}),
('Special screenings','#d9dce2',{'OF','SS','MS'}),
('Talk / event','#ffffff',{'Talk'}),
('Unclassified','#e8e8e8',set())]
def style(r):
    codes=r.get('category_codes') or (r['category'],)
    return next(((label,col) for label,col,group in GROUPS if codes[0] in group),GROUPS[-1][:2])
def clock(t):return t.strftime('%I:%M %p').lstrip('0')
def layouts(records):
    dates=defaultdict(list)
    for r in records:dates[r['date']].append(r)
    for date,items in sorted(dates.items()):
        base=datetime.fromisoformat(date)+timedelta(hours=7)
        venues=defaultdict(list)
        for r in items:venues[r['venue']].append(r)
        order=[v for v in VENUES if v in venues]+sorted(set(venues)-set(VENUES))
        lanes=[]
        for v in order:
            ends=[]; entries=[]
            for r in sorted(venues[v],key=lambda x:x['start']):
                start=datetime.fromisoformat(r['start']);end=datetime.fromisoformat(r['end'])
                lane=next((i for i,e in enumerate(ends) if e<=start),len(ends))
                if lane==len(ends):ends.append(end)
                else:ends[lane]=end
                left=max(0,(start-base).total_seconds()/3600)
                right=min(24,(end-base).total_seconds()/3600)
                if right>left:entries.append((lane,r,left,right-left,start,end))
            lanes.append((v,max(1,len(ends)),entries))
        yield date,base,lanes,items[0]['day']
def title(r):return r['title'].split('/')[0].strip() or r['title']
def category(r):return '/'.join(r.get('category_codes') or (r['category'],))
def legend(records):
    used={style(r)[0] for r in records}
    return [(label,col) for label,col,_ in GROUPS if label in used]
def html_schedule(records,name):
    sections=[]
    for date,base,lanes,day in layouts(records):
        ticks=''.join(f'<span class="tick" style="left:{i*180}px">{clock(base+timedelta(hours=i)).replace(":00","")}</span>' for i in range(25))
        rows=[]
        for venue,n,entries in lanes:
            cards=[]
            for lane,r,left,width,start,end in entries:
                _,col=style(r); border='#999' if col=='#ffffff' else '#0002'
                tip=escape(f"{r['title']} | {clock(start)} – {clock(end)} | {venue}",quote=True)
                cards.append(f'<div class="pill" title="{tip}" style="left:{left*180}px;width:{width*180}px;top:{lane*84+2}px;background:{col};border-color:{border}"><div class="pair"><span>{clock(start)}</span><span>{clock(end)}</span></div><strong>{escape(title(r))}</strong><div class="pair"><span>{escape(str(r["runtime"]))} min</span><span>{escape(category(r))}</span></div></div>')
            rows.append(f'<div class="row" style="height:{n*84}px"><div class="venue">{escape(venue)}</div><div class="track">{"".join(cards)}</div></div>')
        sections.append(f'<h2>{escape(name)} — Day {day} · {base.strftime("%d %B %Y")}</h2><div class="scroll"><div class="axis row"><div class="venue">VENUE</div><div class="track">{ticks}</div></div>{"".join(rows)}</div>')
    keys=''.join(f'<span class="key"><i style="background:{col}"></i>{escape(label)}</span>' for label,col in legend(records))
    return f"""<!doctype html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{escape(name)}</title><style>
*{{box-sizing:border-box}}body{{font:14px Arial,sans-serif;color:#17243c;background:white;margin:12px}}h2{{font-size:20px;margin:16px 0}}.legend{{display:flex;flex-wrap:wrap;gap:8px 16px}}.key{{display:inline-flex;align-items:center;gap:5px}}.key i{{width:22px;height:12px;border:1px solid #999;border-radius:6px}}.scroll{{overflow:auto;max-height:72vh;border:1px solid #dce3ec}}.row{{display:flex;width:4520px;border-bottom:1px solid #dce3ec}}.row:nth-child(even){{background:#f5f7fa}}.venue{{position:sticky;left:0;z-index:2;flex:0 0 180px;background:#e9eef6;display:flex;align-items:center;padding:8px;font-weight:bold}}.track{{position:relative;flex:0 0 4340px;background:repeating-linear-gradient(90deg,#cad4e3 0 1px,transparent 1px 180px)}}.axis{{height:34px;position:sticky;top:0;background:white;z-index:4}}.tick{{position:absolute;top:8px;white-space:nowrap;font-size:12px}}.pill{{position:absolute;height:80px;border:1px solid;border-radius:10px;padding:6px;overflow:hidden;display:flex;flex-direction:column;justify-content:space-between;font-size:12px}}.pill strong{{font-size:14.4px;overflow-wrap:anywhere;overflow:hidden}}.pair{{display:flex;justify-content:space-between;gap:2px;white-space:nowrap}}
</style></head><body><div class="legend">{keys}</div>{''.join(sections)}</body></html>"""
def pdf_segments(records):
    """Split at a globally clear boundary, with programmes on both pages."""
    for date,base,lanes,day in layouts(records):
        # Include the actual ending time even for a screening running past 7 AM.
        entries=[(lane,r,left,(end-start).total_seconds()/3600,start,end)
                 for _,_,items in lanes for lane,r,left,_,start,end in items]
        finish=max([24]+[(e[5]-base).total_seconds()/3600 for e in entries])
        intervals=sorted((e[2],(e[5]-base).total_seconds()/3600) for e in entries)
        merged=[]
        for a,b in intervals:
            if merged and a<merged[-1][1]:
                merged[-1]=(merged[-1][0],max(b,merged[-1][1]))
            else: merged.append((a,b))
        gaps=[(a[1],b[0]) for a,b in zip(merged,merged[1:])]
        # Prefer a split near the middle of the occupied hours, not the empty overnight period.
        midpoint=(intervals[0][0]+max(b for _,b in intervals))/2 if intervals else 12
        cuts=[]
        if gaps:
            def candidate(g):
                a,b=g
                whole=range(int(a)+1,int(b)+1)
                options=[a,b]+list(whole)
                return min(options,key=lambda x:(abs(x-midpoint),x%1!=0))
            cuts=[min((candidate(g) for g in gaps),key=lambda x:abs(x-midpoint))]
        bounds=[0]+cuts+[finish]
        for part,(lo,hi) in enumerate(zip(bounds,bounds[1:]),1):
            segment=[]
            for venue,n,items in lanes:
                kept=[(lane,r,left-lo,(end-start).total_seconds()/3600,start,end)
                      for lane,r,left,_,start,end in items if lo<=left<hi]
                segment.append((venue,n,kept))
            yield date,base,segment,day,lo,hi,part,len(bounds)-1

def pdf_schedule(records,name):
    from reportlab.pdfgen import canvas
    from reportlab.lib.pagesizes import A4,landscape
    from reportlab.lib.colors import HexColor
    from reportlab.pdfbase.pdfmetrics import stringWidth
    from reportlab.lib.utils import simpleSplit
    buffer=BytesIO(); W,H=landscape(A4); c=canvas.Canvas(buffer,pagesize=(W,H))
    c.setTitle(name)
    ink=HexColor('#17243c')
    for date,base,lanes,day,lo,hi,part,parts in pdf_segments(records):
        margin=17; labelw=80; x0=margin+labelw; hour=(W-margin-x0)/(hi-lo)
        c.setFillColor(ink);c.setFont('Helvetica-Bold',16)
        c.drawString(margin,H-28,f'{name} - Day {day}'+(f' ({part}/{parts})' if parts>1 else ''))
        c.setFont('Helvetica',8);c.drawString(margin,H-40,base.strftime('%d %B %Y')+'  |  '+clock(base+timedelta(hours=lo))+' - '+clock(base+timedelta(hours=hi)))
        keys=legend(records)
        for i,(label,col) in enumerate(keys):
            x=350+(i%3)*155;y=H-24-(i//3)*10
            c.setFillColor(HexColor(col));c.setStrokeColor(HexColor('#999999'));c.setLineWidth(.35);c.roundRect(x,y-2,10,6,3,fill=1,stroke=1)
            c.setFillColor(ink);c.setFont('Helvetica',7);c.drawString(x+13,y-1,label)
        top=H-75;rh=min(55,(top-margin)/sum(n for _,n,_ in lanes))
        c.setFillColor(ink);c.setFont('Helvetica-Bold',7)
        ticks=[lo]+[i for i in range(int(lo)+1,int(hi)+1) if lo<i<hi]+[hi]
        for i in ticks:
            x=x0+(i-lo)*hour;txt=clock(base+timedelta(hours=i)).replace(':00','')
            if i==lo:c.drawString(x,top+6,txt)
            elif i==hi:c.drawRightString(x,top+6,txt)
            elif min(i-lo,hi-i)*hour>22:c.drawCentredString(x,top+6,txt)
        for v,n,entries in lanes:
            bottom=top-n*rh
            c.setFillColor(HexColor('#dbe5f3' if v in ('Tagore','Tagore Premises') else '#e9eef6'));c.rect(margin,bottom,labelw,n*rh,fill=1,stroke=0)
            c.setFillColor(ink);c.setFont('Helvetica-Bold',7);c.drawString(margin+3,top-n*rh/2,v)
            c.setStrokeColor(HexColor('#cad4e3'));c.setLineWidth(.25)
            for i in ticks:c.line(x0+(i-lo)*hour,bottom,x0+(i-lo)*hour,top)
            c.line(margin,bottom,W-margin,bottom)
            for lane,r,left,width,start,end in entries:
                x=x0+left*hour; w=width*hour;h=rh-2;y=top-(lane+1)*rh+1
                _,col=style(r);c.setFillColor(HexColor(col));c.setStrokeColor(HexColor('#999999' if col=='#ffffff' else '#c5cad3'))
                c.roundRect(x,y,w,h,min(5,w/2,h/2),fill=1,stroke=1)
                a,b=clock(start),clock(end);d=f"{r['runtime']} min";cat=category(r);t=title(r)
                pad=min(2,w*.05,h*.08);avail=w-2*pad;gap=min(1,avail*.03)
                units=max(stringWidth(a,'Helvetica-Bold',1)+stringWidth(b,'Helvetica-Bold',1),stringWidth(d,'Helvetica',1)+stringWidth(cat,'Helvetica',1))
                fs=min(7,(avail-gap)/max(units,1),(h-2*pad)/5.3)
                for _ in range(200):
                    ts=fs*1.2; lines=simpleSplit(t,'Helvetica-Bold',ts,avail)
                    if len(lines)<=2 and all(stringWidth(s,'Helvetica-Bold',ts)<=avail for s in lines):break
                    fs*=.95
                c.saveState();p=c.beginPath();p.rect(x,y,w,h);c.clipPath(p,stroke=0,fill=0)
                c.setFillColor(ink);c.setFont('Helvetica-Bold',fs)
                first=y+h-pad-fs*.8;last=y+pad+fs*.2
                c.drawString(x+pad,first,a);c.drawRightString(x+w-pad,first,b)
                c.setFont('Helvetica-Bold',ts)
                center=(first+last)/2
                for j,line in enumerate(lines):c.drawString(x+pad,center+(len(lines)-1)*ts*.55-j*ts*1.1-ts*.3,line)
                c.setFont('Helvetica',fs);c.drawString(x+pad,last,d);c.drawRightString(x+w-pad,last,cat)
                c.restoreState()
            top=bottom
        c.showPage()
    c.save();return buffer.getvalue()
