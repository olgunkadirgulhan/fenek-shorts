"""Bölüm üretici: sitenin içeriğinden (content/course.json) her slot için bir Shorts senaryosu kurar.

Formatlar (günde 4 slot, sırayla):
  sahne  ünitenin diyaloğunu Emre ve Lena canlandırır, sonda artikel sorusu
  kelime 5 kelime kartı (emoji + artikel renkli Almanca + Türkçe)
  quiz   3 soru (artikel / anlam), 3 sn geri sayım, cevap
  av     harf tablosunda 5 saklı kelime, 10 sn geri sayım
  hata   bank/ klasöründeki elle yazılmış "tipik hata" skeçleri (varsa sahne yerine)

Her şey içerikten türetilir; kelime/cümle uydurulmaz. Aynı içerik kısa sürede tekrar etmez (history.json).
"""
import json
import os
import random
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
COURSE = json.loads((ROOT / 'content' / 'course.json').read_text(encoding='utf-8'))
SRC, TGT = 'tr', 'de'  # anlatım dili, öğretilen dil (kanal: tr-de)
LEVEL_WEIGHT = {'A1': 5, 'A2': 4, 'B1': 3, 'B2': 2, 'C1': 1, 'C2': 1}
ART = re.compile(r'^(der|die|das) (.+)$')
ART_COLOR = {'der': '#2F6FEB', 'die': '#E5484D', 'das': '#16A37E'}
# 6'lık döngü: ilk hafta medyan izlenme kelime 743, sahne 651, quiz 200, av 76 (format başına 4-5 video);
# güçlü formatlar ikişer kez, zayıflar bir kez. Format listesi (--format) ilk geçişten okunur.
# 2026-10-20: kelime/sayılar/"nasıl söylenir" 950-1.260 izlenme, quiz ve av 0-1 → quiz/av çıkarıldı (kullanıcı onayı);
# 60 paket × 25 kelime, 5'li seçim + paket döngüsü → tekrar yok.
SLOT_FORMATS = ['kelime', 'kelime', 'sahne']   # 2026-11-02: diyalog (sahne) 1-25 izlenme, kelime/sınav başlığı 130-2.263 → kelime 2/3
LEVELS = [l.strip() for l in (os.environ.get('LEVELS') or 'A1,A2,B1').split(',')]  # kanalın hedef seviyeleri

# Açılış cümleleri: konu adı söylenmez (zaten ekranın üstünde yazıyor), kısa ve doğrudan
HOOKS = {
    'sahne': ['Almancada böyle konuşulur!', 'Bu diyaloğu ezberle!', 'Dinle ve tekrar et!'],
    'kelime': ['Beş Almanca kelime. Hazır mısın?', 'Beş kelime, otuz saniye!'],
    'quiz': ['Üç soru, üç saniye. Hazır mısın?', 'Kendini dene! Üç soru.'],
    'av': ['Bu tabloda beş Almanca kelime saklı. On saniyen var!', 'Beş kelime saklı. Kaç tanesini bulabilirsin?'],
}
SITE_CTAS = ['Tüm ünite sitede ücretsiz. Link açıklamada!', 'Bunun devamı sitede, ücretsiz. Link açıklamada!']   # link gerçekten açıklamada (yanıltıcı olmasın)
FOLLOW_CTAS = ['Her gün yeni Almanca video için takip et!', 'Kaç tanesini bildin? Yorumlara yaz!',
               'Bunu kaydet, yarın tekrar et!', 'Yarın yeni kelimeler var. Takip et!']
# Site açılana kadar (SITE_URL boş) siteye/markaya yönlendiren cümle kurulmaz
BRAND = bool((os.environ.get('SITE_URL') or '').strip())
CTAS = SITE_CTAS + FOLLOW_CTAS if BRAND else FOLLOW_CTAS


def noun(w):
    m = ART.match(w[TGT])
    return (m.group(1), m.group(2)) if m and not w.get('plural') else (None, None)


def pick_least_used(items, key, used, rng, weight=lambda x: 1):
    """En az kullanılan (ve en eskide kullanılan) öğeyi seç; seviye ağırlığıyla."""
    counts = {}
    for i, u in enumerate(used):
        counts[u] = (counts.get(u, (0, -1))[0] + 1, i)
    def score(x):
        c, last = counts.get(key(x), (0, -1))
        return (c, last, -weight(x) * rng.random())
    pool = sorted(items, key=score)
    best = [x for x in pool if score(x)[:2] == score(pool[0])[:2]]
    return rng.choices(best, weights=[weight(x) for x in best])[0]


def beat(who, lang, text, sub='', **st):
    return {'who': who, 'lang': lang, 'text': text, 'sub': sub, 'st': st}


def pause(sec, **st):
    return {'who': None, 'lang': None, 'text': '', 'silence': sec, 'st': st}


def up(s):
    """Türkçe büyük harf (i -> İ)."""
    return s.replace('i', 'İ').replace('ı', 'I').upper()


def lower_first(s):
    return s[:1].lower() + s[1:] if s else s


# ------------------------------------------------------------------ formatlar

def ep_sahne(unit, rng):
    t = unit['title'][SRC]
    lines = unit['lines']
    roles = {'A': 'lena', 'B': 'emre'}
    cold = SRC == 'tr'
    if cold:   # 2027-01-01 (IG verisi: ort. izlenme <4,5 sn → erişim ~205, üstü ~1.100): ilk saniyede diyaloğun son, en çarpıcı cümlesi; çevirisi sonda
        z = lines[:8][-1]
        beats = [beat(roles[z['who']], TGT, z[TGT], 'Bunu anladın mı?', phase='dialog', mood={'emre': 'happy'})]
    else:
        beats = [beat('fenek', SRC, rng.choice(HOOKS['sahne']).format(t=t, tl=lower_first(t)), phase='hook', fenek=True)]
    for i, ln in enumerate(lines[:8]):
        beats.append(beat(roles[ln['who']], TGT, ln[TGT], ln[SRC], phase='dialog', mood={'emre': 'happy' if i == 7 else 'neutral'}))
    nouns = [w for w in unit['words'] if noun(w)[0]]
    if nouns and not cold:   # artikel sorusu (3 sn sessizlik) çıkarıldı: diyalog bitince kapanış
        w = rng.choice(nouns)
        art, n = noun(w)
        q = {'type': 'quiz', 'kind': 'art', 'emoji': w['emoji'], 'word': n, 'opts': ['der', 'die', 'das'], 'answer': art, 'tr': w[SRC]}
        beats += [beat('fenek', SRC, 'Bu kelimenin artikeli ne?', overlay=q, key='q', fenek=True),
                  pause(3.0, overlay=q, key='q', countdown=3, fenek=True),
                  beat('emre', TGT, w[TGT], w[SRC], overlay={**q, 'reveal': True}, key='q', sfx='ding', fenek=True, mood={'emre': 'happy'})]
    beats.append(beat('fenek', SRC, rng.choice([c for c in CTAS if 'Kaç tanesini' not in c]), overlay={'type': 'cta', 'unit': t, 'emoji': unit['emoji'], 'cefr': unit['cefr']}, key='cta', fenek=True, sfx_before='pop'))
    title = rng.choice([f"{t}: Almanca diyalog {unit['emoji']} | {unit['cefr']} #almanca"] * 3 + [
                        f"{t}: Almanya'da Almanca böyle konuşulur {unit['emoji']} | {unit['cefr']}",
                        f"{t} sahnesi: Emre ve Lena Almanca konuşuyor {unit['emoji']}",
                        f"Bu Almanca konuşmayı anlıyor musun? {t} {unit['emoji']} #almanca",
                        f"Gerçek hayattan Almanca: {t} {unit['emoji']} {unit['cefr']}"])  # klasik başlık en iyi gidiyordu (30.09-06.10)
    return dict(unit_tr=t, caption=[f"{up(t)}", "ALMANCA DİYALOG " + unit['emoji']], tag=f"{unit['cefr']} · ÜNİTE", title=title,
                topic=unit['id'], theme=unit['id'], poster={'emoji': unit['emoji'], 'label': unit['title'][TGT].upper()[:18]}, beats=beats,
                desc=f"{t} ({unit['cefr']}) ünitesinden Almanca diyalog. Türkçe altyazılı, sesli.")


def ep_kelime(pack, rng):
    t = pack['title'][SRC]
    words = rng.sample(pack['words'], min(5, len(pack['words'])))
    beats = [beat('fenek', SRC, rng.choice(HOOKS['kelime']).format(t=t, tl=lower_first(t)), phase='hook', fenek=True)]
    for i, w in enumerate(words):
        art, n = noun(w)
        card = {'type': 'card', 'emoji': w['emoji'], 'de': w[TGT], 'art': art, 'noun': n, 'tr': w[SRC], 'i': i + 1, 'n': len(words)}
        who = 'lena' if i % 2 == 0 else 'emre'
        beats += [beat(who, TGT, w[TGT], '', overlay=card, key=f'c{i}', sfx_before='whoosh', nosub=True),
                  beat('fenek', SRC, w[SRC], '', overlay=card, key=f'c{i}', fenek=True, nosub=True)]
    beats.append(beat('fenek', SRC, rng.choice(CTAS), overlay={'type': 'cta', 'unit': t, 'emoji': pack['emoji'], 'cefr': pack['cefr']}, key='cta', fenek=True, sfx_before='pop'))
    return dict(caption=[f"5 ALMANCA KELİME", f"{up(t)} {pack['emoji']}"], tag=f"{pack['cefr']} · KELİME", topic=pack['id'], theme='study', poster={'emoji': pack['emoji'], 'label': pack['title'][TGT].upper()[:18]},
                title=rng.choice([f"5 Almanca kelime: {t} {pack['emoji']} | {pack['cefr']} #almanca", f"{t} Almancada nasıl söylenir? {pack['emoji']} | {pack['cefr']}", f"Bu 5 kelimeyi biliyor musun? {t} {pack['emoji']} #almanca", f"{t}: günlük hayatta en çok lazım olan 5 Almanca kelime {pack['emoji']}", f"Almanca {t} kelimeleri {pack['emoji']} {pack['cefr']} seviyesi"]), beats=beats,
                desc=f"{t} konusunda 5 Almanca kelime ({pack['cefr']}). Artikelleriyle, sesli ve Türkçe anlamlarıyla.")


def ep_quiz(pack, rng):
    t = pack['title'][SRC]
    pool = pack['words'][:]
    rng.shuffle(pool)
    nouns = [w for w in pool if noun(w)[0]]
    qs = []
    # her zaman 3 soru (açılış "üç soru" diyor): artikel sorusu yapılamayan konularda anlam sorusuyla tamamlanır
    kinds = ['art', 'mean', 'art' if len(nouns) > 1 else 'mean'] + ['mean'] * 3
    for kind in kinds:
        if len(qs) >= 3:
            break
        cand = [w for w in (nouns if kind == 'art' else pool) if w not in [q['w'] for q in qs]]
        if not cand:
            continue
        w = cand[0]
        if kind == 'art':
            art, n = noun(w)
            qs.append({'w': w, 'q': {'type': 'quiz', 'kind': 'art', 'emoji': w['emoji'], 'word': n, 'opts': ['der', 'die', 'das'], 'answer': art, 'tr': w[SRC]}})
        else:
            same = [x for x in pool if x is not w and x[SRC] != w[SRC] and bool(noun(x)[0]) == bool(noun(w)[0])]
            wrong = rng.sample(same if len(same) >= 2 else [x for x in pool if x is not w and x[SRC] != w[SRC]], 2)
            opts = [w[SRC]] + [x[SRC] for x in wrong]
            rng.shuffle(opts)
            qs.append({'w': w, 'q': {'type': 'quiz', 'kind': 'mean', 'emoji': '❓', 'word': w[TGT], 'opts': opts, 'answer': w[SRC], 'tr': w[SRC]}})
    beats = [beat('fenek', SRC, rng.choice(HOOKS['quiz']).format(t=t, tl=lower_first(t)), phase='hook', fenek=True)]
    for i, item in enumerate(qs):
        q, w = dict(item['q'], i=i + 1, n=len(qs)), item['w']
        ask = 'Artikeli ne?' if q['kind'] == 'art' else 'Bu kelime ne demek?'   # soru numarası kartta yazıyor, söylenmez
        beats += [beat('fenek', SRC, ask, overlay=q, key=f'q{i}', fenek=True, sfx_before='whoosh', nosub=True)]
        if q['kind'] == 'mean':
            beats.append(beat('lena', TGT, w[TGT], '', overlay=q, key=f'q{i}', fenek=True, nosub=True))
        beats.append(pause(3.0, overlay=q, key=f'q{i}', countdown=3, fenek=True))
        if q['kind'] == 'mean':
            # kelimeyi Lena zaten söyledi: cevabı Fenek Türkçe verir (aynı kelime iki kez duyulmasın)
            beats.append(beat('fenek', SRC, f"Cevap: {w[SRC]}!", '', overlay={**q, 'reveal': True}, key=f'q{i}', sfx='ding', fenek=True, nosub=True, mood={'emre': 'happy'}))
        else:
            beats.append(beat('emre', TGT, w[TGT], w[SRC], overlay={**q, 'reveal': True}, key=f'q{i}', sfx='ding', fenek=True, mood={'emre': 'happy'}))
    beats.append(beat('fenek', SRC, rng.choice(CTAS), overlay={'type': 'cta', 'unit': t, 'emoji': pack['emoji'], 'cefr': pack['cefr']}, key='cta', fenek=True, sfx_before='pop'))
    return dict(caption=['ALMANCA QUIZ 🤔', f"{up(t)}"], tag=f"{pack['cefr']} · QUIZ", topic=pack['id'], theme='study', poster={'emoji': pack['emoji'], 'label': pack['title'][TGT].upper()[:18]},
                title=rng.choice([f"Almanca quiz: {t} 🤔 3 soruda kendini dene! | {pack['cefr']}"] * 4 + [f"{t} konusunda Almancan ne kadar iyi? 🤔 {pack['cefr']}", f"3 soru, 1 konu: {t} 🧠 #almanca", f"Hepsini bilirsen {pack['cefr']} seviyedesin: {t} 🤔", f"Almanca test: {t} ✍️ Kaç doğru yapacaksın?"]), beats=beats,
                desc=f"{t} ({pack['cefr']}) üzerine 3 soruluk Almanca quiz. Kaç doğru yaptın? Yorumlara yaz!")


HUNT_FILL = 'ABCDEFGHIJKLMNOPRSTUVWZÄÖÜ'


def hunt_word(w):
    art, n = noun(w)
    s = (n or w[TGT]).upper()
    return re.sub(r'[^A-ZÄÖÜ]', '', s.replace('ß', 'SS'))


def make_grid(words, rng, size=8):
    grid = [[''] * size for _ in range(size)]
    placed = []
    dirs = [(0, 1), (1, 0), (1, 1)]
    for wd in words:
        for _ in range(300):
            dr, dc = rng.choice(dirs)
            r = rng.randrange(size - (len(wd) - 1) * dr)
            c = rng.randrange(size - (len(wd) - 1) * dc)
            cells = [(r + k * dr, c + k * dc) for k in range(len(wd))]
            if all(grid[a][b] in ('', wd[k]) for k, (a, b) in enumerate(cells)):
                for k, (a, b) in enumerate(cells):
                    grid[a][b] = wd[k]
                placed.append(cells)
                break
        else:
            return None
    for a in range(size):
        for b in range(size):
            grid[a][b] = grid[a][b] or rng.choice(HUNT_FILL[:23])
    return [''.join(r) for r in grid], placed


def ep_av(pack, rng):
    t = pack['title'][SRC]
    cands = [w for w in pack['words'] if 3 <= len(hunt_word(w)) <= 8]
    for _ in range(40):
        ws = rng.sample(cands, min(5, len(cands)))
        g = make_grid([hunt_word(w) for w in ws], rng)
        if g:
            break
    else:
        raise RuntimeError(f'grid failed for {pack["id"]}')
    grid, cells = g
    words = [{'w': hunt_word(w), 'de': w[TGT], 'tr': w[SRC], 'emoji': w['emoji'], 'cells': c} for w, c in zip(ws, cells)]
    base = {'type': 'grid', 'grid': grid, 'words': words}
    beats = [beat('fenek', SRC, rng.choice(HOOKS['av']), overlay={**base, 'found': 0}, key='g', fenek=True),
             pause(10.0, overlay={**base, 'found': 0}, key='g', countdown=10, fenek=False)]
    for i, w in enumerate(words):
        who = 'lena' if i % 2 == 0 else 'emre'
        beats.append(beat(who, TGT, w['de'], w['tr'], overlay={**base, 'found': i + 1}, key='g', sfx_before='pop'))
    beats.append(beat('fenek', SRC, 'Kaç tanesini buldun? Yorumlara yaz!', overlay={**base, 'found': len(words)}, key='g', fenek=True))
    beats.append(beat('fenek', SRC, rng.choice([c for c in CTAS if 'Yorumlara' not in c]), overlay={'type': 'cta', 'unit': t, 'emoji': pack['emoji'], 'cefr': pack['cefr']}, key='cta', fenek=True, sfx_before='pop'))
    return dict(caption=['5 KELİME SAKLI 🔍', '10 SANİYEN VAR!'], tag=f"{pack['cefr']} · KELİME AVI", topic=pack['id'], theme='study', poster={'emoji': pack['emoji'], 'label': pack['title'][TGT].upper()[:18]},
                title=rng.choice([f"Bu tabloda 5 Almanca kelime saklı 🔍 Bulabilir misin? | {t}", f"Kelime avı: {t} 🔍 10 saniyede bul!", f"{t}: harflerin arasına 5 Almanca kelime gizlendi 👀", f"Gözüne güveniyor musun? 🔍 {t} kelime avı", f"10 saniye, 5 kelime: {t} 🔎 #almanca"]), beats=beats,
                desc=f"Kelime avı: {t} ({pack['cefr']}). Harf tablosunda saklı 5 Almanca kelimeyi 10 saniyede bul!")


def ep_bank(item):
    return dict(item, beats=item['beats'])


# ------------------------------------------------------------------ anlatım sesi

# NARRATION=lite (varsayılan, 2026-10-06'dan beri): anlatım dilinde yalnız açılış kancası ve kapanış çağrısı seslendirilir;
# kart anlamları, sorular ve cevaplar sadece ekranda yazı olarak kalır (daha çok hedef dil, daha kısa video).
# NARRATION=full: eski davranış (her şey seslendirilir). Karşılaştırma: memory/youtube-kanal-stratejisi.
NARRATION = (os.environ.get('NARRATION') or 'lite').lower()


def lite(ep):
    out = []
    for i, b in enumerate(ep['beats']):
        st = b.get('st', {})
        ov = st.get('overlay') or {}
        if i > 0 and b.get('who') == 'fenek' and b.get('lang') == SRC and st.get('phase') != 'hook' and ov.get('type') != 'cta':
            reveal = bool(ov.get('reveal'))
            keep = {k: v for k, v in st.items() if k in ('overlay', 'key', 'fenek', 'mood', 'sfx', 'sfx_before', 'caption', 'tag')}
            out.append(pause(1.6 if reveal else (1.3 if ov.get('type') == 'card' else 0.9), quiet=True, **keep))
        else:
            out.append(b)
    ep['beats'] = out
    return ep


# 2026-10-12 trendler: kanalın YouTube arama önerilerinde adı geçen ünite/paket (ör. "almanca renkler") %40 öncelikli
TREND_SEEDS = {'tr': ['almanca', 'almanca kelimeler', 'almanca a1'], 'en': ['learn german', 'german words', 'german a1']}
_TREND = None


def trend_text():
    global _TREND
    if _TREND is None:
        _TREND = ''
        try:
            import requests
            for q in TREND_SEEDS.get(SRC, []):
                r = requests.get('https://suggestqueries.google.com/complete/search',
                                 params={'client': 'firefox', 'ds': 'yt', 'hl': SRC, 'q': q}, timeout=6)
                _TREND += ' ' + ' '.join(r.json()[1]).lower()
        except Exception:
            pass
    return _TREND


def trend_pick(items, key, used, rng, weight):
    """Arama önerilerinde adı geçen öğeler arasından (varsa, %40) en az kullanılanı; yoksa normal seçim."""
    tt = trend_text()
    name = lambda x: (x['title'].get(SRC, '') + ' ' + x['title'].get('en', '')).lower() if isinstance(x.get('title'), dict) else ''
    hits = [x for x in items if tt and any(w in tt for w in name(x).split() if len(w) > 3)]
    if hits and rng.random() < 0.4:
        print('trend konusu:', [key(x) for x in hits][:6], flush=True)
        return pick_least_used(hits, key, used, rng, weight)
    return pick_least_used(items, key, used, rng, weight)



# ------------------------------------------------------------------ yeni diyalog (2026-10-13)
# Kurs ünitelerinin diyalogları sabit (A1-B1'de 18 ünite) → tekrar riski. En iyi giden diyaloglar A1 günlük
# konular ve 30-40 sn'ydi; her sahne videosu için Gemini ile YENİ, kısa (6 satır) A1/A2 diyalog yazılır.
SCENES = [('A1', '☕', 'Kafede sipariş'), ('A1', '🥖', 'Fırında'), ('A1', '🚌', 'Otobüste'), ('A1', '🛒', 'Markette'),
          ('A1', '👋', 'Yeni komşu'), ('A1', '🏫', 'Okulun ilk günü'), ('A1', '📱', 'Telefonda'), ('A1', '🍕', 'Pizza siparişi'),
          ('A1', '🎂', 'Doğum günü'), ('A1', '🧭', 'Yol sorma'), ('A1', '🏨', 'Otelde giriş'), ('A1', '🍎', 'Pazarda meyve'),
          ('A1', '🚆', 'Tren istasyonunda'), ('A1', '👕', 'Mağazada beden'), ('A1', '⏰', 'Saat kaç?'), ('A1', '🐶', 'Parkta köpek'),
          ('A1', '🍽️', 'Akşam yemeği'), ('A1', '📚', 'Kütüphanede'), ('A1', '🌧️', 'Yağmurlu gün'), ('A1', '🎒', 'Sınıfta'),
          ('A1', '🏠', 'Ev arkadaşı'), ('A1', '🚲', 'Bisiklet kiralama'), ('A1', '🍦', 'Dondurmacıda'), ('A1', '🎬', 'Sinema bileti'),
          ('A2', '🩺', 'Doktorda'), ('A2', '💊', 'Eczanede'), ('A2', '🏦', 'Bankada'), ('A2', '📦', 'Postanede'),
          ('A2', '✈️', 'Havalimanında'), ('A2', '🔑', 'Ev kiralama'), ('A2', '💼', 'İş görüşmesi'), ('A2', '🍳', 'Mutfakta yardım'),
          ('A2', '⚽', 'Maç planı'), ('A2', '🎁', 'Hediye seçmek'), ('A2', '🚕', 'Taksiyle'), ('A2', '🧳', 'Kayıp bavul')]


def _gem(prompt, key, temperature):
    import requests
    for model in ('gemini-flash-latest', 'gemini-flash-lite-latest'):
        try:
            r = requests.post(f'https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent',
                              json={'contents': [{'parts': [{'text': prompt}]}],
                                    'generationConfig': {'temperature': temperature, 'responseMimeType': 'application/json',
                                                         **({} if 'lite' in model else {'thinkingConfig': {'thinkingBudget': 0}})}},
                              headers={'x-goog-api-key': key}, timeout=90)
            if r.status_code != 200:
                print(f'{model}: {r.status_code}', flush=True); continue
            txt = ''.join(p.get('text', '') for p in r.json()['candidates'][0]['content']['parts'] if not p.get('thought'))
            return json.loads(txt[txt.index('{'):txt.rindex('}') + 1]), model
        except Exception as e:  # noqa: BLE001
            print(f'{model}: {str(e)[:120]}', flush=True)
    return None, None


def _lines_ok(d):
    try:
        lines = [dict(who=l['who'], de=l['de'].strip(), tr=l['tr'].strip()) for l in d['lines']]
    except Exception:  # noqa: BLE001
        return None
    ok = (len(lines) == 6 and all(l['who'] in 'AB' and l['de'] and l['tr'] and len(l['de'].split()) <= 11 for l in lines)
          and [l['who'] for l in lines] == ['A', 'B'] * 3
          and not any(re.search(r'[ğışçĞİŞÇ]', l['de']) or l['de'] == l['tr'] for l in lines))   # Almanca satır gerçekten Almanca
    return lines if ok else None


def gen_unit(rng, used):
    """Gemini ile yeni kısa diyalog (+ dil kontrol turu) → ep_sahne'nin beklediği ünite biçimi. Olmazsa None."""
    key = os.environ.get('GEMINI_API_KEY')
    if not key or SRC != 'tr' or TGT != 'de':
        return None
    lvl = 'A1' if rng.random() < 0.7 else 'A2'
    cands = [x for x in SCENES if x[0] == lvl]
    cnt = {x[2]: sum(1 for u in used if u == 'g_' + slug(x[2])) for x in cands}
    low = min(cnt.values())
    cefr, emoji, t = rng.choice([x for x in cands if cnt[x[2]] == low])
    prompt = (f'Write a NEW, natural German dialogue for Turkish learners. Situation: "{t}" (Turkish name). Level {cefr}.\n'
              'Exactly 6 lines alternating speakers A and B (A is Lena, B is Emre). Each German line max 9 words, everyday '
              'spoken German, correct grammar; the last line is a small funny or warm twist. Audience is Turkish: no pork (ham, Schinken, bacon), no alcohol, no politics or religion. Give an accurate natural '
              'Turkish translation for each line. Also give ONE useful singular noun from the dialogue with its article.\n'
              'Return ONLY JSON: {"lines":[{"who":"A","de":"...","tr":"..."},...],"noun":{"de":"der/die/das Wort","tr":"...","emoji":"..."},'
              '"title_de":"short German name of the situation (max 3 words)"}\n'
              f'Variation seed: {rng.randrange(10**6)} (make it different from a textbook dialogue).')
    for _ in range(2):
        d, model = _gem(prompt, key, 1.0)
        if not d or not _lines_ok(d):
            continue
        rev, _m = _gem('You are a strict German teacher and Turkish proofreader. Fix any German grammar/word-choice errors '
                       'and any Turkish translation or spelling errors in this JSON. Keep the same structure, speakers, '
                       'meaning and 6 lines; keep German lines short. Return ONLY the corrected JSON.\n' + json.dumps(d, ensure_ascii=False),
                       key, 0.2)
        if rev and _lines_ok(rev):
            d = {**d, **rev}
        lines = _lines_ok(d)
        n = d.get('noun') or {}
        words = [dict(de=n['de'], tr=n['tr'], emoji=n.get('emoji', emoji))] if n.get('de') and ART.match(n['de']) and n.get('tr') else []
        print(f'yeni diyalog ({model}, kontrol {"ok" if rev else "yok"}): {t} {cefr}', flush=True)
        return {'id': 'g_' + slug(t), 'cefr': cefr, 'emoji': emoji,
                'title': {SRC: t, 'en': t, TGT: (d.get('title_de') or t).strip()[:30]}, 'lines': lines, 'words': words}
    return None


def slug(s):
    return re.sub(r'[^a-z0-9]+', '_', s.lower().translate(str.maketrans('çğıöşüâ', 'cgiosua'))).strip('_')


# ------------------------------------------------------------------ seçim

# 2026-10-12 YouTube arama önerileri: "almanca 9. sınıf 1. dönem 1. yazılı" yazılı dönemlerinde çok aranıyor.
# MEB 9. sınıf Almanca A1.1 konularıyla örtüşen A1 içeriklerde başlığın yarısı bu aramaya göre yazılır (içerik aynı, dürüst).
SCHOOL9 = {'greet', 'family', 'a1num', 'a1col', 'a1cal', 'a1time', 'a1people', 'a1school', 'a1small', 'a1food', 'a1home', 'a1verbs'}


def exam_season():
    """(term, n) while students search for an upcoming MEB yazılı, else None.
    2026-11-21: the 1st term's 2nd yazılı is late Dec / early Jan, so titles must keep running after 20 Nov
    (they used to stop exactly when the search for it starts)."""
    from datetime import date
    d = date.today(); md = (d.month, d.day)
    if (10, 1) <= md <= (11, 20): return '1. dönem', '1.'
    if md >= (11, 21) or md <= (1, 16): return '1. dönem', '2.'
    if (3, 1) <= md <= (4, 20): return '2. dönem', '1.'
    if (4, 21) <= md <= (6, 10): return '2. dönem', '2.'
    return None


def in_exam_season():
    return exam_season() is not None


def exam_title(ep, item, rng):
    season = exam_season()
    if SRC != 'tr' or not season or item.get('cefr') != 'A1' or item.get('id') not in SCHOOL9:
        return   # 2026-11-02: sınav başlıkları kanalın tek büyüyen içeriği → uygun konuda her zaman
    t = item['title']['tr'] if isinstance(item.get('title'), dict) else str(item.get('title', ''))
    term, n = season
    # 2026-11-21: both 5K-view videos used the exact search phrase "9. Sınıf Almanca 1. dönem 1. yazılıya hazırlık"
    # 2026-12-16 (canlandırma testi): yazılı döneminde kanal tek fikre döndü: numaralı "yazılıya hazırlık" serisi.
    k = exam_number()
    ep['title'] = rng.choices([f"9. Sınıf Almanca {term} {n} yazılıya hazırlık ✍️ {t} | Ders {k}",
                               f"Almanca 9. sınıf {term} {n} yazılı: {t} {item.get('emoji', '')} Ders {k} #almanca"], weights=[7, 3])[0]
    ep['caption'] = ['YAZILIYA HAZIRLIK', f"DERS {k}: {up(t)}"]
    ep['tag'] = '9. SINIF · YAZILI'
    ep['desc'] = (f"9. sınıf Almanca {term} {n} yazılıya hazırlık, ders {k}: {t}. " + ep.get('desc', '')
                  + " Yazılı haftasına kadar her gün bir konu. Okulunun konu listesini öğretmeninden kontrol et.")
    ep['beats'][0]['text'] = rng.choice(['Almanca yazılın mı var? Bu beş kelimeyi bil!', 'Yazılıdan önce beş kelime. Hazır mısın?',
                                         'Dokuzuncu sınıf Almanca yazılısına hazırlık. Başla!'])
    if (ep['beats'][-1].get('st', {}).get('overlay') or {}).get('type') == 'cta':
        ep['beats'][-1]['text'] = rng.choice(['Yazılıya kadar her gün bir konu. Takip et!', 'Bunu kaydet, yazılıdan önce tekrar izle!',
                                              'Hangi konu zor geliyor? Yorumlara yaz!'])


def exam_number():
    """Bu yazılı dönemindeki kaçıncı hazırlık videosu (2026-12-16'dan itibaren numaralı)."""
    f = ROOT / 'published.csv'
    if not f.exists(): return 1
    from datetime import date, timedelta
    import csv
    since = max('2026-12-16', str(date.today() - timedelta(days=60)))
    with f.open(newline='', encoding='utf-8') as fh:
        return 1 + sum(' Ders ' in r['title'] and r['date_utc'][:10] >= since for r in csv.DictReader(fh))


def make_episode(slot, hist, seed):
    rng = random.Random(seed)
    used = [h['topic'] for h in hist.get('recent', []) if h.get('topic')]
    fmt = SLOT_FORMATS[slot % len(SLOT_FORMATS)]
    if SRC == 'tr': fmt = 'sahne'   # 2027-01-01 (kullanıcı): yazılı serisi bitti (YouTube 15 video medyan 4, IG 211); diyalog IG'de en iyi (1.095 erişim, 7,1 sn)
    bank_dir = ROOT / 'bank'
    if fmt == 'sahne' and bank_dir.exists():
        done = set(hist.get('bank_used', []))
        fresh = sorted(p for p in bank_dir.glob('*.json') if p.stem not in done)
        if fresh and rng.random() < 0.5:
            item = json.loads(fresh[0].read_text(encoding='utf-8'))
            ep = dict(item, format='hata', bank_id=fresh[0].stem)
            return ep
    lw = lambda x: LEVEL_WEIGHT.get(x['cefr'], 1)
    if fmt == 'sahne':
        unit = gen_unit(rng, used) if rng.random() < 0.8 else None
        unit = unit or trend_pick([u for u in COURSE['units'] if u['cefr'] in LEVELS], lambda u: u['id'], used, rng, lw)
        ep = ep_sahne(unit, rng)
    else:
        packs = [p for p in COURSE['packs'] if len(p['words']) >= 8 and p['cefr'] in LEVELS]
        school = [p for p in packs if p['id'] in SCHOOL9 and p['cefr'] == 'A1']
        if school and in_exam_season():   # 2026-11-02: yazılı döneminde okul konuları; 2026-12-16: hep
            packs = school
        pack = trend_pick(packs, lambda p: p['id'], used, rng, lw)
        ep = {'kelime': ep_kelime, 'quiz': ep_quiz, 'av': ep_av}[fmt](pack, rng)
    ep['format'] = fmt
    if SRC != 'tr': exam_title(ep, unit if fmt == 'sahne' else pack, rng)
    # sadece kelime kartlarında: quiz/sahne/av'da soru-cevap sessiz kalınca uzun ölü hava oluşuyordu (2026-10-06 testi)
    if NARRATION == 'lite' and fmt == 'kelime':
        lite(ep)
    return ep
