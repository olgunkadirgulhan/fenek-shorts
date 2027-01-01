"""Fenektr in 3D: Fenek, Lena and Emre with the channel's own recorded voices; word cards, quiz cards and Turkish translations are drawn above them."""
import random, re, subprocess, sys, wave
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, features
sys.path.insert(0, str(Path(__file__).resolve().parent))
import core

CAST = dict(fenek=0, lena=6, emre=7); ART = dict(der='#2f7de1', die='#e0454b', das='#25a35a'); INK, DIM, SUN = '#1b1436', '#e6e2f2', '#ffd23d'
PLACE = {'cafe': 'kafe'}; WORDS = [('kafe', 'kafe|pizza|dondurma|restoran|yemeg|siparis'), ('mutfak', 'mutfak'), ('dukkan', 'market|magaza|firin|pazar|eczane|beden|kiyafet|hediye|shop'),
    ('berlins', 'tren|otobus|taksi|bavul|havaliman|telefon|saat|transport|travel'), ('park', 'park|kopek|bisiklet|mac_|hobby'), ('ev', 'komsu|ev_|ev$|dogum|home|family')]   # place from the topic id
BRIGHT = ['berlin', 'berlins', 'parkp']   # 2027-01-01: 'oda' (dark sofa, giant record in front) looked bad on Instagram


def emoji(e, sz):
    if not features.check('raqm'): e = e.split('\u200d')[0]      # joined emoji need raqm; without it only the first one is drawn
    for f, s in (('/usr/share/fonts/truetype/noto/NotoColorEmoji.ttf', 109), ('/System/Library/Fonts/Apple Color Emoji.ttc', 160)):
        if Path(f).exists():
            c = Image.new('RGBA', (s * 2, s * 2)); ImageDraw.Draw(c).text((s // 2, s // 4), e, font=ImageFont.truetype(f, s), embedded_color=True); b = c.getbbox()
            return core.contain(c.crop(b), sz, sz) if b else None


def sheet(h):
    c = Image.new('RGBA', (980, h)); d = ImageDraw.Draw(c); d.rounded_rectangle((0, 0, 979, h - 1), 44, fill='#ffffff'); return c, d


def put(c, e, cx, cy, sz):
    im = emoji(e, sz) if e else None
    if im: c.alpha_composite(im, (int(cx - im.width / 2), int(cy - im.height / 2)))


def mid(d, y, t, sz, col=INK, w=900): d.text((490, y), t, font=core.fit(d, t, sz, w), fill=col, anchor='mm')


def place(ep3):
    th = ep3.get('theme') or ep3.get('topic') or ''
    return PLACE.get(th) or next((p for p, w in WORDS if re.search(w, th)), None)


def hook(title):
    """opening card: what the video is about, readable from the first second (also the Reels cover)"""
    t = re.sub(r'#\w+', '', title.split('|')[0]); p = [x.strip(' :') for x in re.split(r'[\U0001F000-\U0001FAFF\u2600-\u27BF\ufe0f]+|: ', t) if x.strip(' :')]
    if not p: return None
    c, d = sheet(330); big = p[-1]; small = p[0] if len(p) > 1 else ''
    if small: mid(d, 88, small, 50, '#6a6480')
    mid(d, 205 if small else 165, big, 104); return c


def picture(o, sub, left=None):
    """overlay of the old look → card"""
    T = o.get('type')
    if T == 'card':
        c, d = sheet(700); d.text((40, 52), f"{o['i']} / {o['n']}", font=core.font(44), fill='#8d88a3', anchor='lm'); put(c, o['emoji'], 490, 210, 270)
        if o.get('art'): d.rounded_rectangle((380, 366, 600, 446), 40, fill=ART.get(o['art'], INK)); mid(d, 406, o['art'], 54, '#ffffff', 200); mid(d, 515, o['noun'], 110)
        else: mid(d, 470, o['de'], 110)
        mid(d, 630, o['tr'], 60, '#6a6480'); return c
    if T == 'quiz':
        c, d = sheet(720); put(c, o['emoji'], 490, 150, 210); mid(d, 325, o['word'], 96)
        for i, a in enumerate(o['opts']):
            good = o.get('reveal') and a == o['answer']; y = 400 + i * 102; d.rounded_rectangle((60, y, 920, y + 88), 30, fill='#25a35a' if good else DIM); mid(d, y + 44, a, 54, '#ffffff' if good else ('#a09bb5' if o.get('reveal') else INK), 780)
        if left: d.ellipse((850, 24, 950, 124), fill=INK); d.text((900, 74), str(left), font=core.font(62), fill='#ffffff', anchor='mm')
        return c
    if T == 'cta':
        c, d = sheet(330); d.rounded_rectangle((0, 0, 979, 329), 44, fill=SUN); put(c, '🔔', 150, 165, 170); d.text((270, 165), 'Takip et!', font=core.font(110), fill=INK, anchor='lm'); return c
    if T: raise ValueError(f'no 3D card for {T}')
    return core.banner(sub, '#ffffff', INK, 980, 62) if sub else None


def cta_start(mp4, total):
    """second at which the yellow 'Takip et!' card appears, None if there is none (the Instagram copy is cut there)"""
    a = max(0, total - 9); raw = subprocess.run(['ffmpeg', '-loglevel', 'error', '-ss', f'{a:.2f}', '-i', str(mp4), '-vf', 'fps=10,crop=iw*0.5:ih*0.14:iw*0.25:ih*0.05,scale=16:8', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'], capture_output=True).stdout
    for k in range(len(raw) // 384):
        f = raw[k * 384:(k + 1) * 384]; sun = sum(f[j] > 215 and 170 < f[j + 1] < 235 and f[j + 2] < 120 for j in range(0, 384, 3))
        if sun > 50: return a + k / 10
    return None


def render(ep3, out, synth, n=0):
    if not core.on(n): return None
    try:
        out = Path(out); ep = core.Ep(out / 'ep3d', 'tr', 'lofi'); L = []; pl = place(ep3) or random.Random(ep3['id']).choice(['kafe', *BRIGHT])
        if ep3['format'] == 'kelime': pl = BRIGHT[n % len(BRIGHT)]
        for b in ep3['beats']:
            st = b.get('st') or {}; o = st.get('overlay') or {}
            if b.get('silence'):       # a pause belongs to the line before it: the picture changes, nobody talks
                if not L: continue
                L[-1]['pause'] += b['silence']; L[-1]['pics'] += [picture(o, b.get('sub'), k) for k in (3, 2, 1)] if st.get('countdown') == 3 else [picture(o, b.get('sub'))]
            else: L.append(dict(who=b['who'], text=b['text'], wav=synth(b['who'], b['lang'], b['text'])[0], pause=0, pics=[picture(o, b.get('sub'))], g=st.get('key')))
        for i, l in enumerate(L):
            f = ep.dir / f'v{i}.wav'; subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', str(l['wav']), '-af', f"apad=pad_dur={l['pause']:.2f}", '-ar', '24000', '-ac', '1', '-c:a', 'pcm_s16le', str(f)], check=True)
            if i == 0 and ep3['format'] == 'sahne': l['pics'] = [hook(f"{ep3.get('unit_tr') or 'Almanca diyalog'} · Almanca: Bunu anladın mı?")]
            elif i == 0 and not any(l['pics']): l['pics'] = [hook(ep3.get('title', ''))]
            pics = []                  # the same card twice in a row is one picture
            for p in l['pics']:
                if p and (not pics or p.tobytes() != pics[-1].tobytes()): pics.append(p)
            other = next((x['who'] for x in L[i + 1:] + L[:i][::-1] if x['who'] != l['who'] and (ep3['format'] != 'sahne' or l['who'] == 'fenek' or x['who'] != 'fenek')), None)   # in a dialogue the fox is never the listener
            ep.say(pl, CAST[l['who']], CAST.get(other), l['text'], pics, l['g'] or f's{i}', voice=f)
        r = core.make(ep, out / 'video.mp4')
        if r:
            ep3['3d'] = True                          # the timings of the old look no longer fit (social copy uses them)
            for b in ep3['beats']: b.pop('t0', None); b.pop('t1', None)
            s = subprocess.run(['ffmpeg', '-i', str(r)], capture_output=True, text=True).stderr; h, m, x = re.search(r'Duration: (\d+):(\d+):([\d.]+)', s).groups(); ep3['total'] = int(h) * 3600 + int(m) * 60 + float(x); ep3['cta_at'] = cta_start(r, ep3['total'])
        return r
    except Exception as e:
        print(f'::warning::3D episode failed, old look: {type(e).__name__} {str(e)[:200]}', flush=True); return None
