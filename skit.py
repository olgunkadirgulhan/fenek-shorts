"""IG 4. format: 'Fenek mini skeç' (kullanıcı 12-04). Almanca komik sahne + altyazı (en/tr) + kelime etiketleri.
Sahne: scenes/<ad>.jpg (CF img2, boş mekân), karakterler: chars/cut/<ad>.png (rembg ile kesilmiş).
İçerik: content/ig_skits.json (elle yazılmış, $0). ig_en.py çağırır: make_skit(sk, ui, out)."""
import numpy as np
from PIL import Image, ImageDraw, ImageEnhance

import ig_en as E

W, H, FPS = E.W, E.H, E.FPS
WHITE = (255, 255, 255)
ROBOT = ('de-DE-ConradNeural', '+12%')          # konuşan eşya (buzdolabı vb.)
T = {'en': dict(hook='Can you understand this German joke?', tag='German mini scene', got='Did you get the joke?',
                words='3 words from this scene', say='Say them out loud!'),
     'tr': dict(hook='Bu Almanca şakayı anlayabilecek misin?', tag='Almanca mini sahne', got='Şakayı anladın mı?',
                words='Bu sahneden 3 kelime', say='Sesli tekrar et!')}


def _cover(im, w, h):
    s = max(w / im.width, h / im.height)
    im = im.resize((int(im.width * s) + 1, int(im.height * s) + 1), Image.LANCZOS)
    return im.crop(((im.width - w) // 2, (im.height - h) // 2, (im.width - w) // 2 + w, (im.height - h) // 2 + h))


def make_skit(sk, ui, out):
    out.mkdir(parents=True, exist_ok=True)
    E.UI = ui
    t = T[ui]
    # ── oyuncular ──
    cast = {}
    for k, who in sk['cast'].items():
        if who == 'robot':
            cast[k] = dict(img=E.emoji_png('🤖', 520), voice=ROBOT[0], rate=ROBOT[1])
        else:
            im = Image.open(E.HERE / 'chars' / 'cut' / f'{who}.png').convert('RGBA')
            s = 840 / im.height
            cast[k] = dict(img=im.resize((int(im.width * s), 840), Image.LANCZOS), voice=E.CHARS[who][1], rate='-4%')
    side = {'A': 280, 'B': W - 280}
    # ── ses + zaman çizelgesi ──
    tr = E.Track(out)
    HOOK = 2.6
    tr.sfx(0.05, 'whoosh', 0.35)
    segs, cur = [], HOOK
    last = len(sk['lines']) - 1
    for i, ln in enumerate(sk['lines']):
        c = cast[ln['s']]
        d = tr.say(cur, ln['de'], c['voice'], c['rate'])
        if ln.get('prop'):
            tr.sfx(cur + 0.05, 'pop', 0.35)
        hold = 1.1 if ui == 'tr' or len(ln[ui]) > 30 else 0.8      # altyazıyı okuma payı
        segs.append(dict(t0=cur, t1=cur + d, end=cur + d + hold + (0.6 if i == last else 0), ln=ln, i=i))
        if i == last:
            tr.sfx(cur + d + 0.15, 'rimshot', 0.5)
        cur = segs[-1]['end']
    PUNCH = segs[-1]['t0']
    REC = cur                                    # kelime tekrarı: her kelime karakter sesiyle
    rec = []
    for j, v in enumerate(sk['vocab']):
        c = cast['A' if j % 2 == 0 or cast['B'].get('voice') == ROBOT[0] else 'B']
        tr.sfx(cur, 'ding', 0.2)
        d = tr.say(cur + 0.15, v['de'], c['voice'], '-12%')
        rec.append(cur)
        cur += 0.15 + d + 0.55
    OUT = cur
    o = (tr.say(cur + 0.4, 'Her gün yeni Almanca için takip et! Fenek uygulamasını da ücretsiz indir.', E.TR_VOICE) if ui == 'tr' else
         tr.say(cur + 0.4, 'Follow for more, and download the free Fenek app!', 'en-US-AvaNeural'))
    total = cur + max(3.2, 0.4 + o + 1.0)
    tr.write(total, sum(map(ord, sk['id'])) % 1000)

    # ── görseller ──
    scene = _cover(Image.open(E.HERE / 'scenes' / f"{sk['scene']}.jpg").convert('RGB'), int(W * 1.12), int(H * 1.12))
    grad = np.clip(np.linspace(120, 0, H), 0, 255).astype(np.uint8)
    shade = Image.fromarray(np.repeat(grad[:, None], W, axis=1))
    dark = Image.new('RGB', (W, H), (20, 14, 30))
    dim = {k: ImageEnhance.Brightness(c['img']).enhance(0.72) for k, c in cast.items()}
    props = {s['i']: E.emoji_png(s['ln']['prop'], 200) for s in segs if s['ln'].get('prop')}
    vic = {j: E.emoji_png(v['e'], 96) for j, v in enumerate(sk['vocab'])}
    f_de, f_sub = E.font(E.FONT_B, 62), E.font(E.FONT_S, 42)
    wde = {s['i']: E.wrap(s['ln']['de'], E.FONT_B, W - 220, 64, 4) for s in segs}
    wsub = {s['i']: E.wrap(s['ln'][ui], E.FONT_S, W - 240, 42, 3, 34) for s in segs}
    f_tag, f_chip = E.font(E.FONT_B, 40), E.font(E.FONT_B, 50)
    lg = E.logo()
    n_all = sum(len(u['words']) for u in E.topics()) // 100 * 100
    title = sk['title'][ui]

    def bg_at(tm):
        z = 1.0 + 0.06 * min(tm / max(OUT, 1), 1)
        if PUNCH <= tm < PUNCH + 0.35:                              # punchline'da kamera vuruşu
            z += 0.05 * np.sin((tm - PUNCH) / 0.35 * np.pi)
        sw, sh = int(W * 1.12 / z), int(H * 1.12 / z)
        x0, y0 = (scene.width - sw) // 2, (scene.height - sh) // 2
        img = scene.crop((x0, y0, x0 + sw, y0 + sh)).resize((W, H), Image.BILINEAR)
        return Image.composite(dark, img, shade)

    def actor(img, k, tm, speaking, enter):
        c = cast[k]
        src = c['img'] if speaking or tm < HOOK else dim[k]
        if speaking:
            b = abs(np.sin(tm * 12))
            sx, sy, rot = 1.0 - 0.02 * b, 1.0 + 0.035 * b, 2.5 * np.sin(tm * 5) * (1 if k == 'A' else -1)
        else:
            sx, sy, rot = 1.0, 1.0 + 0.01 * np.sin(tm * 2.2 + (k == 'B')), 0.8 * np.sin(tm * 1.1)
        w, h = max(2, int(src.width * sx)), max(2, int(src.height * sy))
        e = src.resize((w, h), Image.BILINEAR)
        if rot:
            e = e.rotate(rot, resample=Image.BICUBIC, expand=True)
        off = int((1 - E.ease(enter)) * 700) * (-1 if k == 'A' else 1)
        img.paste(e, (int(side[k] - e.width / 2) + off, H - e.height + 30), e)

    def bubble(d, s, a):
        k = s['ln']['s']
        fd, ld = wde[s['i']]
        fs, ls = wsub[s['i']]
        h1, h2 = int(fd.size * 1.18) * len(ld), int(fs.size * 1.2) * len(ls)
        top, h = 300, h1 + h2 + 110
        d.rounded_rectangle((70, top, W - 70, top + h), 48, fill=WHITE, outline=E.INK if a else WHITE, width=5)
        tx = side[k]
        d.polygon([(tx - 40, top + h - 3), (tx + 40, top + h - 3), (tx + (30 if k == 'A' else -30), top + h + 70)],
                  fill=WHITE)
        E.draw_lines(d, 70, W - 70, top + 36, ld, fd, E.INK)
        E.draw_lines(d, 70, W - 70, top + 70 + h1, ls, fs, E.SOFT)
        return top + h + 80

    def chip(img, d, y, v, j, a):
        txt = f"{v['de']} = {v[ui]}"
        f = E.fit(txt, E.FONT_B, W - 330, 50)
        w = int(f.getlength(txt)) + 180
        x = (W - w) / 2 + (1 - E.ease(a)) * 300
        d.rounded_rectangle((x, y, x + w, y + 120), 60, fill=E.ORANGE)
        img.paste(vic[j], (int(x + 22), int(y + 12)), vic[j])
        d.text((x + 140, y + 60 - f.size * 0.62), txt, font=f, fill=WHITE)

    def frame(tm):
        if tm >= OUT:
            img = E.background()
            E.outro_frame(img, tm - OUT, lg, n_all, t['got'])
            return img
        img = bg_at(tm)
        d = ImageDraw.Draw(img)
        cur_s = next((s for s in segs if s['t0'] <= tm < s['end']), None)
        if tm < REC:
            for k in ('A', 'B'):
                sp = cur_s is not None and cur_s['ln']['s'] == k and tm < cur_s['t1']
                actor(img, k, tm, sp, min(1, (tm - (0.1 if k == 'A' else 0.35)) / 0.6))
        d = ImageDraw.Draw(img)
        # üst etiket
        pill = f"🇩🇪  {t['tag']}"
        d.rounded_rectangle((W / 2 - 300, 70, W / 2 + 300, 150), 40, fill=E.INK)
        fl = E.emoji_png('🇩🇪', 52)
        img.paste(fl, (int(W / 2 - 270), 84), fl)
        E.center_text(d, 86, '     ' + t['tag'], E.fit('     ' + t['tag'], E.FONT_B, 520, 40), WHITE)
        if tm < HOOK:
            a = min(1, tm / 0.35)
            d.rounded_rectangle((60, 330, W - 60, 760), 56, fill=WHITE)
            fh, lh = E.wrap(t['hook'], E.FONT_B, W - 200, 76, 3)
            E.draw_lines(d, 60, W - 60, 380, lh, fh, E.INK)
            E.center_text(d, 650, title, E.fit(title, E.FONT_B, W - 200, 60), E.ORANGE)
            em = E.emoji_png('😂', int(150 * E.ease(a)) or 1)
            img.paste(em, (W - 190, 250), em)
        elif cur_s is not None:
            yb = bubble(d, cur_s, True)
            i = cur_s['i']
            for j, v in enumerate(sk['vocab']):                # kelime etiketi (o satırda)
                if v['line'] == i and tm - cur_s['t0'] > 0.5:
                    chip(img, d, yb + [x['line'] for x in sk['vocab']][:j].count(i) * 140, v, j,
                         min(1, (tm - cur_s['t0'] - 0.5) / 0.4))
            if i in props:                                    # sahneye fırlayan obje
                lt = tm - cur_s['t0']
                s = E.ease(min(1, lt / 0.4))
                sz = max(2, int(200 * s))
                p = props[i].resize((sz, sz), Image.LANCZOS).rotate(8 * np.sin(lt * 4), expand=True)
                px = W // 2 - p.width // 2 + (60 if cur_s['ln']['s'] == 'A' else -60)
                img.paste(p, (px, int(H - 900 - 20 * abs(np.sin(lt * 3)))), p)
            if i == last and tm > cur_s['t1']:
                em = E.emoji_png('😂', 170)
                img.paste(em, (W // 2 - 85, H - 1010), em)
        if tm >= REC:                                         # kelime tekrarı ekranı
            d.rounded_rectangle((60, 300, W - 60, 1180), 56, fill=WHITE)
            E.center_text(d, 350, t['words'], E.fit(t['words'], E.FONT_B, W - 200, 64), E.INK)
            for j, v in enumerate(sk['vocab']):
                if tm >= rec[j]:
                    chip(img, d, 480 + j * 160, v, j, min(1, (tm - rec[j]) / 0.35))
            E.center_text(d, 1000, t['say'], E.font(E.FONT_B, 56), E.ORANGE)
        return img

    mp4 = E.encode(frame, total, out, OUT)
    frame(segs[0]['t0'] + 1.2).save(out / 'thumb.png')
    return mp4, total


def captions(sk, ui):
    v = '\n'.join(f"{x['e']} {x['de']} = {x[ui]}" for x in sk['vocab'])
    script = '\n'.join(f"— {ln['de']}" for ln in sk['lines'])
    if ui == 'tr':
        title = f"Almanca mini sahne: {sk['title']['tr']} 😂"
        ig = (f"{title}\n\n{script}\n\nBu sahneden 3 kelime:\n{v}\n\n📩 Almanca öğrenen arkadaşına gönder!\n"
              f"Fenek ile ücretsiz Almanca 🦊 link profilde\n📄 Ücretsiz kelime listesi: A1'den B2'ye Almanca (ve 9 dil daha), PDF olarak indir → getfenek.com · link profilde\n💬 Yorumlara BAŞLA yaz, uygulama linkini DM'den göndereyim\n\n" + ' '.join(E.TR_TAGS))
        tags = E.TR_TAGS
    else:
        title = f"German mini scene: {sk['title']['en']} 😂"
        tags = E.LANG['de']['tags']
        ig = (f"{title}\n\n{script}\n\n3 words from this scene:\n{v}\n\n📩 Send this to your study buddy!\n"
              f"Learn German for free with Fenek 🦊 link in bio\n\n" + ' '.join(tags))
    tt = f"{title}\n\n" + ' '.join(tags[:4] + ['#fyp'])
    return ig, tt, tags, title


def pick(hist, sid=None):
    import json
    bank = json.loads((E.HERE / 'content' / 'ig_skits.json').read_text(encoding='utf-8'))
    if sid:
        return next(b for b in bank if b['id'] == sid)
    used = hist.setdefault('used_skit', [])
    sk = next((b for b in bank if b['id'] not in used), None)
    if sk is None:                                   # banka bitti → baştan (yeni skeç yazılana kadar)
        used.clear()
        sk = bank[0]
    return sk
