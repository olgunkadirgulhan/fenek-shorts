"""Bot oyun kaydı (fenek-dil-kursu/tools/wordgames-reels.mjs) → sesli Reel + kapanışta getfenek.com reklamı.
  python3 tools/game_reel.py <kayıt klasörü> <id>   → content/ig_games/<id>/{video.mp4,post.json}"""
import json
import sys
from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import ig_en as g  # noqa: E402

WHITE = (255, 255, 255)
OUTRO = 6.4
TAGS = ['#almanca', '#almanya', '#deutschlernen', '#deutsch', '#almancaöğreniyorum']   # 12-07: büyük + konuya uygun, en fazla 5


def main(rec_dir, rid):
    rec_dir = Path(rec_dir)
    r = json.loads((rec_dir / 'rec.json').read_text(encoding='utf-8'))
    game, total = r['dur'], r['dur'] + OUTRO
    wheel = r['kind'] == 'wheel'
    NAVY, GOLD = (tuple(int(r[k][i:i + 2], 16) for i in (1, 3, 5)) for k in ('bg', 'fg'))
    tr = g.Track(rec_dir)
    tr.say(0.15, r['hook'], g.TR_VOICE, '+8%')
    last_fx = -1
    for t, k, v in r['ev']:
        if t < 0 or t > game:
            continue
        if k == 'say':
            tr.say(t + 0.12, v, 'de-DE-KatjaNeural')
        elif k == 'key':
            tr.sfx(t, 'pop', 0.16)
        elif k == 'fx' and t - last_fx > 0.12:      # hızlı bölümde sesler üst üste binmesin
            last_fx = t
            tr.sfx(t, 'thud' if v == 'bad' else 'ding', 0.4 if v == 'bad' else 0.3)
    tr.sfx(game, 'whoosh', 0.35)
    n = tr.say(game + 0.35, 'Sıra sende! Sitede oyna, uygulamayı ücretsiz indir.', g.TR_VOICE, '+10%')
    assert n < OUTRO - 0.6, f'kapanış sesi sığmıyor: {n:.1f} sn'
    tr.write(total, seed=sum(map(ord, rid)))
    stores = Image.open(ROOT / 'channel' / 'stores.png').convert('RGBA')
    lg, fr, cache = g.logo(), r['frames'], {'i': 0, 'n': -1, 'im': None}

    def frame(t):
        if t < game:
            while cache['i'] + 1 < len(fr) and fr[cache['i'] + 1][0] <= t:
                cache['i'] += 1
            if cache['n'] != cache['i']:
                im = Image.open(fr[cache['i']][1]).convert('RGB')
                cache['im'] = im if im.size == (g.W, g.H) else im.resize((g.W, g.H), Image.LANCZOS)
                cache['n'] = cache['i']
            return cache['im']
        lt = t - game
        img = Image.new('RGB', (g.W, g.H), NAVY)
        d = ImageDraw.Draw(img)
        sz = max(2, int(240 * g.ease(lt / 0.45)))
        e = lg.resize((sz, sz), Image.LANCZOS)
        img.paste(e, ((g.W - sz) // 2, 430 - sz // 2), e)
        g.center_text(d, 575, 'Sıra sende!', g.font(g.FONT_B, 100), WHITE)
        g.center_text(d, 735, 'Oyunu tarayıcıda oyna', g.font(g.FONT_S, 48), WHITE)
        p = 1 + 0.025 * abs(((lt * 1.6) % 2) - 1)   # düğme hafif nefes alır
        hw, hh = int(400 * p), int(80 * p)
        d.rounded_rectangle((g.W // 2 - hw, 905 - hh, g.W // 2 + hw, 905 + hh), hh, fill=g.ORANGE)
        g.center_text(d, 852, 'getfenek.com', g.font(g.FONT_B, 74), WHITE)
        g.center_text(d, 1005, 'Her gün 1 tur ücretsiz', g.font(g.FONT_S, 42), GOLD)
        if lt > 0.9:                                # mağazalar: alttan yaylanarak gelir
            y = int(80 * (1 - g.ease((lt - 0.9) / 0.4)))
            txt = 'Fenek uygulamasını ücretsiz indir'
            g.center_text(d, 1135 + y, txt, g.fit(txt, g.FONT_B, g.W - 130, 54), WHITE)
            img.paste(stores, ((g.W - stores.width) // 2, 1220 + y), stores)
            g.center_text(d, 1395 + y, 'Link profilde', g.font(g.FONT_B, 48), GOLD)
        return img

    mp4 = g.encode(frame, total, rec_dir)
    out = ROOT / 'content' / 'ig_games' / rid
    out.mkdir(parents=True, exist_ok=True)
    (out / 'video.mp4').write_bytes(mp4.read_bytes())
    name = 'Harf Çemberi' if wheel else 'Çapraz Bulmaca'
    clues = '\n'.join(f"{i}. {w['tr']} = ?" for i, w in enumerate(r['asked'], 1))
    head = f"{r['hook']} {'🎡' if wheel else '🧩'}🇩🇪"
    ig = (f"{head}\n\n{clues}\n\nKaç tane bildin? Yorumlara yaz 👇\n📩 Almanca öğrenen arkadaşına gönder, bakalım seni geçebilecek mi?\n\n"
          f"Sen de oyna: getfenek.com → Pratik → {name} 🦊 Her gün 1 tur ücretsiz.\n"
          f"📲 Fenek uygulamasını ücretsiz indir: App Store ve Google Play, link profilde.\n\n" + ' '.join(TAGS))
    (out / 'post.json').write_text(json.dumps({
        'channel': 'Fenek TR', 'title': r['hook'], 'instagram': ig, 'tiktok': f'{head}\n\n' + ' '.join(TAGS[:4] + ['#fyp']),
        'tags': TAGS, 'comment': 'Kaç tane bildin? 5/5 yapan var mı? 👇 Oyun: getfenek.com 🦊 Uygulama (iPhone + Android): link profilde 📲',
        'lang': 'de', 'format': 'bulmaca', 'topic': rid}, ensure_ascii=False, indent=1), encoding='utf-8')
    print(rid, f'{total:.1f} sn', (out / 'video.mp4').stat().st_size // 1024, 'KB')


main(*sys.argv[1:3])
