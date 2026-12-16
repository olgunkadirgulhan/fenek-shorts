"""Günün bot oyunu Reel'i (12-07): content/ig_games/<id>/ sıradaki video → social/ (social-hub 'fenek' 09 UTC yuvası).
KİLİT: oyun getfenek.com'da canlı değilse hiçbir şey paylaşılmaz (reklamı yapılan oyun sitede olmalı). Her video bir kez.
Yeni set: fenek-dil-kursu/tools/wordgames-reels.mjs → tools/game_reel.py"""
import json
import re
import shutil
import subprocess
import sys
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
HIST = HERE / 'ig_history_games.json'
OLD_OUTRO = 6.4   # hazır videoların sonundaki eski kapanış (20 videoda ölçüldü: 6,3–6,4 sn)
LIVE = 'https://getfenek.com/js/wordgames.js'


def live():
    try:
        q = urllib.request.Request(LIVE, headers={'User-Agent': 'Mozilla/5.0'})
        with urllib.request.urlopen(q, timeout=30) as r:
            return b'function wheelNew' in r.read()
    except Exception as e:  # noqa: BLE001
        print(f'[ig_games] {LIVE}: {e}')
        return False


def brand(src, dst):
    """12-16: her karede site adresi + mağaza logoları; son 6,4 sn'lik eski kapanış yerine 'takip et + indir' kartı."""
    try:
        import ig_en
        m = re.search(r'Duration: (\d+):(\d+):([\d.]+)', subprocess.run(['ffmpeg', '-i', str(src)], capture_output=True, text=True).stderr)
        dur = int(m[1]) * 3600 + int(m[2]) * 60 + float(m[3])
    except Exception as e:  # noqa: BLE001
        print(f'::warning::marka şeridi atlandı: {e}')
        shutil.copy(src, dst)
        return
    ig_en.brand_clip(src, dst, dur - OLD_OUTRO, 'Oyunu getfenek.com’da oyna!',
                     "Sıra sende! Oyunu getfenek nokta com'da oyna. Takip et, Fenek uygulamasını ücretsiz indir.",
                     ((1080 - 640) // 2, 1650))


def main():
    if not live():
        print('[ig_games] oyun sitede canlı değil → paylaşım yok'); return
    used = json.loads(HIST.read_text(encoding='utf-8')) if HIST.exists() else []
    left = [p.parent for p in sorted((HERE / 'content' / 'ig_games').glob('*/post.json')) if p.parent.name not in used]
    if not left:
        print('::warning::oyun Reels bitti, yeni set üret'); return
    if len(left) <= 4:
        print(f'::warning::{len(left)} oyun Reel kaldı, yeni set üret')
    out = HERE / 'social'
    out.mkdir(exist_ok=True)
    shutil.copy(left[0] / 'post.json', out / 'post.json')
    brand(left[0] / 'video.mp4', out / 'video.mp4')
    if '--no-history' not in sys.argv:
        HIST.write_text(json.dumps(used + [left[0].name], indent=1), encoding='utf-8')
    print(f'[ig_games] {left[0].name} (kalan {len(left) - 1})')


main()
