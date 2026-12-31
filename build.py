#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""静的サイトビルダー。
content/site.toml と content/works/*.md（TOML frontmatter + 日英本文）を読み、
originals/<ID>/ の画像を images/<ID>/ に縮小（ffmpeg）して、全HTML + sitemap + robots を生成する。
依存：Python 標準ライブラリ（tomllib）＋ ffmpeg（PATH 上）。"""
import os, re, json, glob, subprocess, datetime, tomllib

ROOT = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(ROOT, 'docs')   # 配信ファイルの出力先（GitHub Pages: main/docs）
FONTS = ('<link rel="preconnect" href="https://fonts.googleapis.com">\n'
         '<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>\n'
         '<link rel="stylesheet" href="https://fonts.googleapis.com/css2?'
         'family=Barlow+Semi+Condensed:wght@400;500;600&family=M+PLUS+1+Code:wght@400;500&'
         'family=Zen+Kaku+Gothic+New:wght@400;500;700&display=swap">')

def A(s):  # attribute value
    return str(s).replace('&', '&amp;').replace('"', '&quot;').replace('<', '&lt;')
def T(s):  # text node
    return str(s).replace('&', '&amp;').replace('<', '&lt;')
def short_title(t):
    return t.split('〜')[0].strip()
def title_html(t):
    """副題（〜…〜）を分け、折り返すときは副題の前で折り返す。"""
    head, sep, tail = str(t).partition(' 〜')
    return T(head) + (' <span>%s</span>' % T('〜' + tail) if sep else '')

# ---------- load data ----------
def load():
    site = tomllib.load(open(os.path.join(ROOT, 'content', 'site.toml'), 'rb'))
    works = {}
    for f in glob.glob(os.path.join(ROOT, 'content', 'works', '*.md')):
        s = open(f, encoding='utf-8').read()
        _, fm, body = s.split('+++', 2)
        d = tomllib.loads(fm)
        d['id'] = os.path.splitext(os.path.basename(f))[0]
        # body -> statement paragraphs
        ja = en = ''
        if '## English' in body:
            pre, en = body.split('## English', 1)
        else:
            pre, en = body, ''
        if '## 日本語' in pre:
            ja = pre.split('## 日本語', 1)[1]
        split = lambda t: [p.strip() for p in re.split(r'\n\s*\n', t.strip()) if p.strip()]
        d['st_ja'] = split(ja)
        d['st_en'] = split(en)
        d['short'] = short_title(d['title'])
        d['materials'] = next((v for k, v in d['info'] if k == '素材'), '')
        d['published'] = bool(d.get('photos'))  # 写真が無い作品は下書き扱い
        works[d['slug']] = d
    return site, works

# ---------- images ----------
def build_images(site, works):
    if not os.path.isdir(os.path.join(ROOT, 'originals')):
        # 元画像の無い環境（GitHub から取得しただけのフォルダ等）では公開済みの画像に触らない
        print('originals/ が無いため画像の処理を省略しました')
        return 0
    mx = int(site.get('image_max', 1800))
    vf = ("scale=w='min(%d,iw)':h='min(%d,ih)':"
          "force_original_aspect_ratio=decrease:force_divisible_by=2" % (mx, mx))
    n = 0
    for w in works.values():
        src_dir = os.path.join(ROOT, 'originals', w['id'])
        dst_dir = os.path.join(OUT, 'images', w['id'])
        os.makedirs(dst_dir, exist_ok=True)
        wanted = {os.path.basename(s) for s in glob.glob(os.path.join(src_dir, '*.jpg'))}
        for old in glob.glob(os.path.join(dst_dir, '*.jpg')):  # リネーム等で不要になった旧画像を掃除
            if os.path.basename(old) not in wanted:
                os.remove(old)
        for src in sorted(glob.glob(os.path.join(src_dir, '*.jpg'))):
            dst = os.path.join(dst_dir, os.path.basename(src))
            subprocess.run(['ffmpeg', '-y', '-v', 'error', '-i', src, '-vf', vf,
                            '-q:v', '2', dst], check=True)
            n += 1
    return n

def image_size(w, name):
    """公開用 JPEG の幅と高さ（標準ライブラリだけで読む）。読めなければ 3:2 とみなす。"""
    try:
        with open(os.path.join(OUT, 'images', w['id'], name), 'rb') as f:
            f.read(2)
            while True:
                b = f.read(1)
                while b and b != b'\xff':
                    b = f.read(1)
                while b == b'\xff':
                    b = f.read(1)
                if not b:
                    break
                m, n = b[0], int.from_bytes(f.read(2), 'big')
                if 0xC0 <= m <= 0xCF and m not in (0xC4, 0xC8, 0xCC):
                    d = f.read(5)
                    return int.from_bytes(d[3:5], 'big'), int.from_bytes(d[1:3], 'big')
                f.seek(n - 2, 1)
    except (OSError, IndexError):
        pass
    return 1800, 1200

# ---------- shared html ----------
_CORNER = '<svg width="46" height="46" viewBox="0 0 46 46"><path d="M0 34H22V0M0 22H34V0"></path></svg>'
_CENTER = ('<svg width="80" height="40" viewBox="0 0 80 40"><path d="M0 20H80M40 0V40"></path>'
           '<circle cx="40" cy="20" r="10"></circle></svg>')
TRIM = '  <div class="trim" aria-hidden="true">%s%s</div>' % (_CORNER * 4, _CENTER * 2)  # トンボ
WAVE = ('<svg aria-hidden="true" viewBox="0 0 100 50" preserveAspectRatio="none" fill="none">'
        '<path d="M10 0V50M20 0V50M30 0V50M40 0V50M50 0V50M60 0V50M70 0V50M80 0V50M90 0V50M0 10H100M0 20H100M0 30H100M0 40H100" '
        'stroke="#8fb0e8" stroke-opacity="0.35" vector-effect="non-scaling-stroke"></path>'
        '<path d="M0 25H100" stroke="#fbfbf8" stroke-width="2.5" vector-effect="non-scaling-stroke"></path></svg>')
CROSS = ('<svg aria-hidden="true" viewBox="0 0 100 100" preserveAspectRatio="none" fill="none">'
         '<path d="M0 0L100 100M100 0L0 100" vector-effect="non-scaling-stroke"></path></svg>')
PROCESS = ['#00a0e9', '#e4007f', '#fff100', '#231815', '#1d2088', '#009944', '#e60012', '#0a3a9e']
SWATCHES = ''.join('<i style="background:%s"></i>' % c for c in PROCESS)

def sel(label=''):
    """編集ソフトの選択枠。label は枠の左上の札。"""
    return '<span class="sel" aria-hidden="true"><i>%s</i></span>' % T(label)

def head(site, title, desc, path, ogtype, img_rel, jsonld, pfx, cls=''):
    base = site['base_url'].rstrip('/')
    url = base + '/' + path
    img = base + img_rel
    css = pfx + 'css/style.css'
    out = ['<!doctype html>', '<html lang="ja">', '<head>',
           '<meta charset="utf-8">',
           '<meta name="viewport" content="width=device-width, initial-scale=1">',
           '<title>%s</title>' % T(title), FONTS,
           '<meta name="description" content="%s">' % A(desc)]
    if site.get('google_verification'):
        out.append('<meta name="google-site-verification" content="%s">'
                   % A(site['google_verification']))
    for obj in jsonld:
        out.append('<script type="application/ld+json">\n%s\n</script>'
                   % json.dumps(obj, ensure_ascii=False))
    out += ['<link rel="canonical" href="%s">' % A(url),
            '<meta property="og:type" content="%s">' % ogtype,
            '<meta property="og:site_name" content="%s">' % A(site['site_name']),
            '<meta property="og:locale" content="ja_JP">',
            '<meta property="og:title" content="%s">' % A(title),
            '<meta property="og:description" content="%s">' % A(desc),
            '<meta property="og:url" content="%s">' % A(url),
            '<meta property="og:image" content="%s">' % A(img),
            '<meta name="twitter:card" content="summary_large_image">',
            '<meta name="twitter:title" content="%s">' % A(title),
            '<meta name="twitter:description" content="%s">' % A(desc),
            '<meta name="twitter:image" content="%s">' % A(img),
            '<link rel="stylesheet" href="%s">' % css, '</head>', '<body>',
            '<div class="page%s">' % ((' ' + cls) if cls else ''), TRIM]
    return '\n'.join(out)

def header(site, active, pfx, extra=''):
    def item(href, label, key):
        cur = ' aria-current="page"' if key == active else ''
        return '        <a href="%s%s"%s>%s</a>' % (pfx, href, cur, label)
    return ('  <header class="site-header">\n'
            '    <a class="brand ws" href="%sindex.html">\n'
            '      <span class="brand__ja vh">%s</span>\n'
            '      <span class="brand__en">%s</span>\n'
            '      <span class="brand__portfolio">%s</span>\n'
            '    </a>\n'
            '    <div class="bar">\n'
            '      <nav class="nav ws" aria-label="メインメニュー">\n%s\n%s\n%s\n%s\n'
            '      </nav>\n%s'
            '    </div>\n'
            '  </header>' % (pfx, T(site['artist_ja']), T(site['artist_en']),
                             T(site['portfolio_label']),
                             item('works.html', 'Works', 'works'),
                             item('exhibitions.html', 'Exhibitions', 'exhibitions'),
                             item('about.html', 'About', 'about'),
                             item('contact.html', 'Contact', 'contact'), extra))

def footer(site):
    return ('  <footer class="site-footer">\n    <div class="colorbar" aria-hidden="true">%s</div>\n'
            '    <span>%s</span>\n  </footer>\n'
            '</div>' % (SWATCHES, T(site['copyright'])))

def person(site, desc=None):
    base = site['base_url'].rstrip('/')
    ab = site.get('about', {})
    p = {
        "@type": "Person",
        "name": site['artist_ja'],
        # 検索語の揺れ（スペース有無・読み・英名）を網羅して同一人物として認識されやすくする
        "alternateName": [site['artist_en'], "若尾俊", "わかお しゅん", "Shun Wakao"],
        "jobTitle": ["美術作家", "アーティスト"],
        "url": base + '/',
        "nationality": {"@type": "Country", "name": "日本"},
        "workLocation": {"@type": "Place", "name": "長野県安曇野"},
        "knowsAbout": ["インスタレーション", "現代美術", "サイアノタイプ",
                       "自然科学", "アートプロジェクト"],
        "alumniOf": [{"@type": "CollegeOrUniversity", "name": "京都芸術大学大学院"},
                     {"@type": "CollegeOrUniversity", "name": "北里大学"}],
        "sameAs": [site['instagram_url']],
    }
    bp = ab.get('birthplace')
    if bp:
        p["birthPlace"] = {"@type": "Place", "name": re.sub(r'^\d+年', '', bp)}
    if desc:
        p["description"] = desc
    return p

PERSON_DESC = "長野県安曇野を拠点に、自然×科学×身体をテーマとしたインスタレーションを制作する美術作家。"

def _banner(cfg, modifier):
    return ('    <a class="now-on-view w %s" href="%s">\n'
            '      <span class="now-on-view__label">%s</span>\n'
            '      <span class="now-on-view__title">%s</span>\n'
            '      <span class="now-on-view__more">%s</span>\n'
            '      <span class="now-on-view__meta">%s</span>\n'
            '    </a>' % (modifier, A(cfg['link']), T(cfg['label']), T(cfg['title']),
                         T(cfg['more']), T(cfg['meta'])))

def now_group(site):
    now, up = resolve_now(site), resolve_upcoming(site)
    if now:
        parts = [_banner(now, 'now ws')]
    else:  # 開催中の展示が無いときは空き枠として残す
        parts = ['    <a class="now-on-view w now now--empty ws" href="exhibitions.html">%s\n'
                 '      <span class="now-on-view__label">NOW ON VIEW</span>\n'
                 '      <span>現在開催中の展示はありません</span>\n    </a>' % CROSS]
    if up:
        parts.append(_banner(up, 'upcoming bt'))
    return '\n'.join(parts)

def ym_ja(s):
    """'2026.09' -> '2026年9月'（桁揃えなし）。変換できなければそのまま返す。"""
    try:
        y, m = str(s).split('.')
        return '%s年%d月' % (y, int(m))
    except Exception:
        return s

MONTHS_EN = ['', 'Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun',
             'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']

def period_en(full):
    """'2026年9月12日〜2026年12月6日' -> 'Sep 12 – Dec 6, 2026'。"""
    m = re.match(r'(\d+)年(\d+)月(\d+)日〜(\d+)年(\d+)月(\d+)日', str(full))
    if not m:
        return str(full)
    y1, mo1, d1, y2, mo2, d2 = map(int, m.groups())
    end = str(d2) if mo1 == mo2 else '%s %d' % (MONTHS_EN[mo2], d2)
    return '%s %d – %s, %d' % (MONTHS_EN[mo1], d1, end, y2)

def place_from_venue(venue):
    """'会場（県）' -> '県　会場'（作品の『場所』表記を会場から導出）。"""
    m = re.match(r'^(.*?)（([^（）]+)）\s*$', str(venue))
    if m:
        return '%s　%s' % (m.group(2).strip(), m.group(1).strip())
    return str(venue)

def exhibition_by_date(site, date):
    for e in site.get('exhibitions', []):
        if e.get('date') == date:
            return e
    return None

def exhibition_of_work(site, slug):
    for e in site.get('exhibitions', []):
        if slug in (e.get('works') or []):
            return e
    return None

def work_info(site, w):
    """作品の情報行。出展したグループ展があれば 展示・場所 を先頭に導出して付ける。"""
    rows = []
    e = exhibition_of_work(site, w.get('slug'))
    if e:
        rows.append(['展示', '%s（%s）' % (e.get('name', ''), e.get('period', ''))])
        rows.append(['場所', place_from_venue(e.get('venue', ''))])
    rows += [list(r) for r in w.get('info', [])
             if len(r) >= 2 and r[0] not in ('展示', '場所') and str(r[1]).strip()]
    return rows

def resolve_now(site):
    """now_on_view が参照するグループ展から、表示用の cfg を組み立てる。"""
    nv = site.get('now_on_view', {})
    if not nv.get('enabled'):
        return None
    e = exhibition_by_date(site, nv.get('exhibition'))
    if not e:
        return None
    slug = (e.get('works') or [None])[0]
    return {
        'enabled': True, 'label': 'NOW ON VIEW',
        'title': e.get('name', ''), 'title_en': e.get('name_en', e.get('name', '')),
        'meta': '%s　%s' % (e.get('period', ''), e.get('venue', '')),
        'meta_en': '%s · %s' % (period_en(e.get('period', '')), e.get('venue_en', '')),
        'work_link': ('works/%s.html' % slug) if slug else '',
        'event_url': e.get('event_url', ''),
        'link': nv.get('link', 'exhibitions.html'),
        'more': nv.get('more', '詳しく見る →'),
    }

def resolve_upcoming(site):
    """upcoming（次回展示）の period・venue から表示用 cfg を組み立てる。"""
    up = site.get('upcoming', {})
    if not up.get('enabled'):
        return None
    return {
        'enabled': True, 'label': up.get('label', 'UPCOMING'),
        'title': up.get('title', ''), 'title_en': up.get('title_en', up.get('title', '')),
        'meta': '%s　%s' % (up.get('period', ''), up.get('venue', '')),
        'meta_en': '%s · %s' % (period_en(up.get('period', '')), up.get('venue_en', '')),
        'event_url': up.get('event_url', ''),
        'link': up.get('link', 'exhibitions.html'),
        'more': up.get('more', '詳しく見る →'),
    }

def _exh_box(cfg, modifier='', lang='ja'):
    if not cfg.get('enabled'):
        return ''
    cls = 'exh-now %s' % ((modifier + ' bt') if modifier else 'ws')
    en = (lang == 'en')
    if en:
        aria = 'Upcoming' if modifier else 'Now on view'
    else:
        aria = '次回展示' if modifier else '開催中'
    title = cfg.get('title_en') if en and cfg.get('title_en') else cfg.get('title')
    meta = cfg.get('meta_en') if en and cfg.get('meta_en') else cfg.get('meta')
    links = []
    if cfg.get('work_link'):
        links.append('<a class="box" href="%s">%s</a>'
                     % (A(cfg['work_link']), 'Work page →' if en else '作品ページ →'))
    if cfg.get('event_url'):
        links.append('<a class="box" href="%s" target="_blank" rel="noopener">%s</a>'
                     % (A(cfg['event_url']), 'Exhibition ↗' if en else '展覧会ページ ↗'))
    links_html = ''
    if links:
        links_html = ('        <p class="exh-now__links">%s</p>\n'
                      % '\n        '.join(links))
    return ('      <section class="%s" aria-label="%s">\n'
            '        <p class="exh-now__label">%s</p>\n'
            '        <h2 class="exh-now__title">%s</h2>\n'
            '        <p class="exh-now__meta">%s</p>\n'
            '%s'
            '      </section>' % (cls, aria, T(cfg['label']), T(title),
                                  T(meta), links_html))

def exh_now_group(site, lang='ja'):
    parts = [_exh_box(resolve_now(site) or {}, '', lang),
             _exh_box(resolve_upcoming(site) or {}, 'exh-now--upcoming', lang)]
    parts = [p for p in parts if p]
    if not parts:
        return ''
    return '    <div class="exh-now-group">\n' + '\n'.join(parts) + '\n    </div>\n\n'

# ---------- pages ----------
# トップの校正刷り（小さな写真）の置き場所：[左, 上, 幅, 傾き, 重なり順]。1200px 幅での値。
# スライドが 8 点より多いときは、残りを下の段に並べる。
PROOFS = [(-26, 236, 146, -3, 3), (-34, 372, 118, 2, 1), (-20, 488, 134, -1, 3), (440, 748, 176, 1.5, 3),
          (602, 800, 150, -4, 4), (744, 786, 206, 2, 3), (918, 822, 140, -2, 4), (1068, 782, 160, 3, 3),
          (1010, 920, 130, 2, 4), (1130, 930, 120, -3, 4)]
BARCODE = 'M0 0h2v10h-2zM3 0h1v10h-1zM6 0h1v10h-1zM11 0h2v10h-2zM14 0h3v10h-3zM18 0h1v10h-1zM22 0h2v10h-2zM27 0h1v10h-1zM29 0h1v10h-1zM33 0h2v10h-2zM36 0h3v10h-3zM40 0h3v10h-3zM44 0h1v10h-1zM46 0h3v10h-3zM52 0h2v10h-2zM55 0h3v10h-3zM59 0h1v10h-1zM63 0h2v10h-2zM66 0h1v10h-1zM68 0h1v10h-1zM72 0h2v10h-2zM77 0h1v10h-1zM79 0h2v10h-2zM84 0h3v10h-3zM88 0h1v10h-1zM90 0h1v10h-1zM94 0h2v10h-2zM99 0h1v10h-1zM103 0h3v10h-3zM107 0h2v10h-2zM110 0h1v10h-1zM113 0h2v10h-2zM117 0h3v10h-3zM121 0h1v10h-1zM125 0h1v10h-1zM129 0h2v10h-2zM132 0h1v10h-1zM136 0h3v10h-3zM140 0h2v10h-2zM143 0h1v10h-1zM145 0h3v10h-3zM149 0h2v10h-2zM154 0h1v10h-1zM158 0h1v10h-1zM161 0h2v10h-2zM165 0h2v10h-2zM170 0h3v10h-3zM174 0h1v10h-1zM176 0h2v10h-2z'  # Code 128「SHUNWAKAO.COM」

def page_index(site, works):
    pfx = ''
    base = site['base_url'].rstrip('/')
    jsonld = [{"@context": "https://schema.org", "@type": "WebSite",
               "name": site['site_name'], "url": base + '/', "inLanguage": "ja",
               "about": {"@type": "Person", "name": site['artist_ja'],
                         "alternateName": site['artist_en']}},
              dict({"@context": "https://schema.org"}, **person(site, PERSON_DESC))]
    desc = ("美術作家 若尾 俊（SHUN WAKAO）のポートフォリオ。薬剤師でもある作家が東京・長野県安曇野を拠点に、"
            "自然科学と古い技術、身体を用いて地域の生命力を立ち上げるインスタレーションを制作。")
    h = head(site, site['site_name'], desc, '', 'website', '/images/04-mizu/1.jpg', jsonld, pfx, 'page--top')
    slides = [sl for sl in site['slideshow'] if sl.get('slug') in works]
    imgs, proofs = [], []
    u = lambda n: 'calc(var(--u) * %s)' % n
    for i, sl in enumerate(slides):
        w = works[sl['slug']]
        on = ' is-active' if i == 0 else ''
        imgs.append('        <img class="slideshow__img%s" src="images/%s/1.jpg" alt="%s" data-slug="%s" '
                    'data-title="%s" data-year="%s" data-place="%s" data-href="works/%s.html">'
                    % (on, w['id'], A(sl['alt']), A(sl['slug']), A(sl['title']), A(sl['year']),
                       A(sl['place']), A(sl['slug'])))
        x, y, wd, rot, z = PROOFS[i] if i < len(PROOFS) else (440 + (i - len(PROOFS)) * 110, 900, 104, 0, 2)
        proofs.append('      <button type="button" class="proof w%s" data-proof aria-label="%sを表示" '
                      'style="left:%s;top:%s;width:%s;z-index:%d;transform:rotate(%sdeg)">'
                      '<span class="ht"><img src="images/%s/1.jpg" alt=""></span>'
                      '<span class="proof__name">%s</span></button>'
                      % (on, A(short_title(sl['title']).strip('《》')), u(x), u(y), u(wd), z, rot, w['id'],
                         T(short_title(sl['title']).strip('《》'))))
    s0 = slides[0] if slides else {'title': '', 'year': '', 'place': '', 'slug': ''}
    t0, sep, t1 = s0['title'].partition(' 〜')
    tints = []
    for n in range(100, -1, -10):
        c = tuple(round(p + (q - p) * n / 100) for p, q in zip((251, 251, 248), (10, 58, 158)))
        tints.append('<span><i style="background:rgb(%d,%d,%d)"></i>%d</span>' % (c + (n,)))
    main = ['  <main class="main desk">',
            '    <h1 class="vh">%s</h1>' % T(site['site_name']),
            '    <div class="undrawn" aria-hidden="true"></div>',
            now_group(site),
            '    <div class="caption w grab" data-frame="caption">',
            '      <div class="note ws" data-note>',
            '        <p class="caption__title"><span data-title>%s</span><span data-sub>%s</span></p>'
            % (T(t0 + (' ' if sep else '')), T('〜' + t1 if sep else '')),
            '        <p class="caption__year" data-year>%s</p>' % T(s0['year']),
            '        <p class="caption__place" data-place>%s</p>' % T(s0['place']),
            '      </div>', '    </div>',
            '    <div class="monitor w grab ws" data-frame="monitor">' + sel('monitor'),
            '      <div class="slideshow" data-slideshow data-seconds="%d">' % int(site.get('slideshow_seconds', 6)),
            '\n'.join(imgs),
            '        <div class="film film--tone"></div><div class="film film--grain" data-grain></div><div class="film film--lines"></div>',
            '        <a class="slideshow__link" data-slide-link draggable="false" href="works/%s.html" aria-label="%sの作品ページを開く"></a>'
            % (A(s0['slug']), A(s0['title'])),
            '      </div>', '    </div>',
            '    <div class="scope w grab bt" data-frame="scope">' + sel('scope'),
            '      <div class="screen bt"><canvas data-scope role="img" aria-label="表示中の写真を上から下へ走査した、明暗の周波数の波形。左が低い周波数、右が高い周波数"></canvas></div>',
            '    </div>',
            '    <div class="input w grab ws" data-frame="input">' + sel('input'),
            '      <canvas data-input role="img" aria-label="写真の横一列の明るさ"></canvas>',
            '    </div>',
            '    <div class="proofs">', '\n'.join(proofs), '    </div>',
            '    <div class="log w grab bt" data-frame="log" aria-hidden="true">' + sel('log') + '<pre data-log></pre></div>',
            '    <div class="sticker w grab" data-frame="sticker">',
            '      <div class="sticker__body ws"><div class="sticker__inner">',
            '        <canvas data-film width="800" height="176" role="img" aria-label="表示中の写真の明暗を濃淡の縞に置きかえた、可変濃度式の波形"></canvas>',
            '        <div class="barcode"><svg aria-hidden="true" viewBox="0 0 178 10" preserveAspectRatio="none"><path d="%s"></path></svg><span>SHUNWAKAO.COM</span></div>' % BARCODE,
            '      </div></div>', '    </div>',
            '    <div class="tints w" aria-hidden="true">%s</div>' % ''.join(tints),
            '    <div class="colorstrip w" aria-hidden="true">%s</div>' % SWATCHES,
            '    <svg class="register w" aria-hidden="true" width="60" height="60" viewBox="0 0 60 60" fill="none" stroke="#062a78" stroke-width="1.5"><path d="M0 30H60M30 0V60"></path><circle cx="30" cy="30" r="17"></circle><circle cx="30" cy="30" r="8" fill="#062a78"></circle><path d="M22 30H38M30 22V38" stroke="#fbfbf8"></path></svg>',
            '  </main>']
    motion = ('      <button type="button" class="motion ws" data-motion aria-pressed="true">'
              '<span>Motion on</span><i aria-hidden="true"></i></button>\n')
    return '\n'.join([h, header(site, None, pfx, motion), '\n'.join(main), footer(site),
                      '<script src="js/signal.js"></script>', '<script src="js/top.js"></script>',
                      '</body>', '</html>', ''])

def page_works(site, works):
    pfx = ''
    order = sorted([w for w in works.values() if w['published']], key=lambda w: -w['order'])  # newest first
    jsonld = [{"@context": "https://schema.org", "@type": "CollectionPage",
               "name": "Works ｜ 若尾 俊",
               "about": {"@type": "Person", "name": site['artist_ja'], "alternateName": site['artist_en']},
               "mainEntity": {"@type": "ItemList", "itemListElement": [
                   {"@type": "ListItem", "position": i + 1,
                    "item": {"@type": "VisualArtwork", "name": w['title']}}
                   for i, w in enumerate(order)]}}]
    desc = '若尾 俊の作品一覧。%sの%d作品。' % (''.join('《%s》' % w['short'] for w in order), len(order))
    cards = []
    for w in order:
        a0 = w['photos'][0]['alt']
        cards.append('      <a class="work-card ws" href="works/%s.html">\n'
                     '        <img src="images/%s/1.jpg" alt="%s">\n'
                     '        <span class="work-card__title">%s</span>\n'
                     '        <span class="work-card__meta"><b>%s</b>　%s</span>\n'
                     '      </a>' % (w['slug'], w['id'], A(a0), title_html('《%s》' % w['title']),
                                     T(w['year']), T(w['materials'])))
    main = ('  <main class="main main--works">\n'
            '    <h1 class="page-title">Works</h1>\n'
            '    <section class="works-grid" aria-label="作品一覧">\n%s\n'
            '    </section>\n  </main>' % '\n'.join(cards))
    h = head(site, 'Works ｜ 若尾 俊 SHUN WAKAO', desc, 'works.html', 'website',
             '/images/04-mizu/1.jpg', jsonld, pfx)
    return '\n'.join([h, header(site, 'works', pfx), main, footer(site), '</body>', '</html>', ''])

def page_work(site, works, w):
    pfx = '../'
    by_order = {x['order']: x for x in works.values() if x['published']}
    older = by_order.get(w['order'] - 1)
    newer = by_order.get(w['order'] + 1)
    art = {"@context": "https://schema.org", "@type": "VisualArtwork",
           "name": w['title'], "dateCreated": str(w['year']), "artMedium": w['materials'],
           "creator": {"@type": "Person", "name": site['artist_ja'], "alternateName": site['artist_en']},
           "description": w['summary'],
           "image": site['base_url'].rstrip('/') + '/images/%s/1.jpg' % w['id'],
           "url": site['base_url'].rstrip('/') + '/works/%s.html' % w['slug']}
    h = head(site, '%s ｜ 若尾 俊 SHUN WAKAO' % w['title'], w['summary'],
             'works/%s.html' % w['slug'], 'article', '/images/%s/1.jpg' % w['id'], [art], pfx)
    p0 = w['photos'][0]
    size = [image_size(w, ph['file']) for ph in w['photos']]
    many = len(w['photos']) > 1
    thumbs = []
    for i, ph in enumerate(w['photos'], 1):
        thumbs.append('        <button type="button"%s data-thumb data-full="../images/%s/%s" data-w="%d" data-h="%d" '
                      'data-alt="%s" data-caption="%s" aria-label="%d枚目の写真を表示">'
                      '<span class="ht"><img src="../images/%s/%s" alt=""></span></button>'
                      % ((' class="is-active"' if i == 1 else '', w['id'], ph['file']) + size[i - 1] +
                         (A(ph['alt']), A(ph['caption']), i, w['id'], ph['file'])))
    info = '\n'.join('        <div><dt>%s</dt><dd>%s</dd></div>' % (T(k), T(v))
                     for k, v in work_info(site, w))
    ja = '\n'.join('        <p>%s</p>' % T(p) for p in w['st_ja'])
    en = '\n'.join('        <p>%s</p>' % T(p) for p in w['st_en'])
    figs = []
    for v in w.get('videos') or []:
        figs.append('      <figure class="video">\n'
                    '        <div class="video__frame">\n'
                    '          <img src="../images/%s/%s" alt="">%s\n'
                    '          <span class="pending">映像埋め込み予定</span>\n'
                    '        </div>\n'
                    '        <figcaption><span>%s</span></figcaption>\n'
                    '      </figure>' % (w['id'], v['poster'], CROSS, T(v['label'])))
    # 音声：[[audio]] の file に docs/audio/ に置いたファイル名を書くと再生できる。空なら予定枠。
    playable = False
    for a in w.get('audio') or []:
        src = a.get('file', '')
        playable = playable or bool(src)
        label = a.get('label', '音声')
        figs.append('      <figure class="audio"%s>\n'
                    '        <div class="audio__body bt">\n'
                    '          <div class="screen bt">%s</div>\n'
                    '          <div class="audio__bar">\n'
                    '            <button type="button" class="audio__play" aria-label="%s"%s>'
                    '<svg class="play" width="20" height="20" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="M8 5v14l11-7z"></path></svg>'
                    '<svg class="pause" width="20" height="20" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="M7 5h4v14H7zM13 5h4v14h-4z"></path></svg></button>\n'
                    '            <input class="audio__seek" type="range" min="0" max="1000" value="0" aria-label="再生位置"%s>\n'
                    '            <span class="audio__time">0:00</span>\n'
                    '          </div>\n%s'
                    '        </div>\n'
                    '        <figcaption><span>%s</span></figcaption>\n'
                    '      </figure>'
                    % (' data-audio' if src else '',
                       '<canvas aria-hidden="true"></canvas>' if src else WAVE + '<span class="pending">音声埋め込み予定</span>',
                       '音声を再生' if src else '音声を再生（準備中）', '' if src else ' disabled', '' if src else ' disabled',
                       '          <audio preload="metadata" src="../audio/%s"></audio>\n' % A(src) if src else '', T(label)))
    media = ''
    if figs:
        media = ('\n    <section class="media" aria-label="映像と音声">\n%s\n    </section>\n' % '\n'.join(figs))
    pager = ['    <nav class="work-pager" aria-label="前後の作品">']
    if older:
        pager.append('      <a class="box" href="%s.html">← 《%s》</a>' % (older['slug'], T(older['short'])))
    pager.append('      <a class="box" href="../works.html">作品一覧</a>')
    if newer:
        pager.append('      <a class="box" href="%s.html">《%s》 →</a>' % (newer['slug'], T(newer['short'])))
    pager.append('    </nav>')
    arrow = ('          <button type="button" class="viewer__nav viewer__nav--%s" data-viewer-%s aria-label="%s">'
             '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><path d="%s"></path></svg></button>\n')
    nav = (arrow % ('prev', 'prev', '前の写真', 'M15 5l-7 7 7 7') + arrow % ('next', 'next', '次の写真', 'M9 5l7 7-7 7')) if many else ''
    mark = '<svg width="20" height="20" viewBox="0 0 20 20" aria-hidden="true"><path d="M0 19H14M19 0V14"></path></svg>'
    main = ('  <main class="main main--detail">\n'
            '    <section class="viewer" data-viewer aria-label="写真">\n'
            '      <div class="viewer__frame ws"><span class="sel" aria-hidden="true"><i data-viewer-tag>photo 1/%d %d×%d</i></span>\n'
            '        <div class="viewer__stage">\n'
            '          <div class="viewer__photo" data-viewer-photo style="--r:%.4f"><img class="viewer__img" data-viewer-img src="../images/%s/%s" alt="%s">%s</div>\n'
            '%s'
            '        </div>\n'
            '        <canvas class="viewer__density" data-viewer-density width="1440" height="4" aria-hidden="true"></canvas>\n'
            '      </div>\n'
            '      <div class="viewer__bar">\n'
            '        <p class="viewer__caption"><span data-viewer-caption>%s</span></p>\n'
            '        <p class="viewer__counter" data-viewer-counter>1 / %d</p>\n'
            '      </div>\n'
            '      <div class="thumbs"%s>\n%s\n      </div>\n'
            '    </section>\n\n'
            '    <section class="work-head">\n'
            '      <div class="work-head__title-group note ws">\n'
            '        <h1 class="work-head__title">%s</h1>\n'
            '        <p class="work-head__year">%s</p>\n'
            '      </div>\n'
            '      <dl class="work-meta sheet ws">\n%s\n      </dl>\n'
            '    </section>\n\n'
            '    <section class="statement sheet sheet--text ws">\n'
            '      <div class="statement__ja">\n%s\n      </div>\n'
            '      <div class="statement__en" lang="en">\n%s\n      </div>\n'
            '    </section>\n%s\n%s\n  </main>'
            % (len(w['photos']), size[0][0], size[0][1], size[0][0] / size[0][1],
               w['id'], p0['file'], A(p0['alt']), mark * 4, nav, T(p0['caption']), len(w['photos']),
               '' if many else ' hidden', '\n'.join(thumbs), title_html(w['title']), T(w['year']),
               info, ja, en, media, '\n'.join(pager)))
    js = ['<script src="../js/signal.js"></script>', '<script src="../js/viewer.js"></script>']
    if playable:
        js.append('<script src="../js/audio.js"></script>')
    return '\n'.join([h, header(site, 'works', pfx), main, footer(site)] + js + ['</body>', '</html>', ''])

def page_exhibitions(site, works):
    pfx = ''
    iso = {'2026.09': ('2026-09-12', '2026-12-06'),
           '2025.09': ('2025-09-13', '2025-09-22'), '2025.01': ('2025-01-19', '2025-02-02'),
           '2024.09': ('2024-09-23', '2024-10-01'), '2024.01': ('2024-01-17', '2024-02-01'),
           '2023.09': ('2023-09-17', '2023-09-24')}
    items = []
    for i, e in enumerate(site['exhibitions'], 1):
        st, en = iso.get(e['date'], ('', ''))
        ev = {"@type": "ExhibitionEvent", "name": e['name'], "startDate": st, "endDate": en,
              "location": {"@type": "Place", "name": e['venue'].split('（')[0]}}
        items.append({"@type": "ListItem", "position": i, "item": ev})
    jsonld = [{"@context": "https://schema.org", "@type": "ItemList",
               "name": "Exhibitions ｜ 若尾 俊", "itemListElement": items}]
    desc = ("若尾 俊の展示・ワークショップ・受賞の記録。長野市芸術館アート・グループ展、"
            "AKAP 夏展・冬展、安曇野市×京都芸術大学連携アートプロジェクトほか。")
    MONTHS = ['', 'Jan.', 'Feb.', 'Mar.', 'Apr.', 'May', 'Jun.',
              'Jul.', 'Aug.', 'Sep.', 'Oct.', 'Nov.', 'Dec.']
    def date_en(d):
        y, m = d.split('.')
        return '%s %s' % (MONTHS[int(m)], y)
    def wlink(s):
        w = works[s]
        if w['published']:
            return '<a href="works/%s.html">《%s》</a>' % (w['slug'], T(w['title']))
        return '《%s》' % T(w['title'])
    def exh_rows(lang):
        en = (lang == 'en')
        out = []
        for e in site['exhibitions']:
            if en:
                d, name = date_en(e['date']), e.get('name_en', e['name'])
                venue, links = T(e.get('venue_en', e['venue'])), ''
            else:
                d, name = ym_ja(e['date']), e['name']
                venue = T(e['venue']) + ('<br>' + T(e['period']) if e.get('period') else '')
                links = ''.join(wlink(s) for s in e['works'])
            out.append('      <div class="exh-row">\n'
                       '        <span class="exh-row__date">%s</span>\n'
                       '        <div class="exh-row__body">\n'
                       '          <span class="exh-row__name">%s</span>\n'
                       '          <span class="exh-row__venue">%s</span>\n'
                       '          <span class="exh-row__works">%s</span>\n'
                       '        </div>\n'
                       '      </div>' % (T(d), T(name), venue, links))
        return '\n\n'.join(out)
    ws, aw = site.get('workshop', []), site.get('award', [])
    def panel(lang, hidden):
        en = (lang == 'en')
        hid = ' hidden' if hidden else ''
        h_exh = 'Group Exhibitions' if en else 'グループ展'
        h_ws = 'Workshop' if en else 'ワークショップ'
        h_aw = 'Award' if en else '受賞'
        def minis(items):
            rows = []
            for it in items:
                d = date_en(it['date']) if en else ym_ja(it['date'])
                t = it.get('text_en', it['text']) if en else it['text']
                rows.append('        <div class="exh-mini">\n'
                            '          <span class="exh-mini__date">%s</span>\n          <span class="exh-mini__text">%s</span>\n'
                            '        </div>' % (T(d), ''.join('<span>%s</span>' % T(x) for x in t.split('　'))))
            return '\n'.join(rows)
        return ('      <div class="exh-lang" data-lang="%s" lang="%s"%s>\n'
                '%s'
                '    <section class="exh-section sheet sheet--text ws">\n'
                '      <h2 class="exh-section__title">%s</h2>\n\n%s\n'
                '    </section>\n\n'
                '    <div class="exh-cols">\n'
                '      <section class="exh-col sheet ws">\n'
                '        <h2 class="exh-section__title">%s</h2>\n'
                '%s\n'
                '      </section>\n\n'
                '      <section class="exh-col sheet ws">\n'
                '        <h2 class="exh-section__title">%s</h2>\n'
                '%s\n'
                '      </section>\n'
                '    </div>\n'
                '      </div>'
                % (lang, lang, hid, exh_now_group(site, lang), T(h_exh), exh_rows(lang),
                   T(h_ws), minis(ws), T(h_aw), minis(aw)))
    main = ('  <main class="main main--exh">\n'
            '    <div class="about-head">\n'
            '      <h1 class="page-title">Exhibitions</h1>\n'
            '      <div class="lang-toggle ws" role="group" aria-label="表示言語 / Language" data-lang-toggle>\n'
            '        <button type="button" data-lang="ja" aria-pressed="true">日本語</button>\n'
            '        <button type="button" data-lang="en" aria-pressed="false">English</button>\n'
            '      </div>\n'
            '    </div>\n\n'
            '%s\n\n'
            '%s\n'
            '  </main>' % (panel('ja', False), panel('en', True)))
    h = head(site, 'Exhibitions ｜ 若尾 俊 SHUN WAKAO', desc, 'exhibitions.html', 'website',
             '/images/04-mizu/1.jpg', jsonld, pfx)
    return '\n'.join([h, header(site, 'exhibitions', pfx), main, footer(site),
                      '<script src="js/lang.js"></script>', '</body>', '</html>', ''])

def page_about(site):
    pfx = ''
    ab = site['about']
    desc = ("美術作家 若尾 俊（SHUN WAKAO）について。薬剤師でもあり、自然科学の専門性と"
            "地域の自然・素材を活かしたインスタレーションを制作。略歴・学歴・職歴。")
    about_desc = ("1992年東京生まれ。薬学の学位を持つ薬剤師であり、医療機器の研究開発に携わる"
                  "かたわら、長野県安曇野を拠点にインスタレーションを制作する美術作家。"
                  "2025年3月に京都芸術大学大学院を修了。")
    jsonld = [{"@context": "https://schema.org", "@type": "ProfilePage",
               "mainEntity": person(site, about_desc)}]
    def lang_block(lang, bio, cv, head_label, link_label, hidden):
        bios = '\n'.join('          <p>%s</p>' % T(p) for p in bio)
        rows = '\n'.join('              <div class="about-cv__row"><span class="about-cv__d">%s</span><span>%s</span></div>'
                         % (T(ym_ja(a) if lang == 'ja' else a), T(b)) for a, b in cv)
        hid = ' hidden' if hidden else ''
        aria_bio = '略歴' if lang == 'ja' else 'Biography'
        aria_cv = '学歴・職歴' if lang == 'ja' else 'Education / Career'
        return ('      <div class="about-lang" data-lang="%s" lang="%s"%s>\n'
                '        <section class="about-bio sheet sheet--text ws" aria-label="%s">\n%s\n        </section>\n'
                '        <section class="about-cv sheet ws" aria-label="%s">\n'
                '          <div class="about-cv__group">\n'
                '            <h2 class="about-cv__head">%s</h2>\n'
                '            <div class="about-cv__rows">\n%s\n            </div>\n'
                '          </div>\n'
                '        </section>\n'
                '        <a class="about-exh-link box" href="exhibitions.html">%s</a>\n'
                '      </div>' % (lang, lang, hid, aria_bio, bios, aria_cv,
                                  T(head_label), rows, T(link_label)))
    ja = lang_block('ja', ab['bio_ja'], ab['cv_ja'], ab['cv_head_ja'], ab['exh_link_ja'], False)
    en = lang_block('en', ab['bio_en'], ab['cv_en'], ab['cv_head_en'], ab['exh_link_en'], True)
    main = ('  <main class="main main--about">\n'
            '    <div class="about-head">\n'
            '      <h1 class="about-name">\n'
            '        <span class="about-name__ja">%s</span>\n'
            '        <span class="about-name__en">%s</span>\n'
            '      </h1>\n'
            '      <div class="lang-toggle ws" role="group" aria-label="表示言語" data-lang-toggle>\n'
            '        <button type="button" data-lang="ja" aria-pressed="true">日本語</button>\n'
            '        <button type="button" data-lang="en" aria-pressed="false">English</button>\n'
            '      </div>\n'
            '    </div>\n\n'
            '    <div class="about-body">\n'
            '      <!-- 日本語 -->\n%s\n\n'
            '      <!-- English -->\n%s\n'
            '    </div>\n  </main>'
            % (T(site['artist_ja']), T(site['artist_en']), ja, en))
    h = head(site, 'About ｜ 若尾 俊 SHUN WAKAO', desc, 'about.html', 'profile',
             '/images/04-mizu/1.jpg', jsonld, pfx)
    return '\n'.join([h, header(site, 'about', pfx), main, footer(site),
                      '<script src="js/lang.js"></script>', '</body>', '</html>', ''])

def page_contact(site):
    pfx = ''
    desc = ("若尾 俊へのお問い合わせ。展示・制作のご依頼、取材などはフォームよりご連絡ください。"
            "Instagram: %s。" % site['instagram_handle'])
    jsonld = [dict({"@context": "https://schema.org"}, **person(site))]
    ig = site['instagram_url']; igh = site['instagram_handle']
    cc = site.get('contact', {})
    maint = bool(cc.get('maintenance'))
    intro = (T(cc.get('maintenance_note', '')) if maint else T(site['contact_intro']))
    dis = ' disabled' if maint else ''
    form = ('    <form class="contact-form sheet sheet--text ws">%s\n'
            '      <div class="contact-field">\n'
            '        <label for="c-name">お名前 Name</label>\n'
            '        <input id="c-name" name="name" type="text" autocomplete="name"%s>\n'
            '      </div>\n'
            '      <div class="contact-field">\n'
            '        <label for="c-mail">メールアドレス Email</label>\n'
            '        <input id="c-mail" name="email" type="email" autocomplete="email"%s>\n'
            '      </div>\n'
            '      <div class="contact-field">\n'
            '        <label for="c-body">内容 Message</label>\n'
            '        <textarea id="c-body" name="message" rows="8"%s></textarea>\n'
            '      </div>\n'
            '      <button type="button" class="contact-submit"%s>送信する</button>\n'
            '    </form>'
            % (CROSS if maint else '', dis, dis, dis, dis))
    if maint:
        form = ('    <div class="contact-form-wrap is-maintenance">' + sel('form disabled') + '\n'
                '%s\n'
                '      <p class="contact-cover note ws" role="status"><span>%s</span></p>\n'
                '    </div>' % (form, T(cc.get('maintenance_label', '整備中'))))
    sns = ('    <a class="contact-sns bt" href="%s" target="_blank" rel="noopener" aria-label="Instagram %s（別タブで開く）">\n'
           '      <svg width="30" height="30" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" aria-hidden="true"><rect x="3" y="3" width="18" height="18" rx="5"></rect><circle cx="12" cy="12" r="4"></circle><circle cx="17.5" cy="6.5" r="0.8" fill="currentColor"></circle></svg>\n'
           '      <span class="contact-sns__label">Instagram</span><span>%s</span>\n'
           '    </a>' % (A(ig), A(igh), T(igh)))
    main = ('  <main class="main main--contact">\n'
            '    <div class="contact-intro">\n'
            '      <h1 class="page-title">Contact</h1>\n'
            '      <p><span>%s</span></p>\n'
            '    </div>\n\n'
            '%s\n\n'
            '    <!--\n'
            '      TODO: 送信先が未確定です。Formspree 等に接続する場合は、\n'
            '      1) 下の <form> に action="https://formspree.io/f/xxxxxxxx" method="POST" を設定し、\n'
            '      2) 送信ボタンを type="button" から type="submit" に変更し、\n'
            '      3) site.toml の [contact] maintenance を false にしてください。\n'
            '    -->\n'
            '%s\n'
            '  </main>' % (intro, sns, form))
    h = head(site, 'Contact ｜ 若尾 俊 SHUN WAKAO', desc, 'contact.html', 'website',
             '/images/04-mizu/1.jpg', jsonld, pfx)
    return '\n'.join([h, header(site, 'contact', pfx), main, footer(site), '</body>', '</html>', ''])

def write(path, content):
    full = os.path.join(OUT, path)
    os.makedirs(os.path.dirname(full), exist_ok=True)
    open(full, 'w', encoding='utf-8').write(content)

def build_sitemap_robots(site, works):
    base = site['base_url'].rstrip('/')
    today = datetime.date.today().isoformat()
    paths = ['', 'works.html', 'exhibitions.html', 'about.html', 'contact.html']
    paths += ['works/%s.html' % w['slug'] for w in sorted(works.values(), key=lambda w: w['order']) if w['published']]
    sm = ['<?xml version="1.0" encoding="UTF-8"?>',
          '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    for p in paths:
        sm.append('  <url><loc>%s/%s</loc><lastmod>%s</lastmod></url>' % (base, p, today))
    sm.append('</urlset>\n')
    write('sitemap.xml', '\n'.join(sm))
    write('robots.txt', 'User-agent: *\nAllow: /\n\nSitemap: %s/sitemap.xml\n' % base)

def main():
    site, works = load()
    nimg = build_images(site, works)
    write('index.html', page_index(site, works))
    write('works.html', page_works(site, works))
    write('exhibitions.html', page_exhibitions(site, works))
    write('about.html', page_about(site))
    write('contact.html', page_contact(site))
    for w in works.values():
        if w['published']:
            write('works/%s.html' % w['slug'], page_work(site, works, w))
    build_sitemap_robots(site, works)
    # 独自ドメイン運用時は GitHub Pages 用の CNAME を自動生成（base_url から導出）
    host = site['base_url'].split('//', 1)[-1].split('/', 1)[0]
    if host and not host.endswith('github.io'):
        write('CNAME', host + '\n')
    print('built: 5 + %d work pages | images resized: %d' % (len(works), nimg))

if __name__ == '__main__':
    main()
