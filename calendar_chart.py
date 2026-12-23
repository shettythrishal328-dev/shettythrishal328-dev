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

def night(value='1;1;0;0;1'):
    return f'<animate attributeName="opacity" values="{value}" keyTimes="0;.28;.49;.73;1" dur="32s" repeatCount="indefinite"/>'

def constellation():
    # Project a tubular trefoil. Shade the visible surface with ASCII glyphs.
    from math import sin,cos,tau,sqrt
    grid={}
    path=[]
    for i in range(480):
        a=tau*i/480
        x=651+21*(sin(a)+2*sin(2*a))
        y=90+18*(cos(a)-2*cos(2*a))
        z=25*sin(3*a)
        path.append(f'{x:.1f},{y:.1f}')
        for u in range(round(x/3.5)-4,round(x/3.5)+5):
            for v in range(round(y/5)-3,round(y/5)+4):
                dx,dy=(u*3.5-x)/13,(v*5-y)/12
                if dx*dx+dy*dy>=1: continue
                dz=sqrt(1-dx*dx-dy*dy)
                depth=z+13*dz
                b=max(0,min(.999,.31-.32*dx-.41*dy+.32*dz+depth*.004))
                if depth>grid.get((u,v),(-99,))[0]:grid[u,v]=(depth,b)
    out=['''<g><defs>
    <linearGradient id="midnight" x2="0" y2="1"><stop stop-color="#050920"/><stop offset=".45" stop-color="#142950"/><stop offset=".73" stop-color="#377891"/><stop offset="1" stop-color="#a796da"/></linearGradient>
    <radialGradient id="aura"><stop stop-color="#4b8aaa"/><stop offset="1" stop-color="#34509a" stop-opacity="0"/></radialGradient>
    <radialGradient id="spark"><stop stop-color="#fff"/><stop offset=".25" stop-color="#8dfffa" stop-opacity=".7"/><stop offset="1" stop-color="#9ee7ff" stop-opacity="0"/></radialGradient></defs>
    <rect width="846" height="192" fill="url(#midnight)"/><ellipse cx="651" cy="85" rx="180" ry="126" fill="url(#aura)"/>''',night()]
    for i in range(30):
        y=24+i*3
        col='#71ffda' if i<16 else '#b297ff'
        out.append(f'<path d="M340 {y} Q440 {y+75} 532 {y+14}T866 {y+40}" fill="none" stroke="{col}" stroke-width="3.7" opacity="{.01+.094*sin(i*.105)**2:.3f}"><animateTransform attributeName="transform" type="translate" values="-15 0;20 -14;-15 0" begin="-{i*.19:.2f}s" dur="18s" repeatCount="indefinite"/></path>')
    out.append('</g>')
    sky=''.join(out)
    out=['''<g><g><animateTransform attributeName="transform" type="translate" values="0 0;0 -5;0 0" dur="12s" repeatCount="indefinite"/>
    <g fill="none" stroke="#bdedff" transform="rotate(-19 651 82)"><ellipse cx="651" cy="82" rx="111" ry="35" opacity=".3" stroke-dasharray="1 4"/><ellipse cx="651" cy="82" rx="119" ry="40" stroke-width=".6" opacity=".24"/></g><g font-family="monospace" font-size="6.1" text-anchor="middle">''']
    for k,color in enumerate(['#4787a4','#6ec1da','#96ebf3','#bffff5','#e4fffb','#fff7d4']):
        out.append(f'<g fill="{color}">')
        for (u,v),(_,b) in grid.items():
            if int(b*6)==k:
                out.append(f'<text x="{u*3.5}" y="{v*5+2}">{".:-=+*#%@"[round(b*8)]}</text>')
        out.append(f'<animate attributeName="opacity" values="1;.65;1" dur="6s" begin="-{k*.71}s" repeatCount="indefinite"/></g>')
    orbit='M'+'L'.join(path)+'Z'
    out.append(f'</g><g><circle r="14" fill="url(#spark)"/><circle r="2.4" fill="#fff"/><animateMotion path="{orbit}" dur="14s" repeatCount="indefinite"/></g></g>'+night()+'</g>')
    return sky,''.join(out)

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
    sky,knot=constellation()
    art.append(sky)
    for i in range(146):
        x,y=rng.randrange(846),rng.randrange(139)
        if x<424 and 29<y<132:continue
        a=rng.uniform(.22,.88)
        art.append(f'<circle cx="{x}" cy="{y}" r="{rng.uniform(.32,1.04):.2f}" opacity="{a:.2f}" fill="#fff9dc"><animate attributeName="opacity" values="{a:.2f};.13;{a:.2f}" begin="-{i%9}s" dur="{4+i%6}s" repeatCount="indefinite"/></circle>')
    art.append('''<g opacity="0"><path d="M0 0L-92 35" stroke="url(#tail)" stroke-width="1.6"/><circle cx="-92" cy="35" r="1.5" fill="#fff"/><animateTransform attributeName="transform" type="translate" values="750 -24;530 62;530 62" keyTimes="0;.15;1" dur="13s" repeatCount="indefinite"/><animate attributeName="opacity" values="0;1;0;0" keyTimes="0;.06;.15;1" dur="13s" repeatCount="indefinite"/></g>
    <circle cx="651" cy="141" r="49" fill="#ffedba" opacity="0"><animate attributeName="cy" values="210;210;138;132;210" keyTimes="0;.28;.49;.73;1" dur="32s" repeatCount="indefinite"/><animate attributeName="opacity" values="0;0;1;1;0" keyTimes="0;.28;.49;.73;1" dur="32s" repeatCount="indefinite"/></circle>''')
    for i in range(13):
        x,y=rng.randrange(400,844),rng.randrange(102,155)
        art.append(f'<path d="M{x} {y}l{rng.randrange(22,103)} -1" stroke="#ffbc97" opacity=".32" stroke-width="{1+i%2}"><animateTransform attributeName="transform" type="translate" values="-30 0;30 0;-30 0" dur="{35+i}s" repeatCount="indefinite"/></path>')
    art.append(knot)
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
    art.append('<g><rect y="204" width="846" height="66" fill="url(#midnight)" transform="translate(0 474) scale(1 -1)"/>'+night()+'</g>')
    for i in range(155):
        y=rng.randrange(205,268)
        sun=i<70
        x=651+rng.gauss(0,8+(y-204)*.51) if sun else rng.randrange(846)
        col='#ffd49e' if sun else '#b8abdf'
        art.append(f'<path d="M{x:.1f} {y}h{rng.randrange(4,32)}" stroke="{col}" opacity=".44"><animate attributeName="opacity" values=".07;{.85 if sun else .32};.07" begin="-{i%11*.53:.2f}s" dur="{3+i%6}s" repeatCount="indefinite"/></path>')
    art.append('<g><rect y="204" width="846" height="66" fill="#0e2952" opacity=".5"/>'+night())
    light_rng=random.Random(44)
    for j in range(60):
        y=light_rng.randrange(206,269)
        x=651+light_rng.gauss(0,15+(y-206)*.42)
        art.append(f'<path d="M{x:.1f} {y}h{light_rng.randrange(2,17)}" stroke="#7eeeff"><animate attributeName="opacity" values=".04;.72;.04" begin="-{j*.17:.2f}s" dur="{4+j%5}s" repeatCount="indefinite"/></path>')
    art.append('</g>')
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

def skill_tiles(folder):
    # Cache each icon with its caption so they wrap together on narrow screens.
    origin='https://raw.githubusercontent.com/tandpfun/skill-icons/main/'
    filenames={"py":"Python-Dark.svg","cpp":"CPP.svg","c":"C.svg","java":"Java-Dark.svg","js":"JavaScript.svg","ts":"TypeScript.svg","html":"HTML.svg","css":"CSS.svg","react":"React-Dark.svg","nextjs":"NextJS-Dark.svg","svg":"SVG-Dark.svg","nodejs":"NodeJS-Dark.svg","express":"ExpressJS-Dark.svg","django":"Django.svg","fastapi":"FastAPI.svg","flask":"Flask-Dark.svg","graphql":"GraphQL-Dark.svg","postgres":"PostgreSQL-Dark.svg","mysql":"MySQL-Dark.svg","mongodb":"MongoDB.svg","firebase":"Firebase-Dark.svg","git":"Git.svg","github":"Github-Dark.svg","gitlab":"GitLab-Dark.svg","githubactions":"GithubActions-Dark.svg","linux":"Linux-Dark.svg"}
    if not (folder/'LICENSE').exists():
        with urllib.request.urlopen(origin+'LICENSE',timeout=15) as res:
            (folder/'LICENSE').write_bytes(res.read())
    from xml.etree import ElementTree
    from concurrent.futures import ThreadPoolExecutor
    folder.mkdir(exist_ok=True)
    skills=[["py","Python"],["cpp","C++"],["c","C"],["java","Java"],["js","JavaScript"],["ts","TypeScript"],["sql","SQL"],["html","HTML5"],["css","CSS3"],["react","React.js"],["nextjs","Next.js"],["svg","SVG"],["canvas","Canvas"],["nodejs","Node.js"],["express","Express.js"],["django","Django"],["fastapi","FastAPI"],["flask","Flask"],["graphql","GraphQL"],["postgres","PostgreSQL"],["mysql","MySQL"],["mongodb","MongoDB"],["firebase","Firebase"],["git","Git"],["github","GitHub"],["gitlab","GitLab"],["githubactions","GitHub Actions"],["linux","Linux"]]
    symbols={
        'sql':'<rect width="40" height="40" rx="9" fill="#155886"/><g fill="none" stroke="#fff" stroke-width="1.8"><ellipse cx="20" cy="11" rx="10" ry="4"/><path d="M10 11V29C10 35 30 35 30 29V11M10 17C10 23 30 23 30 17M10 23C10 29 30 29 30 23"/></g>',
        'canvas':'<rect width="40" height="40" rx="9" fill="#442f74"/><rect x="7" y="8" width="26" height="24" rx="3" stroke="#fff" stroke-width="1.7" fill="none"/><circle cx="15" cy="16" r="3" fill="#ffcd86"/><path d="M9 28L16 21L20 24L26 16L31 23V30H9Z" fill="#b4a3ff"/>'}
    def tile(pair):
        key,label=pair
        target=folder/(key+'.svg')
        if target.exists():return
        icon=symbols.get(key)
        if not icon:
            try:
                with urllib.request.urlopen(origin+'icons/'+filenames[key],timeout=12) as res:
                    data=res.read()
                if not ElementTree.fromstring(data).tag.endswith('svg'):raise ValueError('Not an SVG')
                source=data.decode('utf-8')
                content=source[source.index('>',source.index('<svg'))+1:source.rindex('</svg>')]
                box=ElementTree.fromstring(data).get('viewBox','0 0 256 256')
                icon=f'<svg xmlns:xlink="http://www.w3.org/1999/xlink" width="40" height="40" viewBox="{box}">{content}</svg>'
            except Exception as err:
                print('Unavailable skill icon',key,type(err).__name__)
                return
        svg=('<svg xmlns="http://www.w3.org/2000/svg" width="100" height="78" viewBox="0 0 100 78">'
             '<style>text{fill:#24292f}@media(prefers-color-scheme:dark){text{fill:#e6edf3}}</style>'
             f'<g transform="translate(30 3)">{icon}</g>'
             f'<text x="50" y="63" text-anchor="middle" font-family="Arial,sans-serif" font-size="12.5">{label}</text></svg>')
        target.write_text(svg)
    with ThreadPoolExecutor(max_workers=3) as pool:list(pool.map(tile,skills))

def refresh():
    folder=Path('artwork')
    folder.mkdir(exist_ok=True)
    result=query('contributionsCollection{contributionCalendar{totalContributions weeks{contributionDays{date contributionCount}}}}')
    calendar=result['contributionsCollection']['contributionCalendar']
    days={dt.date.fromisoformat(d['date']):d['contributionCount'] for w in calendar['weeks'] for d in w['contributionDays']}
    if len(days)<360: raise ValueError('Incomplete contribution calendar')
    days=daily_counts(days)
    skill_tiles(folder/'skills')
    (folder/'afterglow.svg').write_text(skyline(days))
    Path('signal.svg').write_text(render(days,calendar['totalContributions']))

if __name__=='__main__':
    refresh()
