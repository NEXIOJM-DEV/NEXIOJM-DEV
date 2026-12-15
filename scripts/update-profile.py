"""Generate public GitHub stats and configure README badges. Standard library only."""
from collections import Counter
from datetime import date, datetime, timedelta, timezone
import html
import json
import os
import re
from pathlib import Path
from urllib.parse import quote, urlsplit
from urllib.request import Request, urlopen


def api(path, token):
    req = Request('https://api.github.com' + path, headers={
        'Authorization': 'Bearer ' + token,
        'Accept': 'application/vnd.github+json',
        'User-Agent': 'NEXIO-JM-profile-dashboard',
    })
    with urlopen(req, timeout=30) as response:
        return json.load(response)


def stats_svg(user):
    items = [('REPOS PÚBLICOS', user['public_repos']),
             ('SEGUIDORES', user['followers']),
             ('SIGUIENDO', user['following']),
             ('GISTS PÚBLICOS', user['public_gists'])]
    cells = []
    for i, (label, value) in enumerate(items):
        x = 20 + i * 215
        cells.append(f'<rect x="{x}" y="67" width="200" height="95" rx="10" fill="#172747" stroke="#334b72"/>'
                     f'<text x="{x+15}" y="95" font-size="13" fill="#a5b4fc">{label}</text>'
                     f'<text x="{x+15}" y="140" font-size="35" font-weight="bold" fill="#f8fafc">{int(value)}</text>')
    return ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 900 190" role="img">'
            '<rect width="900" height="190" rx="15" fill="#0b1325"/>'
            '<g font-family="Arial,sans-serif">'
            f'<text x="24" y="39" font-size="21" fill="#67e8f9">GITHUB / @{html.escape(user["login"])}</text>'
            + ''.join(cells) + '</g></svg>')


def update_block(readme, label, value):
    start = f'<!-- NEXIO:{label}:START -->'
    end = f'<!-- NEXIO:{label}:END -->'
    return re.sub(re.escape(start) + r'.*?' + re.escape(end),
                  lambda _: start + '\n  ' + value + '\n  ' + end,
                  readme, count=1, flags=re.S)


def panel(title, subtitle, body, height):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 900 {height}" role="img">'
            f'<title>{html.escape(title)}</title><rect x="1" y="1" width="898" height="{height-2}" rx="16" fill="#0b1325" stroke="#294769"/>'
            '<g font-family="Arial, sans-serif">'
            f'<text x="24" y="35" font-size="22" fill="#67e8f9" font-weight="bold">{html.escape(title)}</text>'
            f'<text x="24" y="59" font-size="15" fill="#b7cce5">{html.escape(subtitle)}</text>'
            + body + '</g></svg>')


def calendar(token, username):
    query = """query($login:String!, $from:DateTime!, $to:DateTime!) {
      user(login:$login) { contributionsCollection(from:$from,to:$to) {
        contributionCalendar { weeks { contributionDays { date contributionCount } } }
      } }
    }"""
    now = datetime.now(timezone.utc)
    start = now.date() - timedelta(days=364)
    begin = datetime.combine(start, datetime.min.time(), tzinfo=timezone.utc)
    req = Request('https://api.github.com/graphql', data=json.dumps({'query':query, 'variables':{'login':username,'from':begin.isoformat(),'to':now.isoformat()}}).encode(), headers={'Authorization':'Bearer '+token,'Content-Type':'application/json','User-Agent':'NEXIO-JM-profile-dashboard'})
    with urlopen(req, timeout=30) as r:
        result = json.load(r)
    if result.get('errors'):
        raise RuntimeError('GraphQL devolvió errores')
    weeks = result['data']['user']['contributionsCollection']['contributionCalendar']['weeks']
    values = {date.fromisoformat(d['date']):int(d['contributionCount']) for w in weeks for d in w['contributionDays']}
    days = [start+timedelta(days=i) for i in range(365)]
    if not all(d in values for d in days):
        raise RuntimeError('Calendario incompleto')
    return days, [values[d] for d in days]


def activity_svg(days, counts):
    longest = run = 0
    for n in counts:
        run = run+1 if n else 0
        longest = max(longest,run)
    current = 0
    for n in reversed(counts if counts[-1] else counts[:-1]):
        if not n: break
        current += 1
    body = ''
    for i,(label,value) in enumerate([('CONTRIBUCIONES',sum(counts)),('RACHA ACTUAL',current),('MEJOR RACHA',longest),('DÍAS ACTIVOS',sum(n>0 for n in counts))]):
        x=24+i*215
        body+=f'<rect x="{x}" y="77" width="202" height="74" rx="9" fill="#142747"/><text x="{x+12}" y="98" font-size="13" fill="#a9c8ed">{label}</text><text x="{x+12}" y="135" font-size="29" font-weight="bold" fill="#f5f9ff">{value}</text>'
    weekly = [sum(counts[i:i+7]) for i in range(0,len(counts),7)]
    scale=max(1,max(weekly))
    body+='<path d="M24 250H876" stroke="#345475"/>'
    for i,n in enumerate(weekly):
        h=round(n/scale*78)
        body+=f'<rect x="{26+i*16}" y="{250-max(2,h)}" width="12" height="{max(2,h)}" rx="2" fill="{("#38bdf8" if n else "#26334a")}"/>'
    body+=f'<text x="24" y="277" font-size="13" fill="#a9c8ed">{days[0].isoformat()}</text><text x="876" y="277" text-anchor="end" font-size="13" fill="#a9c8ed">{days[-1].isoformat()} UTC</text>'
    return panel('ACTIVIDAD / RACHAS','365 días · barras semanales · rachas en días',body,294)


def public_languages(username, token):
    result=Counter()
    page=1
    while True:
        repos=api('/users/'+quote(username,safe='')+'/repos?type=owner&per_page=100&page='+str(page),token)
        for repo in repos:
            if repo['fork'] or repo['private']: continue
            langs=api('/repos/'+quote(repo['owner']['login'],safe='')+'/'+quote(repo['name'],safe='')+'/languages',token)
            result.update({k:int(v) for k,v in langs.items()})
        if len(repos)<100: break
        page+=1
    return result


def languages_svg(languages):
    total=sum(languages.values())
    if not total:
        return panel('LENGUAJES','Repositorios públicos propios, sin forks','<text x="24" y="105" font-size="18" fill="#b7cce5">Sin bytes de código registrados.</text>',130)
    items=languages.most_common(6)
    rest=total-sum(n for _,n in items)
    if rest: items.append(('Otros',rest))
    colors=['#38bdf8','#a78bfa','#2dd4bf','#fbbf24','#60a5fa','#f472b6','#94a3b8']
    body=''
    for i,(name,n) in enumerate(items):
        y=82+i*37; pct=100*n/total
        body+=f'<text x="24" y="{y+18}" font-size="17" fill="#f5f9ff">{html.escape(name[:24])}</text><rect x="245" y="{y+3}" width="530" height="17" rx="6" fill="#182c49"/><rect x="245" y="{y+3}" width="{530*n/total:.2f}" height="17" rx="6" fill="{colors[i]}"/><text x="876" y="{y+18}" font-size="17" text-anchor="end" fill="#c9def5">{pct:.1f}%</text>'
    return panel('LENGUAJES / CÓDIGO','Distribución por bytes · repositorios públicos propios, sin forks',body,95+37*len(items))


def generate_extra(username,token):
    tasks=[('github-activity.svg',lambda:activity_svg(*calendar(token,username))),('github-languages.svg',lambda:languages_svg(public_languages(username,token)))]
    for filename,task in tasks:
        target=Path('assets')/filename
        try:
            target.write_text(task(),encoding='utf-8')
        except Exception as exc:
            print(f'::warning::{filename}: no se pudo actualizar ({type(exc).__name__}).')
            # Never display fabricated statistics. Replace with a clearly labelled state.
            target.write_text(panel('DATOS NO DISPONIBLES','No se pudo consultar GitHub en esta ejecución.','<text x="24" y="105" font-size="18" fill="#b7cce5">Consultar el registro de GitHub Actions.</text>',130),encoding='utf-8')


def main():
    username = os.environ['PROFILE_USER']
    token = os.environ['GH_TOKEN']
    user = api('/users/' + quote(username, safe=''), token)
    Path('assets/github-stats.svg').write_text(stats_svg(user), encoding='utf-8')
    generate_extra(username, token)
    readme = Path('README.md')
    text = readme.read_text(encoding='utf-8')
    counter = ('<img src="https://komarev.com/ghpvc/?username=' + quote(username, safe='')
               + '&amp;label=PROFILE+VIEWS&amp;color=7c3aed&amp;style=for-the-badge" alt="Cargas aproximadas del perfil" />')
    text = update_block(text, 'COUNTER', counter)
    website = os.environ.get('NEXIO_WEBSITE', '').strip()
    if website:
        parsed = urlsplit(website)
        if parsed.scheme != 'https' or not parsed.hostname or parsed.username or parsed.password:
            raise ValueError('NEXIO_WEBSITE debe ser una URL HTTPS pública válida')
        button = ('<a href="' + html.escape(website, quote=True) + '"><img '
                  'src="https://img.shields.io/badge/NEXIO_JM-Website-2563EB?style=for-the-badge" '
                  'alt="Web corporativa NEXIO JM" /></a>')
        text = update_block(text, 'WEBSITE', button)
    readme.write_text(text, encoding='utf-8')


if __name__ == '__main__':
    main()
