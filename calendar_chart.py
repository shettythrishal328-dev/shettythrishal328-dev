import datetime as dt
import os,json,urllib.request
from pathlib import Path

def render(days, total):
    last=max(days)
    first=last-dt.timedelta(days=364)
    first-=dt.timedelta(days=(first.weekday()+1)%7)
    import math
    peak = max(3, max(days.values()))
    parts=['<svg xmlns="http://www.w3.org/2000/svg" width="846" height="226" viewBox="0 0 846 226"><rect width="846" height="226" fill="#0d1117"/><g font-family="monospace" font-size="14" letter-spacing="1.5" fill="#a1abb7">',
    f'<text x="3" y="33" fill="#ff693e">(02)</text><text x="58" y="33" fill="#e6edf3">SIGNAL</text><text x="843" y="33" text-anchor="end">{total} CONTRIBUTIONS · LAST 12 MONTHS</text><path d="M2 51H844" stroke="#30363d"/>']
    for i in range((last-first).days+1):
        day=first+dt.timedelta(days=i)
        x=8+830*(i//7)/((last-first).days//7)
        y=81+16*(i%7)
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
            parts.append(f'<text x="{x:.1f}" y="208" font-size="12">{day:%b}</text>')
    return ''.join(parts)+'</g></svg>'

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

def counters(total, opened, merged, projects):
    out = ['<svg xmlns="http://www.w3.org/2000/svg" width="846" height="99" viewBox="0 0 846 99"><rect width="846" height="99" fill="#0d1117"/>']
    for x,label,value in [(3,'CONTRIBUTIONS · 1Y',total),(235,'PUBLIC PRs',opened),(435,'MERGED PRs',merged),(640,'PROJECTS',projects)]:
        out.append(f'<text x="{x}" y="22" font-family="monospace" font-size="14" letter-spacing="1.4" fill="#a1abb7">{label}</text>')
        out.append(f'<text x="{x}" y="73" font-family="Georgia,serif" font-size="42" fill="#e6edf3">{value:,}</text>')
    return ''.join(out)+'</svg>'

def refresh():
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
    totals=(calendar['totalContributions'],opened,merged,len(projects))
    print("Contributions, public PRs, merged PRs, projects:",totals)
    Path('stats.svg').write_text(counters(*totals))
    Path('signal.svg').write_text(render(days, totals[0]))

if __name__=='__main__':
    refresh()
