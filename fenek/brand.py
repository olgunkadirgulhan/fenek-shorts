"""Marka şeridi (12-16, kullanıcı kararı): her karede getfenek.com + App Store/Google Play logosu; kapanışta takip et + indir.
Şerit y=1520'de: Instagram açıklama/kullanıcı adı alanı ~1610'dan sonra başlar, daha aşağısı uygulamada görünmez."""
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent.parent
FONT_B = str(HERE / 'fonts' / 'Poppins-ExtraBold.ttf')
FONT_S = str(HERE / 'fonts' / 'Poppins-SemiBold.ttf')
SITE = 'getfenek.com'
INK, WHITE = (30, 27, 46), (255, 255, 255)
STRIP_Y, STRIP_H, STRIP_W = 1520, 88, 640


def icon(name, size):
    return Image.open(HERE / 'brand' / f'{name}.png').convert('RGBA').resize((size, size), Image.LANCZOS)


def strip():
    """Tilki + getfenek.com | App Store + Google Play logosu (RGBA, STRIP_W x STRIP_H)."""
    im = Image.new('RGBA', (STRIP_W, STRIP_H), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((0, 0, STRIP_W - 1, STRIP_H - 1), STRIP_H // 2, fill=INK + (255,))
    n = 68
    fox = Image.open(HERE / 'channel' / 'profil_fenek_1080.png').convert('RGBA').resize((n, n), Image.LANCZOS)
    m = Image.new('L', (n * 4, n * 4), 0)
    ImageDraw.Draw(m).ellipse((0, 0, n * 4 - 1, n * 4 - 1), fill=255)
    im.paste(fox, (10, 10), m.resize((n, n), Image.LANCZOS))
    d.text((98, STRIP_H // 2), SITE, font=ImageFont.truetype(FONT_B, 44), fill=WHITE, anchor='lm')
    d.line((474, 22, 474, STRIP_H - 22), fill=(110, 104, 135), width=3)
    for name, x in (('apple', 500), ('play', 566)):
        ic = icon(name, 46)
        im.paste(ic, (x, (STRIP_H - 46) // 2), ic)
    return im


def badge(store, w=400, h=120):
    """Siyah mağaza düğmesi: 'apple' → App Store, 'play' → Google Play."""
    im = Image.new('RGBA', (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((0, 0, w - 1, h - 1), 28, fill=(0, 0, 0, 255))
    ic = icon(store, 62)
    im.paste(ic, (30, (h - 62) // 2), ic)
    top, name = (('iPhone · iPad', 'App Store') if store == 'apple' else ('Android', 'Google Play'))
    d.text((112, 38), top, font=ImageFont.truetype(FONT_S, 25), fill=(215, 215, 220), anchor='lm')
    d.text((112, 76), name, font=ImageFont.truetype(FONT_B, 40), fill=WHITE, anchor='lm')
    return im
