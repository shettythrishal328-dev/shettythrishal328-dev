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

def skyline(days):
    # One sample per day on the middle ridge. Fixed seed keeps the sky stable.
    import random
    from math import sin, cos, log1p, exp
    rng=random.Random(328)
    last=max(days)
    values=[days.get(last-dt.timedelta(days=i),0) for i in range(364,-1,-1)]
    peaks=[(i/364*846,log1p(n)) for i,n in enumerate(values) if n]
    art=['''<defs>
    <linearGradient id="dusk" x2="0" y2="1"><stop stop-color="#080e22"/><stop offset=".36" stop-color="#273258"/><stop offset=".61" stop-color="#aa6281"/><stop offset=".78" stop-color="#ffa577"/></linearGradient>
    <radialGradient id="glow"><stop stop-color="#ffbe7b"/><stop offset=".37" stop-color="#fa8169" stop-opacity=".76"/><stop offset="1" stop-color="#fe706e" stop-opacity="0"/></radialGradient>
    <linearGradient id="water" x2="0" y2="1"><stop stop-color="#b06c89"/><stop offset=".35" stop-color="#493e6b"/><stop offset="1" stop-color="#131b39"/></linearGradient>
    <linearGradient id="mist"><stop stop-color="#141a37"/><stop offset=".76" stop-color="#87506b"/><stop offset="1" stop-color="#382948"/></linearGradient>
    <linearGradient id="tail"><stop stop-color="#fff" stop-opacity="0"/><stop offset="1" stop-color="#fff2cf"/></linearGradient></defs>
    <rect width="846" height="270" fill="url(#dusk)"/>
    <ellipse cx="651" cy="157" rx="291" ry="173" fill="url(#glow)"/>''']
    for i in range(146):
        x,y=rng.randrange(846),rng.randrange(139)
        if x<424 and 29<y<132:continue
        a=rng.uniform(.22,.88)
        art.append(f'<circle cx="{x}" cy="{y}" r="{rng.uniform(.32,1.04):.2f}" opacity="{a:.2f}" fill="#fff9dc"><animate attributeName="opacity" values="{a:.2f};.13;{a:.2f}" begin="-{i%9}s" dur="{4+i%6}s" repeatCount="indefinite"/></circle>')
    art.append('''<g opacity="0"><path d="M0 0L-92 35" stroke="url(#tail)" stroke-width="1.6"/><circle cx="-92" cy="35" r="1.5" fill="#fff"/><animateTransform attributeName="transform" type="translate" values="750 -24;530 62;530 62" keyTimes="0;.15;1" dur="13s" repeatCount="indefinite"/><animate attributeName="opacity" values="0;1;0;0" keyTimes="0;.06;.15;1" dur="13s" repeatCount="indefinite"/></g>
    <circle cx="651" cy="141" r="49" fill="#ffedba"><animate attributeName="cy" values="141;134;141" dur="26s" repeatCount="indefinite"/></circle>''')
    for i in range(13):
        x,y=rng.randrange(400,844),rng.randrange(102,155)
        art.append(f'<path d="M{x} {y}l{rng.randrange(22,103)} -1" stroke="#ffbc97" opacity=".32" stroke-width="{1+i%2}"><animateTransform attributeName="transform" type="translate" values="-30 0;30 0;-30 0" dur="{35+i}s" repeatCount="indefinite"/></path>')
    for layer,col in enumerate(['url(#mist)','#393051','#1c213e','#10182e']):
        points=[]
        for x in range(0,847,2):
            h=abs(x-651)/651
            y=169+layer*15-39*h-abs(sin(x*.018+layer*4))*21-abs(sin(x*.047+layer))*7-abs(sin(x*.13))*3+rng.uniform(-1.8,1.8)
            if layer==1:
                y-=max((min(62,18*b)*exp(-((x-pos)/(8+b*7))**2) for pos,b in peaks),default=0)
            points.append(f'{x},{y:.1f}')
        art.append(f'<polygon points="0,227 {" ".join(points)} 846,227" fill="{col}"/>')
    art.append('<rect y="204" width="846" height="66" fill="url(#water)"/>')
    for i in range(155):
        y=rng.randrange(205,268)
        sun=i<70
        x=651+rng.gauss(0,8+(y-204)*.51) if sun else rng.randrange(846)
        col='#ffd49e' if sun else '#b8abdf'
        art.append(f'<path d="M{x:.1f} {y}h{rng.randrange(4,32)}" stroke="{col}" opacity=".44"><animate attributeName="opacity" values=".07;{.85 if sun else .32};.07" begin="-{i%11*.53:.2f}s" dur="{3+i%6}s" repeatCount="indefinite"/></path>')
    for side in (0,1):
        boundary=493 if not side else 129
        pts=[]
        for u in range(boundary):
            x=846-u if side else u
            f=1-u/boundary
            y=274-85*f**.72+sin(u*.032)*5*f
            pts.append(f'{x},{y:.1f}')
            if rng.random()<.23:
                h=4+f*rng.uniform(12,55)
                for j in range(3):
                    tip=y-h+j*h*.24
                    w=h*(.085+.048*j)
                    art.append(f'<path d="M{x} {tip:.1f}l-{w:.1f} {h*.57:.1f}h{2*w:.1f}Z" fill="#090e20"/>')
        edge=846*side
        art.append(f'<polygon points="{edge},270 {" ".join(pts)} {x},270" fill="#090e20"/>')
    art.append('''<text x="36" y="81" fill="#fff8ed" font-size="53" font-weight="700" letter-spacing="-2.6">Thrishal Shetty</text>
    <text x="39" y="110" font-size="13" font-family="monospace" letter-spacing="1.6" fill="#fff0df">FULL-STACK DEVELOPER  /  INDIA</text>''')
    return panel(846,270,''.join(art))

def refresh():
    folder=Path('artwork')
    folder.mkdir(exist_ok=True)
    result=query('contributionsCollection{contributionCalendar{totalContributions weeks{contributionDays{date contributionCount}}}}')
    calendar=result['contributionsCollection']['contributionCalendar']
    days={dt.date.fromisoformat(d['date']):d['contributionCount'] for w in calendar['weeks'] for d in w['contributionDays']}
    if len(days)<360: raise ValueError('Incomplete contribution calendar')
    days=daily_counts(days)
    (folder/'horizon.svg').write_text(skyline(days))
    Path('signal.svg').write_text(render(days,calendar['totalContributions']))

if __name__=='__main__':
    refresh()
