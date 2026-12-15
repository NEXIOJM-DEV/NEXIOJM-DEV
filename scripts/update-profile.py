"""Generate public GitHub stats and configure README badges. Standard library only."""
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


def main():
    username = os.environ['PROFILE_USER']
    token = os.environ['GH_TOKEN']
    user = api('/users/' + quote(username, safe=''), token)
    Path('assets/github-stats.svg').write_text(stats_svg(user), encoding='utf-8')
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
