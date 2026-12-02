"""Instagram (global 'Fenek • Learn Languages') için ÇEVİRİSİZ kelime Reel'i: resim + yazı + ses.

    emoji 👋  +  "hello"  +  okunuş (2 kez, 2. yavaş)  → 6 kelime → kapanış (uygulama çağrısı)

Dil: varsayılan İngilizce; her 4. video Almanca (aynı format). Konu sırası: course.json units+packs, CEFR sırasıyla.
YouTube Türkçe fenek-shorts'a DOKUNMAZ: çıktı yalnızca social/ (artifact 'social-<run>') → social-hub 'fenek' slug'ı paylaşır.

Kullanım
  python ig_en.py                 # sıradaki konu, social/video.mp4 + post.json
  python ig_en.py --lang de --topic cafe --out /tmp/x
Maliyet: $0 (edge-tts + Noto emoji PNG + Pillow + ffmpeg).
"""
import argparse
import asyncio
import json
import subprocess
import sys
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from fenek import audio  # noqa: E402

SR = audio.SR
W, H, FPS = 1080, 1920, 30
HIST = HERE / 'ig_history.json'
CACHE = Path.home() / '.cache' / 'fenek' / 'ig'
FONT_B = str(HERE / 'fonts' / 'Poppins-ExtraBold.ttf')
FONT_S = str(HERE / 'fonts' / 'Poppins-SemiBold.ttf')
N_WORDS = 6
CEFR = ['A1', 'A2', 'B1', 'B2', 'C1', 'C2']

LANG = {
    'en': {'name': 'English', 'flag': '🇬🇧', 'voice': 'en-US-AvaNeural', 'n': 'English words',
           'tags': ['#learnenglish', '#englishvocabulary', '#english', '#languagelearning', '#esl']},
    'de': {'name': 'German', 'flag': '🇩🇪', 'voice': 'de-DE-KatjaNeural', 'n': 'German words',
           'tags': ['#learngerman', '#germanvocabulary', '#deutschlernen', '#languagelearning', '#german']},
}
NUM = {6: 'Six'}
BG, BG2, INK, ORANGE, SOFT = (255, 244, 230), (255, 226, 196), (30, 27, 46), (255, 122, 26), (120, 108, 140)


# ── içerik ──────────────────────────────────────────────────────────────
def topics():
    c = json.loads((HERE / 'content' / 'course.json').read_text(encoding='utf-8'))
    allt = c['units'] + c['packs']
    return sorted(allt, key=lambda u: CEFR.index(u.get('cefr', 'A1')) if u.get('cefr') in CEFR else 9)


def pick(hist, topic_id=None, lang=None):
    ts = topics()
    if topic_id:
        t = next(u for u in ts if u['id'] == topic_id)
    else:
        used = set(hist['used'])
        t = next((u for u in ts if u['id'] not in used), None) or ts[hist['count'] % len(ts)]
    lang = lang or ('de' if hist['count'] % 4 == 3 else 'en')
    words = [w for w in t['words'] if w.get(lang) and w.get('emoji') and len(w[lang]) <= 22][:N_WORDS]
    return t, lang, words


# ── görsel ──────────────────────────────────────────────────────────────
NOTO = 'https://raw.githubusercontent.com/googlefonts/noto-emoji/v2.047'   # sabit sürüm (main'de png/ yok)


def _get(url, f):
    try:
        urllib.request.urlretrieve(url, f)
        return True
    except Exception:  # noqa: BLE001
        return False


def emoji_png(e, size):
    """Noto emoji 512px PNG (Apache/OFL) — CI ve Mac'te aynı görünüm. Bayraklar region-flags'tan."""
    CACHE.mkdir(parents=True, exist_ok=True)
    cps = [ord(ch) for ch in e if ord(ch) != 0xfe0f]
    if len(cps) == 2 and all(0x1f1e6 <= c <= 0x1f1ff for c in cps):          # 🇬🇧 → GB.png, kareye ortalanır
        cc = ''.join(chr(c - 0x1f1e6 + 65) for c in cps)
        f = CACHE / f'flag_{cc}.png'
        if f.exists() or _get(f'{NOTO}/third_party/region-flags/png/{cc}.png', f):
            fl = Image.open(f).convert('RGBA')
            fl.thumbnail((size, int(size * 0.7)), Image.LANCZOS)
            m = Image.new('L', fl.size, 0)
            ImageDraw.Draw(m).rounded_rectangle((0, 0, fl.width - 1, fl.height - 1), max(2, size // 12), fill=255)
            fl.putalpha(m)
            sq = Image.new('RGBA', (size, size), (0, 0, 0, 0))
            sq.paste(fl, ((size - fl.width) // 2, (size - fl.height) // 2), fl)
            return sq
    for cand in (cps, cps[:1]):
        f = CACHE / f"emoji_u{'_'.join(f'{c:04x}' for c in cand)}.png"
        if f.exists() or _get(f'{NOTO}/png/512/{f.name}', f):
            return Image.open(f).convert('RGBA').resize((size, size), Image.LANCZOS)
    return Image.new('RGBA', (size, size), (0, 0, 0, 0))


def font(path, size):
    return ImageFont.truetype(path, size)


def fit(text, path, maxw, start):
    s = start
    while s > 40:
        f = font(path, s)
        if f.getlength(text) <= maxw:
            return f
        s -= 6
    return font(path, s)


def background():
    y = np.linspace(0, 1, H)[:, None, None]
    g = (np.array(BG) * (1 - y) + np.array(BG2) * y).astype(np.uint8)
    img = Image.fromarray(np.repeat(g, W, axis=1))
    d = ImageDraw.Draw(img)
    for cx, cy, r in ((120, 260, 180), (980, 1700, 240), (960, 420, 90)):    # yumuşak daireler
        d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=(255, 236, 214))
    return img


def ease(x):
    x = min(max(x, 0), 1)
    return 1 + 2.70158 * (x - 1) ** 3 + 1.70158 * (x - 1) ** 2      # easeOutBack


def center_text(d, y, text, f, fill):
    d.text(((W - f.getlength(text)) / 2, y), text, font=f, fill=fill)


def logo():
    p = HERE / 'channel' / 'profil_fenek_1080.png'
    im = Image.open(p).convert('RGBA').resize((300, 300), Image.LANCZOS)
    m = Image.new('L', im.size, 0)
    ImageDraw.Draw(m).ellipse((0, 0, 299, 299), fill=255)
    im.putalpha(m)
    return im


# ── ses ─────────────────────────────────────────────────────────────────
def tts(text, voice, rate, path):
    import edge_tts
    mp3 = path.with_suffix('.mp3')

    async def go():
        await asyncio.wait_for(edge_tts.Communicate(text, voice, rate=rate).save(str(mp3)), timeout=40)
    for _ in range(3):
        try:
            asyncio.run(go())
            break
        except Exception as e:  # noqa: BLE001
            err = e
    else:
        raise RuntimeError(f'edge-tts: {err}')
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', str(mp3), '-af',
                    'silenceremove=start_periods=1:start_threshold=-50dB,areverse,'
                    'silenceremove=start_periods=1:start_threshold=-50dB,areverse',
                    '-ac', '1', '-ar', str(SR), '-f', 'f32le', str(path)], check=True)
    return np.fromfile(path, np.float32)


# ── üretim ──────────────────────────────────────────────────────────────
def make(t, lang, words, out):
    out.mkdir(parents=True, exist_ok=True)
    L = LANG[lang]
    title = t['title']['en']                     # izleyici global: konu başlığı hep İngilizce
    n = len(words)
    voices, effects, mask = [], [], [(0.0, 0.0)]

    def say(start, text, rate, key):
        x = tts(text, L['voice'], rate, out / f'{key}.raw')
        voices.append((start, x, 1.0))
        mask.extend([(start - 0.05, 1.0), (start + len(x) / SR + 0.05, 1.0), (start + len(x) / SR + 0.25, 0.0)])
        return len(x) / SR

    # zaman çizelgesi
    INTRO = 2.2
    intro_text = f"{NUM.get(n, n)} {L['n']}: {title}" if lang == 'en' else f"{t['title'].get('de') or title}!"
    d0 = say(0.35, intro_text, '+0%', 'intro')
    INTRO = max(INTRO, 0.35 + d0 + 0.35)
    segs, cur = [], INTRO
    for i, w in enumerate(words):
        a = say(cur + 0.35, w[lang], '-5%', f'w{i}a')
        b = say(cur + 0.35 + a + 0.55, w[lang], '-30%', f'w{i}b')
        dur = max(2.6, 0.35 + a + 0.55 + b + 0.55)
        effects.append((cur + 0.02, audio.sfx('pop', i), 0.5))
        segs.append((cur, dur, w))
        cur += dur
    OUTRO_T = cur
    q = 'Which one was new to you? 👇'
    o = say(cur + 0.4, 'Learn more for free with Fenek!' if lang == 'en' else 'Learn German for free with Fenek!', '+0%', 'outro')
    total = cur + max(3.2, 0.4 + o + 1.0)
    effects.append((cur + 0.05, audio.sfx('ding', 7), 0.4))

    mt, mv = zip(*sorted(mask))
    mix = audio.mix(total, voices, effects, audio.music(total + 1, seed=hash(t['id']) % 1000),
                    (np.array(mt), np.array(mv)))
    (out / 'track.f32').write_bytes(mix.astype(np.float32).tobytes())

    # görsel katmanlar
    bg = background()
    fb_word = lambda s: fit(s, FONT_B, W - 140, 150)  # noqa: E731
    f_head, f_small, f_mid, f_say = font(FONT_S, 46), font(FONT_S, 40), font(FONT_B, 82), font(FONT_B, 54)
    flag_small = emoji_png(L['flag'], 70)
    topic_em = emoji_png(t.get('emoji') or words[0]['emoji'], 380)
    em_cache = {i: emoji_png(w['emoji'], 560) for i, (_, _, w) in enumerate(segs)}
    lg = logo()
    n_all = sum(len(u['words']) for u in topics()) // 100 * 100

    def header(img, i):
        d = ImageDraw.Draw(img)
        img.paste(flag_small, (70, 120), flag_small)
        d.text((160, 128), f"{L['name']} · {t.get('cefr', 'A1')}", font=f_head, fill=INK)
        if i is not None:                                   # ilerleme noktaları
            x0 = W - 70 - n * 40
            for k in range(n):
                c = ORANGE if k <= i else (230, 210, 190)
                d.ellipse((x0 + k * 40, 145, x0 + k * 40 + 24, 169), fill=c)

    def frame(tm):
        img = bg.copy()
        d = ImageDraw.Draw(img)
        if tm < INTRO:
            header(img, None)
            s = ease(tm / 0.45)
            sz = max(2, int(380 * s))
            e = topic_em.resize((sz, sz), Image.LANCZOS)
            img.paste(e, ((W - sz) // 2, 560 - (sz - 380) // 2), e)
            center_text(d, 1010, f"{n} {L['n']}", f_mid, ORANGE)
            ft = fit(title, FONT_B, W - 140, 110)
            center_text(d, 1120, title, ft, INK)
            center_text(d, 1330, 'Watch · Listen · Repeat', f_small, SOFT)
        elif tm < OUTRO_T:
            i = next(k for k, (s0, du, _) in enumerate(segs) if tm < s0 + du)
            s0, du, w = segs[i]
            lt = tm - s0
            header(img, i)
            s = ease(lt / 0.4)
            sz = max(2, int(560 * s))
            bob = int(10 * np.sin(lt * 3.2))
            e = em_cache[i].resize((sz, sz), Image.LANCZOS) if sz != 560 else em_cache[i]
            img.paste(e, ((W - sz) // 2, 430 - (sz - 560) // 2 + bob), e)
            word = w[lang]
            fw = fb_word(word)
            a = min(max((lt - 0.25) / 0.25, 0), 1)
            col = tuple(int(BG[k] + (INK[k] - BG[k]) * a) for k in range(3))
            center_text(d, 1100 + int(30 * (1 - a)), word, fw, col)
            if lt > 1.2:                                    # 2. (yavaş) okunuşta "tekrar et" ipucu
                d.rounded_rectangle((W / 2 - 210, 1360, W / 2 + 210, 1450), 45, fill=ORANGE)
                center_text(d, 1372, 'Say it!', f_say, (255, 255, 255))
        else:
            lt = tm - OUTRO_T
            header(img, n - 1)
            s = ease(lt / 0.45)
            sz = max(2, int(300 * s))
            e = lg.resize((sz, sz), Image.LANCZOS)
            img.paste(e, ((W - sz) // 2, 470 - (sz - 300) // 2), e)
            center_text(d, 830, q.replace(' 👇', ''), fit(q.replace(' 👇', ''), FONT_B, W - 120, 72), INK)
            center_text(d, 960, f'{n_all}+ words · free', f_small, SOFT)
            d.rounded_rectangle((140, 1100, W - 140, 1240), 70, fill=ORANGE)
            center_text(d, 1128, 'Fenek app · link in bio', fit('Fenek app · link in bio', FONT_B, W - 360, 64), (255, 255, 255))
        return img

    mp4 = out / 'video.mp4'
    nf = int(total * FPS)
    p = subprocess.Popen(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}',
                          '-r', str(FPS), '-i', '-', '-f', 'f32le', '-ar', str(SR), '-ac', '2', '-i', str(out / 'track.f32'),
                          '-c:v', 'libx264', '-preset', 'medium', '-crf', '20', '-pix_fmt', 'yuv420p',
                          '-c:a', 'aac', '-b:a', '160k', '-shortest', '-movflags', '+faststart', str(mp4)],
                         stdin=subprocess.PIPE)
    for k in range(nf):
        p.stdin.write(frame(k / FPS).tobytes())
    p.stdin.close()
    if p.wait():
        raise RuntimeError('ffmpeg başarısız')
    frame(segs[0][0] + 2.0).save(out / 'thumb.png')
    return mp4, total


def captions(t, lang, words):
    L = LANG[lang]
    title = t['title']['en']
    lines = '\n'.join(f"{w['emoji']} {w[lang]}" for w in words)
    ig = (f"{len(words)} {L['n']}: {title} {L['flag']}\n\n{lines}\n\n"
          f"Listen, then say each word out loud 🗣️ Save it for later 📌\n"
          f"Learn {L['name']} for free with Fenek 🦊 link in bio\n\n" + ' '.join(L['tags']))
    tiktok = f"{len(words)} {L['n']}: {title} {L['flag']}\nSay them out loud 🗣️\n\n" + ' '.join(L['tags'][:4] + ['#fyp'])
    return ig, tiktok


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--lang', choices=list(LANG))
    ap.add_argument('--topic')
    ap.add_argument('--out', default=str(HERE / 'social'))
    ap.add_argument('--no-history', action='store_true')
    a = ap.parse_args()
    hist = json.loads(HIST.read_text(encoding='utf-8')) if HIST.exists() else {'used': [], 'count': 0}
    t, lang, words = pick(hist, a.topic, a.lang)
    out = Path(a.out)
    work = HERE / 'output' / f"ig-{t['id']}-{lang}"
    mp4, total = make(t, lang, words, work)
    out.mkdir(parents=True, exist_ok=True)
    (out / 'video.mp4').write_bytes(mp4.read_bytes())
    ig, tiktok = captions(t, lang, words)
    title = f"{len(words)} {LANG[lang]['n']}: {t['title']['en']}"
    (out / 'post.json').write_text(json.dumps({
        'channel': 'Fenek Global', 'title': title, 'instagram': ig, 'tiktok': tiktok,
        'tags': LANG[lang]['tags'], 'comment': 'Which word was new for you? Write it below 👇 Follow for a new word list every day 🦊',
        'lang': lang, 'topic': t['id']}, ensure_ascii=False, indent=1), encoding='utf-8')
    if not a.no_history:
        hist['used'].append(t['id'])
        hist['count'] += 1
        hist['last'] = datetime.now(timezone.utc).isoformat()
        HIST.write_text(json.dumps(hist, ensure_ascii=False, indent=1), encoding='utf-8')
    print(f'[ig_en] {title} ({lang}, {total:.1f} sn) → {out / "video.mp4"}')


if __name__ == '__main__':
    main()
