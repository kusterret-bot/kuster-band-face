#!/usr/bin/env python3
"""Faces aprovadas pelo Everson (2026-12-22) no formato V confirmado.

Gera 4 faces (blob cru 535.200 B + CRCNew32 anexado = 535.204 B):
  - Kuster Minimal Melhorada (base gerar_preview_melhorada/clima)
  - Kuster Vibrante / Elegante / Esportiva (base gerar_preview_faces)

Data em dia/mes: slot 295 = DIA (esquerda), slot 265 = MES (direita)
— na face instalada os slots renderam mes/dia (12/22), entao as
posicoes x foram trocadas.

CLIMA: slot dinamico ainda desconhecido no firmware. A pilula de
clima entra como elemento visual estatico no fundo com icone +
"--°" (sem numero fixo enganoso): a temperatura NAO atualiza ate
descobrirmos o slot/canal de clima.

Celulas dinamicas sao opacas (RGB565 sem alfa): cada array e
desenhado sobre o recorte do proprio fundo na posicao do slot,
para casar com gradientes/cartoes. Slots extras do original
(AM/PM 385, segundos 476/489, calorias 671/723) entram como
recortes do fundo (invisiveis), mantendo os 20 slots da v2 que
instalou. ID/nome/bloco global = Complex (como na face instalada).
"""
import hashlib
import math
import shutil
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import gerar_preview_clima as clima  # noqa: E402
import gerar_preview_faces as gf  # noqa: E402
import gerar_preview_melhorada as base  # noqa: E402
import packer  # noqa: E402
from manifest_study import scan_entries  # noqa: E402
from packer_v7 import crc_new32  # noqa: E402
from PIL import Image, ImageDraw, ImageFont  # noqa: E402

HERE = Path(__file__).resolve().parent
ASSETS = HERE / "app/app/src/main/assets"
SS = 4
W, H = 172, 320
TARGET_BLOB = 535200
WEEKDAYS = ("SEG", "TER", "QUA", "QUI", "SEX", "SAB", "DOM")


# ---------------------------------------------------------------- helpers
def finish(im, w, h):
    return im.resize((w, h), Image.LANCZOS).convert("RGB")


def patch(bg, x, y, w, h):
    return bg.crop((x, y, x + w, y + h)).copy()


def text_on(patch_im, text, fpath, size, color, tracking=0):
    """Texto centrado sobre recorte do fundo (supersampled)."""
    w, h = patch_im.size
    im = patch_im.resize((w * SS, h * SS), Image.LANCZOS).convert("RGBA")
    d = ImageDraw.Draw(im)
    f = ImageFont.truetype(fpath, round(size * SS))
    if tracking:
        widths = [d.textlength(ch, font=f) for ch in text]
        total = sum(widths) + tracking * SS * (len(text) - 1)
        box = d.textbbox((0, 0), text, font=f)
        x = (w * SS - total) / 2
        y = (h * SS - (box[3] - box[1])) / 2 - box[1]
        for ch, cw in zip(text, widths):
            d.text((x, y), ch, font=f, fill=color + (255,))
            x += cw + tracking * SS
    else:
        d.text((w * SS / 2, h * SS / 2), text, font=f,
               fill=color + (255,), anchor="mm")
    return finish(im, w, h)


def digit_array(bg, x, y, w, h, fpath, size, color, tracking=0):
    p = patch(bg, x, y, w, h)
    return [text_on(p, str(d), fpath, size, color, tracking)
            for d in range(10)]


def weekday_array(bg, x, y, w, h, fpath, size, color, tracking=1,
                  pill=None, pill_outline=None):
    p = patch(bg, x, y, w, h)
    out = []
    for t in WEEKDAYS:
        cell = p.resize((w * SS, h * SS), Image.LANCZOS).convert("RGBA")
        if pill:
            d = ImageDraw.Draw(cell)
            d.rounded_rectangle([SS, SS, (w - 2) * SS, (h - 2) * SS],
                                8 * SS, fill=pill + (255,),
                                outline=(pill_outline or pill) + (255,),
                                width=SS)
        cell = finish(cell, w, h)
        out.append(text_on(cell, t, fpath, size, color, tracking))
    return out * 3


def ring_array(bg, x, y, size, stops, track, width=4, icon=None,
               label=None, label_color=(255, 255, 255)):
    """Anel de progresso cnt11 sobre recorte do fundo."""
    p = patch(bg, x, y, size, size)
    out = []
    for k in range(11):
        im = p.resize((size * SS, size * SS), Image.LANCZOS).convert("RGBA")
        # anel centrado na celula (reusa gf.ring em coords locais)
        gf.ring(im, size / 2, size / 2, size / 2 - width / 2 - 1, width,
                k / 10, stops, track=track + (255,))
        if icon == "steps":
            gf.icon_steps(im, size / 2, size * 0.30, size * 0.34,
                          label_color)
        if label:
            gf.text(im, (size / 2, size * 0.84), label, gf.COND_SB,
                    max(7, size * 0.12), label_color + (255,), tracking=1.2)
        out.append(finish(im, size, size))
    return out


def bar_array(bg, x, y, w, h, stops, track=(255, 255, 255, 60),
              outline=None):
    """Barra de progresso cnt11 (bateria/passos) sobre recorte."""
    p = patch(bg, x, y, w, h)
    out = []
    for k in range(11):
        im = p.resize((w * SS, h * SS), Image.LANCZOS).convert("RGBA")
        if outline:
            ImageDraw.Draw(im).rounded_rectangle(
                [0, 0, w * SS - 1, h * SS - 1], (h / 2) * SS,
                outline=outline + (255,), width=SS)
        gf.progress_bar(im, (1, 1, w - 1, h - 1), k / 10, stops, track=track)
        out.append(finish(im, w, h))
    return out


def extra_arrays(bg, pos):
    """Slots extras invisiveis: recortes do fundo (AM/PM, seg, calorias)."""
    sizes = {"ampm": (26, 30, 6), "sec_digits": (10, 16, 10),
             "cal_ring": (36, 36, 11), "cal_digits": (14, 22, 10)}
    out = {}
    for name, (w, h, cnt) in sizes.items():
        x, y = pos[name]
        out[name] = [patch(bg, x, y, w, h)] * cnt
    return out


EXTRA_LAYOUT = {385: ("ampm", 1), 476: ("sec_digits", 1),
                489: ("sec_digits", 1), 671: ("cal_ring", 1),
                723: ("cal_digits", 4)}


def build_blob(bg, arrays, layout, extra_pos):
    """layout: slot -> (array, x, y, flag_y240, N). Retorna blob 535200."""
    arrays = dict(arrays)
    arrays.update(extra_arrays(bg, extra_pos))
    full_layout = dict(layout)
    for slot, (name, n) in EXTRA_LAYOUT.items():
        x, y = extra_pos[name]
        if slot == 489:
            x += 10
        full_layout[slot] = (name, x, y, 0, n)

    face = compose(bg, arrays, layout)
    preview = face.resize((packer.PREVIEW_W, packer.PREVIEW_H),
                          Image.LANCZOS)
    offsets, blob_arrays = {}, bytearray()
    for name, imgs in arrays.items():
        offsets[name] = packer.ARRAYS_OFF + len(blob_arrays)
        for im in imgs:
            blob_arrays += packer.rgb565be_bytes(im)

    manifest = bytearray(packer.MANIFEST_LEN)
    manifest[0:20] = packer.FACE_ID
    manifest[20] = len(packer.FACE_NAME)
    manifest[21:21 + len(packer.FACE_NAME)] = packer.FACE_NAME
    manifest[100:153] = packer.GLOBAL_BLOCK
    for slot, (name, x, y, flag, n) in full_layout.items():
        imgs = arrays[name]
        w, h, cnt = imgs[0].width, imgs[0].height, len(imgs)
        entry = struct.pack("<HHHBB", x | (flag << 8), y, w, h, cnt)
        entry += struct.pack(">I", offsets[name]) * n + b"\x00"
        assert slot + len(entry) <= packer.MANIFEST_LEN, slot
        assert not any(manifest[slot:slot + len(entry)]), f"slot {slot}"
        assert x + w * n <= W and y + (240 if flag else 0) + h <= H, slot
        manifest[slot:slot + len(entry)] = entry

    blob = (bytes(manifest) + packer.rgb565be_bytes(preview)
            + packer.rgb565be_bytes(bg) + bytes(blob_arrays))
    assert len(blob) <= TARGET_BLOB, len(blob)
    blob += bytes(TARGET_BLOB - len(blob))
    return blob, face


def compose(bg, arrays, layout):
    """Render de exemplo: 22/12 TER, 19:32, 8432 passos, 72 bpm, 85%."""
    im = bg.copy()

    def put(slot, idx):
        name, x, y, flag, _ = layout[slot]
        im.paste(arrays[name][idx], (x, y + (240 if flag else 0)))

    def num(slot, value):
        name, x, y, flag, n = layout[slot]
        w = arrays[name][0].width
        s = str(value).rjust(n)
        for i, ch in enumerate(s):
            if ch != " ":
                im.paste(arrays[name][int(ch)],
                         (x + i * w, y + (240 if flag else 0)))

    put(372, 1)          # TER
    num(295, 22)         # dia
    put(282, 0)          # /
    num(265, 12)         # mes
    for slot, dig in ((398, 1), (411, 9), (437, 3), (450, 2)):
        put(slot, dig)
    put(502, 8)          # anel/barra de passos ~80%
    num(554, 8432)
    num(636, 72)
    put(153, 9)          # bateria ~90%
    num(205, 85)
    put(192, 0)          # %
    return im


def save_face(slug, bg, arrays, layout, extra_pos):
    blob, face = build_blob(bg, arrays, layout, extra_pos)
    out = blob + struct.pack("<I", crc_new32(blob))
    assert len(out) == TARGET_BLOB + 4
    assert struct.unpack("<I", out[-4:])[0] == crc_new32(out[:-4])
    entries = scan_entries(blob)
    assert len(entries) == 20, (slug, len(entries))
    bin_path = HERE / f"kuster-{slug}-formato-v.bin"
    bin_path.write_bytes(out)
    asset = ASSETS / f"face-kuster-{slug}-v.bin"
    shutil.copyfile(bin_path, asset)
    thumb = ASSETS / f"thumb-{slug}.png"
    face.save(thumb)
    face.resize((W * 4, H * 4), Image.LANCZOS).save(
        HERE / f"validacao-{slug}.png")
    print(f"{slug}: {len(out)} B crc={crc_new32(blob):08x} "
          f"md5={hashlib.md5(out).hexdigest()} "
          f"sha256={hashlib.sha256(out).hexdigest()}")
    print(f"  bin={bin_path.name} asset={asset.name} thumb={thumb.name} "
          f"entries={len(entries)}")
    return out


# ------------------------------------------------------- Minimal Melhorada
def minimal_melhorada():
    # fundo do clima, mas temperatura "--°" (slot dinamico desconhecido)
    im = base.canvas(W, H)
    d = ImageDraw.Draw(im)
    for cy in (70, 88):
        d.ellipse([(86 - 3.2) * SS, (cy - 3.2) * SS,
                   (86 + 3.2) * SS, (cy + 3.2) * SS], fill=base.SOFT)
    d.rounded_rectangle([38 * SS, 112 * SS, 134 * SS, 140 * SS], 14 * SS,
                        fill=(26, 24, 16), outline=(92, 72, 28), width=SS)
    for x in range(26, 147):
        t = 1 - abs(x - 86) / 60
        col = base.lerp((10, 13, 18), (100, 116, 139), max(t, 0) ** 1.5)
        d.line([x * SS, 154 * SS, x * SS, 154 * SS + SS - 1], fill=col)
    bg = base.finish(im, W, H)
    from PIL import ImageChops
    icon = Image.new("RGB", (W, H), (0, 0, 0))
    icon.paste(clima.weather_icon(), (46, 111))
    temp = Image.new("RGB", (W, H), (0, 0, 0))
    temp.paste(base.text_cell(34, 22, "--°", base.DISPLAY_SB, 19,
                              (255, 224, 150)), (82, 115))
    bg = ImageChops.lighter(ImageChops.lighter(bg, icon), temp)
    bg.paste(base.heart_img(), (30, 214))
    bg.paste(base.text_cell(30, 16, "bpm", base.DISPLAY_MD, 11,
                            base.MUTED), (118, 227))
    arrays = base.build_arrays()
    layout = {
        295: ("date_digits", 30, 20, 0, 2),   # DIA
        282: ("date_sep", 50, 20, 0, 1),
        265: ("date_digits", 56, 20, 0, 2),   # MES
        372: ("weekday", 86, 20, 0, 1),
        398: ("time_digits", 10, 52, 0, 1),
        411: ("time_digits", 44, 52, 0, 1),
        437: ("time_digits", 96, 52, 0, 1),
        450: ("time_digits", 130, 52, 0, 1),
        502: ("steps_ring", 30, 164, 0, 1),
        554: ("small_digits", 76, 171, 0, 5),
        623: ("heart_dash", 76, 221, 0, 1),
        636: ("small_digits", 76, 221, 0, 3),
        153: ("battery_bar", 34, 42, 1, 1),   # y efetivo 282
        205: ("battery_digits", 90, 38, 1, 3),
        192: ("percent", 122, 38, 1, 1),
    }
    extra = {"ampm": (2, 114), "sec_digits": (140, 114),
             "cal_ring": (136, 282), "cal_digits": (8, 296)}
    save_face("minimal-melhorada", bg, arrays, layout, extra)


# ---------------------------------------------------------------- Vibrante
def vibrante():
    im = gf.bg_canvas([(0, (43, 6, 110)), (0.42, (168, 24, 150)),
                       (0.72, (238, 62, 110)), (1, (255, 122, 24))])
    gf.glow(im, 158, 34, 62, (0, 220, 255), 90)
    gf.glow(im, 8, 300, 70, (255, 214, 0), 80)
    gf.glow(im, 170, 210, 55, (255, 0, 170), 70)
    for off, alpha in ((-30, 30), (2, 20)):
        gf.translucent_polygon(im, [(96 + off, 0), (112 + off, 0),
                                    (56 + off, H), (40 + off, H)],
                               (255, 255, 255, alpha))
    glass = (24, 8, 56, 205)
    glass_line = (235, 225, 255, 255)
    gf.card(im, (10, 12, 84, 39), 13, glass, glass_line)
    gf.card(im, (92, 12, 162, 39), 13, (255, 214, 0, 235))
    # dois-pontos da hora
    d = gf.draw(im)
    for cy in (74, 94):
        d.ellipse([gf.S(82.8), gf.S(cy - 3.2), gf.S(89.2), gf.S(cy + 3.2)],
                  fill=(255, 255, 255, 255))
    gf.card(im, (38, 116, 134, 121), 2.5, (255, 255, 255, 255),
            grad_stops=[(0, (0, 229, 255)), (0.35, (0, 255, 170)),
                        (0.65, (255, 214, 0)), (1, (255, 64, 160))])
    gf.card(im, (34, 131, 138, 163), 16, glass, glass_line)
    gf.icon_sun_cloud(im, 62, 145, 0.86)
    gf.text(im, (104, 148), "--°", gf.DISPLAY_XB, 21, (255, 236, 170, 255))
    gf.card(im, (10, 173, 82, 237), 16, glass, (0, 229, 255, 255))
    gf.text(im, (19, 186), "PASSOS", gf.DISPLAY_SB, 8.5,
            (140, 240, 255, 255), anchor="lm", tracking=1.2)
    gf.icon_steps(im, 68, 186, 17, (0, 229, 255))
    gf.card(im, (90, 173, 162, 237), 16, glass, (255, 110, 170, 255))
    gf.text(im, (99, 186), "PULSO", gf.DISPLAY_SB, 8.5,
            (255, 180, 205, 255), anchor="lm", tracking=1.2)
    gf.icon_heart(im, 148, 186, 16, (255, 170, 190), (255, 64, 110))
    gf.text(im, (148, 228), "bpm", gf.DISPLAY_MD, 10,
            (255, 200, 220, 255))
    gf.card(im, (10, 247, 162, 281), 17, glass, glass_line)
    gf.icon_bolt(im, 28, 264, 19, (255, 214, 0))
    gf.text(im, (86, 300), "KUSTER GAMES", gf.DISPLAY_SB, 9,
            (255, 255, 255, 205), tracking=3.4)
    bg = finish(im, W, H)

    white = (248, 250, 252)
    arrays = {
        "date_digits": digit_array(bg, 24, 16, 10, 18, gf.DISPLAY_SB, 15, white),
        "date_sep": [text_on(patch(bg, 44, 16, 6, 18), "/",
                             gf.DISPLAY_SB, 14, white)],
        "weekday": weekday_array(bg, 105, 16, 44, 18, gf.DISPLAY_XB, 13,
                                 (74, 20, 110), tracking=2),
        "time_h1": digit_array(bg, 6, 56, 36, 54, gf.DISPLAY_BLK, 50, (0, 229, 255)),
        "time_h2": digit_array(bg, 44, 56, 36, 54, gf.DISPLAY_BLK, 50, (190, 245, 255)),
        "time_m1": digit_array(bg, 92, 56, 36, 54, gf.DISPLAY_BLK, 50, (255, 240, 170)),
        "time_m2": digit_array(bg, 130, 56, 36, 54, gf.DISPLAY_BLK, 50, (255, 196, 0)),
        "steps_bar": bar_array(bg, 19, 223, 54, 7,
                               [(0, (0, 180, 255)), (1, (0, 255, 190))]),
        "steps_digits": digit_array(bg, 16, 194, 12, 24, gf.DISPLAY_XB, 21, white),
        "heart_digits": digit_array(bg, 102, 194, 14, 24, gf.DISPLAY_XB, 21, white),
        "heart_dash": [text_on(patch(bg, 102, 194, 42, 24), "--",
                               gf.DISPLAY_XB, 20, (255, 200, 220))],
        "battery_bar": bar_array(bg, 42, 259, 74, 10,
                                 [(0, (0, 230, 140)), (1, (190, 255, 60))]),
        "battery_digits": digit_array(bg, 116, 255, 10, 18, gf.DISPLAY_XB, 15, white),
        "percent": [text_on(patch(bg, 146, 255, 11, 18), "%",
                            gf.DISPLAY_XB, 13, white)],
    }
    layout = {
        295: ("date_digits", 24, 16, 0, 2),
        282: ("date_sep", 44, 16, 0, 1),
        265: ("date_digits", 50, 16, 0, 2),
        372: ("weekday", 105, 16, 0, 1),
        398: ("time_h1", 6, 56, 0, 1),
        411: ("time_h2", 44, 56, 0, 1),
        437: ("time_m1", 92, 56, 0, 1),
        450: ("time_m2", 130, 56, 0, 1),
        502: ("steps_bar", 19, 223, 0, 1),
        554: ("steps_digits", 16, 194, 0, 5),
        623: ("heart_dash", 102, 194, 0, 1),
        636: ("heart_digits", 102, 194, 0, 3),
        153: ("battery_bar", 42, 19, 1, 1),   # y efetivo 259
        205: ("battery_digits", 116, 15, 1, 3),
        192: ("percent", 146, 15, 1, 1),
    }
    extra = {"ampm": (2, 42), "sec_digits": (150, 40),
             "cal_ring": (136, 284), "cal_digits": (8, 284)}
    save_face("vibrante", bg, arrays, layout, extra)


# ---------------------------------------------------------------- Elegante
def elegante():
    im = gf.bg_canvas([(0, (21, 23, 31)), (0.55, (10, 11, 17)),
                       (1, (4, 5, 8))], "radial")
    gold = (212, 175, 105)
    champagne = (240, 222, 180)
    muted = (150, 152, 165)
    d = gf.draw(im)
    d.rounded_rectangle([gf.S(7), gf.S(7), gf.S(W - 8), gf.S(H - 8)],
                        gf.S(18), outline=(148, 124, 74, 255), width=SS)
    for cx, cy, a0 in ((25, 25, 180), (147, 25, 270), (147, 295, 0),
                       (25, 295, 90)):
        d.arc([gf.S(cx - 18), gf.S(cy - 18), gf.S(cx + 18), gf.S(cy + 18)],
              a0, a0 + 90, fill=gold + (255,), width=round(gf.S(1.6)))
    gf.text(im, (80, 34), "·", gf.DISPLAY_RG, 14, champagne + (255,))
    for x0, x1 in ((34, 76), (96, 138)):
        d.line([gf.S(x0), gf.S(54), gf.S(x1), gf.S(54)],
               fill=(138, 114, 68, 255), width=SS)
    d.polygon([(gf.S(86), gf.S(50)), (gf.S(90), gf.S(54)),
               (gf.S(86), gf.S(58)), (gf.S(82), gf.S(54))],
              fill=gold + (255,))
    for cy in (92, 112):  # dois-pontos
        d.ellipse([gf.S(83.4), gf.S(cy - 2.6), gf.S(88.6), gf.S(cy + 2.6)],
                  fill=champagne + (255,))
    for x0, x1 in ((26, 50), (122, 146)):
        d.line([gf.S(x0), gf.S(160), gf.S(x1), gf.S(160)],
               fill=(128, 106, 64, 255), width=SS)
    gf.icon_sun_cloud(im, 66, 159, 0.82, sun=(232, 196, 120),
                      sun_deep=(196, 152, 76), cloud=(244, 240, 232),
                      cloud_sh=(196, 190, 175))
    gf.text(im, (104, 161), "--°", gf.DISPLAY_LT, 21, champagne + (255,))
    d.line([gf.S(34), gf.S(192), gf.S(138), gf.S(192)],
           fill=(112, 92, 56, 255), width=SS)
    gf.icon_heart(im, 86, 216, 20, (240, 214, 160), (196, 152, 76))
    for cx, label in ((36, "PASSOS"), (86, "BPM"), (136, "BATERIA")):
        gf.text(im, (cx, 265), label, gf.DISPLAY_RG, 8, muted + (255,),
                tracking=1.8)
    for cx in (61, 111):
        d.line([gf.S(cx), gf.S(208), gf.S(cx), gf.S(268)],
               fill=(78, 66, 44, 255), width=SS)
    gf.text(im, (86, 296), "KUSTER", gf.DISPLAY_RG, 9.5,
            (186, 154, 96, 255), tracking=5)
    bg = finish(im, W, H)

    soft = (232, 234, 240)
    arrays = {
        "weekday": weekday_array(bg, 30, 25, 44, 18, gf.DISPLAY_RG, 13,
                                 champagne, tracking=2),
        "date_digits": digit_array(bg, 88, 25, 10, 18, gf.DISPLAY_RG, 13, champagne),
        "date_sep": [text_on(patch(bg, 108, 25, 6, 18), "/",
                             gf.DISPLAY_RG, 13, champagne)],
        "time_h1": digit_array(bg, 7, 72, 34, 56, gf.DISPLAY_XL, 54, soft),
        "time_h2": digit_array(bg, 43, 72, 34, 56, gf.DISPLAY_XL, 54, soft),
        "time_m1": digit_array(bg, 95, 72, 34, 56, gf.DISPLAY_XL, 54, soft),
        "time_m2": digit_array(bg, 131, 72, 34, 56, gf.DISPLAY_XL, 54, soft),
        "steps_ring": ring_array(bg, 18, 198, 36,
                                 [(0, (196, 152, 76)), (1, gold)],
                                 (52, 44, 28), width=3, icon="steps",
                                 label_color=gold),
        "steps_digits": digit_array(Image.new("RGB", (W, H), (10, 11, 17)), 8, 232, 11, 22, gf.DISPLAY_MD, 17, soft),
        "heart_digits": digit_array(bg, 68, 232, 12, 22, gf.DISPLAY_MD, 17, soft),
        "heart_dash": [text_on(patch(bg, 68, 232, 36, 22), "--",
                               gf.DISPLAY_MD, 16, muted)],
        "battery_bar": bar_array(bg, 121, 212, 30, 8,
                                 [(0, (196, 152, 76)), (1, champagne)],
                                 track=(255, 255, 255, 40),
                                 outline=gold),
        "battery_digits": digit_array(bg, 118, 232, 11, 22, gf.DISPLAY_MD, 17, soft),
        "percent": [text_on(patch(bg, 151, 232, 11, 22), "%",
                            gf.DISPLAY_MD, 14, soft)],
    }
    layout = {
        372: ("weekday", 30, 25, 0, 1),
        295: ("date_digits", 88, 25, 0, 2),
        282: ("date_sep", 108, 25, 0, 1),
        265: ("date_digits", 114, 25, 0, 2),
        398: ("time_h1", 7, 72, 0, 1),
        411: ("time_h2", 43, 72, 0, 1),
        437: ("time_m1", 95, 72, 0, 1),
        450: ("time_m2", 131, 72, 0, 1),
        502: ("steps_ring", 18, 198, 0, 1),
        554: ("steps_digits", 8, 232, 0, 5),
        623: ("heart_dash", 68, 232, 0, 1),
        636: ("heart_digits", 68, 232, 0, 3),
        153: ("battery_bar", 121, 212, 0, 1),
        205: ("battery_digits", 118, 232, 0, 3),
        192: ("percent", 151, 232, 0, 1),
    }
    extra = {"ampm": (12, 60), "sec_digits": (140, 54),
             "cal_ring": (126, 272), "cal_digits": (12, 272)}
    save_face("elegante", bg, arrays, layout, extra)


# --------------------------------------------------------------- Esportiva
def esportiva():
    im = gf.bg_canvas([(0, (10, 18, 34)), (0.6, (5, 10, 20)),
                       (1, (2, 4, 10))], "vert")
    lime = (163, 255, 18)
    cyan = (0, 220, 255)
    orange = (255, 140, 0)
    pink = (255, 45, 120)
    d = gf.draw(im)
    for i, col in enumerate((lime, cyan, pink)):
        x = 76 + i * 11
        gf.translucent_polygon(im, [(x + 12, 4), (x + 18, 4), (x, 40),
                                    (x - 6, 40)], col + (215,))
    for i, col in enumerate((cyan, lime)):
        x = 2 + i * 10
        gf.translucent_polygon(im, [(x, H), (x + 6, H), (x + 18, H - 26),
                                    (x + 12, H - 26)], col + (150,))
    for gy in range(150, 250, 14):
        for gx in range(10, 166, 14):
            d.ellipse([gf.S(gx), gf.S(gy), gf.S(gx) + SS, gf.S(gy) + SS],
                      fill=(36, 56, 86, 255))
    gf.card(im, (112, 12, 160, 37), 8, (163, 255, 18, 26), lime + (255,),
            width=1.3)
    for cy in (66, 86):  # dois-pontos lima
        d.ellipse([gf.S(82.6), gf.S(cy - 3.4), gf.S(89.4), gf.S(cy + 3.4)],
                  fill=lime + (255,))
    gf.card(im, (14, 108, 104, 113), 2.5, (255, 255, 255, 255),
            grad_stops=[(0, lime), (1, cyan)])
    gf.card(im, (110, 108, 132, 113), 2.5, pink + (255,))
    gf.card(im, (10, 122, 162, 152), 10, (16, 28, 48, 225),
            (90, 140, 200, 255))
    gf.icon_sun_cloud(im, 36, 135, 0.84)
    gf.text(im, (74, 138), "--°", gf.COND_XB_IT, 22, (255, 224, 130, 255))
    gf.text(im, (150, 138), "CLIMA", gf.COND_SB, 10,
            (150, 175, 205, 255), anchor="rm", tracking=2)
    # anel estatico do batimento (sem slot dinamico de pulso)
    gf.ring(im, 126, 203, 35, 8, 0.62, [(0, orange), (1, pink)])
    gf.icon_heart(im, 126, 183, 17, (255, 170, 190), pink)
    gf.text(im, (126, 220), "BPM", gf.COND_SB, 8.5,
            (255, 180, 200, 255), tracking=1.6)
    gf.icon_bolt(im, 17, 262, 16, lime)
    gf.text(im, (27, 262), "BATERIA", gf.COND_SB, 10.5,
            (170, 195, 220, 255), anchor="lm", tracking=2)
    for i in range(11):
        x = 12 + i * 14.8
        d.line([gf.S(x), gf.S(288), gf.S(x), gf.S(292)],
               fill=(110, 140, 175, 255), width=SS)
    gf.text(im, (86, 306), "KUSTER SPORT", gf.COND_SB, 9.5,
            (150, 175, 205, 255), tracking=3)
    bg = finish(im, W, H)

    white = (248, 250, 252)
    arrays = {
        "date_digits": digit_array(bg, 12, 15, 11, 20, gf.COND_SB, 16, white),
        "date_sep": [text_on(patch(bg, 34, 15, 6, 20), "/",
                             gf.COND_SB, 15, white)],
        "weekday": weekday_array(bg, 114, 15, 44, 18, gf.COND_XB_IT, 14,
                                 lime, tracking=1.5),
        "time_digits": digit_array(bg, 7, 48, 34, 54, gf.COND_XB_IT, 52, white),
        "steps_ring": ring_array(bg, 10, 167, 72,
                                 [(0, lime), (1, cyan)], (32, 46, 68),
                                 width=8, icon="steps", label="PASSOS",
                                 label_color=(170, 230, 160)),
        "steps_digits": digit_array(Image.new("RGB", (W, H), (6, 11, 22)), 21, 190, 10, 22, gf.COND_BD, 19, white),
        "heart_digits": digit_array(bg, 108, 192, 12, 24, gf.COND_BD, 22, white),
        "heart_dash": [text_on(patch(bg, 108, 192, 36, 24), "--",
                               gf.COND_BD, 20, (255, 180, 200))],
        "battery_bar": bar_array(bg, 12, 274, 148, 10,
                                 [(0, (0, 220, 140)), (1, lime)],
                                 track=(40, 58, 84, 255)),
        "battery_digits": digit_array(bg, 118, 253, 11, 18, gf.COND_XB_IT, 16, white),
        "percent": [text_on(patch(bg, 151, 253, 11, 18), "%",
                            gf.COND_XB_IT, 14, white)],
    }
    layout = {
        295: ("date_digits", 12, 15, 0, 2),
        282: ("date_sep", 34, 15, 0, 1),
        265: ("date_digits", 40, 15, 0, 2),
        372: ("weekday", 114, 15, 0, 1),
        398: ("time_digits", 7, 48, 0, 1),
        411: ("time_digits", 43, 48, 0, 1),
        437: ("time_digits", 95, 48, 0, 1),
        450: ("time_digits", 131, 48, 0, 1),
        502: ("steps_ring", 10, 167, 0, 1),
        554: ("steps_digits", 21, 190, 0, 5),
        623: ("heart_dash", 108, 192, 0, 1),
        636: ("heart_digits", 108, 192, 0, 3),
        153: ("battery_bar", 12, 34, 1, 1),   # y efetivo 274
        205: ("battery_digits", 118, 13, 1, 3),
        192: ("percent", 151, 13, 1, 1),
    }
    extra = {"ampm": (140, 104), "sec_digits": (8, 104),
             "cal_ring": (2, 238), "cal_digits": (8, 292)}
    save_face("esportiva", bg, arrays, layout, extra)


def thumbs_extras():
    """Miniaturas da grade: Minimal antiga e Tetris oficial."""
    Image.open(HERE / "preview-sem-clima.png").resize(
        (W, H), Image.LANCZOS).save(ASSETS / "thumb-minimal.png")
    tetris = Image.open(HERE / "tetris-preview.png").convert("RGB")
    # recorta centro para 172x320 proporcional
    scale = max(W / tetris.width, H / tetris.height)
    tetris = tetris.resize((round(tetris.width * scale),
                            round(tetris.height * scale)), Image.LANCZOS)
    x = (tetris.width - W) // 2
    y = (tetris.height - H) // 2
    tetris.crop((x, y, x + W, y + H)).save(ASSETS / "thumb-tetris.png")
    print("thumbs extras: thumb-minimal.png thumb-tetris.png")


if __name__ == "__main__":
    minimal_melhorada()
    vibrante()
    elegante()
    esportiva()
    thumbs_extras()
