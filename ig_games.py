"""Günün bot oyunu Reel'i (12-07): content/ig_games/<id>/ sıradaki video → social/ (social-hub 'fenek' 09 UTC yuvası).
KİLİT: oyun getfenek.com'da canlı değilse hiçbir şey paylaşılmaz (reklamı yapılan oyun sitede olmalı). Her video bir kez.
Yeni set: fenek-dil-kursu/tools/wordgames-reels.mjs → tools/game_reel.py"""
import json
import shutil
import sys
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
HIST = HERE / 'ig_history_games.json'
LIVE = 'https://getfenek.com/js/wordgames.js'


def live():
    try:
        q = urllib.request.Request(LIVE, headers={'User-Agent': 'Mozilla/5.0'})
        with urllib.request.urlopen(q, timeout=30) as r:
            return b'function wheelNew' in r.read()
    except Exception as e:  # noqa: BLE001
        print(f'[ig_games] {LIVE}: {e}')
        return False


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
    for f in ('video.mp4', 'post.json'):
        shutil.copy(left[0] / f, out / f)
    if '--no-history' not in sys.argv:
        HIST.write_text(json.dumps(used + [left[0].name], indent=1), encoding='utf-8')
    print(f'[ig_games] {left[0].name} (kalan {len(left) - 1})')


main()
