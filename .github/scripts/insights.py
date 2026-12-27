# 스레드 새 글 → 인사이트 페이지. 목록(CSV)을 읽어 새 글·바뀐 글만 만든다. 목록에서 줄이 사라져도 페이지는 지우지 않는다('내림'일 때만 지운다).
# 시험: INSIGHTS_FEED_URL=파일경로 python3 .github/scripts/insights.py
import csv, datetime, hashlib, html, io, json, os, pathlib, re, shutil, sys, urllib.request
from email.utils import format_datetime
ROOT = pathlib.Path(__file__).resolve().parents[2]; I = ROOT / 'insights'; B = 'https://agency-def.com'
STATE = ROOT / '.github/insights-auto.json'; KST = datetime.timezone(datetime.timedelta(hours=9))
ARROW = '<svg viewBox="0 0 12 12" fill="none" stroke="currentColor" stroke-width="1.5" aria-hidden="true"><path d="M2 10 10 2M3.5 2H10v6.5"/></svg>'
ROW = re.compile(r'<li><a class="post is-row" href="/insights/([a-z0-9-]+)/"><span class="t-small c-caption">([\d.]+)</span><span class="post-t">(.*?)</span>.*?</a></li>', re.S)
esc = lambda x: html.escape(x, quote=False)

def one(pat, new, t):
    t, n = re.subn(pat, lambda _: new, t, flags=re.S)
    if n != 1: raise SystemExit(f'틀이 바뀜: {pat} ({n})')
    return t

def feed():
    src = os.environ['INSIGHTS_FEED_URL']
    raw = urllib.request.urlopen(src, timeout=30).read().decode('utf-8-sig') if src.startswith('https://') else pathlib.Path(src).read_text()
    rows = list(csv.DictReader(io.StringIO(raw)))
    if not raw.startswith('ID,'): raise SystemExit('목록을 읽지 못함')
    return rows

def article(r):
    slug, date, title, tag, body = r['주소'], r['날짜'], r['제목'], r['태그'], r['본문']
    t = (I / 'small-budget/index.html').read_text().replace('/insights/small-budget/', f'/insights/{slug}/')
    first = ' '.join(body.split()); desc = first if len(first) <= 90 else first[:88].rsplit(' ', 1)[0] + '…'
    full = f'{title} | 홈쇼핑 벤더 드에프'
    t = one(r'<title>.*?</title>', f'<title>{esc(full)}</title>', t)
    for a in ('name="description"', 'property="og:description"'): t = one(f'<meta {a} content=".*?">', f'<meta {a} content="{html.escape(desc)}">', t)
    t = one('<meta property="og:title" content=".*?">', f'<meta property="og:title" content="{html.escape(full)}">', t)
    t = one('<meta property="article:tag" content="홈쇼핑 성공 사례">', f'<meta property="article:tag" content="{html.escape(tag)}">', t)
    ld = json.loads(re.search(r'<script type="application/ld\+json">(.*?)</script>', t, re.S).group(1))
    ld.update(headline=title, description=desc, datePublished=date.replace('.', '-'), mainEntityOfPage=f'{B}/insights/{slug}/', keywords=['홈쇼핑 벤더', '홈쇼핑 입점', tag])
    t = one(r'<script type="application/ld\+json">.*?</script>', '<script type="application/ld+json">' + json.dumps(ld, ensure_ascii=False).replace('</', '<\\/') + '</script>', t)
    t = one(r'(?<=<article class="article">\n)<p class="t-small c-caption">.*?</p>', f'<p class="t-small c-caption">{date}</p>', t)
    t = one(r'<h1 class="t-title">.*?</h1>', f'<h1 class="t-title">{esc(title)}</h1>', t)
    paras = [p.strip() for p in re.split(r'\n\s*\n', body.replace('\r', '')) if p.strip()]
    t = one(r'<div class="article-body">.*?</div>', '<div class="article-body">\n' + '\n'.join('<p>' + esc(p).replace('\n', '<br>') + '</p>' for p in paras) + '\n</div>', t)
    return one(r'<li><span>홈쇼핑 성공 사례</span></li>', f'<li><span>{esc(tag)}</span></li>', t)

def ok(r):
    return (r['ID'].isdigit() and re.fullmatch(r'[a-z0-9]+(-[a-z0-9]+)*', r['주소']) and len(r['주소']) <= 60 and re.fullmatch(r'\d{4}\.\d{2}\.\d{2}', r['날짜'])
            and 0 < len(r['제목']) <= 80 and 0 < len(r['태그']) <= 20 and 0 < len(r['본문']) <= 20000)

def main():
    if not os.environ.get('INSIGHTS_FEED_URL'): print('아직 목록 주소가 없음'); return 0
    state = json.loads(STATE.read_text()) if STATE.exists() else {}
    lst = I / 'index.html'; page = lst.read_text(); posts = [list(m) for m in ROW.findall(page)]
    if len(posts) < 10: raise SystemExit('글 목록을 읽지 못함')
    changed, bad = [], 0
    for r in feed():
        r = {k: (v or '').strip() for k, v in r.items() if k}; old = state.get(r['ID'])
        if r['상태'] == '내림' and old:
            shutil.rmtree(I / old['slug'], ignore_errors=True); posts = [p for p in posts if p[0] != old['slug']]; del state[r['ID']]; changed.append(old['slug']); continue
        if r['상태'] != '올림': continue
        if not ok(r): print('형식이 맞지 않아 건너뜀', r['ID']); bad += 1; continue
        if old: r['주소'] = old['slug']   # 한 번 정한 주소는 바꾸지 않는다
        elif (I / r['주소']).exists(): r['주소'] += '-' + r['ID'][-5:]
        h = hashlib.sha256('\0'.join(r[k] for k in ('날짜', '제목', '태그', '본문')).encode()).hexdigest()[:16]
        if old and old['hash'] == h: continue
        f = I / r['주소'] / 'index.html'; f.parent.mkdir(exist_ok=True); f.write_text(article(r))
        posts = [p for p in posts if p[0] != r['주소']]
        at = next((i for i, p in enumerate(posts) if p[1] <= r['날짜']), len(posts)); posts.insert(at, [r['주소'], r['날짜'], esc(r['제목'])])
        state[r['ID']] = {'slug': r['주소'], 'hash': h}; changed.append(r['주소'])
    if not changed and (I / 'rss.xml').exists(): print('새 글 없음'); return bad
    rows = '\n'.join(f'<li><a class="post is-row" href="/insights/{s}/"><span class="t-small c-caption">{d}</span><span class="post-t">{t}</span>{ARROW}</a></li>' for s, d, t in posts)
    lst.write_text(one(r'(?<=<ul class="posts" aria-label="글 목록">)\n.*?\n(?=</ul>)', '\n' + rows + '\n', page))
    items = []
    for i, (s, d, t) in enumerate(posts):
        f = I / s / 'index.html'; x = f.read_text(); q, cap = (posts[i + 1], '이전 글') if i + 1 < len(posts) else (posts[0], '최신 글')
        y = one(r'(?<=<ul class="posts posts-s">\n)<li>.*?</li>', f'<li><a class="post" href="/insights/{q[0]}/"><span class="post-t">{q[2]}</span><span class="t-small c-caption">{cap}</span></a></li>', x)
        if x != y: f.write_text(y)
        body = re.search(r'<div class="article-body">\n(.*?)\n</div>', y, re.S).group(1)
        when = datetime.datetime.strptime(d, '%Y.%m.%d').replace(hour=9, tzinfo=KST)
        items.append(f'<item><title>{t}</title><link>{B}/insights/{s}/</link><guid isPermaLink="true">{B}/insights/{s}/</guid><pubDate>{format_datetime(when)}</pubDate><description>{esc(body)}</description></item>')
    (I / 'rss.xml').write_text('<?xml version="1.0" encoding="UTF-8"?>\n<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom"><channel><title>홈쇼핑 벤더 드에프 인사이트</title><link>' + f'{B}/insights/</link><atom:link href="{B}/insights/rss.xml" rel="self" type="application/rss+xml"/><description>홈쇼핑 벤더 드에프가 홈쇼핑 입점, 방송, 뷰티 브랜드 현장에서 배운 것들을 기록합니다.</description><language>ko</language>\n' + '\n'.join(items) + '\n</channel></rss>\n')
    f = ROOT / 'sitemap.xml'; t = f.read_text(); today = datetime.datetime.now(KST).date(); live = {p[0] for p in posts}
    for s in changed:
        t = re.sub(rf'  <url><loc>{B}/insights/{s}/</loc>.*?</url>\n', '', t)
        if s in live: t = t.replace('</urlset>', f'  <url><loc>{B}/insights/{s}/</loc><lastmod>{today}</lastmod><priority>0.6</priority></url>\n</urlset>')
    if changed: t = re.sub(rf'(<loc>{B}/insights/</loc><lastmod>)[^<]*', rf'\g<1>{today}', t)
    f.write_text(t)
    STATE.write_text(json.dumps(state, ensure_ascii=False, indent=1) + '\n')
    if os.environ.get('GITHUB_OUTPUT') and changed:
        open(os.environ['GITHUB_OUTPUT'], 'a').write('urls=' + json.dumps([f'{B}/insights/'] + [f'{B}/insights/{s}/' for s in changed if s in live]) + '\n')
    print('바뀐 글', changed, '전체', len(posts)); return bad

if __name__ == '__main__': sys.exit(main() and 0)
