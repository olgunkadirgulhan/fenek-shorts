"""Instagram (global 'Fenek • Learn Languages') için ÇEVİRİSİZ Reel'ler — 3 format sırayla:
  kelime: emoji + kelime + okunuş (yarısı Almanca) · oyun: "I say / You say" konuşma oyunu · cumle: 6 günlük cümle
  (oyun/cumle içeriği Gemini ücretsiz kota; hata olursa kelime formatına düşer)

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
import os
import re
import subprocess
import sys
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from fenek import audio, brand  # noqa: E402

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


FONT_AR = str(HERE / 'fonts' / 'NotoSansArabic-Bold.ttf')   # 12-10: Arapça arayüz (Noto, OFL; sunum biçimleri tam — Pillow'da raqm yok)
_AR = re.compile(r'[\u0600-\u06FF]')


def font(path, size):
    if path == FONT_AR:
        f = ImageFont.truetype(path, size)
        try:
            f.set_variation_by_name('Bold')
        except Exception:  # noqa: BLE001
            pass
        return f
    return ImageFont.truetype(path, size)


def ar_shape(text):
    """Arapça harfleri birleştirip sağdan sola sıraya koyar (Pillow'da raqm yok)."""
    if not _AR.search(text or ''):
        return text
    import arabic_reshaper
    from bidi.algorithm import get_display
    return get_display(arabic_reshaper.reshape(text))


def fit(text, path, maxw, start):
    if _AR.search(text or ''):
        path, text = FONT_AR, ar_shape(text)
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
    if _AR.search(text or ''):
        text = ar_shape(text)
        if getattr(f, 'path', '') != FONT_AR:
            f = font(FONT_AR, int(f.size))
        y -= int(f.size * 0.22)   # Noto Arabic'in üst boşluğu Poppins'ten büyük: hapın içinde ortalansın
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
    # 12-05 HATA: Multilingual sesler edge-tts'de dili kendisi tahmin ediyor → Almanca yerine başka dil konuştu. YASAK.
    assert 'Multilingual' not in voice, f'çok dilli ses yasak: {voice}'
    # 12-05 kullanıcı: sadece bildiğimiz (Emre/Lena videolarında denenmiş) Almanca sesler
    assert not voice.startswith('de-') or voice in ('de-DE-KatjaNeural', 'de-DE-ConradNeural'), f'denenmemiş Almanca ses: {voice}'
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


# ── içerik üretimi (Gemini, ücretsiz kota) ──────────────────────────────
FORMATS = ['kelime', 'oyun', 'cumle', 'skit']   # sırayla döner (12-02: üçü de; 12-04: + Almanca mini skeç, skit.py)
CHARS = {   # 12-02: 12 yeni animasyon karakteri (chars/<ad>.jpg) → (İngilizce ses, Almanca ses, cinsiyet)
    'zeynep': ('en-US-AvaNeural', 'de-DE-KatjaNeural', 'f'), 'kofi': ('en-US-GuyNeural', 'de-DE-ConradNeural', 'm'),
    'sofia': ('en-US-EmmaNeural', 'de-DE-KatjaNeural', 'f'), 'hiro': ('en-US-BrianNeural', 'de-DE-ConradNeural', 'm'),
    'amira': ('en-US-JennyNeural', 'de-DE-KatjaNeural', 'f'), 'ben': ('en-US-ChristopherNeural', 'de-DE-ConradNeural', 'm'),
    'lea': ('en-US-AriaNeural', 'de-DE-KatjaNeural', 'f'), 'raj': ('en-GB-RyanNeural', 'de-DE-ConradNeural', 'm'),
    'nina': ('en-GB-SoniaNeural', 'de-DE-KatjaNeural', 'f'), 'omar': ('en-US-AndrewNeural', 'de-DE-ConradNeural', 'm'),
    'grace': ('en-AU-NatashaNeural', 'de-DE-KatjaNeural', 'f'), 'tom': ('en-US-EricNeural', 'de-DE-ConradNeural', 'm')}
UI = 'en'   # --ui tr: akşam yuvası, Türkçe arayüz + Almanca içerik (content/ig_bank_de.json)
U = {'en': dict(practice='Practice your English', i='I say', you='You say', q4='Can you answer all 4?', turn='Your turn!',
                YOU='YOU', send='Send this to your study buddy!', words='{n}+ words · free', app='Fenek app · link in bio',
                wlr='Watch · Listen · Repeat', say='Say it!', got='Did you get them all?', new='Which one was new to you?'),
     'tr': dict(practice='Almanca pratik', i='Ben söylerim', you='Sen söyle', q4='4’ünü de bilebilir misin?', turn='Sıra sende!',
                YOU='SEN', send='Almanca öğrenen arkadaşına gönder!', words='{n}+ kelime · ücretsiz', app='Fenek · link profilde',
                wlr='İzle · Dinle · Tekrarla', say='Sen söyle!', got='Hepsini bildin mi?', new='Hangisi yeniydi?')}
U['ar'] = dict(practice='تدرّب على الإنجليزية', i='أنا أقول', you='أنت تقول', q4='هل تعرف الإجابات الأربع؟', turn='دورك!',
               YOU='أنت', send='أرسلها لصديق يتعلم الإنجليزية!', words='أكثر من {n} كلمة مجانًا', app='تطبيق فينك - الرابط في البايو',
               wlr='شاهد، استمع، كرّر', say='قلها!', got='هل عرفتها كلها؟', new='أي جملة كانت جديدة عليك؟')
# 12-16: kapanış = takip et + uygulamayı indir (hesap adı, düğme, indir satırı, alt satır)
FOLLOW = {'tr': ('@getfenek', 'Takip et', 'Uygulamayı ücretsiz indir', 'Link profilde'),
          'en': ('@fenek.english', 'Follow', 'Get the free app', 'Link in bio'),
          'ar': ('@fenek.arabic', 'تابعنا', 'حمّل التطبيق مجانًا', 'الرابط في البايو'),
          'pt': ('@fenek.ingles', 'Siga', 'Baixe o app grátis', 'Link na bio')}
AR_VOICE = 'ar-EG-SalmaNeural'
AR_TAGS = ['#تعلم_الانجليزية', '#انجليزي', '#اللغة_الانجليزية', '#تعلم_اللغات', '#كلمات_انجليزية']
HIST_AR = HERE / 'ig_history_ar.json'
U['pt'] = dict(practice='Pratique seu inglês', i='Eu digo', you='Você diz', q4='Você acerta as 4?', turn='Sua vez!',
               YOU='VOCÊ', send='Mande para um amigo que estuda inglês!', words='{n}+ palavras · grátis', app='App Fenek · link na bio',
               wlr='Assista · Ouça · Repita', say='Fale!', got='Acertou todas?', new='Qual frase era nova pra você?')
# 12-10: yerel hesaplar (İngilizce kelime + yerel anlam, yerel ses/arayüz/açıklama). Yeni dil = buraya bir satır + U[...]
LOC = {
    'ar': dict(unit='جمل إنجليزية', voice=AR_VOICE, outro='تابعنا لجمل جديدة كل يوم، وحمّل تطبيق فينك مجانًا!', tags=AR_TAGS,
               hist=HIST_AR, channel='Fenek Arabic',
               body='استمع وكرّر كل جملة بصوت عالٍ 🗣️ احفظ المنشور 📌\n📩 أرسله لصديق يتعلم الإنجليزية!\nتعلّم الإنجليزية مجانًا مع Fenek 🦊 الرابط في البايو\n💬 اكتب «ابدأ» في التعليقات وسأرسل لك الرابط',
               comment='أي جملة كانت جديدة عليك؟ اكتبها في التعليقات 👇 تابعنا لجمل جديدة كل يوم 🦊'),
    'pt': dict(unit='frases em inglês', voice='pt-BR-FranciscaNeural', outro='Siga para aprender inglês todo dia, e baixe grátis o app Fenek!',
               tags=['#aprenderingles', '#ingles', '#inglesonline', '#dicasdeingles', '#vocabularioingles'],
               hist=HERE / 'ig_history_pt.json', channel='Fenek Brasil',
               body='Ouça e repita cada frase em voz alta 🗣️ Salve o post 📌\n📩 Mande para um amigo que estuda inglês!\nAprenda inglês grátis com o Fenek 🦊 link na bio\n💬 Comente COMEÇAR e eu te mando o link por DM',
               comment='Qual frase era nova pra você? Escreva aqui 👇 Siga para novas frases todo dia 🦊'),
}
TR_VOICE = 'tr-TR-EmelNeural'
TR_TAGS = ['#almanca', '#almancaöğreniyorum', '#almanya', '#deutschlernen', '#dilöğren']
HIST_TR = HERE / 'ig_history_tr.json'


def gemini(prompt):
    import requests
    key = os.environ.get('GEMINI_API_KEY', '')
    if not key:
        return None
    for model in ('gemini-flash-latest', 'gemini-flash-lite-latest'):
        try:
            r = requests.post(f'https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent',
                              json={'contents': [{'parts': [{'text': prompt}]}],
                                    'generationConfig': {'temperature': 0.9, 'responseMimeType': 'application/json'}},
                              headers={'x-goog-api-key': key}, timeout=90)
            if r.status_code != 200:
                print(f'{model}: {r.status_code}', flush=True); continue
            txt = ''.join(p.get('text', '') for p in r.json()['candidates'][0]['content']['parts'] if not p.get('thought'))
            return json.loads(txt[txt.index('{'):txt.rindex('}') + 1])
        except Exception as e:  # noqa: BLE001
            print(f'{model}: {str(e)[:120]}', flush=True)
    return None


def short(s, n):
    return isinstance(s, str) and 0 < len(s.split()) <= n and len(s) <= 60


def gen_game(t):
    d = gemini(f"Write a short spoken English role-play for language learners, CEFR {t.get('cefr', 'A1')}, topic "
               f"'{t['title']['en']}'. A character in a fitting role (waiter, friend, doctor…) talks to the viewer and the "
               f"viewer answers. Return JSON {{\"pairs\":[{{\"a\":\"character line\",\"b\":\"viewer's natural reply\"}}]}} "
               f"with exactly 5 pairs that form one small conversation. Each line max 9 words, everyday natural English, "
               f"no names, no brands, family friendly.")
    try:
        pairs = [{'a': p['a'].strip(), 'b': p['b'].strip()} for p in d['pairs']]
        pairs = [p for p in pairs if short(p['a'], 10) and short(p['b'], 10)][:5]
        return pairs if len(pairs) >= 4 else None
    except Exception:  # noqa: BLE001
        return None


def gen_sentences(t):
    d = gemini(f"Give 6 useful everyday English sentences for CEFR {t.get('cefr', 'A1')} learners about "
               f"'{t['title']['en']}'. Each max 8 words, each with ONE fitting common emoji (single code point preferred). "
               f"Return JSON {{\"items\":[{{\"emoji\":\"☕\",\"text\":\"Can I have a coffee, please?\"}}]}}. Family friendly.")
    try:
        items = [{'emoji': i['emoji'].strip(), 'text': i['text'].strip()} for i in d['items']]
        items = [i for i in items if short(i['text'], 9)][:6]
        return items if len(items) >= 5 else None
    except Exception:  # noqa: BLE001
        return None


def pick(hist, topic_id=None, lang=None, fmt=None):
    ts = topics()
    fmt = fmt or FORMATS[hist['count'] % len(FORMATS)]
    used = set(hist['used'] if fmt == 'kelime' else hist.get(f'used_{fmt}', []))
    if fmt in ('oyun', 'cumle'):                 # önce sabit banka (content/ig_bank.json), bitince Gemini, o da yoksa kelime
        bank = json.loads((HERE / 'content' / 'ig_bank.json').read_text(encoding='utf-8'))[fmt]
        e = next((b for b in bank if b['topic'] == topic_id), None) if topic_id else \
            next((b for b in bank if b['topic'] not in used), None)
        if e:
            t = next(u for u in ts if u['id'] == e['topic'])
            t = dict(t, title={**t['title'], 'en': e.get('title', t['title']['en'])}, cefr=e.get('cefr', t.get('cefr')),
                     who=e.get('who'))
            return t, 'en', fmt, e['pairs' if fmt == 'oyun' else 'items']
    t = next(u for u in ts if u['id'] == topic_id) if topic_id else \
        (next((u for u in ts if u['id'] not in used), None) or ts[hist['count'] % len(ts)])
    if fmt == 'oyun' and (pairs := gen_game(t)):
        return t, 'en', fmt, pairs
    if fmt == 'cumle' and (items := gen_sentences(t)):
        return t, 'en', fmt, items
    if fmt != 'kelime':
        print(f'[ig_en] {fmt}: içerik üretilemedi (Gemini yok/hata) → kelime formatı', flush=True)
        fmt = 'kelime'
    k = hist.get('kelime_n', 0)
    lang = lang or ('de' if k % 2 == 1 else 'en')               # kelime videolarının yarısı Almanca
    words = [{'emoji': w['emoji'], 'text': w[lang]} for w in t['words']
             if w.get(lang) and w.get('emoji') and len(w[lang]) <= 22][:N_WORDS]
    return t, lang, 'kelime', words


# ── yardımcılar ─────────────────────────────────────────────────────────
def wrap(text, path, maxw, start, max_lines=3, minsize=44):
    s = start
    while True:
        f = font(path, s)
        lines, cur = [], ''
        for w in text.split():
            nxt = f'{cur} {w}'.strip()
            if f.getlength(nxt) <= maxw or not cur:
                cur = nxt
            else:
                lines.append(cur); cur = w
        lines.append(cur)
        if (len(lines) <= max_lines and all(f.getlength(l) <= maxw for l in lines)) or s <= minsize:
            return f, lines
        s -= 4


def draw_lines(d, x0, x1, y, lines, f, fill, gap=1.18):
    lh = int(f.size * gap)
    for i, l in enumerate(lines):
        d.text((x0 + (x1 - x0 - f.getlength(l)) / 2, y + i * lh), l, font=f, fill=fill)
    return lh * len(lines)


def circle(path, size):
    im = Image.open(path).convert('RGBA').resize((size, size), Image.LANCZOS)
    m = Image.new('L', im.size, 0)
    ImageDraw.Draw(m).ellipse((0, 0, size - 1, size - 1), fill=255)
    im.putalpha(m)
    ring = Image.new('RGBA', (size + 24, size + 24), (0, 0, 0, 0))
    ImageDraw.Draw(ring).ellipse((0, 0, size + 23, size + 23), fill=ORANGE)
    ring.paste(im, (12, 12), im)
    return ring


def encode(frame, total, out, outro=None):
    """outro: kapanışın başladığı saniye; ondan önceki her kareye marka şeridi basılır (kapanışta büyük rozetler var)."""
    mp4 = out / 'video.mp4'
    st = brand.strip()
    p = subprocess.Popen(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}',
                          '-r', str(FPS), '-i', '-', '-f', 'f32le', '-ar', str(SR), '-ac', '2', '-i', str(out / 'track.f32'),
                          '-c:v', 'libx264', '-preset', 'medium', '-crf', '20', '-pix_fmt', 'yuv420p',
                          '-c:a', 'aac', '-b:a', '160k', '-shortest', '-movflags', '+faststart', str(mp4)],
                         stdin=subprocess.PIPE)
    for k in range(int(total * FPS)):
        img = frame(k / FPS)
        if outro is None or k / FPS < outro:
            img.paste(st, ((W - st.width) // 2, brand.STRIP_Y), st)
        p.stdin.write(img.tobytes())
    p.stdin.close()
    if p.wait():
        raise RuntimeError('ffmpeg başarısız')
    return mp4


class Track:
    def __init__(self, out):
        self.out, self.voices, self.effects, self.mask, self.k = out, [], [], [(0.0, 0.0)], 0

    def say(self, start, text, voice, rate='+0%'):
        self.k += 1
        x = tts(text, voice, rate, self.out / f'v{self.k}.raw')
        self.voices.append((start, x, 1.0))
        e = start + len(x) / SR
        self.mask.extend([(start - 0.05, 1.0), (e + 0.05, 1.0), (e + 0.25, 0.0)])
        return len(x) / SR

    def sfx(self, start, name, g=0.45):
        self.effects.append((start, audio.sfx(name, self.k), g))

    def write(self, total, seed):
        mt, mv = zip(*sorted(self.mask))
        mix = audio.mix(total, self.voices, self.effects, audio.music(total + 1, seed=seed),
                        (np.array(mt), np.array(mv)))
        (self.out / 'track.f32').write_bytes(mix.astype(np.float32).tobytes())


def outro_frame(img, lt, lg, n_all, q):
    d = ImageDraw.Draw(img)
    user, follow, get, bio = FOLLOW[UI]
    sz = max(2, int(260 * ease(lt / 0.45)))
    e = lg.resize((sz, sz), Image.LANCZOS)
    img.paste(e, ((W - sz) // 2, 330 - (sz - 260) // 2), e)
    center_text(d, 625, q, fit(q, FONT_B, W - 200, 60), INK)
    # takip düğmesi: hafif nabız
    k = 1 + 0.03 * np.sin(lt * 6)
    bw, bh = 340 * k, 66 * k
    d.rounded_rectangle((W / 2 - bw, 810 - bh, W / 2 + bw, 810 + bh), bh, fill=ORANGE)
    ff = fit(follow, FONT_B, 560, 72)
    center_text(d, 810 - ff.size * 0.75, follow, ff, (255, 255, 255))
    center_text(d, 890, user, font(FONT_B, 48), INK)
    center_text(d, 1045, get, fit(get, FONT_B, W - 200, 58), INK)
    if lt > 0.3:
        dy = int((1 - ease((lt - 0.3) / 0.4)) * 60)
        for st, x in (('apple', W // 2 - 415), ('play', W // 2 + 15)):
            b = brand.badge(st)
            img.paste(b, (x, 1150 + dy), b)
    center_text(d, 1310, brand.SITE, font(FONT_B, 66), ORANGE)
    center_text(d, 1405, bio, font(FONT_S, 42), SOFT)


def brand_clip(src, dst, cut, q, say, pos, scale=1.0):
    """Hazır videoya (bot oyunu, Emre-Lena sahnesi) marka şeridi + yeni kapanış: 0–cut arası + 'takip et, indir' kartı (Türkçe).
    pos: şeridin sol üst köşesi. Hata olursa video olduğu gibi kullanılır (paylaşım asla durmaz)."""
    import shutil
    import tempfile
    global UI
    old, UI = UI, 'tr'
    try:
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            st = brand.strip()
            if scale != 1:
                st = st.resize((int(st.width * scale), int(st.height * scale)), Image.LANCZOS)
            st.save(td / 'strip.png')
            tr = Track(td)
            total = max(3.6, 0.35 + tr.say(0.35, say, TR_VOICE) + 0.8)
            tr.sfx(0.05, 'ding', 0.4)
            tr.write(total, 7)
            bg, lg = background(), logo()

            def frame(tm):
                img = bg.copy()
                outro_frame(img, tm, lg, 0, q)
                return img
            card = encode(frame, total, td, 0)
            af = f'aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo'
            subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', str(src), '-i', str(td / 'strip.png'), '-i', str(card),
                            '-filter_complex',
                            f'[0:v]trim=0:{cut:.3f},setpts=PTS-STARTPTS,fps={FPS},scale={W}:{H}[v0];'
                            f'[v0][1:v]overlay={pos[0]}:{pos[1]},setsar=1,format=yuv420p[v];'
                            f'[0:a]atrim=0:{cut:.3f},asetpts=PTS-STARTPTS,afade=t=out:st={max(0, cut - 0.2):.3f}:d=0.2,{af}[a];'
                            f'[2:v]setsar=1,format=yuv420p[cv];[2:a]loudnorm=I=-14:TP=-1.5:LRA=9,{af}[ca];'
                            '[v][a][cv][ca]concat=n=2:v=1:a=1[ov][oa]',
                            '-map', '[ov]', '-map', '[oa]', '-c:v', 'libx264', '-preset', 'medium', '-crf', '20',
                            '-c:a', 'aac', '-b:a', '160k', '-movflags', '+faststart', str(td / 'son.mp4')], check=True)
            shutil.copy(td / 'son.mp4', dst)
        return True
    except Exception as e:  # noqa: BLE001
        print(f'::warning::marka şeridi eklenemedi, video olduğu gibi: {e}')
        shutil.copy(src, dst)
        return False
    finally:
        UI = old


# her setin en merak ettiren / en işe yarar cümlesi (açılış)
HOOK_DE = dict(greet=3, cafe=4, city=5, doctor=2, shopping=5, restaurant=5, travel=1, work=4, routine=0, family=5, weather=3, hobby=5,
               a1time=5, a1food=4, a1home=1, a1transport=3, a1school=2, a1jobs=2, a2money=2, a2health=3, a2sport=5, a2feel=5, a2dir=5, a2office=3)


# ── format 1+3: kelime / cümle kartları ─────────────────────────────────
def make_cards(t, lang, fmt, items, out):
    out.mkdir(parents=True, exist_ok=True)
    L = LANG[lang]
    title = t['title']['en']                     # izleyici global: konu başlığı hep İngilizce
    n = len(items)
    u, trui = U[UI], UI == 'tr'
    unit = (('Almanca kelime' if fmt == 'kelime' else 'Almanca cümle') if trui else
            L['n'] if fmt == 'kelime' else f"{L['name']} sentences")
    tr = Track(out)
    arui = UI in LOC    # yerel hesap (ar, pt, ...)
    if arui:
        unit = LOC[UI]['unit']
        title = t['title'].get(UI) or title
    intro_text = (f"{n} {unit}: {title}" if trui or arui else
                  f"{NUM.get(n, n)} {unit}: {title}" if lang == 'en' else f"{t['title'].get('de') or title}!")
    ask = None
    if trui and fmt == 'cumle' and items[0].get('tr'):   # 2027-01-01: ilk saniyede en güçlü cümle + soru (boş başlık kartı yerine)
        k = HOOK_DE.get(t['id'], 0); k = k if k < n else 0
        items = [items[k]] + items[:k] + items[k + 1:]; ask = items[0]['tr']
        intro_text = ask   # soru ekranda yazıyor; seslendirmek açılışı 4 sn yapıyordu
    INTRO = max(2.2, (0.1 if ask else 0.35) + tr.say(0.1 if ask else 0.35, intro_text, LOC[UI]['voice'] if arui else TR_VOICE if trui else L['voice']) + 0.35)
    segs, cur = [], INTRO
    for i, it in enumerate(items):
        a = tr.say(cur + 0.35, it['text'], L['voice'], '-5%')
        b = tr.say(cur + 0.35 + a + 0.6, it['text'], L['voice'], '-30%')
        dur = max(2.6, 0.35 + a + 0.6 + b + 0.6)
        tr.sfx(cur + 0.02, 'pop', 0.5)
        segs.append((cur, dur, it))
        cur += dur
    OUTRO_T = cur
    o = (tr.say(cur + 0.4, LOC[UI]['outro'], LOC[UI]['voice']) if arui else
         tr.say(cur + 0.4, 'Her gün yeni Almanca için takip et! Fenek uygulamasını da ücretsiz indir.', TR_VOICE) if trui else
         tr.say(cur + 0.4, f"Follow for new {L['name']} every day, and download the free Fenek app!", LANG['en']['voice']))
    total = cur + max(3.2, 0.4 + o + 1.0)
    tr.sfx(cur + 0.05, 'ding', 0.4)
    tr.write(total, hash(t['id'] + fmt) % 1000)

    bg = background()
    f_head, f_small, f_mid, f_say = font(FONT_S, 46), font(FONT_S, 40), font(FONT_B, 82), font(FONT_B, 54)
    flag_small = emoji_png(L['flag'], 70)
    topic_em = emoji_png(t.get('emoji') or items[0]['emoji'], 380)
    esz = 560 if fmt == 'kelime' else 400
    em = {}
    for i, it in enumerate(items):
        e = emoji_png(it['emoji'], esz)
        em[i] = e if e.getbbox() else emoji_png(t.get('emoji') or '💬', esz)
    txt = {i: (fit(it['text'], FONT_B, W - 140, 150), [it['text']]) if fmt == 'kelime'
           else wrap(it['text'], FONT_B, W - 160, 96) for i, it in enumerate(items)}
    lg = logo()
    n_all = sum(len(u['words']) for u in topics()) // 100 * 100
    ey, ty = (380, 1030) if fmt == 'kelime' else (350, 850)   # altı marka şeridine (1520) kalır

    f_ask = font(FONT_B, 72)
    if ask:
        ask_f, ask_l = wrap(ask, FONT_B, W - 140, 112)

    def header(img, i):
        d = ImageDraw.Draw(img)
        img.paste(flag_small, (70, 120), flag_small)
        d.text((160, 128), f"{'Almanca' if trui else L['name']} · {t.get('cefr', 'A1')}", font=f_head, fill=INK)
        if i is not None:
            x0 = W - 70 - n * 40
            for k in range(n):
                d.ellipse((x0 + k * 40, 145, x0 + k * 40 + 24, 169), fill=ORANGE if k <= i else (230, 210, 190))

    def frame(tm):
        img = bg.copy()
        d = ImageDraw.Draw(img)
        if tm < INTRO and ask:
            header(img, None)
            e = em[0]; img.paste(e, ((W - e.width) // 2, ey + int(10 * np.sin(tm * 3.2))), e)
            h = draw_lines(d, 70, W - 70, ty - 20, ask_l, ask_f, INK)
            y = ty + h + 40; w2 = f_ask.getlength('Almancası ne?') / 2 + 60
            d.rounded_rectangle((W / 2 - w2, y, W / 2 + w2, y + 120), 60, fill=ORANGE)
            center_text(d, y + 16, 'Almancası ne?', f_ask, (255, 255, 255))
            center_text(d, 240, f"{n} {unit}: {title}", fit(f"{n} {unit}: {title}", FONT_B, W - 140, 56), ORANGE)
        elif tm < INTRO:
            header(img, None)
            sz = max(2, int(380 * ease(tm / 0.45)))
            e = topic_em.resize((sz, sz), Image.LANCZOS)
            img.paste(e, ((W - sz) // 2, 560 - (sz - 380) // 2), e)
            center_text(d, 1010, f"{n} {unit}", fit(f"{n} {unit}", FONT_B, W - 140, 82), ORANGE)
            center_text(d, 1120, title, fit(title, FONT_B, W - 140, 110), INK)
            center_text(d, 1330, u['wlr'], f_small, SOFT)
        elif tm < OUTRO_T:
            i = next(k for k, (s0, du, _) in enumerate(segs) if tm < s0 + du)
            s0, du, it = segs[i]
            lt = tm - s0
            header(img, i)
            sz = max(2, int(esz * ease(lt / 0.4)))
            e = em[i].resize((sz, sz), Image.LANCZOS) if sz != esz else em[i]
            img.paste(e, ((W - sz) // 2, ey - (sz - esz) // 2 + int(10 * np.sin(lt * 3.2))), e)
            a = min(max((lt - 0.25) / 0.25, 0), 1)
            col = tuple(int(BG[k] + (INK[k] - BG[k]) * a) for k in range(3))
            f, lines = txt[i]
            h = draw_lines(d, 70, W - 70, ty + int(30 * (1 - a)), lines, f, col)
            if it.get('tr') and a > 0:                       # Türkçe anlamı (akşam Almanca modu)
                center_text(d, ty + h + 25, it['tr'], fit(it['tr'], FONT_S, W - 160, 50), SOFT)
                h += 80
            if lt > 1.2:
                y = ty + h + 70
                w2 = max(210, f_say.getlength(u['say']) / 2 + 50)
                d.rounded_rectangle((W / 2 - w2, y, W / 2 + w2, y + 90), 45, fill=ORANGE)
                center_text(d, y + 12, u['say'], f_say, (255, 255, 255))
        else:
            header(img, n - 1)
            outro_frame(img, tm - OUTRO_T, lg, n_all, u['new'])
        return img

    mp4 = encode(frame, total, out, OUTRO_T)
    frame(segs[0][0] + 2.0).save(out / 'thumb.png')
    return mp4, total


# ── format 2: konuşma oyunu (I say / You say) ───────────────────────────
def make_game(t, pairs, out):
    out.mkdir(parents=True, exist_ok=True)
    title = t['title']['en']
    who = t.get('who') if t.get('who') in CHARS else list(CHARS)[sum(map(ord, t['id'])) % len(CHARS)]
    ve, vd, g = CHARS[who]
    u, trui = U[UI], UI == 'tr'
    v_char = vd if trui else ve
    v_you = (('de-DE-ConradNeural' if g == 'f' else 'de-DE-KatjaNeural') if trui else
             ('en-US-AndrewNeural' if g == 'f' else 'en-US-EmmaNeural'))
    tr = Track(out)
    pairs = pairs[:4]
    i0 = tr.say(0.25, f"Dördünü de bilebilir misin? {title}!" if trui else f"Can you answer all four? {title}!",
                TR_VOICE if trui else v_char)
    INTRO = max(2.0, 0.25 + i0 + 0.3)
    talk = [(0.25, 0.25 + i0)]                     # karakterin konuştuğu aralıklar (animasyon)
    WAIT = 2.3                                     # izleyicinin cevap vereceği sessiz süre
    segs, cur = [], INTRO
    for p in pairs:
        a = tr.say(cur + 0.3, p['a'], v_char)
        talk.append((cur + 0.3, cur + 0.3 + a))
        tb = cur + 0.3 + a + 0.35                   # "Your turn" + cevap metni görünür
        tc = tb + WAIT                              # doğrulama sesi
        b = tr.say(tc, p['b'], v_you)
        tr.sfx(cur + 0.02, 'pop', 0.4)
        tr.sfx(tc - 0.05, 'ding', 0.25)
        dur = tc + b + 0.7 - cur
        segs.append((cur, dur, tb - cur, tc - cur, p))
        cur += dur
    OUTRO_T = cur
    o = (tr.say(cur + 0.4, 'Her gün yeni Almanca için takip et! Fenek uygulamasını da ücretsiz indir.', TR_VOICE) if trui else
         tr.say(cur + 0.4, 'Follow for daily practice, and download the free Fenek app!', v_char))
    total = cur + max(3.2, 0.4 + o + 1.0)
    tr.write(total, hash(t['id'] + 'oyun') % 1000)

    bg = background()
    lg = logo()
    n_all = sum(len(u['words']) for u in topics()) // 100 * 100
    face = circle(next(p for p in (HERE / 'chars' / f'{who}.jpg', HERE / 'chars' / f'{who}.png') if p.exists()), 360)
    f_tr = font(FONT_S, 40)

    def anim(img, tm, y, scale=1.0):
        """Animasyon: konuşurken zıplama/esneme + baş sallama + ses dalgası, susarken nefes alma."""
        sp = any(a0 <= tm < a1 for a0, a1 in talk)
        if sp:
            k = abs(np.sin(tm * 13))
            sx, sy, rot = 1 - 0.025 * k, 1 + 0.05 * k, 4 * np.sin(tm * 5)
        else:
            sx, sy, rot = 1.0, 1 + 0.012 * np.sin(tm * 2.4), 1.5 * np.sin(tm * 1.3)
        bw, bh = max(2, int(384 * scale * sx)), max(2, int(384 * scale * sy))
        e = face.resize((bw, bh), Image.LANCZOS).rotate(rot, resample=Image.BICUBIC, expand=True)
        img.paste(e, (int(W / 2 - e.width / 2), int(y + 384 * scale - e.height)), e)
        if sp:                                       # konuşma dalgası (sağda 3 çubuk)
            d = ImageDraw.Draw(img)
            for j in range(3):
                hh = 18 + 34 * abs(np.sin(tm * 11 + j * 1.3))
                x = W / 2 + 230 + j * 28
                d.rounded_rectangle((x, y + 192 - hh, x + 16, y + 192 + hh), 8, fill=ORANGE)
    f_h, f_pill, f_lab = font(FONT_B, 70), font(FONT_B, 44), font(FONT_S, 38)
    wa = {i: wrap(p['a'], FONT_B, W - 260, 66) for i, p in enumerate(pairs)}
    wb = {i: wrap(p['b'], FONT_B, W - 260, 66) for i, p in enumerate(pairs)}
    n = len(pairs)

    def top(d):
        center_text(d, 110, u['practice'], f_h, INK)
        for x0, x1, lab, c in ((W / 2 - 330, W / 2 - 10, u['i'], ORANGE), (W / 2 + 10, W / 2 + 330, u['you'], INK)):
            d.rounded_rectangle((x0, 215, x1, 295), 22, fill=c)
            fp = fit(lab, FONT_B, x1 - x0 - 30, 44)
            d.text((x0 + (x1 - x0 - fp.getlength(lab)) / 2, 225 + (44 - fp.size) // 2), lab, font=fp, fill=(255, 255, 255))

    def bubble(d, y, lines, f, fill, ink, a=1.0):
        lh = int(f.size * 1.18)
        h = lh * len(lines) + 70
        fillc = tuple(int(BG[k] + (fill[k] - BG[k]) * a) for k in range(3))
        inkc = tuple(int(fillc[k] + (ink[k] - fillc[k]) * a) for k in range(3))
        d.rounded_rectangle((90, y, W - 90, y + h), 46, fill=fillc)
        draw_lines(d, 90, W - 90, y + 32, lines, f, inkc)
        return h

    def frame(tm):
        img = bg.copy()
        d = ImageDraw.Draw(img)
        top(d)
        if tm < INTRO:
            x = min(1.0, tm / 0.5)                    # yaylı giriş (hafif taşma)
            sc = max(0.01, 1 + 0.18 * np.sin(x * np.pi) * (1 - x) * 3 - (1 - ease(x)))
            anim(img, tm, 520 + 384 * (1 - sc) / 2, sc)
            center_text(d, 990, title, fit(title, FONT_B, W - 140, 100), INK)
            center_text(d, 1110, u['q4'], fit(u['q4'], FONT_B, W - 160, 76), ORANGE)
        elif tm < OUTRO_T:
            i = next(k for k, s in enumerate(segs) if tm < s[0] + s[1])
            s0, du, ob, oc, p = segs[i]
            lt = tm - s0
            anim(img, tm, 320)
            x0 = W - 70 - n * 40
            for k in range(n):
                d.ellipse((x0 + k * 40, 1830, x0 + k * 40 + 24, 1854), fill=ORANGE if k <= i else (230, 210, 190))
            fa, la = wa[i]
            ha = bubble(d, 740, la, fa, (255, 255, 255), INK, min(1, lt / 0.25))
            if p.get('a_tr'):                              # Türkçe anlamı
                center_text(d, 740 + ha + 14, p['a_tr'], fit(p['a_tr'], FONT_S, W - 200, 40), SOFT)
                ha += 56
            if lt >= ob:
                yb = 740 + ha + 40
                d.text((100, yb - 6), u['YOU'], font=f_lab, fill=SOFT)
                fb, lb = wb[i]
                hb = bubble(d, yb + 44, lb, fb, ORANGE if lt >= oc else INK, (255, 255, 255), min(1, (lt - ob) / 0.25))
                if p.get('b_tr') and lt >= oc:
                    center_text(d, yb + 44 + hb + 14, p['b_tr'], fit(p['b_tr'], FONT_S, W - 200, 40), SOFT)
                if lt < oc:                                   # geri sayım çubuğu + "Your turn!"
                    r = 1 - (lt - ob) / (oc - ob)
                    yb2 = yb + 44 + hb + 40
                    d.rounded_rectangle((140, yb2, W - 140, yb2 + 22), 11, fill=(235, 220, 205))
                    d.rounded_rectangle((140, yb2, 140 + max(22, (W - 280) * r), yb2 + 22), 11, fill=ORANGE)
                    center_text(d, yb2 + 50, u['turn'], font(FONT_B, 60), INK)
                else:
                    cx, cy = W - 120, yb + 44
                    d.ellipse((cx - 40, cy - 40, cx + 40, cy + 40), fill=(46, 170, 90))
                    d.line((cx - 18, cy, cx - 4, cy + 15, cx + 20, cy - 14), fill=(255, 255, 255), width=10)
        else:
            outro_frame(img, tm - OUTRO_T, lg, n_all, u['got'])
        return img

    mp4 = encode(frame, total, out, OUTRO_T)
    frame(segs[0][0] + segs[0][2] + 1.0).save(out / 'thumb.png')
    return mp4, total


# ── kaydırmalı gönderi (Salı+Cuma; Mosseri 2025: carousel + kaydet/gönder iyi çalışıyor) ──
CW, CH = 1080, 1350
RAW = 'https://raw.githubusercontent.com/olgunkadirgulhan/fenek-shorts/{SHA}/'   # repo herkese açık; SHA iş akışında yazılır
CAR_DIR = HERE / 'ig_carousel'


def make_carousel(t, words, lang='en'):
    L = LANG[lang]
    title = t['title']['en']
    n = len(words)
    d0 = CAR_DIR / f"{datetime.now(timezone.utc):%Y%m%d}-{t['id']}"
    d0.mkdir(parents=True, exist_ok=True)
    y = np.linspace(0, 1, CH)[:, None, None]
    bgimg = Image.fromarray(np.repeat((np.array(BG) * (1 - y) + np.array(BG2) * y).astype(np.uint8), CW, axis=1))
    flag = emoji_png(L['flag'], 64)
    f_head, f_small = font(FONT_S, 42), font(FONT_S, 38)
    files = []

    def base_(k):
        im = bgimg.copy()
        dr = ImageDraw.Draw(im)
        im.paste(flag, (64, 64), flag)
        dr.text((148, 70), f"{L['name']} · {t.get('cefr', 'A1')}", font=f_head, fill=INK)
        if k:
            dr.text((CW - 64 - f_small.getlength(k), 74), k, font=f_small, fill=SOFT)
        dr.text(((CW - f_small.getlength('fenek')) / 2, CH - 90), 'fenek', font=f_small, fill=ORANGE)
        return im, dr

    def cx(dr, yy, text, f, fill):
        dr.text(((CW - f.getlength(text)) / 2, yy), text, font=f, fill=fill)

    im, dr = base_('')                                           # kapak
    e = emoji_png(t.get('emoji') or words[0]['emoji'], 380)
    im.paste(e, ((CW - 380) // 2, 230), e)
    cx(dr, 690, f"{n} {L['n']}", fit(f"{n} {L['n']}", FONT_B, CW - 140, 84), ORANGE)
    cx(dr, 800, title, fit(title, FONT_B, CW - 140, 112), INK)
    dr.rounded_rectangle((CW / 2 - 200, 1010, CW / 2 + 200, 1110), 50, fill=INK)
    fs = font(FONT_B, 58)
    tx = CW / 2 - (fs.getlength('Swipe') + 60) / 2
    dr.text((tx, 1026), 'Swipe', font=fs, fill=(255, 255, 255))
    ax = tx + fs.getlength('Swipe') + 20                       # ok (Poppins'te → yok)
    dr.line((ax, 1062, ax + 40, 1062), fill=(255, 255, 255), width=8)
    dr.polygon([(ax + 30, 1046), (ax + 52, 1062), (ax + 30, 1078)], fill=(255, 255, 255))
    slides = [im]
    for i, w in enumerate(words):                                # kelime slaytları
        im, dr = base_(f'{i + 1}/{n}')
        e = emoji_png(w['emoji'], 520)
        im.paste(e, ((CW - 520) // 2, 200), e)
        cx(dr, 800, w['text'], fit(w['text'], FONT_B, CW - 140, 150), INK)
        dr.rounded_rectangle((CW / 2 - 230, 1030, CW / 2 + 230, 1120), 45, fill=ORANGE)
        cx(dr, 1043, 'Say it out loud', font(FONT_B, 50), (255, 255, 255))
        slides.append(im)
    im, dr = base_('')                                           # kapanış
    lg = logo().resize((260, 260), Image.LANCZOS)
    im.paste(lg, ((CW - 260) // 2, 200), lg)
    cx(dr, 540, 'Save this for later', fit('Save this for later', FONT_B, CW - 140, 84), INK)
    cx(dr, 660, 'Send it to your study buddy!', fit('Send it to your study buddy!', FONT_B, CW - 160, 60), ORANGE)
    dr.rounded_rectangle((140, 860, CW - 140, 1000), 70, fill=ORANGE)
    cx(dr, 888, 'Fenek app · link in bio', fit('Fenek app · link in bio', FONT_B, CW - 360, 64), (255, 255, 255))
    slides.append(im)
    for k, im in enumerate(slides):
        f = d0 / f'{k + 1:02d}.jpg'
        im.convert('RGB').save(f, quality=90)
        files.append(f)
    for old in sorted(CAR_DIR.iterdir())[:-6]:                  # IG görseli yayında kopyalar; eskileri tut-ma
        for x in old.iterdir():
            x.unlink()
        old.rmdir()
    return files


def pick_carousel(hist, topic_id=None):
    used = set(hist.get('used_carousel', []))
    ok = lambda u: len([w for w in u['words'] if w.get('en') and w.get('emoji') and len(w['en']) <= 22]) >= 8  # noqa: E731
    ts = [u for u in topics() if ok(u)]
    t = next(u for u in ts if u['id'] == topic_id) if topic_id else \
        (next((u for u in ts if u['id'] not in used), None) or ts[len(used) % len(ts)])
    words = [{'emoji': w['emoji'], 'text': w['en']} for w in t['words']
             if w.get('en') and w.get('emoji') and len(w['en']) <= 22][:8]
    return t, words


# ── açıklamalar ─────────────────────────────────────────────────────────
GAME_TAGS = ['#learnenglish', '#englishspeaking', '#speakenglish', '#englishpractice', '#languagelearning']


def captions(t, lang, fmt, items):
    L = LANG[lang]
    title = t['title']['en']
    if UI == 'tr':
        send = '📩 Almanca öğrenen arkadaşına gönder, birlikte pratik yapın!\nFenek ile ücretsiz Almanca öğren 🦊 link profilde\n📄 Ücretsiz kelime listesi: A1\'den B2\'ye Almanca (ve 9 dil daha), PDF olarak indir → getfenek.com · link profilde\n💬 Yorumlara BAŞLA yaz, uygulama linkini DM\'den göndereyim\n\n'
        if fmt == 'oyun':
            lines = '\n'.join(f"💬 {p['a']} ({p['a_tr']})\n🗣️ {p['b']} ({p['b_tr']})" for p in items[:4])
            head = f"Almanca pratik: {title}"
            ig = f"{head} 🇩🇪🗣️\n4'ünü de bilebilir misin? Ses söylemeden önce sen söyle 👀\n\n{lines}\n\n{send}" + ' '.join(TR_TAGS)
        else:
            lines = '\n'.join(f"{i['emoji']} {i['text']} — {i['tr']}" for i in items)
            head = f"{len(items)} Almanca cümle: {title}"
            ig = f"{head} 🇩🇪\n\n{lines}\n\nDinle, her birini sesli tekrar et 🗣️ Kaydet 📌\n{send}" + ' '.join(TR_TAGS)
        return ig, f"{head} 🇩🇪\n\n" + ' '.join(TR_TAGS[:4] + ['#fyp']), TR_TAGS, head
    if fmt == 'oyun':
        lines = '\n'.join(f"💬 {p['a']}\n🗣️ {p['b']}" for p in items[:4])
        ig = (f"Practice your English: {title} 🗣️\nCan you answer all 4? Say it out loud before the voice does 👀\n\n{lines}\n\n"
              f"📩 Send this to your study buddy and practice together!\nLearn English for free with Fenek 🦊 link in bio\n💬 Comment START and I'll DM you the link\n\n" + ' '.join(GAME_TAGS))
        tt = f"Practice your English: {title} 🗣️ I say… you say!\n\n" + ' '.join(GAME_TAGS[:4] + ['#fyp'])
        return ig, tt, GAME_TAGS, f"Practice your English: {title}"
    unit = L['n'] if fmt == 'kelime' else f"{L['name']} sentences"
    head = f"{len(items)} {unit}: {title}"
    lines = '\n'.join(f"{i['emoji']} {i['text']}" for i in items)
    ig = (f"{head} {L['flag']}\n\n{lines}\n\nListen, then say each one out loud 🗣️ Save it for later 📌\n"
          f"📩 Send it to a friend who's learning too!\n"
          f"Learn {L['name']} for free with Fenek 🦊 link in bio\n💬 Comment START and I'll DM you the link\n\n" + ' '.join(L['tags']))
    tt = f"{head} {L['flag']}\nSay them out loud 🗣️\n\n" + ' '.join(L['tags'][:4] + ['#fyp'])
    return ig, tt, L['tags'], head


def run_skit(a, hist, hist_path, ui):
    import skit
    sk = skit.pick(hist, a.topic)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    mp4, total = skit.make_skit(sk, ui, HERE / 'output' / f"ig-{ui}-skit-{sk['id']}")
    (out / 'video.mp4').write_bytes(mp4.read_bytes())
    ig, tiktok, tags, title = skit.captions(sk, ui)
    (out / 'post.json').write_text(json.dumps({
        'channel': 'Fenek TR' if ui == 'tr' else 'Fenek Global', 'title': title, 'instagram': ig, 'tiktok': tiktok,
        'tags': tags, 'comment': ('Şakayı anladın mı? 😂 Yorumlara bir Almanca kelime yaz 👇 Her akşam yeni sahne için takip et 🦊'
                                  if ui == 'tr' else
                                  'Did you get the joke? 😂 Write one German word you learned below 👇 Follow for more 🦊'),
        'lang': 'de', 'format': 'skit', 'topic': sk['id']}, ensure_ascii=False, indent=1), encoding='utf-8')
    if not a.no_history:
        hist.setdefault('used_skit', []).append(sk['id'])
        hist['last'] = datetime.now(timezone.utc).isoformat()
        hist_path.write_text(json.dumps(hist, ensure_ascii=False, indent=1), encoding='utf-8')
    print(f'[ig_{ui}] skit: {title} ({total:.1f} sn) → {out / "video.mp4"}')


def main_tr(a):
    """Akşam yuvası (17 UTC): Türkçe arayüzlü Almanca. Gün sırası: eski fenek-shorts videosu → karakter oyunu → cümle.
    Eski video günü burada hiçbir şey üretilmez; social-hub o yuvada videos.yml'ye düşer."""
    global UI
    UI = 'tr'
    # Sabitlenmiş tek seferlik gönderi (content/ig_pinned/<id>/video.mp4 + post.json): rotasyondan önce, bir kez
    if not a.format:
        hist0 = json.loads(HIST_TR.read_text(encoding='utf-8')) if HIST_TR.exists() else {}
        done = hist0.setdefault('used_pinned', [])
        for d in sorted((HERE / 'content' / 'ig_pinned').glob('*/post.json')):
            if d.parent.name in done:
                continue
            out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
            (out / 'video.mp4').write_bytes((d.parent / 'video.mp4').read_bytes())
            (out / 'post.json').write_text(d.read_text(encoding='utf-8'), encoding='utf-8')
            if not a.no_history:
                done.append(d.parent.name); HIST_TR.write_text(json.dumps(hist0, ensure_ascii=False, indent=1), encoding='utf-8')
            print(f'[ig_tr] sabitlenmiş gönderi: {d.parent.name}'); return
    fmt = a.format
    if not fmt:
        now = datetime.now(timezone.utc)   # 12-05: sabah (09 UTC) da Türkçe; sabah sırası 2 gün kaydırılır → aynı gün farklı format
        # 12-10 (IG verisi: '6 Almanca cümle' ve diyalog/yazılı videoları en çok kaydedilen/erişilen): 7 günlük sıra,
        # 14 yuvada cümle 6, eski usul (diyalog sahnesi + yazılı dönemi başlıkları, videos.yml) 4, oyun 2, skeç 2.
        SEQ = ('cumle', 'eski', 'oyun', 'cumle', 'eski', 'cumle', 'cumle')   # 2027-01-01: skeç çıktı (ort. 38 erişim), cümle 8/14
        fmt = SEQ[(now.timetuple().tm_yday + (2 if (os.environ.get('SCHED') or '').startswith('23 4 ') or (not os.environ.get('SCHED') and now.hour < 10) else 0)) % 7]   # +2: aynı gün iki yuva hiç aynı format olmaz
        if fmt == 'eski':
            print('[ig_tr] bugün eski usul (fenek-shorts videosu) → üretim yok'); return
    if fmt not in ('oyun', 'cumle', 'skit'):
        raise SystemExit('--ui tr yalnız oyun/cumle/skit')
    hist = json.loads(HIST_TR.read_text(encoding='utf-8')) if HIST_TR.exists() else {}
    if fmt == 'skit':
        return run_skit(a, hist, HIST_TR, 'tr')
    bank = json.loads((HERE / 'content' / 'ig_bank_de.json').read_text(encoding='utf-8'))[fmt]
    used = hist.setdefault(f'used_{fmt}', [])
    if a.topic:
        e = next(b for b in bank if b['topic'] == a.topic)
    else:
        e = next((b for b in bank if b['topic'] not in used), None)
        if e is None:                                # banka bitti → baştan (yeni set yazılana kadar)
            used.clear(); e = bank[0]
    t = next(u for u in topics() if u['id'] == e['topic'])
    t = dict(t, title={**t['title'], 'en': e['title']}, cefr=e.get('cefr'), who=e.get('who'))
    items = e['pairs' if fmt == 'oyun' else 'items']
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    work = HERE / 'output' / f"ig-tr-{fmt}-{t['id']}"
    mp4, total = make_game(t, items, work) if fmt == 'oyun' else make_cards(t, 'de', fmt, items, work)
    (out / 'video.mp4').write_bytes(mp4.read_bytes())
    ig, tiktok, tags, title = captions(t, 'de', fmt, items)
    (out / 'post.json').write_text(json.dumps({
        'channel': 'Fenek TR', 'title': title, 'instagram': ig, 'tiktok': tiktok, 'tags': tags,
        'comment': ('Hangisi en zordu? Yorumlara yaz 👇 Her akşam Almanca pratik için takip et 🦊' if fmt == 'oyun' else
                    'Hangi cümle yeniydi? Yorumlara yaz 👇 Her akşam yeni Almanca için takip et 🦊'),
        'lang': 'de', 'format': fmt, 'topic': t['id']}, ensure_ascii=False, indent=1), encoding='utf-8')
    if not a.no_history:
        used.append(t['id'])
        hist['last'] = datetime.now(timezone.utc).isoformat()
        HIST_TR.write_text(json.dumps(hist, ensure_ascii=False, indent=1), encoding='utf-8')
    print(f'[ig_tr] {fmt}: {title} ({total:.1f} sn) → {out / "video.mp4"}')


def main_loc(a):
    """12-10: yerel hesaplar (@fenek.arabic, @fenek.ingles…): günlük İngilizce cümle + yerel anlam/ses/arayüz.
    Konu sırası course.json (A1→), geçmiş LOC[ui]['hist']."""
    global UI
    UI = a.ui
    C = LOC[UI]
    hist = json.loads(C['hist'].read_text(encoding='utf-8')) if C['hist'].exists() else {'used': []}
    # 2027-01-01: kelime kartı (ort. 2-4 erişim) yerine günlük cümle (content/ig_bank_loc.json)
    bank = json.loads((HERE / 'content' / 'ig_bank_loc.json').read_text(encoding='utf-8'))['cumle']
    used = hist.setdefault('used_cumle', [])
    if a.topic:
        e = next(b for b in bank if b['topic'] == a.topic)
    else:
        e = next((b for b in bank if b['topic'] not in used), None)
        if e is None:                                # banka bitti → baştan (yeni set yazılana kadar)
            used.clear(); e = bank[0]
    t = dict(next(u for u in topics() if u['id'] == e['topic']), cefr=e['cefr'])
    items = [{'emoji': i['emoji'], 'text': i['text'], 'tr': i[UI]} for i in e['items']]
    work = HERE / 'output' / f"ig-{UI}-cumle-{t['id']}"
    mp4, total = make_cards(t, 'en', 'cumle', items, work)
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    (out / 'video.mp4').write_bytes(mp4.read_bytes())
    head = f"{len(items)} {C['unit']}: {t['title'][UI]}"
    lines = '\n'.join(f"{i['emoji']} {i['text']} — {i['tr']}" for i in items)
    ig = f"{head} 🇬🇧\n\n{lines}\n\n{C['body']}\n\n" + ' '.join(C['tags'])
    (out / 'post.json').write_text(json.dumps({
        'channel': C['channel'], 'title': head, 'instagram': ig, 'tiktok': '', 'tags': C['tags'], 'comment': C['comment'],
        'lang': 'en', 'format': 'cumle', 'topic': t['id']}, ensure_ascii=False, indent=1), encoding='utf-8')
    if not a.no_history:
        used.append(t['id']); hist['last'] = datetime.now(timezone.utc).isoformat()
        C['hist'].write_text(json.dumps(hist, ensure_ascii=False, indent=1), encoding='utf-8')
    print(f'[ig_{UI}] cumle: {t["id"]} ({total:.1f} sn) → {out / "video.mp4"}')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--lang', choices=list(LANG))
    ap.add_argument('--format', choices=FORMATS + ['carousel'])
    ap.add_argument('--topic')
    ap.add_argument('--out', default=str(HERE / 'social'))
    ap.add_argument('--no-history', action='store_true')
    ap.add_argument('--ui', choices=['en', 'tr', 'ar', 'pt'], default='en')
    a = ap.parse_args()
    if a.ui == 'tr':
        return main_tr(a)
    if a.ui in LOC:
        return main_loc(a)
    hist = json.loads(HIST.read_text(encoding='utf-8')) if HIST.exists() else {'used': [], 'count': 0}
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    if a.format == 'carousel' or (not a.format and not a.topic and datetime.now(timezone.utc).weekday() in (1, 4) and datetime.now(timezone.utc).hour < 10):   # Salı+Cuma sabah
        t, words = pick_carousel(hist, a.topic)
        files = make_carousel(t, words)
        (out / 'video.mp4').unlink(missing_ok=True)
        title = f"{len(words)} English words: {t['title']['en']}"
        lines = '\n'.join(f"{w['emoji']} {w['text']}" for w in words)
        ig = (f"{title} 🇬🇧\n\n{lines}\n\nSwipe, say each word out loud 🗣️ Save it for later 📌\n"
              f"📩 Send it to your study buddy!\nLearn English for free with Fenek 🦊 link in bio\n💬 Comment START and I'll DM you the link\n\n" + ' '.join(LANG['en']['tags']))
        (out / 'post.json').write_text(json.dumps({
            'channel': 'Fenek Global', 'title': title, 'instagram': ig, 'tiktok': '', 'tags': LANG['en']['tags'],
            'carousel': [RAW + str(f.relative_to(HERE)) for f in files],
            'comment': 'Which word was new for you? Write it below 👇 Follow for a new list every day 🦊',
            'lang': 'en', 'format': 'carousel', 'topic': t['id']}, ensure_ascii=False, indent=1), encoding='utf-8')
        if not a.no_history:
            hist.setdefault('used_carousel', []).append(t['id'])
            hist['last'] = datetime.now(timezone.utc).isoformat()
            HIST.write_text(json.dumps(hist, ensure_ascii=False, indent=1), encoding='utf-8')
        print(f'[ig_en] carousel: {title} ({len(files)} slayt) → {files[0].parent}')
        return
    if a.format == 'skit' or (not a.format and not a.lang and FORMATS[hist['count'] % len(FORMATS)] == 'skit'):
        hist['count'] += 1
        return run_skit(a, hist, HIST, 'en')
    t, lang, fmt, items = pick(hist, a.topic, a.lang, a.format)
    work = HERE / 'output' / f"ig-{fmt}-{t['id']}-{lang}"
    mp4, total = make_game(t, items, work) if fmt == 'oyun' else make_cards(t, lang, fmt, items, work)
    (out / 'video.mp4').write_bytes(mp4.read_bytes())
    ig, tiktok, tags, title = captions(t, lang, fmt, items)
    (out / 'post.json').write_text(json.dumps({
        'channel': 'Fenek Global', 'title': title, 'instagram': ig, 'tiktok': tiktok, 'tags': tags,
        'comment': ('Which answer was hardest? Write it below 👇 Follow for daily practice 🦊' if fmt == 'oyun' else
                    'Which one was new for you? Write it below 👇 Follow for a new list every day 🦊'),
        'lang': lang, 'format': fmt, 'topic': t['id']}, ensure_ascii=False, indent=1), encoding='utf-8')
    if not a.no_history:
        if fmt == 'kelime':
            hist['used'].append(t['id']); hist['kelime_n'] = hist.get('kelime_n', 0) + 1
        else:
            hist.setdefault(f'used_{fmt}', []).append(t['id'])
        hist['count'] += 1
        hist['last'] = datetime.now(timezone.utc).isoformat()
        HIST.write_text(json.dumps(hist, ensure_ascii=False, indent=1), encoding='utf-8')
    print(f'[ig_en] {fmt}: {title} ({lang}, {total:.1f} sn) → {out / "video.mp4"}')


if __name__ == '__main__':
    main()
