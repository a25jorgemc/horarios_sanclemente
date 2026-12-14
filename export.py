"""Printable weekly grid: grouped events, parallel collision lanes, and a legend.

The PDF uses the same interval-merging/lane assignment policy as planner.js;
no browser or external rendering service is needed by Docker.
"""
from datetime import date
from io import BytesIO
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.pdfgen import canvas
from reportlab.pdfbase.pdfmetrics import stringWidth
from db import ROOT
from scheduling import clock

DAYS=['Lunes','Martes','Miércoles','Jueves','Viernes']
INK=colors.HexColor('#002B4A'); BLUE=colors.HexColor('#007BC4')
PALE=colors.HexColor('#F4F8FA'); MUTED=colors.HexColor('#5B7283')
LINE=colors.HexColor('#D7E4ED'); WARN=colors.HexColor('#AE6518')
W,H=landscape(A4)
SHORT={'MP0612':'DWEC','MP0613':'DWES','MP0615':'DIW','MP0614':'DAW','MP0484':'BD','MP0485':'PROG','MP0483':'SI','MP0487':'ED','MP0373':'LMSGI','MP0179':'ING','MP1710':'IPE II','MP1709':'IPE I','MP5021':'IC','MP5022':'BRS','MP5023':'PPS','MP5024':'AFI','MP5025':'HE','MP5026':'NC'}


def short(e):
    return SHORT.get(e['code']) or ''.join(w[0] for w in e['name'].split() if w.lower() not in ('de','del','la','las','el','los','en','y','e','a','al','para')).upper()[:7] or 'Módulo'


def tint(hexcolor):
    c=colors.HexColor(hexcolor)
    return colors.Color(*[1-(1-n)*.12 for n in (c.red,c.green,c.blue)])


def merged_events(events):
    out=[]
    for e in sorted(events,key=lambda e:(e['day'],e['module'],e['cohort'],e['begin'],e['end'])):
        prev=out[-1] if out else None
        if prev and all(prev[k]==e[k] for k in ('day','module','cohort')) and prev['end']==e['begin'] and prev.get('teacher')==e.get('teacher'):
            prev['end']=e['end']; prev['ids'].append(e['id'])
            if e['room'] not in prev['rooms']: prev['rooms'].append(e['room'])
        else: out.append({**e,'ids':[e['id']],'rooms':[e['room']]})
    return out


def lane_events(events):
    out=[]
    for day in range(5):
        clusters=[]
        for e in sorted((e for e in events if e['day']==day),key=lambda e:(e['begin'],-e['end'],e['module'],e['cohort'])):
            if clusters and e['begin']<clusters[-1]['end']:
                c=clusters[-1]; c['events'].append(e); c['end']=max(c['end'],e['end'])
            else: clusters.append(dict(end=e['end'],events=[e]))
        for c in clusters:
            ends=[]
            for e in c['events']:
                lane=next((i for i,t in enumerate(ends) if t<=e['begin']),len(ends))
                if lane==len(ends): ends.append(e['end'])
                else: ends[lane]=e['end']
                e['lane']=lane
            for e in c['events']:
                out.append({**e,'lanes':len(ends),'conflict':any(o is not e and o['begin']<e['end'] and e['begin']<o['end'] for o in c['events'])})
    return out


def label(c,x,y,value,size=9,bold=False,tint=INK,width=None):
    font='Helvetica-Bold' if bold else 'Helvetica'; value=str(value)
    if width is not None:
        if width<5:return
        if stringWidth(value,font,size)>width:
            while value and stringWidth(value+'…',font,size)>width:value=value[:-1]
            value=value.rstrip()+'…'
    c.setFont(font,size);c.setFillColor(tint);c.drawString(x,y,value)


def wrap(value,width,size=8,bold=False):
    font='Helvetica-Bold' if bold else 'Helvetica'; lines=[]; line=''
    for word in str(value).split():
        test=(line+' '+word).strip()
        if line and stringWidth(test,font,size)>width:lines.append(line);line=word
        else:line=test
    if line:lines.append(line)
    return lines


def box(c,x,y,w,h,fill,stroke=None,r=6):
    c.setFillColor(fill)
    if stroke:c.setStrokeColor(stroke);c.setLineWidth(.6)
    c.roundRect(x,y,w,h,min(r,w/3,h/3),fill=1,stroke=int(stroke is not None))


def timetable_pdf(user,data):
    """One landscape A4 page, irrespective of the number of timeline intervals."""
    out=BytesIO();c=canvas.Canvas(out,pagesize=(W,H));c.setTitle('Mi horario semanal')
    today=date.today();year=today.year-int(today.month<9);academic=f'{year}/{str(year+1)[-2:]}'
    profile=data['profile'];memberships=profile.get('memberships') or [profile]
    memberships_text=' + '.join(f"{g['year']}º {g['abbr']} · {g['group_name']}" for g in memberships)
    events=lane_events(merged_events(data['lessons'])); spans=data['timeline']
    mods=[m for m in data['modules'] if m['selected']]
    margin=22;right=W-margin;gw=W-2*margin;tw=53;colw=(gw-tw)/5
    c.setFillColor(PALE);c.rect(0,0,W,H,fill=1,stroke=0)
    c.drawImage(str(ROOT/'static/ies.png'),margin,H-42,width=105,height=30,mask='auto',preserveAspectRatio=True)
    c.drawImage(str(ROOT/'static/xunta.png'),right-90,H-42,width=90,height=30,mask='auto',preserveAspectRatio=True)
    label(c,margin,H-58,'Mi horario semanal',18,True)
    label(c,margin,H-72,'Curso '+academic+' · '+str(len(mods))+' módulos'+(' · Coincidencias horarias' if any(e['conflict'] for e in events) else ''),8,tint=MUTED)
    box(c,margin,H-112,gw,30,colors.white,LINE,7)
    label(c,margin+10,H-94,user['name']+' '+user['surname'],9,True,width=220)
    label(c,margin+10,H-105,profile['email'],7.5,tint=MUTED,width=220)
    label(c,margin+240,H-94,'Matrículas',7.5,tint=MUTED)
    label(c,margin+240,H-105,memberships_text,8,True,width=gw-254)
    # Wrap the compact legend on this same page; never create an appendix.
    legend=[];xx=0;row=0
    for m in mods:
        chip=short(m)+' · '+str(m['year'])+'º '+m['cycle_abbr'];cw=stringWidth(chip,'Helvetica-Bold',7)+17
        if xx+cw>gw-12:row+=1;xx=0
        legend.append((m,chip,xx,row,cw));xx+=cw+5
    legend_rows=row+1 if legend else 0
    # Normal catalog sizes keep generous spacing. For unusually many subjects,
    # reduce the legend to a compact scale, keeping every chip on the sheet.
    legend_scale=min(1,48/max(1,legend_rows*15));legend_height=legend_rows*15*legend_scale
    bottom=25+legend_height+(8 if legend else 0);top=H-122
    box(c,margin,bottom,gw,top-bottom,colors.white,LINE,9)
    x0=margin+tw;head=top-25
    for i,day in enumerate(DAYS):
        x=x0+i*colw+2;box(c,x,head,colw-4,17,PALE)
        c.setFillColor(INK);c.setFont('Helvetica-Bold',8.5);c.drawCentredString(x+(colw-4)/2,head+5,day)
    # Short subdivisions occur when two groups have different timing. Give
    # these less height, while preserving all of the actual time boundaries.
    weights=[.46 if s['recess'] else max(.45,min(1.3,(s['end']-s['begin'])/50)) for s in spans]
    usable=head-bottom-11;unit=usable/max(1,sum(weights));layout=[];y=head-4
    for s,weight in zip(spans,weights):
        rh=unit*weight;y-=rh;layout.append((s,y,rh))
        if s['recess']:
            gap=min(2,rh*.12);fs=min(8,rh*.48)
            for day in range(5):
                x=x0+day*colw+2;box(c,x,y+gap,colw-4,max(.1,rh-2*gap),PALE,r=5)
                label(c,x+3,y+rh/2-fs*.34,f"Recreo · {clock(s['begin'])} – {clock(s['end'])}",fs,tint=MUTED,width=colw-10)
        else:
            fs=min(9,max(3.2,rh*.32));label(c,margin+8,y+rh*.59,clock(s['begin']),fs,True)
            label(c,margin+8,y+rh*.59-fs*1.14,clock(s['end']),fs*.88,tint=MUTED)
            for day in s.get('recess_days',[]):
                gap=min(1,rh*.10);x=x0+day*colw+2;box(c,x,y+gap,colw-4,max(.1,rh-2*gap),PALE,r=4)
                label(c,x+3,y+rh*.35,'Recreo',min(7,max(3,rh*.4)),tint=MUTED,width=colw-10)
            # No horizontal separator strokes: the whitespace and time labels
            # delimit rows, leaving merged blocks visually uninterrupted.
    for e in events:
        hits=[(s,y,rh) for s,y,rh in layout if not s['recess'] and s['begin']<e['end'] and e['begin']<s['end']]
        if not hits:continue
        raw_top=hits[0][1]+hits[0][2];raw_bottom=hits[-1][1];gap=min(1.7,(raw_top-raw_bottom)*.10)
        yt=raw_top-gap;yb=raw_bottom+gap;ht=yt-yb
        lane_width=(colw-4)/e['lanes'];x=x0+e['day']*colw+2+e['lane']*lane_width;w=lane_width-min(2,lane_width*.10)
        shade=colors.HexColor(e['color']);box(c,x,yb,w,ht,tint(e['color']),r=5)
        c.setFillColor(shade);bar=min(2.4,w*.16);c.roundRect(x,yb,bar,ht,min(1.2,bar/2,ht/3),fill=1,stroke=0)
        pad=min(6,w*.12);avail=w-pad*2
        size=min(9 if e['lanes']==1 else 8,max(3,ht*.27),max(3,avail/3));yy=yt-size-3
        warn=e['conflict'] and e['lane']>0 and w>=24 and ht>=13
        label(c,x+pad,yy,short(e)+(f" · {e['code']}" if e['lanes']==1 else ''),size,True,shade,width=avail-(10 if warn else 0))
        if warn:
            c.setFillColor(WARN);c.circle(x+w-7,yy+size*.35,4,stroke=0,fill=1);label(c,x+w-8.1,yy,'!',6.5,True,colors.white)
        fs=min(8,max(3.2,size*.9));step=fs*1.15;yy-=step
        room=' / '.join(e['rooms']);count=len(e['ids']);context=f"{e['year']}º {e['cycle_abbr']}"
        # Reserve a line for the classroom before spending space on names.
        if e['lanes']==1:
            maxlines=max(0,min(3,int((yy-yb-3)/step)-1))
            for line in wrap(e['name'],avail,fs)[:maxlines]:label(c,x+pad,yy,line,fs,width=avail);yy-=step
        info=room+(f' · {count} sesiones' if count>1 else '')+(' · '+e['teacher'] if e.get('teacher') and isinstance(e['teacher'],str) else '')
        if e['lanes']>1:
            if yy-step>=yb+3:
                for line in wrap(info,avail,fs)[:max(1,int((yy-yb-3)/step)-1)]:
                    label(c,x+pad,yy,line,fs,tint=MUTED,width=avail);yy-=step
                if yy>=yb+3:label(c,x+pad,yy,context,fs,tint=MUTED,width=avail)
            elif yy>=yb+2:label(c,x+pad,yy,room+' · '+context,fs,tint=MUTED,width=avail)
        else:
            for line in wrap(info,avail,fs):
                if yy<yb+2:break
                label(c,x+pad,yy,line,fs,tint=MUTED,width=avail);yy-=step
    if not events:
        c.setFont('Helvetica',10);c.setFillColor(MUTED);c.drawCentredString(W/2,(bottom+head)/2,'No hay sesiones en el horario seleccionado.')
    for m,chip,xx,row,cw in legend:
        x=margin+6+xx;yy=bottom-7-(row+1)*15*legend_scale
        box(c,x,yy,cw,13*legend_scale,tint(m['color']),r=6)
        shade=colors.HexColor(m['color']);c.setFillColor(shade);c.circle(x+5,yy+6.5*legend_scale,2*legend_scale,fill=1,stroke=0)
        label(c,x+10,yy+4*legend_scale,chip,7*legend_scale,True,shade)
    label(c,margin,12,'IES San Clemente · Santiago de Compostela',7,tint=MUTED)
    c.setFillColor(MUTED);c.setFont('Helvetica',7);c.drawRightString(right,12,f'Generado el {today:%d/%m/%Y}')
    c.showPage();c.save();return out.getvalue()
