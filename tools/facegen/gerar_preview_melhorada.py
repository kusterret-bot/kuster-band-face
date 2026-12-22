#!/usr/bin/env python3
"""Prévia melhorada da Kuster Minimal (pedido do Everson 2026-12-22:
interface "muito pixelada", desenho um pouco mais bonito).

Mesma geometria/slots/tamanhos de célula do packer.py (instalável depois
no formato V sem mudar o manifest), com:
- supersampling 4x + downscale LANCZOS em tudo (anti-aliasing suave);
- tipografia Noto Sans Display (SemiBold/Medium) no lugar da DejaVu;
- ícones refinados: anel de passos com gradiente e pegadas suaves,
  coração preenchido com gradiente e brilho, bateria arredondada;
- divisor com fade nas pontas, dois-pontos arredondados, "TER" em pílula;
- data em dia/mês (22/12) na prévia — na face instalada os slots
  265/295 renderam mês/dia; a inversão é só trocar as posições x
  dos dois slots no packer (aguardando aprovação do Everson).

Saídas: assets-melhorada/*.png (células nos tamanhos dos slots),
preview-melhorada-172.png (172x320) e preview-melhorada.png (4x).
NÃO gera .bin/APK: prévia para aprovação primeiro (regra do Everson).
"""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageFilter

HERE = Path(__file__).resolve().parent
OUT = HERE / "assets-melhorada"
OUT.mkdir(exist_ok=True)
SS = 4  # supersampling

DISPLAY_SB = "/usr/share/fonts/truetype/noto/NotoSansDisplay-SemiBold.ttf"
DISPLAY_MD = "/usr/share/fonts/truetype/noto/NotoSansDisplay-Medium.ttf"
DISPLAY_RG = "/usr/share/fonts/truetype/noto/NotoSansDisplay-Regular.ttf"

WHITE = (248, 250, 252)
SOFT = (203, 213, 225)
MUTED = (128, 140, 155)
BLUE = (96, 180, 255)
BLUE_DEEP = (37, 99, 235)
RED = (255, 84, 112)
PINK = (255, 140, 160)
GREEN = (74, 222, 160)
GREEN_DEEP = (22, 163, 120)


def font(path, size):
    return ImageFont.truetype(path, size * SS)


def canvas(w, h):
    return Image.new("RGB", (w * SS, h * SS), (0, 0, 0))


def finish(im, w, h):
    return im.resize((w, h), Image.LANCZOS)


def text_cell(w, h, text, fpath, size, color, dy=0, tracking=0):
    im = canvas(w, h)
    d = ImageDraw.Draw(im)
    f = font(fpath, size)
    if tracking:
        widths = [d.textlength(ch, font=f) for ch in text]
        total = sum(widths) + tracking * SS * (len(text) - 1)
        box = d.textbbox((0, 0), text, font=f)
        x = (w * SS - total) / 2
        y = (h * SS - (box[3] - box[1])) / 2 - box[1] + dy * SS
        for ch, cw in zip(text, widths):
            d.text((x, y), ch, font=f, fill=color)
            x += cw + tracking * SS
    else:
        box = d.textbbox((0, 0), text, font=f)
        tw, th = box[2] - box[0], box[3] - box[1]
        d.text(((w * SS - tw) / 2 - box[0],
                (h * SS - th) / 2 - box[1] + dy * SS),
               text, font=f, fill=color)
    return finish(im, w, h)


def digit_array(w, h, size, color=WHITE, fpath=DISPLAY_SB):
    return [text_cell(w, h, str(d), fpath, size, color) for d in range(10)]


def lerp(a, b, t):
    return tuple(round(a[i] + (b[i] - a[i]) * t) for i in range(3))


def ring_array(size=36, steps=11):
    """Anel de progresso com gradiente azul e pegadas suaves no centro."""
    imgs = []
    for k in range(steps):
        im = canvas(size, size)
        d = ImageDraw.Draw(im)
        box = [3 * SS, 3 * SS, (size - 4) * SS, (size - 4) * SS]
        d.arc(box, 0, 360, fill=(24, 42, 66), width=4 * SS)
        if k:
            sweep = 360 * k / (steps - 1)
            seg = 72
            for i in range(seg):
                a0 = -90 + sweep * i / seg
                a1 = -90 + sweep * (i + 1) / seg + 1.5
                d.arc(box, a0, a1, fill=lerp(BLUE_DEEP, BLUE, i / seg),
                      width=4 * SS)
            # ponta arredondada do arco
            import math
            ang = math.radians(-90 + sweep)
            cx = cy = size * SS / 2
            r = (size / 2 - 3.5) * SS
            ex, ey = cx + r * math.cos(ang), cy + r * math.sin(ang)
            d.ellipse([ex - 1.9 * SS, ey - 1.9 * SS, ex + 1.9 * SS, ey + 1.9 * SS],
                      fill=BLUE)
        # pegadas: duas solas suaves desencontradas
        for (x, y) in ((14, 12.5), (20, 21.5)):
            d.ellipse([(x - 2.4) * SS, (y - 4.6) * SS,
                       (x + 2.4) * SS, (y + 4.6) * SS], fill=BLUE)
            d.ellipse([(x - 1.8) * SS, (y + 4.8) * SS,
                       (x + 1.8) * SS, (y + 7.4) * SS], fill=BLUE)
        imgs.append(finish(im, size, size))
    return imgs


def battery_bar_array(w=48, h=8, steps=11):
    imgs = []
    for k in range(steps):
        im = canvas(w, h)
        d = ImageDraw.Draw(im)
        d.rounded_rectangle([0, SS, (w - 1) * SS, (h - 2) * SS],
                            3 * SS, outline=(71, 85, 105), width=SS)
        d.rounded_rectangle([(w - 2) * SS, 3 * SS, (w - 1) * SS, 5 * SS],
                            SS, fill=(71, 85, 105))  # terminal
        if k:
            fill_w = max(4, round((w - 5) * k / (steps - 1)))
            for x in range(fill_w):
                col = lerp(GREEN_DEEP, GREEN, x / max(fill_w - 1, 1))
                d.line([(2 + x) * SS, 2.4 * SS, (2 + x) * SS, (h - 3.4) * SS],
                       fill=col, width=SS)
            d.rounded_rectangle([2 * SS, 2.4 * SS, (1 + fill_w) * SS,
                                 (h - 3.4) * SS], 2 * SS,
                                outline=GREEN, width=1)
        imgs.append(finish(im, w, h))
    return imgs


def heart_img(w=36, h=36):
    """Coração preenchido com gradiente vertical e brilho, supersampled."""
    im = canvas(w, h)
    mask = Image.new("L", (w * SS, h * SS), 0)
    d = ImageDraw.Draw(mask)
    cx, cy, s = w * SS / 2, h * SS / 2 - SS, 12.5 * SS
    d.ellipse([cx - s, cy - s * 0.78, cx, cy + s * 0.30], fill=255)
    d.ellipse([cx, cy - s * 0.78, cx + s, cy + s * 0.30], fill=255)
    d.polygon([(cx - s + SS, cy - s * 0.05), (cx + s - SS, cy - s * 0.05),
               (cx, cy + s * 1.05)], fill=255)
    grad = Image.new("RGB", (w * SS, h * SS))
    gd = ImageDraw.Draw(grad)
    for y in range(h * SS):
        gd.line([0, y, w * SS, y], fill=lerp(PINK, RED, y / (h * SS)))
    im.paste(grad, (0, 0), mask)
    # brilho suave no lobo esquerdo
    glow = Image.new("L", (w * SS, h * SS), 0)
    ImageDraw.Draw(glow).ellipse(
        [cx - s * 0.72, cy - s * 0.62, cx - s * 0.18, cy - s * 0.18],
        fill=110)
    glow = glow.filter(ImageFilter.GaussianBlur(3 * SS))
    white = Image.new("RGB", (w * SS, h * SS), (255, 255, 255))
    im.paste(white, (0, 0), glow)
    return finish(im, w, h)


def weekday_cell(text):
    """Dia da semana em pílula discreta azul-escura."""
    w, h = 44, 18
    im = canvas(w, h)
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([SS, SS, (w - 2) * SS, (h - 2) * SS], 8 * SS,
                        fill=(13, 32, 54), outline=(30, 64, 110), width=SS)
    f = font(DISPLAY_SB, 11)
    widths = [d.textlength(ch, font=f) for ch in text]
    total = sum(widths) + SS * (len(text) - 1)
    box = d.textbbox((0, 0), text, font=f)
    x = (w * SS - total) / 2
    y = (h * SS - (box[3] - box[1])) / 2 - box[1]
    for ch, cw in zip(text, widths):
        d.text((x, y), ch, font=f, fill=BLUE)
        x += cw + SS
    return finish(im, w, h)


def background():
    """Fundo 172x320: dois-pontos, divisor com fade, coração, bpm."""
    W, H = 172, 320
    im = canvas(W, H)
    d = ImageDraw.Draw(im)
    for cy in (80, 98):  # hora em y=62..110, centro x=86
        d.ellipse([(86 - 3.2) * SS, (cy - 3.2) * SS,
                   (86 + 3.2) * SS, (cy + 3.2) * SS], fill=SOFT)
    # divisor com fade nas pontas
    for x in range(26, 147):
        t = 1 - abs(x - 86) / 60
        col = lerp((10, 13, 18), (100, 116, 139), max(t, 0) ** 1.5)
        d.line([x * SS, 132 * SS, x * SS, 132 * SS + SS - 1], fill=col)
    im = finish(im, W, H)
    im.paste(heart_img(), (30, 201))  # centro ~ (48, 219), como antes
    bpm = text_cell(30, 16, "bpm", DISPLAY_MD, 11, MUTED)
    im.paste(bpm, (118, 214))
    return im


def build_arrays():
    weekday = [weekday_cell(t) for t in
               ("SEG", "TER", "QUA", "QUI", "SEX", "SAB", "DOM")] * 3
    return {
        "weekday": weekday,                                    # 44x18 cnt21
        "date_digits": digit_array(10, 18, 14, SOFT, DISPLAY_MD),
        "date_sep": [text_cell(6, 18, "/", DISPLAY_RG, 13, MUTED)],
        "time_digits": digit_array(32, 48, 42),                # 32x48 cnt10
        "steps_ring": ring_array(36),                          # 36x36 cnt11
        "small_digits": digit_array(14, 22, 19),               # 14x22 cnt10
        "heart_dash": [text_cell(42, 22, "--", DISPLAY_SB, 17, MUTED)],
        "battery_bar": battery_bar_array(),                    # 48x8 cnt11
        "battery_digits": digit_array(10, 16, 13, SOFT, DISPLAY_MD),
        "percent": [text_cell(12, 16, "%", DISPLAY_MD, 12, MUTED)],
    }


# mesmas posições do packer.py (LAYOUT), exceto data dia/mês:
# slot 265 (x=38) é o MÊS e 295 (x=64) é o DIA no firmware
# (foto instalada: 12/22); para 22/12 trocam-se os x dos slots.
def compose(bg, arrays):
    im = bg.copy()

    def put(name, idx, x, y):
        im.paste(arrays[name][idx], (x, y))

    def put_number(name, value, x, y, places):
        s = str(value).rjust(places)
        w = arrays[name][0].width
        for i, ch in enumerate(s):
            if ch != " ":
                put(name, int(ch), x + i * w, y)

    put_number("date_digits", 22, 38, 24, 2)   # dia (slot 295 movido)
    put("date_sep", 0, 58, 24)
    put_number("date_digits", 12, 64, 24, 2)   # mês (slot 265 movido)
    put("weekday", 1, 90, 24)                  # TER
    for x, digit in ((10, 1), (44, 9), (96, 3), (130, 2)):
        put("time_digits", digit, x, 62)       # 19:32
    put("steps_ring", 8, 30, 148)
    put_number("small_digits", 8432, 76, 155, 5)
    put_number("small_digits", 72, 76, 208, 3)
    put("battery_bar", 9, 34, 269)
    put_number("battery_digits", 85, 90, 265, 3)
    put("percent", 0, 122, 265)
    return im


def main():
    arrays = build_arrays()
    for name, imgs in arrays.items():
        for i, im in enumerate(imgs):
            im.save(OUT / f"{name}_{i}.png")
    bg = background()
    bg.save(OUT / "background.png")
    face = compose(bg, arrays)
    # fidelidade: quantiza para RGB565 (formato real da pulseira)
    face = face.convert('RGB')
    px = face.load()
    for y in range(face.height):
        for x in range(face.width):
            r, g, b = px[x, y]
            px[x, y] = ((r >> 3) * 255 // 31, (g >> 2) * 255 // 63,
                        (b >> 3) * 255 // 31)
    face.save(HERE / "preview-melhorada-172.png")
    face.resize((172 * 4, 320 * 4), Image.LANCZOS).save(
        HERE / "preview-melhorada.png")
    print("prévia:", HERE / "preview-melhorada.png", "(688x1280)")
    print("prévia 1x:", HERE / "preview-melhorada-172.png", "(172x320)")
    print("assets:", OUT, f"({sum(len(v) for v in arrays.values())} células)")


if __name__ == "__main__":
    main()
