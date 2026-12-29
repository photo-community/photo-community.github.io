#!/usr/bin/env python3
"""커뮤니티 인기글 수집 — GitHub Actions가 매일 아침 한 번 실행한다.

- 각 사이트의 robots.txt를 먼저 읽고, 허용된 목록 화면만 천천히 읽는다. 글 본문은 읽지 않는다.
- 보안 확인 화면이나 오류가 나오면 그 사이트는 건너뛰고 전에 모은 글을 그대로 둔다.
- 결과: out/posts.json (data 브랜치에 저장되고 사이트가 읽는다)
"""
import datetime as dt, json, os, re, sys, time, urllib.error, urllib.parse, urllib.request
from bs4 import BeautifulSoup

BOT = 'photo-community-bot'
UA = f'Mozilla/5.0 (compatible; {BOT}/1.0; +https://photo-community.github.io/)'
KST = dt.timezone(dt.timedelta(hours=9))
NOW = dt.datetime.now(KST).replace(tzinfo=None)
KEEP_DAYS = 7      # 며칠 치를 보관할지
OLD_PER_CAT = 10   # 지난 글은 하루·커뮤니티·카테고리마다 이만큼만 남긴다
DELAY = 2.5        # 요청 사이 간격(초)

CATS = {'e': '연예인·방송', 'h': '유머·일상', 'p': '정치·사회', 's': '스포츠', 'j': '경제·직장·IT', 'f': '음식·뷰티', 'l': '연애·가족'}


# ---------- 읽기 ----------
def fetch(url):
    req = urllib.request.Request(url, headers={'User-Agent': UA, 'Accept-Language': 'ko'})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read().decode('utf-8', 'replace')


def allowed(txt, path):
    """robots.txt 판정 (RFC 9309: 가장 길게 맞는 규칙 우선, * 와 $ 지원)"""
    groups, cur, in_agents = [], None, False
    for line in txt.splitlines():
        line = line.split('#')[0].strip()
        if ':' not in line:
            continue
        k, v = (x.strip() for x in line.split(':', 1))
        k = k.lower()
        if k == 'user-agent':
            if not in_agents:
                cur = ([], [])
                groups.append(cur)
            cur[0].append(v.lower())
            in_agents = True
        else:
            in_agents = False
            if k in ('allow', 'disallow') and cur:
                cur[1].append((k, v))
    rules = [r for a, rs in groups if BOT in a for r in rs] or [r for a, rs in groups if '*' in a for r in rs]
    best = (-1, True)
    for k, v in rules:
        if v and re.match(re.escape(v).replace(r'\*', '.*').replace(r'\$', '$'), path):
            best = max(best, (len(v), k == 'allow'))
    return best[1]


_robots = {}


def page(url):
    u = urllib.parse.urlparse(url)
    root = f'{u.scheme}://{u.netloc}'
    if root not in _robots:
        try:
            _robots[root] = fetch(root + '/robots.txt')
        except urllib.error.HTTPError as e:
            if e.code != 404:
                raise
            _robots[root] = ''
        time.sleep(DELAY)
    if not allowed(_robots[root], u.path + ('?' + u.query if u.query else '')):
        raise PermissionError('robots.txt에서 막은 주소: ' + url)
    html = fetch(url)
    time.sleep(DELAY)
    return BeautifulSoup(html, 'lxml')


# ---------- 값 다듬기 ----------
def num(s):
    m = re.search(r'\d[\d,]*', s or '')
    return int(m.group().replace(',', '')) if m else None


def text(el):
    return re.sub(r'\s+', ' ', el.get_text(' ', strip=True)).strip() if el else ''


def when(s):
    """'17:41' · '12-28' · '12.28' · '2026-12-29 17:41:06' -> '2026.12.29 17:41'"""
    s = (s or '').strip()
    if m := re.match(r'(\d{4})[-.](\d\d)[-.](\d\d)(?:\s+(\d\d:\d\d))?', s):
        return '.'.join(m.group(1, 2, 3)) + (' ' + m.group(4) if m.group(4) else '')
    if m := re.match(r'(\d\d?):(\d\d)', s):
        d = NOW.replace(hour=int(m.group(1)), minute=int(m.group(2)))
        if d > NOW + dt.timedelta(minutes=5):
            d -= dt.timedelta(days=1)
        return d.strftime('%Y.%m.%d %H:%M')
    if m := re.match(r'(\d\d?)[-.](\d\d?)$', s):
        d = dt.datetime(NOW.year, int(m.group(1)), int(m.group(2)))
        if d > NOW + dt.timedelta(days=1):
            d = d.replace(year=d.year - 1)
        return d.strftime('%Y.%m.%d')
    return None


def item(url, title, src='', like=None, cmt=None, view=None, at=None):
    return dict(url=url, title=title, src=src, like=like, cmt=cmt, view=view, at=at)


# ---------- 커뮤니티별 목록 해석 ----------
def p_dc(d):
    for r in d.select('tr.ub-content[data-type=icon_btimebest]'):
        a = r.select_one('td.gall_tit a[href*="no="]')
        no = r.get('data-no')
        if not a or not no:
            continue
        t = text(a)
        src = re.match(r'\[([^\]]{1,6})\]', t)
        yield item(f'https://gall.dcinside.com/board/view/?id=dcbest&no={no}', t, src.group(1) if src else '',
                   num(text(r.select_one('.gall_recommend'))), num(text(r.select_one('.reply_num'))) or 0,
                   num(text(r.select_one('.gall_count'))), when(r.select_one('.gall_date').get('title')))


def p_iv(d):
    for r in d.select('.board-list tbody tr'):
        a = r.select_one('a.subject-link')
        if not a:
            continue
        c = a.select_one('.category')
        src = text(c).strip('[]')
        if c:
            c.extract()
        yield item(a['href'].split('?')[0], text(a), src, num(text(r.select_one('.reco'))),
                   num(text(r.select_one('.con-comment'))) or 0, num(text(r.select_one('.view'))), when(text(r.select_one('.date'))))


def p_tq(d):
    for r in d.select('table.theqoo_board_table tbody tr'):
        if r.get('class'):   # 공지
            continue
        a = r.select_one('.title a[href^="/hot/"]')
        if a:
            yield item('https://theqoo.net' + a['href'].split('?')[0], text(a), text(r.select_one('.cate')), None,
                       num(text(r.select_one('.replyNum'))) or 0, num(text(r.select_one('.m_no'))), when(text(r.select_one('.time'))))


def p_iz(d):
    for r in d.select('.result_search'):
        a, m = r.select_one('a[href]'), [text(x) for x in r.select('.minitext3')]
        n = lambda k: next((num(x) for x in m if x.startswith(k)), None)
        if a:
            yield item(a['href'], text(r.select_one('.search_title')), text(r.select_one('.minitext2')), n('좋아요'),
                       num(text(r.select_one('.cmt2'))) or 0, n('조회'), when(m[0]) if m else None)
    for r in d.select('.realchart_item_a a[href]'):
        yield item(r['href'], re.sub(r'^정보/소식 ', '', text(r.select_one('.post_title'))), text(r.select_one('.minitext')), None, num(text(r.select_one('.cmt'))))


def p_c82(d):
    for r in d.select('#bbs table tbody tr'):
        a = r.select_one('.title a[href*="num="]')
        if not a or r.get('class'):
            continue
        no = re.search(r'num=(\d+)', a['href']).group(1)
        n = r.select('td.numbers')
        yield item(f'https://www.82cook.com/entiz/read.php?num={no}', text(a), '', None,
                   num(text(r.select_one('.title em'))) or 0, num(text(n[-1])), when(r.select_one('.regdate').get('title')))


def p_pn(d):
    for a in d.select('a[href*="pann.nate.com/talk/"]'):
        m = re.search(r'/talk/(\d+)', a['href'])
        if m:
            yield item(f'https://pann.nate.com/talk/{m.group(1)}', text(a.select_one('.link') or a), '', None, num(text(a.select_one('.emph'))))


DC = 'https://gall.dcinside.com/board/lists/?id=dcbest&page={}&_dcbest=1'
SITES = [
    dict(id='dc', name='디시인사이드', sex='m', rank=1, visits=356000000, color='#3b4890', host='dcinside.com',
         best='https://gall.dcinside.com/board/lists/?id=dcbest', parse=p_dc, urls=[DC.format(i) for i in range(1, 9)]),
    dict(id='fm', name='에펨코리아', sex='m', rank=2, visits=155000000, color='#3e61a8', host='fmkorea.com',
         best='https://www.fmkorea.com/best', off='사이트에서 자동 수집을 막아 둠'),
    dict(id='rw', name='루리웹', sex='m', rank=4, visits=51000000, color='#1a70dc', host='ruliweb.com',
         best='https://bbs.ruliweb.com/best', off='수집 서버에서 접속되지 않음'),
    dict(id='iv', name='인벤', sex='m', rank=6, visits=46000000, color='#c8371b', host='inven.co.kr',
         best='https://www.inven.co.kr/board/webzine/2097?my=chu', parse=p_iv,
         urls=[f'https://www.inven.co.kr/board/webzine/2097?my=chu&p={i}' for i in range(1, 5)]),
    dict(id='tq', name='더쿠', sex='f', rank=1, visits=81000000, color='#2d5f8b', host='theqoo.net',
         best='https://theqoo.net/hot', parse=p_tq, urls=[f'https://theqoo.net/hot?page={i}' for i in range(1, 11)]),
    dict(id='pn', name='네이트판', sex='f', rank=2, visits=27000000, color='#d8322a', host='pann.nate.com',
         best='https://pann.nate.com/talk/ranking', parse=p_pn, urls=['https://www.nate.com/'], memo='네이트 첫 화면에 오른 글만'),
    dict(id='iz', name='인스티즈', sex='f', rank=3, visits=16000000, color='#2f8f57', host='instiz.net',
         best='https://www.instiz.net/hot.htm', parse=p_iz, urls=['https://www.instiz.net/hot.htm']),
    dict(id='c82', name='82쿡', sex='f', rank=4, visits=8000000, color='#7a9a2e', host='82cook.com',
         best='https://www.82cook.com/entiz/enti.php?bn=15', parse=p_c82, top=100,
         urls=[f'https://www.82cook.com/entiz/enti.php?bn=15&page={i}' for i in range(1, 21)]),
]

# ---------- 분류 (제목에 든 낱말로만 나눈다. AI를 쓰지 않는다) ----------
RULES = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'rules.json'), encoding='utf-8'))
WORDS = {c: re.compile('|'.join(w)) for c, w in RULES['words'].items()}
NAMES = sorted(RULES['names'], key=len, reverse=True)
NAME_RE = re.compile('(?<![가-힣A-Za-z])(' + '|'.join(map(re.escape, NAMES)) + ')(?![A-Za-z])')
SHORT_RE = re.compile('(?<![가-힣A-Za-z])(' + '|'.join(map(re.escape, RULES['short'])) + r')(?=$|[^가-힣A-Za-z]|(?:이|가|은|는|을|를|의|와|과|랑|도|한테|에게)(?:[^가-힣]|$))')


def who(title):
    out = []
    for m in [*NAME_RE.finditer(title), *SHORT_RE.finditer(title)]:
        n = RULES['alias'].get(m.group(1), m.group(1))
        if n not in out:
            out.append(n)
    return out


def classify(site, p, names):
    s = {c: 0.0 for c in CATS}
    title = re.sub(r'^\[[^\]]{1,6}\]\s*', '', p['title']) if site == 'dc' else p['title']
    for c, r in WORDS.items():
        s[c] += len(set(m.group() for m in r.finditer(title))) * {'s': 1.2, 'p': 1.1, 'h': .35}.get(c, 1)
    if names:
        s['e'] += 1.6
    for c, v in RULES['src'].get(site, {}).get(p['src'], {}).items():
        s[c] += v
    s[RULES['default'].get(site, 'h')] += 0.5
    a = sorted(s, key=lambda c: -s[c])
    out = [a[0]] + ([a[1]] if s[a[1]] >= 1.1 and s[a[1]] >= s[a[0]] * .7 else [])
    if names and 'e' not in out:   # 연예인 이름이 나오면 연예 카테고리에서도 보이게
        out = [out[0], 'e']
    return out


# ---------- 모으기 ----------
def collect(site):
    got, err = {}, None
    for u in site['urls']:
        try:
            rows = [p for p in site['parse'](page(u)) if p['title'] and p['url'].startswith('https://')]
        except Exception as e:   # 한 쪽이라도 실패하면 더 두드리지 않는다
            err = f'{type(e).__name__}: {e}'
            break
        if not rows:
            err = '글 목록을 찾지 못함: ' + u
            break
        for p in rows:
            got.setdefault(p['url'], p)
    out = []
    for p in got.values():
        names = who(p['title'])
        out.append(dict(site=site['id'], cat=classify(site['id'], p, names), title=p['title'], url=p['url'], like=p['like'],
                        cmt=p['cmt'], view=p['view'], at=p['at'], who=names))
    if site.get('top'):          # 인기글 목록이 따로 없는 곳은 조회수 많은 글만
        out = sorted(out, key=lambda p: -(p['view'] or 0))[:site['top']]
    return out, err


def main():
    try:
        prev = json.load(open('prev/posts.json', encoding='utf-8'))
    except (OSError, ValueError):
        prev = {'posts': [], 'sites': []}
    today = NOW.strftime('%Y.%m.%d')
    limit = (NOW - dt.timedelta(days=KEEP_DAYS - 1)).strftime('%Y.%m.%d')
    last = {s['id']: s.get('last') for s in prev['sites']}
    posts, sites, ok = [], [], 0
    for s in SITES:
        info = {k: s[k] for k in ('id', 'name', 'sex', 'rank', 'visits', 'color', 'host', 'best')}
        info.update(off=s.get('off'), memo=s.get('memo'), last=last.get(s['id']))
        if s.get('parse'):
            new, err = collect(s)
            print(f"{s['name']}: {len(new)}개" + (f' (중간에 멈춤 — {err})' if err else ''))
            if err:
                print(f"::warning::{s['name']} {err}")
            if new:
                ok += 1
                info['last'] = NOW.strftime('%Y.%m.%d %H:%M')
            urls = {p['url'] for p in new}
            old_seen = {p['url']: p['seen'] for p in prev['posts']}
            for p in new:
                p['seen'] = old_seen.get(p['url'], today)
            old = [p for p in prev['posts'] if p['site'] == s['id'] and p['url'] not in urls and p['seen'] >= limit]
            cnt = {}
            for p in sorted(old, key=lambda p: -(p['cmt'] or 0)):
                k = (p['seen'], p['cat'][0])
                cnt[k] = cnt.get(k, 0) + 1
                if not new or cnt[k] <= OLD_PER_CAT:
                    new.append(p)
            if not new:
                info['off'] = '이번 수집에서 글을 읽지 못함'
            posts += new
        sites.append(info)
    if not ok:
        sys.exit('모든 커뮤니티에서 수집에 실패해 저장하지 않습니다.')
    os.makedirs('out', exist_ok=True)
    data = {'asof': NOW.strftime('%Y.%m.%d %H:%M'), 'cats': CATS, 'sites': sites, 'posts': posts}
    json.dump(data, open('out/posts.json', 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
    print('합계', len(posts), '개')


if __name__ == '__main__':
    main()
