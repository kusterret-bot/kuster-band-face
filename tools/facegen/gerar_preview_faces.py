#!/usr/bin/env python3
"""Prévias de 3 watch faces novas p/ Xiaomi Smart Band 8 Active (172x320).

Pedido do Everson (2026-12-22): opções de design além da Kuster Minimal
instalada. Só PRÉVIAS de design — nenhum .bin/APK (clima ainda sem slot
conhecido no firmware).

Reutiliza as bases existentes:
- gerar_preview_melhorada.py: supersampling 4x, fontes Noto Sans Display,
  lerp de cores, coração com gradiente/brilho;
- gerar_preview_clima.py: ícone sol+nuvem e clima em pílula.

Widgets em todas (valores de exemplo): data 22/12 + TER, hora 19:32,
clima 28°, passos 8432, batimento 72 bpm, bateria 85%.

Faces:
1. preview-face-vibrante  — gradiente roxo→rosa→laranja, hora grande em
   gradiente ciano→amarelo, widgets em cartões/pílulas de vidro escuro.
2. preview-face-elegante  — fundo escuro profundo, dourado/branco,
   tipografia fina, espaçamento generoso, moldura fina dourada.
3. preview-face-esportiva — anéis de progresso grandes (passos/batimento),
   lima/ciano e laranja/rosa, números condensados fortes, itálico.

Saídas por face: <nome>.png (688x1280, 4x) e <nome>-172.png (172x320,
quantizado RGB565 = fidelidade real da pulseira).
"""
import math
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

import gerar_preview_melhorada as base

HERE = Path(__file__).resolve().parent
SS = base.SS
W, H = 172, 320

FONTS = "/usr/share/fonts/truetype/noto"
DISPLAY_XL = f"{FONTS}/NotoSansDisplay-ExtraLight.ttf"
DISPLAY_LT = f"{FONTS}/NotoSansDisplay-Light.ttf"
DISPLAY_RG = base.DISPLAY_RG
DISPLAY_MD = base.DISPLAY_MD
DISPLAY_SB = base.DISPLAY_SB
DISPLAY_XB = f"{FONTS}/NotoSansDisplay-ExtraBold.ttf"
DISPLAY_BLK = f"{FONTS}/NotoSansDisplay-Black.ttf"
COND_XB_IT = f"{FONTS}/NotoSansDisplay-CondensedExtraBoldItalic.ttf"
COND_BD = f"{FONTS}/NotoSansDisplay-CondensedBold.ttf"
COND_SB = f"{FONTS}/NotoSansDisplay-CondensedSemiBold.ttf"

WHITE = (248, 250, 252)


def S(v):
    return v * SS


def font(path, size):
    return ImageFont.truetype(path, round(size * SS))


def draw(im):
    """Draw com blending alpha (vidro translúcido sobre gradiente)."""
    return ImageDraw.Draw(im, "RGBA")


# ---------------------------------------------------------------- gradientes
def _stops_lut(stops):
    """stops: [(pos0..1, (r,g,b)), ...] -> LUT 256x3 float."""
    xs = np.array([p for p, _ in stops], dtype=np.float64)
    cols = np.array([c for _, c in stops], dtype=np.float64)
    t = np.linspace(0, 1, 256)
    return np.stack([np.interp(t, xs, cols[:, i]) for i in range(3)], axis=1)


def gradient(w, h, stops, direction="diag"):
    """Imagem RGB w x h (pixels reais, já supersampled) com gradiente."""
    if direction == "vert":
        t = np.linspace(0, 1, h)[:, None] * np.ones((1, w))
    elif direction == "horiz":
        t = np.ones((h, 1)) * np.linspace(0, 1, w)[None, :]
    elif direction == "radial":
        yy, xx = np.mgrid[0:h, 0:w]
        t = np.sqrt(((xx - w / 2) / (w * 0.72)) ** 2 +
                    ((yy - h / 2) / (h * 0.62)) ** 2)
        t = np.clip(t, 0, 1)
    else:  # diag: canto sup-esq -> inf-dir
        yy, xx = np.mgrid[0:h, 0:w]
        t = (xx / max(w - 1, 1) * 0.55 + yy / max(h - 1, 1) * 0.45)
    lut = _stops_lut(stops)
    idx = np.clip((t * 255).astype(int), 0, 255)
    return Image.fromarray(lut[idx].astype(np.uint8), "RGB")


def bg_canvas(stops, direction="diag"):
    return gradient(W * SS, H * SS, stops, direction).convert("RGBA")


def glow(im, cx, cy, r, color, alpha):
    layer = Image.new("RGBA", im.size, (0, 0, 0, 0))
    ImageDraw.Draw(layer).ellipse(
        [S(cx - r), S(cy - r), S(cx + r), S(cy + r)], fill=color + (alpha,))
    im.alpha_composite(layer.filter(ImageFilter.GaussianBlur(S(r * 0.55))))


# ------------------------------------------------------------------- formas
def card(im, box, radius, fill, outline=None, width=1, grad_stops=None,
         grad_dir="horiz"):
    """Cartão/pílula arredondado; fill=(r,g,b,a) ou gradiente com alpha."""
    x0, y0, x1, y1 = box
    w, h = round(S(x1 - x0)), round(S(y1 - y0))
    mask = Image.new("L", (w, h), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, w - 1, h - 1], S(radius),
                                           fill=255)
    if grad_stops:
        layer = gradient(w, h, grad_stops, grad_dir).convert("RGBA")
        layer.putalpha(mask.point(lambda a: a * fill[3] // 255))
    else:
        layer = Image.new("RGBA", (w, h), fill)
        layer.putalpha(mask.point(lambda a: a * fill[3] // 255))
    im.alpha_composite(layer, (round(S(x0)), round(S(y0))))
    if outline:
        draw(im).rounded_rectangle(
            [S(x0), S(y0), S(x1) - 1, S(y1) - 1], S(radius),
            outline=outline, width=round(S(width)))


def translucent_polygon(im, pts, fill):
    layer = Image.new("RGBA", im.size, (0, 0, 0, 0))
    ImageDraw.Draw(layer).polygon([(S(x), S(y)) for x, y in pts], fill=fill)
    im.alpha_composite(layer)


def progress_bar(im, box, frac, stops, track=(255, 255, 255, 46)):
    x0, y0, x1, y1 = box
    card(im, box, (y1 - y0) / 2, track)
    if frac > 0:
        card(im, (x0, y0, x0 + max((x1 - x0) * frac, y1 - y0), y1),
             (y1 - y0) / 2, (255, 255, 255, 255), grad_stops=stops)


def ring(im, cx, cy, r, width, frac, stops, track=(32, 46, 68, 255)):
    d = draw(im)
    box = [S(cx - r), S(cy - r), S(cx + r), S(cy + r)]
    d.arc(box, 0, 360, fill=track, width=round(S(width)))
    if frac <= 0:
        return
    sweep = 360 * frac
    seg = 90
    lut = _stops_lut(stops)
    for i in range(seg):
        a0 = -90 + sweep * i / seg
        a1 = -90 + sweep * (i + 1) / seg + 1.2
        col = tuple(int(v) for v in lut[int(255 * i / seg)]) + (255,)
        d.arc(box, a0, a1, fill=col, width=round(S(width)))
    for ang_deg, t in ((-90, 0.0), (-90 + sweep, 1.0)):  # pontas redondas
        ang = math.radians(ang_deg)
        ex, ey = cx + r * math.cos(ang), cy + r * math.sin(ang)
        col = tuple(int(v) for v in lut[int(255 * t)]) + (255,)
        d.ellipse([S(ex - width / 2), S(ey - width / 2),
                   S(ex + width / 2), S(ey + width / 2)], fill=col)


# -------------------------------------------------------------------- texto
def _text_size(d, text, f, tracking):
    widths = [d.textlength(ch, font=f) for ch in text]
    box = d.textbbox((0, 0), text, font=f)
    total = sum(widths) + S(tracking) * (len(text) - 1)
    return widths, total, box


def text(im, xy, s, fpath, size, fill, anchor="mm", tracking=0):
    """anchor: 1ª letra l/m/r, 2ª t/m/b (como PIL), com tracking opcional."""
    d = draw(im)
    f = font(fpath, size)
    if not tracking:
        d.text((S(xy[0]), S(xy[1])), s, font=f, fill=fill, anchor=anchor)
        return
    widths, total, box = _text_size(d, s, f, tracking)
    x = S(xy[0]) - {"l": 0, "m": total / 2, "r": total}[anchor[0]]
    th = box[3] - box[1]
    y = S(xy[1]) - {"t": 0, "m": th / 2, "b": th}[anchor[1]] - box[1]
    for ch, cw in zip(s, widths):
        d.text((x, y), ch, font=f, fill=fill)
        x += cw + S(tracking)


def gradient_text(im, xy, s, fpath, size, stops, tracking=0,
                  shadow=(10, 0, 40, 105)):
    """Texto com gradiente horizontal + sombra suave (hora vibrante)."""
    d = draw(im)
    f = font(fpath, size)
    widths, total, box = _text_size(d, s, f, tracking)
    th = box[3] - box[1]
    x0 = S(xy[0]) - total / 2
    y0 = S(xy[1]) - th / 2 - box[1]
    if shadow:
        sh = Image.new("RGBA", im.size, (0, 0, 0, 0))
        sd = ImageDraw.Draw(sh)
        x = x0
        for ch, cw in zip(s, widths):
            sd.text((x, y0 + S(1.2)), ch, font=f, fill=shadow)
            x += cw + S(tracking)
        im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(S(1.6))))
    mask = Image.new("L", im.size, 0)
    md = ImageDraw.Draw(mask)
    x = x0
    for ch, cw in zip(s, widths):
        md.text((x, y0), ch, font=f, fill=255)
        x += cw + S(tracking)
    grad = gradient(im.width, im.height, stops, "horiz").convert("RGBA")
    grad.putalpha(mask)
    im.alpha_composite(grad)


# ------------------------------------------------------------------- ícones
def icon_sun_cloud(im, cx, cy, scale=1.0, sun=(255, 196, 64),
                   sun_deep=(245, 158, 11), cloud=(240, 247, 255),
                   cloud_sh=(170, 200, 232)):
    """Sol + nuvem (base: gerar_preview_clima.weather_icon), transparente."""
    d = draw(im)
    sx, sy, r = cx - 6 * scale, cy - 4 * scale, 6 * scale
    for a in range(0, 360, 45):
        rad = math.radians(a)
        d.line([S(sx + (r + 1.8 * scale) * math.cos(rad)),
                S(sy + (r + 1.8 * scale) * math.sin(rad)),
                S(sx + (r + 4 * scale) * math.cos(rad)),
                S(sy + (r + 4 * scale) * math.sin(rad))],
               fill=sun + (255,), width=round(S(1.8 * scale)))
    for rr in np.linspace(r, 0.6, 14):
        col = base.lerp(sun_deep, (255, 226, 140), 1 - rr / r)
        d.ellipse([S(sx - rr), S(sy - rr), S(sx + rr), S(sy + rr)],
                  fill=col + (255,))
    # nuvem com gradiente via máscara
    w, h = round(S(34 * scale)), round(S(24 * scale))
    mask = Image.new("L", (w, h), 0)
    md = ImageDraw.Draw(mask)
    md.ellipse([S(2 * scale), S(8 * scale), S(18 * scale), S(22 * scale)],
               fill=255)
    md.ellipse([S(12 * scale), S(4 * scale), S(28 * scale), S(20 * scale)],
               fill=255)
    md.rounded_rectangle([S(1 * scale), S(13 * scale), S(31 * scale),
                          S(23 * scale)], S(5 * scale), fill=255)
    grad = gradient(w, h, [(0, cloud), (1, cloud_sh)], "vert").convert("RGBA")
    grad.putalpha(mask)
    im.alpha_composite(grad, (round(S(cx - 11 * scale)),
                              round(S(cy - 6 * scale))))


def icon_heart(im, cx, cy, size, c_top, c_bottom):
    """Coração com gradiente e brilho (base: gerar_preview_melhorada)."""
    w = h = round(S(size))
    mask = Image.new("L", (w, h), 0)
    d = ImageDraw.Draw(mask)
    ccx, ccy, s = w / 2, h / 2 - S(size * 0.04), S(size * 0.36)
    d.ellipse([ccx - s, ccy - s * 0.78, ccx, ccy + s * 0.30], fill=255)
    d.ellipse([ccx, ccy - s * 0.78, ccx + s, ccy + s * 0.30], fill=255)
    d.polygon([(ccx - s + SS, ccy - s * 0.05), (ccx + s - SS, ccy - s * 0.05),
               (ccx, ccy + s * 1.08)], fill=255)
    grad = gradient(w, h, [(0, c_top), (1, c_bottom)], "vert").convert("RGBA")
    grad.putalpha(mask)
    layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    layer.alpha_composite(grad)
    glowm = Image.new("L", (w, h), 0)
    ImageDraw.Draw(glowm).ellipse(
        [ccx - s * 0.72, ccy - s * 0.62, ccx - s * 0.18, ccy - s * 0.18],
        fill=100)
    white = Image.new("RGBA", (w, h), (255, 255, 255, 255))
    white.putalpha(glowm.filter(ImageFilter.GaussianBlur(S(size * 0.09))))
    layer.alpha_composite(white)
    im.alpha_composite(layer, (round(S(cx - size / 2)),
                               round(S(cy - size / 2))))


def icon_steps(im, cx, cy, size, color):
    """Duas pegadas inclinadas (sola + calcanhar)."""
    for dx, dy, ang in ((-size * 0.20, -size * 0.16, -14),
                        (size * 0.20, size * 0.18, -14)):
        w = h = round(S(size * 0.62))
        layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        d = ImageDraw.Draw(layer)
        d.ellipse([w * 0.30, h * 0.04, w * 0.70, h * 0.62],
                  fill=color + (255,))
        d.ellipse([w * 0.36, h * 0.68, w * 0.64, h * 0.96],
                  fill=color + (255,))
        layer = layer.rotate(ang, resample=Image.BICUBIC, expand=True)
        im.alpha_composite(layer, (round(S(cx + dx) - layer.width / 2),
                                   round(S(cy + dy) - layer.height / 2)))


def icon_bolt(im, cx, cy, size, color):
    d = draw(im)
    pts = [(0.08, -0.5), (-0.30, 0.08), (-0.02, 0.08), (-0.12, 0.5),
           (0.32, -0.10), (0.02, -0.10)]
    d.polygon([(S(cx + px * size), S(cy + py * size)) for px, py in pts],
              fill=color + (255,))


def icon_battery(im, cx, cy, w, h, frac, color, fill_color):
    d = draw(im)
    d.rounded_rectangle([S(cx - w / 2), S(cy - h / 2), S(cx + w / 2 - 3),
                         S(cy + h / 2)], S(3), outline=color + (255,),
                        width=round(S(1.4)))
    d.rounded_rectangle([S(cx + w / 2 - 2), S(cy - h / 4), S(cx + w / 2),
                         S(cy + h / 4)], S(1.5), fill=color + (255,))
    inner_w = (w - 7) * frac
    d.rounded_rectangle([S(cx - w / 2 + 2), S(cy - h / 2 + 2),
                         S(cx - w / 2 + 2 + inner_w), S(cy + h / 2 - 2)],
                        S(2), fill=fill_color + (255,))


# ------------------------------------------------------------- face vibrante
def face_vibrante():
    im = bg_canvas([(0, (43, 6, 110)), (0.42, (168, 24, 150)),
                    (0.72, (238, 62, 110)), (1, (255, 122, 24))])
    glow(im, 158, 34, 62, (0, 220, 255), 90)
    glow(im, 8, 300, 70, (255, 214, 0), 80)
    glow(im, 170, 210, 55, (255, 0, 170), 70)
    # faixas diagonais de luz
    for off, alpha in ((-30, 30), (2, 20)):
        translucent_polygon(im, [(96 + off, 0), (112 + off, 0),
                                 (56 + off, H), (40 + off, H)],
                            (255, 255, 255, alpha))

    glass = (24, 8, 56, 168)
    glass_line = (235, 225, 255, 255)
    # data + dia da semana
    card(im, (10, 12, 84, 39), 13, glass, glass_line)
    text(im, (47, 26), "22/12", DISPLAY_SB, 15, WHITE + (255,), tracking=0.5)
    card(im, (92, 12, 162, 39), 13, (255, 214, 0, 235))
    text(im, (127, 26), "TER", DISPLAY_XB, 14, (74, 20, 110, 255), tracking=2)

    # hora grande em gradiente
    gradient_text(im, (86, 84), "19:32", DISPLAY_BLK, 57,
                  [(0.08, (0, 229, 255)), (0.42, (255, 255, 255)),
                   (0.68, (255, 240, 170)), (0.95, (255, 196, 0))])
    card(im, (38, 116, 134, 121), 2.5, (255, 255, 255, 255),
         grad_stops=[(0, (0, 229, 255)), (0.35, (0, 255, 170)),
                     (0.65, (255, 214, 0)), (1, (255, 64, 160))])

    # clima em pílula
    card(im, (34, 131, 138, 163), 16, glass, glass_line)
    icon_sun_cloud(im, 62, 145, 0.86)
    text(im, (104, 148), "28°", DISPLAY_XB, 21, (255, 236, 170, 255))

    # cartões passos / batimento
    card(im, (10, 173, 82, 237), 16, glass, (0, 229, 255, 255))
    text(im, (19, 186), "PASSOS", DISPLAY_SB, 8.5, (140, 240, 255, 255),
         anchor="lm", tracking=1.2)
    icon_steps(im, 68, 186, 17, (0, 229, 255))
    text(im, (46, 208), "8432", DISPLAY_XB, 22, WHITE + (255,))
    progress_bar(im, (19, 224, 73, 230), 0.84,
                 [(0, (0, 180, 255)), (1, (0, 255, 190))])

    card(im, (90, 173, 162, 237), 16, glass, (255, 110, 170, 255))
    text(im, (99, 186), "PULSO", DISPLAY_SB, 8.5, (255, 180, 205, 255),
         anchor="lm", tracking=1.2)
    icon_heart(im, 148, 186, 16, (255, 170, 190), (255, 64, 110))
    text(im, (114, 208), "72", DISPLAY_XB, 22, WHITE + (255,))
    text(im, (133, 212), "bpm", DISPLAY_MD, 10.5, (255, 200, 220, 255),
         anchor="lm")
    progress_bar(im, (99, 224, 153, 230), 0.62,
                 [(0, (255, 140, 60)), (1, (255, 64, 140))])

    # bateria
    card(im, (10, 247, 162, 281), 17, glass, glass_line)
    icon_bolt(im, 28, 264, 19, (255, 214, 0))
    progress_bar(im, (42, 259, 116, 269), 0.85,
                 [(0, (0, 230, 140)), (1, (190, 255, 60))],
                 track=(255, 255, 255, 60))
    text(im, (140, 265), "85%", DISPLAY_XB, 16, WHITE + (255,))

    text(im, (86, 300), "KUSTER GAMES", DISPLAY_SB, 9,
         (255, 255, 255, 205), tracking=3.4)
    return im


# ------------------------------------------------------------- face elegante
def face_elegante():
    im = bg_canvas([(0, (21, 23, 31)), (0.55, (10, 11, 17)),
                    (1, (4, 5, 8))], "radial")
    gold = (212, 175, 105)
    champagne = (240, 222, 180)
    soft = (232, 234, 240)
    muted = (150, 152, 165)

    d = draw(im)
    # moldura fina dourada + cantos reforçados
    d.rounded_rectangle([S(7), S(7), S(W - 8), S(H - 8)], S(18),
                        outline=(148, 124, 74, 255), width=SS)
    for cx, cy, a0 in ((25, 25, 180), (147, 25, 270), (147, 295, 0),
                       (25, 295, 90)):
        d.arc([S(cx - 18), S(cy - 18), S(cx + 18), S(cy + 18)], a0, a0 + 90,
              fill=gold + (255,), width=round(S(1.6)))

    text(im, (86, 34), "TER · 22/12", DISPLAY_RG, 13.5,
         champagne + (255,), tracking=3)
    # divisor com losango central
    for x0, x1 in ((34, 76), (96, 138)):
        d.line([S(x0), S(54), S(x1), S(54)], fill=(138, 114, 68, 255), width=SS)
    d.polygon([(S(86), S(50)), (S(90), S(54)), (S(86), S(58)),
               (S(82), S(54))], fill=gold + (255,))

    # hora fina, branco -> champanhe
    gradient_text(im, (86, 104), "19:32", DISPLAY_XL, 60,
                  [(0.15, (255, 255, 255)), (0.85, champagne)],
                  tracking=1, shadow=(0, 0, 0, 120))

    # clima discreto com filetes laterais
    for x0, x1 in ((26, 50), (122, 146)):
        d.line([S(x0), S(160), S(x1), S(160)], fill=(128, 106, 64, 255), width=SS)
    icon_sun_cloud(im, 66, 159, 0.82, sun=(232, 196, 120),
                   sun_deep=(196, 152, 76), cloud=(244, 240, 232),
                   cloud_sh=(196, 190, 175))
    text(im, (104, 161), "28°", DISPLAY_LT, 21, champagne + (255,))

    d.line([S(34), S(192), S(138), S(192)], fill=(112, 92, 56, 255), width=SS)

    # três colunas: passos / batimento / bateria
    cols = [(36, "8432", "PASSOS"), (86, "72", "BPM"), (136, "85%", "BATERIA")]
    icon_steps(im, 36, 216, 21, gold)
    icon_heart(im, 86, 216, 20, (240, 214, 160), (196, 152, 76))
    icon_battery(im, 136, 216, 30, 15, 0.85, gold, champagne)
    for i, (cx, value, label) in enumerate(cols):
        text(im, (cx, 244), value, DISPLAY_MD, 18, soft + (255,),
             tracking=0.5)
        text(im, (cx, 265), label, DISPLAY_RG, 8, muted + (255,),
             tracking=1.8)
        if i < 2:
            d.line([S(cx + 25), S(208), S(cx + 25), S(268)],
                   fill=(78, 66, 44, 255), width=SS)

    text(im, (86, 296), "KUSTER", DISPLAY_RG, 9.5, (186, 154, 96, 255),
         tracking=5)
    return im


# ------------------------------------------------------------ face esportiva
def face_esportiva():
    im = bg_canvas([(0, (10, 18, 34)), (0.6, (5, 10, 20)),
                    (1, (2, 4, 10))], "vert")
    lime = (163, 255, 18)
    cyan = (0, 220, 255)
    orange = (255, 140, 0)
    pink = (255, 45, 120)

    d = draw(im)
    # três cortes diagonais entre a data e o TER (sem tocar hora/widgets)
    for i, col in enumerate((lime, cyan, pink)):
        x = 76 + i * 11
        translucent_polygon(im, [(x + 12, 4), (x + 18, 4), (x, 40),
                                 (x - 6, 40)], col + (215,))
    # acento no canto inferior esquerdo, abaixo da barra de bateria
    for i, col in enumerate((cyan, lime)):
        x = 2 + i * 10
        translucent_polygon(im, [(x, H), (x + 6, H), (x + 18, H - 26),
                                 (x + 12, H - 26)], col + (150,))
    # grade de pontos sutil
    for gy in range(150, 250, 14):
        for gx in range(10, 166, 14):
            d.ellipse([S(gx), S(gy), S(gx) + SS, S(gy) + SS],
                      fill=(36, 56, 86, 255))

    # data + dia da semana
    text(im, (12, 24), "22/12", COND_SB, 17, WHITE + (255,), anchor="lm",
         tracking=0.5)
    card(im, (112, 12, 160, 37), 8, (163, 255, 18, 26), lime + (255,),
         width=1.3)
    text(im, (136, 25), "TER", COND_XB_IT, 15, lime + (255,), tracking=1.5)

    # hora forte condensada itálica, dois-pontos lima (partes medidas)
    f_time = font(COND_XB_IT, 62)
    widths = {p: draw(im).textlength(p, font=f_time) / SS
              for p in ("19", ":", "32")}
    x = 86 - (sum(widths.values()) + 4) / 2
    for part, col in (("19", None), (":", lime), ("32", None)):
        cx = x + widths[part] / 2
        if col:
            text(im, (cx, 74), part, COND_XB_IT, 58, col + (255,))
        else:
            gradient_text(im, (cx, 76), part, COND_XB_IT, 62,
                          [(0, (255, 255, 255)), (1, (210, 235, 255))],
                          shadow=(0, 0, 0, 130))
        x += widths[part] + 2
    # sublinhado de velocidade
    card(im, (14, 108, 104, 113), 2.5, (255, 255, 255, 255),
         grad_stops=[(0, lime), (1, cyan)])
    card(im, (110, 108, 132, 113), 2.5, pink + (255,))

    # clima em faixa
    card(im, (10, 122, 162, 152), 10, (16, 28, 48, 225),
         (90, 140, 200, 255))
    icon_sun_cloud(im, 36, 135, 0.84)
    text(im, (74, 138), "28°", COND_XB_IT, 22, (255, 224, 130, 255))
    text(im, (150, 138), "CLIMA", COND_SB, 10, (150, 175, 205, 255),
         anchor="rm", tracking=2)

    # anéis grandes: passos (lima->ciano) e batimento (laranja->rosa)
    ring(im, 46, 203, 35, 8, 0.84, [(0, lime), (1, cyan)])
    icon_steps(im, 46, 183, 19, lime)
    text(im, (46, 204), "8432", COND_BD, 20, WHITE + (255,))
    text(im, (46, 220), "PASSOS", COND_SB, 8.5, (170, 230, 160, 255),
         tracking=1.6)

    ring(im, 126, 203, 35, 8, 0.62, [(0, orange), (1, pink)])
    icon_heart(im, 126, 183, 17, (255, 170, 190), pink)
    text(im, (126, 204), "72", COND_BD, 24, WHITE + (255,))
    text(im, (126, 220), "BPM", COND_SB, 8.5, (255, 180, 200, 255),
         tracking=1.6)

    # bateria
    icon_bolt(im, 17, 262, 16, lime)
    text(im, (27, 262), "BATERIA", COND_SB, 10.5, (170, 195, 220, 255),
         anchor="lm", tracking=2)
    text(im, (160, 262), "85%", COND_XB_IT, 17, WHITE + (255,), anchor="rm")
    progress_bar(im, (12, 274, 160, 284), 0.85,
                 [(0, (0, 220, 140)), (1, lime)],
                 track=(40, 58, 84, 255))
    # marcas de escala sob a barra
    for i in range(11):
        x = 12 + i * 14.8
        d.line([S(x), S(288), S(x), S(292)], fill=(110, 140, 175, 255),
               width=SS)

    text(im, (86, 306), "KUSTER SPORT", COND_SB, 9.5,
         (150, 175, 205, 255), tracking=3)
    return im


# -------------------------------------------------------------------- saída
def quantize565(im):
    """RGB565 = fidelidade real da pulseira (igual às prévias anteriores)."""
    a = np.asarray(im.convert("RGB")).astype(np.uint16)
    a[..., 0] = (a[..., 0] >> 3) * 255 // 31
    a[..., 1] = (a[..., 1] >> 2) * 255 // 63
    a[..., 2] = (a[..., 2] >> 3) * 255 // 31
    return Image.fromarray(a.astype(np.uint8), "RGB")


def save_face(name, im):
    face = quantize565(im.resize((W, H), Image.LANCZOS))
    face.save(HERE / f"{name}-172.png")
    face.resize((W * 4, H * 4), Image.LANCZOS).save(HERE / f"{name}.png")
    print(f"{name}.png (688x1280) + {name}-172.png (172x320 RGB565)")


def main():
    save_face("preview-face-vibrante", face_vibrante())
    save_face("preview-face-elegante", face_elegante())
    save_face("preview-face-esportiva", face_esportiva())


if __name__ == "__main__":
    main()
