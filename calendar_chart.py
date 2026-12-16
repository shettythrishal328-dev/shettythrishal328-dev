import datetime as dt
import os,json,urllib.request
from pathlib import Path

def render(days):
    last=max(days)
    first=last-dt.timedelta(days=364)
    first-=dt.timedelta(days=(first.weekday()+1)%7)
    total=sum(v for k,v in days.items() if first<=k<=last)
    parts=['<svg xmlns="http://www.w3.org/2000/svg" width="846" height="226" viewBox="0 0 846 226"><rect width="846" height="226" fill="#0d1117"/><g font-family="monospace" font-size="14" letter-spacing="1.5" fill="#a1abb7">',
    f'<text x="3" y="33" fill="#ff693e">(02)</text><text x="58" y="33" fill="#e6edf3">SIGNAL</text><text x="843" y="33" text-anchor="end">{total} CONTRIBUTIONS · LAST 12 MONTHS</text><path d="M2 51H844" stroke="#30363d"/>']
    for i in range((last-first).days+1):
        day=first+dt.timedelta(days=i)
        x=8+830*(i//7)/((last-first).days//7)
        y=81+16*(i%7)
        v=days.get(day,0)
        c=['#303842','#d0dae3','#ffac91','#ff663c'][min(v,3)]
        r=[1.75,4,5,6][min(v,3)]
        parts.append(f'<circle cx="{x:.1f}" cy="{y}" r="{r}" fill="{c}"><title>{day} · {v}</title></circle>')
        if day.day==1 and x<817:
            parts.append(f'<text x="{x:.1f}" y="208" font-size="12">{day:%b}</text>')
    return ''.join(parts)+'</g></svg>'

if __name__=='__main__':
    q='query {user(login:"shettythrishal328-dev"){contributionsCollection{contributionCalendar{weeks{contributionDays{date contributionCount}}}}}}'
    req=urllib.request.Request('https://api.github.com/graphql',json.dumps({'query':q}).encode(),{'Authorization':'Bearer '+os.environ['GH_TOKEN'],'Content-Type':'application/json'})
    with urllib.request.urlopen(req,timeout=25) as response:
        weeks=json.load(response)['data']['user']['contributionsCollection']['contributionCalendar']['weeks']
    days={dt.date.fromisoformat(d['date']):d['contributionCount'] for w in weeks for d in w['contributionDays']}
    if len(days)<360: raise ValueError('Incomplete calendar')
    Path('signal.svg').write_text(render(days))
