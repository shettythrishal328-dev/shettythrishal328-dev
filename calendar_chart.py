import datetime as dt
import os,json,urllib.request
from pathlib import Path


def profile_grid(rows, heading, months, total):
    # A README image has a single hover target. Group empty spans only.
    import hashlib
    folder=Path('artwork/grid')
    folder.mkdir(parents=True, exist_ok=True)
    used=set()
    def image(svg, width, label='', url=''):
        path=folder/('signal-'+hashlib.sha256(svg.encode()).hexdigest()[:16]+'.svg')
        used.add(path)
        path.write_text(svg)
        img=f'<img width="{width:.5f}%" src="{path}" alt="{label}" title="{label}">'
        if url:
            return f'<a href="{url}" title="{label}">{img}</a>'
        return f'<picture>{img}</picture>'
    lines=[image(canvas(59,heading),100,f'{total:,} contributions in the last 12 months')]
    cols=len(rows[0])
    step=830/(cols-1)
    for r,row in enumerate(rows):
        chunks=[]
        a=0
        while a<len(row):
            day,n,_=row[a]
            b=a+1
            while not n and b<len(row) and not row[b][1]:
                b+=1
            w=step*(b-a)
            x=8+(a-.5)*step
            y=63+16*r
            body=''.join(item[2] for item in row[a:b])
            svg=(f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="16" viewBox="{x} {y} {w} 16">'
                 f'<rect x="{x}" y="{y}" width="{w}" height="16" fill="#0d1117"/>{body}</svg>')
            label=url=''
            if n:
                suffix='th' if 11<=day.day<=13 else {1:'st',2:'nd',3:'rd'}.get(day.day%10,'th')
                noun='contribution' if n==1 else 'contributions'
                label=f'{n:,} {noun} on {day:%B} {day.day}{suffix}.'
                url=f'https://{LOGIN}.github.io/{LOGIN}/?day={day}'
            chunks.append(image(svg,99.95*(b-a)/cols,label,url))
            a=b
        lines.append(''.join(chunks))
    lines.append(image(canvas(37,''.join(months)),100))
    for path in folder.glob('signal-*.svg'):
        if path not in used:
            path.unlink()
    file=Path('README.md')
    md=file.read_text()
    start,end='<!-- signal:start -->','<!-- signal:end -->'
    if start in md:
        a=md.index(start)
        b=md.index(end,a)+len(end)
    else:
        a=md.rindex('<picture>',0,md.index('/signal.svg"'))
        b=md.index('\n\n',md.index('[Explore the interactive calendar',a))
    block=start+'\n<p>'+'<br>\n'.join(lines)+'</p>\n\n'
    block+=f'Hover over a white dot for its daily count. Tap to open that day in the [interactive calendar ↗](https://{LOGIN}.github.io/{LOGIN}/).\n\n'+end
    file.write_text(md[:a]+block+md[b:])

def render(days, total):
    last=max(days)
    first=last-dt.timedelta(days=364)
    first-=dt.timedelta(days=(first.weekday()+1)%7)
    import math
    peak = max(3, max(days.values()))
    parts=[text('(02)',2,24,color=accent),text('SIGNAL',54,24,color=ink),text(f'{total:,} CONTRIBUTIONS  ·  LAST 12 MONTHS',844,24,anchor=1),line(40)]
    heading=''.join(parts)
    rows=[[] for _ in range(7)]
    months=[]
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
        rows[i%7].append((day,v,parts[-1]))
        if day.day==1 and x<817:
            parts.append(text(day.strftime('%b').upper(),x,197,10.2))
            months.append(text(day.strftime('%b').upper(),x,20,10.2))
    profile_grid(rows,heading,months,total)
    return canvas(212,''.join(parts))

LOGIN = "shettythrishal328-dev"

def query(fields, after=None):
    gql = 'query($who:String!,$cursor:String){user(login:$who){' + fields + '}}'
    variables = {'who': LOGIN, 'cursor': after}
    req = urllib.request.Request('https://api.github.com/graphql',
        json.dumps({'query':gql,'variables':variables}).encode(),
        {'Authorization':'Bearer '+os.environ['GH_TOKEN'],'Content-Type':'application/json'})
    with urllib.request.urlopen(req, timeout=30) as response:
        result = json.load(response)
    if result.get('errors'):
        raise ValueError(result['errors'])
    return result['data']['user']

def pages(field):
    after = None
    while True:
        data = query(field, after)
        yield data
        page = data['items']['pageInfo']
        if not page['hasNextPage']:
            return
        after = page['endCursor']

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
roman=face('instrumentserif/InstrumentSerif-Regular.ttf')
italic=face('instrumentserif/InstrumentSerif-Italic.ttf')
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

def counters(total, opened, merged, projects):
    body=''
    for x,label,value in [(2,'CONTRIBUTIONS · 1Y',total),(231,'PUBLIC PRS',opened),(440,'MERGED PRS',merged),(652,'PROJECTS',projects)]:
        body+=text(label,x,23)+text(f'{value:,}',x,68,42,roman,ink)
    return canvas(88,body)

def hero():
    body=text('OPEN SOURCE',2,22)+text('BUILDING IN PUBLIC',844,22,anchor=1)+line(40)
    body+='<circle cx="670" cy="18" r="3.5" fill="#ff5c35"><animate attributeName="opacity" values="1;.3;1" dur="3s" repeatCount="indefinite"/></circle>'
    body+=text('Thrishal',3,180,151,roman,ink,limit=500)+text('Shetty',3,303,144,italic,ink,limit=475)
    body+=text('Curiosity drives what I build.',3,365,29,italic)+text('20.59° N  78.96° E  INDIA',688,365,10.7,anchor=.5)+line(397)
    body+='<circle cx="688" cy="200" r="132" fill="none" stroke="#30363d"/>'
    # Orthographic projection. The visible hemisphere travels right to left.
    tilt=math.radians(22)
    ct,st=math.cos(tilt),math.sin(tilt)
    period=28
    samples=64
    def orbit(lat,lon,marker=False):
        frames=[]
        ring=math.cos(lat)
        north=math.sin(lat)
        for j in range(samples+1):
            angle=lon-math.tau*j/samples
            east=ring*math.sin(angle)
            near=ring*math.cos(angle)
            depth=(1+north*st+near*ct)/2
            frames.append((688+131*east,200+131*(near*st-north*ct),
                           .06+.94*depth**1.6,1.77*(.45+.75*depth)))
        tracks=[]
        for attr,values in zip(('cx','cy','opacity','r'),zip(*frames)):
            if marker and attr=='r':
                continue
            data=';'.join(f'{v:.2f}' for v in values)
            tracks.append(f'<animate attributeName="{attr}" dur="{period}s" repeatCount="indefinite" values="{data}"/>')
        x,y,opacity,r=frames[0]
        pos=f'cx="{x:.2f}" cy="{y:.2f}" opacity="{opacity:.2f}"'
        movement=''.join(tracks)
        if marker:
            return (f'<circle {pos} r="2.6" fill="{accent}">{movement}</circle>'
                    f'<g><animate attributeName="opacity" values=".7;0" dur="2.4s" repeatCount="indefinite"/>'
                    f'<circle {pos} r="3" stroke="{accent}" fill="none">{movement}'
                    '<animate attributeName="r" values="3;14" dur="2.4s" repeatCount="indefinite"/></circle></g>')
        return f'<circle {pos} r="{r:.2f}" fill="{ink}">{movement}</circle>'
    for i in range(-6,7):
        lat=math.radians(i*12)
        count=round(34*math.cos(lat))
        for j in range(count):
            body+=orbit(lat,math.tau*(j+.5*(i%2))/count)
    return canvas(400,body+orbit(math.radians(20.59),math.radians(90-(78.96-20)),True))

def record():
    body=text('(01)',2,27,color=accent)+text('RECORD',54,27,color=ink)+text('2025 — NOW',844,27,anchor=1)+line(43)
    rows=[('Finalist','Smart India Hackathon','2025','Reached the national finals with my team.',148),('Contributor','Volcano','MERGED','Revised the getting started guide in PR #5341.',190),('Documentation','Kyverno','3 PROPOSALS','Covered supply chain security, validation and troubleshooting.',226),('Creator','YouTube','VIDEO','Grew my channel to 15K subscribers.',148)]
    for i,(title,org,tag,desc,x) in enumerate(rows):
        y=88+i*92
        body+=text(f'0{i+1}',2,y)+text(title,54,y,31,roman,ink,limit=x-64)+text(org,x,y,31,italic)+text(tag,844,y,anchor=1)
        body+=text(desc,54,y+27,14,tracking=.1)+line(y+45)
    return canvas(412,body)

def footer():
    phrase=text('Built in India',6,64,46,italic,ink)+text('Curiosity drives what I build.',289,64,46,italic,ink,limit=470)
    phrase+='<circle cx="246" cy="51" r="6" fill="#ff5c35"/><circle cx="804" cy="51" r="6" fill="#ff5c35"/>'
    body='<g><animateTransform attributeName="transform" type="translate" from="0 0" to="-846 0" dur="24s" repeatCount="indefinite"/>'+phrase+'<g transform="translate(846 0)">'+phrase+'</g></g>'
    return canvas(148,line(1)+body+line(100)+text('THRISHAL SHETTY',2,129,10.5)+text('GITHUB.COM/SHETTYTHRISHAL328-DEV',844,129,10.5,anchor=1))


def console_panel():
    body='<rect x="1" y="1" width="844" height="76" rx="9" fill="#10161d" stroke="#30363d"/>'
    body+=text('~/thrishal',19,32,14,color=muted,tracking=0)+text('
    folder=Path('artwork')
    folder.mkdir(exist_ok=True)
    for name,body in [('terminal',console_panel()),('tools',ribbon()),('volcano',project_card(True)),('kyverno',project_card(False))]:
        (folder/(name+'.svg')).write_text(body)
    for name,body in [('hero',hero()),('record',record()),('footer',footer()),('skills',canvas(50,text('(03)',2,30,color=accent)+text('SKILLS IN PRACTICE',54,30,color=ink)+line(47))),('links',canvas(50,text('(04)',2,30,color=accent)+text('ELSEWHERE',54,30,color=ink)+line(47)))]:
        (folder/(name+'.svg')).write_text(body)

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

def refresh():
    art()
    projects=set()
    for data in pages("""items:repositories(first:100, after:$cursor, ownerAffiliations:[OWNER], privacy:PUBLIC, isFork:false){
        nodes{nameWithOwner} pageInfo{hasNextPage endCursor}}
        contributionsCollection{contributionCalendar{totalContributions weeks{contributionDays{date contributionCount}}}}"""):
        calendar=data['contributionsCollection']['contributionCalendar']
        projects.update(r['nameWithOwner'].lower() for r in data['items']['nodes'])
    public_prs=[]
    opened=merged=0
    for data in pages("""items:pullRequests(first:100,after:$cursor){
        nodes{merged mergedAt number repository{name nameWithOwner isPrivate isFork}} pageInfo{hasNextPage endCursor}}"""):
        for pr in data['items']['nodes']:
            repo=pr['repository']
            if repo['isPrivate']:
                continue
            public_prs.append(pr)
            opened+=1
            merged+=int(pr['merged'])
            name=repo['nameWithOwner'].lower()
            if not (repo['isFork'] and name.startswith(LOGIN+'/')):
                projects.add(name)
    projects.discard(LOGIN+'/'+LOGIN)
    days={dt.date.fromisoformat(d['date']):d['contributionCount'] for w in calendar['weeks'] for d in w['contributionDays']}
    if len(days)<360:
        raise ValueError('Incomplete calendar')
    days=daily_counts(days)
    Path('artwork/activity.svg').write_text(activity(days,public_prs))
    totals=(calendar['totalContributions'],opened,merged,len(projects))
    print("Contributions, public PRs, merged PRs, projects:",totals)
    Path('stats.svg').write_text(counters(*totals))
    Path('signal.svg').write_text(render(days, totals[0]))

if __name__=='__main__':
    refresh(),119,32,16,color=accent)
    commands=[('whoami','Thrishal Shetty  /  Web developer and open source contributor'),('ls interests','Web interfaces   /   Automation   /   Technical writing'),('cat philosophy.md','Curiosity drives what I build.')]
    for i,(cmd,answer) in enumerate(commands):
        width=9*len(cmd)
        body+=f'<g opacity="{int(i==0)}"><animate attributeName="opacity" calcMode="discrete" values="1;0;0" keyTimes="0;0.333333;1" begin="{i*6}s" dur="18s" repeatCount="indefinite"/>'
        body+=text(cmd,141,32,15,color=ink,tracking=0)+text(f'0{i+1} / 03',824,31,11,anchor=1)
        steps=';'.join(str(141+9*k) for k in range(len(cmd)+1))+f';{141+width}'
        times=';'.join(f'{k*.012:.3f}' for k in range(len(cmd)+1))+';1'
        body+=f'<g><animateTransform attributeName="transform" type="translate" values="{steps}" keyTimes="{times}" calcMode="discrete" begin="{i*6}s" dur="18s" repeatCount="indefinite"/><rect y="12" width="240" height="26" fill="#10161d"/><rect y="18" width="7" height="16" fill="{accent}"><animate attributeName="opacity" values="1;1;0;0" dur="1.2s" repeatCount="indefinite"/></rect></g>'
        body+=f'<g><animate attributeName="opacity" values="0;0;1;1" keyTimes="0;{len(cmd)*.012:.3f};{len(cmd)*.012+.025:.3f};1" begin="{i*6}s" dur="18s" repeatCount="indefinite"/>'+text(answer,19,59,14,color='#bfc9d4',tracking=.15)+'</g></g>'
    return canvas(78,body)

def ribbon():
    icons=[('Python','M2 10V7Q2 4 5 4H12V1H6M18 10V13Q18 16 15 16H8V19H14M5 10H15'),('GraphQL','M10 1L2 6V15L10 19L18 15V6ZM10 1L2 15H18Z'),('Git','M10 1L19 10L10 19L1 10ZM6 5L10 9V15M10 9H15'),('SVG','M1 11Q10 -7 19 11Q10 27 1 11ZM10 7V15M6 11H14'),('GitHub Actions','M7 5A3 3 0 1 1 1 5A3 3 0 1 1 7 5M4 8V15H9M10 14L13 17L19 9'),('HTML','M6 4L1 10L6 16M14 4L19 10L14 16M12 2L8 18'),('CSS','M2 2H18L16 16L10 19L4 16ZM6 7H14L13 13L10 14L7 13')]
    group=''
    x=0
    for label,path in icons:
        group+=f'<g transform="translate({x} 18)"><path d="{path}" fill="none" stroke="#c6ced7" stroke-width="1.5" stroke-linejoin="round"/></g>'+text(label,x+30,33,14,color=ink,tracking=.2)
        x+=round(8.6*len(label))+79
        group+=f'<circle cx="{x-25}" cy="28" r="2" fill="{accent}"/>'
    return canvas(56,f'<defs><linearGradient id="shade"><stop stop-color="#0d1117"/><stop offset=".07" stop-color="#0d1117" stop-opacity="0"/><stop offset=".93" stop-color="#0d1117" stop-opacity="0"/><stop offset="1" stop-color="#0d1117"/></linearGradient></defs><g><animateTransform attributeName="transform" type="translate" from="0 0" to="-{x} 0" dur="48s" repeatCount="indefinite"/>{group}<g transform="translate({x} 0)">{group}</g></g><rect width="846" height="56" fill="url(#shade)"/>')

def project_card(volcano):
    title,tag,subtitle=('Volcano','MERGED  /  #5341','Getting started guide') if volcano else ('Kyverno','3 PROPOSALS','Policy validation and security')
    art='<rect width="420" height="172" fill="#0d1117"/><rect x="1" y="1" width="418" height="170" rx="9" fill="#10161d" stroke="#30363d"/>'
    if volcano:
        for i in range(19):
            y=24+i*3.7
            w=15+i*8.3
            art+=f'<path d="M{222-w} {y}q{w*.6} -15 {w} -4t{w} 4" stroke="{accent if i<4 else muted}" opacity="{1-i*.038:.2f}" fill="none"/>'
        art+='<ellipse cx="222" cy="17" rx="13" ry="3" fill="#ff5c35"/>'
    else:
        for i in range(-6,7):
            x=210+i*29
            for j in range(3):
                y=25+26*j
                art+=f'<path transform="translate({x} {y})" d="M0 -15L26 0L0 15L-26 0Z" stroke="#485463" opacity="{1-abs(i)*.14:.2f}" fill="none"/>'
        art+='<path d="M210 22L241 33Q241 66 210 81Q179 66 179 33Z" stroke="#ff5c35" stroke-width="2" fill="#231b1b"/><path d="M197 49L207 59L224 40" fill="none" stroke="#e6edf3" stroke-width="3"/>'
    art+=text(title,17,133,32,roman,ink)+text(tag,401,129,11,color=accent,anchor=1,tracking=1)+text(subtitle,18,155,13,color='#b9c4d0',tracking=.2)
    return '<svg xmlns="http://www.w3.org/2000/svg" width="420" height="172" viewBox="0 0 420 172">'+art+'</svg>'

def activity(days,prs):
    from collections import Counter
    last=max(days)
    week=sum(days.get(last-dt.timedelta(days=i),0) for i in range(7))
    cursor=last if days[last] else last-dt.timedelta(days=1)
    streak=0
    while days.get(cursor):
        streak+=1
        cursor-=dt.timedelta(days=1)
    counts=Counter(pr['repository']['nameWithOwner'] for pr in prs)
    top=counts.most_common(1)[0][0] if counts else 'None yet'
    latest=max((pr for pr in prs if pr['mergedAt']),key=lambda pr:pr['mergedAt'],default=None)
    merge=latest['repository']['name']+' #'+str(latest['number']) if latest else 'None yet'
    body=line(2)+line(90)
    for x,label,value,limit in [(2,'LAST 7 DAYS',f'{week} contribution'+('s' if week!=1 else ''),190),(215,'ACTIVE STREAK',f'{streak} day'+('s' if streak!=1 else ''),144),(380,'MOST PRS',top,232),(637,'LATEST MERGE',merge,204)]:
        body+=text(label,x,29,11.4)+text(value,x,65,27,roman,ink,limit=limit)
    return canvas(94,body)

def art():
    folder=Path('artwork')
    folder.mkdir(exist_ok=True)
    for name,body in [('hero',hero()),('record',record()),('footer',footer()),('skills',canvas(50,text('(03)',2,30,color=accent)+text('SKILLS IN PRACTICE',54,30,color=ink)+line(47))),('links',canvas(50,text('(04)',2,30,color=accent)+text('ELSEWHERE',54,30,color=ink)+line(47)))]:
        (folder/(name+'.svg')).write_text(body)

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

def refresh():
    art()
    projects=set()
    for data in pages("""items:repositories(first:100, after:$cursor, ownerAffiliations:[OWNER], privacy:PUBLIC, isFork:false){
        nodes{nameWithOwner} pageInfo{hasNextPage endCursor}}
        contributionsCollection{contributionCalendar{totalContributions weeks{contributionDays{date contributionCount}}}}"""):
        calendar=data['contributionsCollection']['contributionCalendar']
        projects.update(r['nameWithOwner'].lower() for r in data['items']['nodes'])
    opened=merged=0
    for data in pages("""items:pullRequests(first:100,after:$cursor){
        nodes{merged repository{nameWithOwner isPrivate isFork}} pageInfo{hasNextPage endCursor}}"""):
        for pr in data['items']['nodes']:
            repo=pr['repository']
            if repo['isPrivate']:
                continue
            opened+=1
            merged+=int(pr['merged'])
            name=repo['nameWithOwner'].lower()
            if not (repo['isFork'] and name.startswith(LOGIN+'/')):
                projects.add(name)
    projects.discard(LOGIN+'/'+LOGIN)
    days={dt.date.fromisoformat(d['date']):d['contributionCount'] for w in calendar['weeks'] for d in w['contributionDays']}
    if len(days)<360:
        raise ValueError('Incomplete calendar')
    days=daily_counts(days)
    totals=(calendar['totalContributions'],opened,merged,len(projects))
    print("Contributions, public PRs, merged PRs, projects:",totals)
    Path('stats.svg').write_text(counters(*totals))
    Path('signal.svg').write_text(render(days, totals[0]))

if __name__=='__main__':
    refresh()
