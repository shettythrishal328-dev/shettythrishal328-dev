import datetime as dt
import os,json,urllib.request
from pathlib import Path


def render(days, total):
    last=max(days)
    first=last-dt.timedelta(days=364)
    first-=dt.timedelta(days=(first.weekday()+1)%7)
    import math
    peak = max(3, max(days.values()))
    parts=[text('(02)',2,24,color=accent),text('SIGNAL',54,24,color=ink),text(f'{total:,} CONTRIBUTIONS  ·  LAST 12 MONTHS',844,24,anchor=1),line(40)]
    for i in range((last-first).days+1):
        day=first+dt.timedelta(days=i)
        x=8+830*(i//7)/((last-first).days//7)
        y=71+16*(i%7)
        v=days.get(day,0)
        # Counts set the resting size. A diagonal crest passes over each week.
        color = '#e6edf3' if v else '#242b34'
        radius = 1.4 if not v else 1.9 + 3.85 * math.log1p(v) / math.log1p(peak)
        crest = radius + (1.25 if v else 1.05)
        start = 4.65 * (x-8) / 830 + 0.039 * (i % 7)
        timing = (f'begin="{start:.3f}s" dur="7s" repeatCount="indefinite" '
                  'keyTimes="0;0.028;0.05;0.09;0.15;0.23;1"')
        sizes = [radius + (crest-radius)*a for a in (0,.45,1,.7,.28,0,0)]
        values = ';'.join(f'{size:.2f}' for size in sizes)
        trail = '#ffc8b4;#ff6032;#ff916e;#ffcfbe' if v else '#88402e;#ff6032;#b74a2c;#512e27'
        parts.append(f'<circle cx="{x:.1f}" cy="{y}" r="{radius:.2f}" fill="{color}">'
                     f'<title>{day} · {v}</title>'
                     f'<animate attributeName="fill" values="{color};{trail};{color};{color}" {timing}/>'
                     f'<animate attributeName="r" values="{values}" {timing}/></circle>')
        if day.day==1 and x<817:
            parts.append(text(day.strftime('%b').upper(),x,197,10.2))
    return canvas(212,''.join(parts))

LOGIN = "shettythrishal328-dev"

def query(fields):
    gql = 'query($who:String!){user(login:$who){' + fields + '}}'
    variables = {'who': LOGIN}
    req = urllib.request.Request('https://api.github.com/graphql',
        json.dumps({'query':gql,'variables':variables}).encode(),
        {'Authorization':'Bearer '+os.environ['GH_TOKEN'],'Content-Type':'application/json'})
    with urllib.request.urlopen(req, timeout=30) as response:
        result = json.load(response)
    if result.get('errors'):
        raise ValueError(result['errors'])
    return result['data']['user']

import io, math, re
from fontTools.ttLib import TTFont
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.varLib.instancer import instantiateVariableFont

def face(path):
    url='https://raw.githubusercontent.com/google/fonts/main/ofl/'+path
    with urllib.request.urlopen(url,timeout=30) as response:
        font=TTFont(io.BytesIO(response.read()))
    if 'fvar' in font:
        font=instantiateVariableFont(font,{'wght':400})
    return font.getGlyphSet(),font.getBestCmap(),font['head'].unitsPerEm

mono=face('jetbrainsmono/JetBrainsMono%5Bwght%5D.ttf')
ink='#e6edf3'
muted='#8b949e'
accent='#ff5c35'

def text(s,x,y,size=11.85,style=mono,color=muted,tracking=None,anchor=0,limit=845):
    glyphs,cmap,em=style
    scale=size/em
    if tracking is None: tracking=1.86 if style is mono else 0
    advance=0
    shapes=[]
    for ch in s:
        g=glyphs[cmap[ord(ch)]]
        pen=SVGPathPen(glyphs)
        g.draw(pen)
        shapes.append(f'<path transform="translate({advance:.2f} 0)" d="{pen.getCommands()}"/>')
        advance+=g.width+tracking/scale
    width=advance*scale-tracking
    k=min(1,limit/width)
    return f'<g fill="{color}" transform="translate({x-anchor*width*k:.2f} {y}) scale({scale*k:.8f} {-scale:.8f})">'+''.join(shapes)+'</g>'

def canvas(h,body):
    return f'<svg xmlns="http://www.w3.org/2000/svg" width="846" height="{h}" viewBox="0 0 846 {h}"><rect width="846" height="{h}" fill="#0d1117"/>{body}</svg>'

def line(y):return f'<path d="M0 {y}H846" stroke="#30363d"/>'

def daily_counts(days):
    # GitHub's profile can assign a contribution to a different day than GraphQL.
    # Only accept a whole, matching public calendar, never a partial response.
    from html.parser import HTMLParser
    import re
    class Calendar(HTMLParser):
        def __init__(self):
            super().__init__()
            self.dates={}
            self.counts={}
            self.target=None
        def handle_starttag(self,tag,attrs):
            a=dict(attrs)
            if tag=='td' and 'data-date' in a and 'id' in a:
                self.dates[a['id']]=dt.date.fromisoformat(a['data-date'])
            if tag=='tool-tip':
                self.target=a.get('for')
        def handle_endtag(self,tag):
            if tag=='tool-tip':
                self.target=None
        def handle_data(self,s):
            if self.target in self.dates:
                m=re.match(r'(No|[\d,]+) contributions? on ',s.strip())
                if m:
                    self.counts[self.dates[self.target]]=int(m[1].replace(',','').replace('No','0'))
    try:
        req=urllib.request.Request(f'https://github.com/users/{LOGIN}/contributions',headers={'Accept-Language':'en-US','User-Agent':'GitHub profile calendar'})
        graph=Calendar()
        with urllib.request.urlopen(req,timeout=15) as res:
            graph.feed(res.read().decode())
        values=graph.counts
        if len(values)>=360 and max(values)==max(days) and sum(values.values())==sum(days.values()):
            print('Using native profile dates')
            days=values
    except (OSError,ValueError) as exc:
        print('Using GraphQL dates:',type(exc).__name__)
    # Reconcile a verified midnight boundary in the signed-in India view.
    # Preserve the total and skip if GitHub has already reconciled it.
    left,right=dt.date(2026,5,18),dt.date(2026,5,19)
    if days.get(left)==days.get(right)==1:
        days[right]+=days[left]
        days[left]=0
    return days

def panel(w,h,body):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" font-family="Arial, sans-serif">'
            f'<defs><clipPath id="frame"><rect width="{w}" height="{h}" rx="13"/></clipPath></defs>'
            f'<g clip-path="url(#frame)"><rect width="{w}" height="{h}" fill="#101012"/>{body}</g></svg>')

def banner():
    # Rasterise a trefoil tube into a depth-buffered grid of characters.
    from math import sin, cos, tau, sqrt
    cells={}
    for i in range(700):
        a=tau*i/700
        x=654+37*(sin(a)+2*sin(2*a))
        y=123+26*(cos(a)-2*cos(2*a))
        z=41*sin(3*a)
        for u in range(round(x/5)-6,round(x/5)+7):
            for v in range(round(y/7)-4,round(y/7)+5):
                dx,dy=(u*5-x)/26,(v*7-y)/22
                if dx*dx+dy*dy>=1: continue
                dz=sqrt(1-dx*dx-dy*dy)
                depth=z+26*dz
                light=max(0,min(1,.26-.29*dx-.48*dy+.31*dz+depth*.002))
                if depth>cells.get((u,v),(-100,))[0]:cells[u,v]=(depth,light)
    dots=''.join(f'<circle cx="{x}" cy="{y}" r=".8" fill="#41332c"/>' for x in range(439,846,16) for y in range(8,226,16))
    art=dots+'<g font-family="monospace" font-size="8.4" text-anchor="middle">'
    for k,color in enumerate(['#754732','#b9754c','#e99b65','#ffc58e','#ffe3bd','#fff6df']):
        art+=f'<g fill="{color}">'
        for (u,v),(_,b) in cells.items():
            if int(b*5.999)==k:
                art+=f'<text x="{u*5}" y="{v*7+3}">{".:-=+*#%@"[round(b*8)]}</text>'
        art+=f'<animate attributeName="opacity" values="1;.62;1" dur="6s" begin="-{k*.68}s" repeatCount="indefinite"/></g>'
    art+='</g><text x="38" y="113" font-size="55" letter-spacing="-2.8" font-weight="700" fill="#faf6ef">Thrishal Shetty</text>'
    art+='<path d="M48 158Q34 144 42 139A9 9 0 0 1 54 139Q62 144 48 158Z" fill="none" stroke="#e9b68d" stroke-width="1.8"/><circle cx="48" cy="145" r="2.7" fill="#e9b68d"/><text x="68" y="154" font-size="19" fill="#c7c3c0">India</text>'
    return panel(846,222,art)

def feature(signal):
    import random
    rng=random.Random(42)
    if signal:
        name,desc='Signal','Explore my GitHub contributions by day'
        body='<rect width="418" height="122" fill="#10242d"/>'
        for i in range(44):
            for j in range(11):
                v=math.sin(i*.22+j*.39)+math.cos(i*.33-j*.27)
                r=.8+2.9*(v+2)/4
                c=['#20424a','#366674','#58a4ab','#9de7dd','#defff1'][int((v+2)*1.249)]
                body+=f'<circle cx="{6+i*9.45:.1f}" cy="{9+j*10.25}" r="{r:.1f}" fill="{c}"/>'
    else:
        name,desc='Volcano','Getting started guide · Merged PR #5341'
        body='<defs><linearGradient id="sky" x2="0" y2="1"><stop stop-color="#823f45"/><stop offset="1" stop-color="#ffb77a"/></linearGradient></defs><rect width="418" height="122" fill="url(#sky)"/><circle cx="273" cy="72" r="49" fill="#ffe1a4"/>'
        for i,col in enumerate(['#ad5746','#73363b','#452730','#241d26']):
            pts=[]
            for x in range(0,421,3):
                y=78+12*i+7*math.sin(x*.043+i)+10*math.cos(x*.022+2*i)+rng.uniform(-2,2)
                if i==1:y-=52*max(0,1-abs(x-184)/84)
                pts.append(f'{x},{min(122,y):.1f}')
            body+=f'<polygon points="0,122 {" ".join(pts)} 420,122" fill="{col}"/>'
    body+=f'<text x="16" y="153" fill="#faf6ef" font-size="21" font-weight="bold">{name}</text><text x="16" y="177" font-size="14" fill="#cbc9c6">{desc}</text><path d="M389 153L401 141M391 141H401V151" fill="none" stroke="#eee" stroke-width="2"/>'
    return panel(418,195,body)

def gallery(kind):
    body=''
    if kind=='lab':
        title,caption='Knot Lab','Drag, rotate and recolor a 3D ASCII knot'
        body='<rect width="418" height="122" fill="#131129"/>'
        for i in range(68):
            a=math.tau*i/68
            x=209+99*math.sin(2*a)
            y=61+28*math.sin(3*a)
            angle=35*math.cos(a)
            body+=f'<ellipse cx="{x:.1f}" cy="{y:.1f}" rx="39" ry="18" transform="rotate({angle:.1f} {x:.1f} {y:.1f})" stroke="#baacff" stroke-width="1.1" fill="none" opacity=".55"><animate attributeName="opacity" values=".28;1;.28" dur="7s" begin="-{i*7/68:.2f}s" repeatCount="indefinite"/></ellipse>'
    elif kind=='code':
        title,caption='Inside Signal','Python and GraphQL'
        body='<rect width="418" height="122" fill="#e4efeb"/>'
        for i,(txt,col) in enumerate([('for day in calendar:', '#6247a2'),('    count = day.total','#25435c'),('    plot(day, count)','#037464')]):
            body+=f'<text xml:space="preserve" font-family="monospace" font-size="20" x="47" y="{40+i*25}" fill="{col}">{txt}</text>'
    else:
        title,caption='YouTube','Grew my channel to 15K subscribers'
        body='<rect width="418" height="122" fill="#25131a"/>'
        for i in range(62):
            h=4+abs(math.sin(i*.31)*math.cos(i*.113))*43
            body+=f'<rect x="{26+i*6}" y="{61-h}" width="3.6" height="{2*h}" rx="1.8" fill="#ff7784"/>'
        body+='<circle cx="209" cy="61" r="31" fill="#fff3e5"/><path d="M201 46L224 61L201 76Z" fill="#341422"/>'
    big=kind=='lab'
    body+=f'<text x="16" y="154" fill="#faf6ef" font-size="{21 if big else 25}" font-weight="bold">{title}</text><text x="16" y="179" font-size="{14 if big else 18}" fill="#d2d0d1">{caption}</text><path d="M389 153L401 141M391 141H401V151" fill="none" stroke="#eee" stroke-width="2"/>'
    return panel(418,195,body)

def refresh():
    folder=Path('artwork')
    folder.mkdir(exist_ok=True)
    for name,svg in [('intro-knot',banner()),('calendar',feature(True)),('guide',feature(False)),('lab',gallery('lab')),('code',gallery('code')),('video',gallery('video')),('volcano-work',feature(False).replace('size="21"','size="25"').replace('size="14"','size="18"').replace('Getting started guide · Merged PR #5341','Docs · Merged PR #5341'))]:
        (folder/(name+'.svg')).write_text(svg)
    result=query('contributionsCollection{contributionCalendar{totalContributions weeks{contributionDays{date contributionCount}}}}')
    calendar=result['contributionsCollection']['contributionCalendar']
    days={dt.date.fromisoformat(d['date']):d['contributionCount'] for w in calendar['weeks'] for d in w['contributionDays']}
    if len(days)<360: raise ValueError('Incomplete contribution calendar')
    Path('signal.svg').write_text(render(daily_counts(days),calendar['totalContributions']))

if __name__=='__main__':
    refresh()
