#!/usr/bin/env python3
"""6 faces sem clima variadas aprovadas (2026-12-22) no formato V.

Base visual: gerar_preview_sem_clima_variadas.py
(preview-semclima-*.png). Passos (502/554) + batimento (623/636)
fixos; 3o item variado:
  minimal-estresse       calorias 723 (v0.27; era 583 parcial)
  vibrante-spo2          calorias 723 (v0.27; era 583 parcial)
  elegante-calorias      calorias 723 (N4, dinamico)
  esportiva-segundos     segundos 476/489 (dinamico)
  azul-escuro-estresse   segundos 476/489 (v0.27; era 583)
  black-total-calorias   calorias 723 (N4, dinamico)

Formato V confirmado: blob cru 535200 B + CRCNew32 = 535204 B.
Slots conhecidos: data dia 295 / "/" 282 / mes 265, semana 372,
hora 398/411/437/450, passos 502/554, batimento 623/636,
bateria 153/205/192. Extras invisiveis (recortes do fundo, como
v11/v13): AM/PM 385, segundos 476/489, anel calorias 671,
digitos calorias 723 -- exceto quando o slot e o 3o item real.

v0.27: slot 583 REMOVIDO das faces. Na pulseira ele desenha so
1 digito parcial (foto: SpO2 "3%", estresse "9") — numero
enganoso. Minimal/Vibrante usam calorias 723 N4 dinamico e
Azul usa segundos 476/489 dinamico; bloco global original,
sem bitmap FF.

Reusa helpers de packer_v11 (digit/weekday/bar/text_on) e
packer_v13 (gradient_digit_array, ring_array2,
battery_icon_array) sem altera-los. Build/compose proprios
(extras seletivos, bitmap FF, compose com 386 kcal / 45 s,
583 nao colado na validacao: placeholder do fundo).

Desvios vs previa (detalhe no relatorio):
- celulas opacas sobre recorte do fundo; digitos multi-casa
  compartilham um recorte limpo do interior do cartao (sem
  borda repetida) e o espacamento e a largura da celula;
- anel/barra cnt11: validacao mostra passos 80% / bateria 90%
  com digitos de exemplo 8432/85%; barra/anel de pulso sem
  slot (vibrante/azul/esportiva) estatico em 62% no fundo;
- elegante/black sem progresso de passos: slot 502 invisivel;
- hora em gradiente real por digito (vibrante/elegante/azul),
  sem sombra suave; esportiva cor solida clara;
- SpO2: "--" e "%" separados p/ celula 583 nao cobrir o "%";
- black: valores a esquerda p/ 8432/72/386; 5o digito de
  passos / 3o de bpm / 4o de kcal preenchem a casa da esquerda.
"""
import hashlib
import shutil
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import gerar_preview_faces as gf  # noqa: E402
import gerar_preview_melhorada as base  # noqa: E402
import gerar_preview_sem_clima_variadas as var  # noqa: E402
import packer  # noqa: E402
import packer_v11 as v11  # noqa: E402
import packer_v13_clima_compacto as v13  # noqa: E402
from gerar_preview_sem_clima_estresse import icon_stress  # noqa: E402
from manifest_study import scan_entries  # noqa: E402
from packer_v7 import crc_new32  # noqa: E402
from PIL import Image, ImageChops, ImageDraw, ImageStat  # noqa: E402

HERE = Path(__file__).resolve().parent
ASSETS = HERE / "app/app/src/main/assets"
SS, W, H = v11.SS, v11.W, v11.H
WHITE = gf.WHITE
finish, patch, text_on = v11.finish, v11.patch, v11.text_on
digit_array, weekday_array, bar_array = (
    v11.digit_array, v11.weekday_array, v11.bar_array)
gradient_digit_array = v13.gradient_digit_array
ring_array2, battery_icon_array = v13.ring_array2, v13.battery_icon_array

# extras invisiveis: nome -> (slots, w, h, cnt) como packer_v11
EXTRA_DEFS = {
    "ampm": ((385,), 26, 30, 6),
    "sec_digits": ((476, 489), 10, 16, 10),
    "cal_ring": ((671,), 36, 36, 11),
    "cal_digits": ((723,), 14, 22, 10),
}

PREVIEW172 = {
    "minimal-estresse": "preview-semclima-minimal-estresse-172.png",
    "vibrante-spo2": "preview-semclima-vibrante-spo2-172.png",
    "elegante-calorias": "preview-semclima-elegante-calorias-172.png",
    "esportiva-segundos": "preview-semclima-esportiva-segundos-172.png",
    "azul-escuro-estresse": "preview-semclima-azulescuro-estresse-172.png",
    "black-total-calorias": "preview-semclima-blacktotal-calorias-172.png",
}


# ------------------------------------------------------------------- build
def compose18(bg, arrays, layout):
    """Exemplo: 22/12 TER 19:32, 8432 passos, 72 bpm, 85%,
    386 kcal / 45 s quando presentes; 583 fica no placeholder."""
    im = bg.copy()

    def put(slot, idx):
        name, x, y, flag, _ = layout[slot]
        im.paste(arrays[name][idx], (x, y + (240 if flag else 0)))

    def num(slot, value):
        name, x, y, flag, n = layout[slot]
        w = arrays[name][0].width
        for i, ch in enumerate(str(value).rjust(n)):
            if ch != " ":
                im.paste(arrays[name][int(ch)],
                         (x + i * w, y + (240 if flag else 0)))

    put(372, 1)
    num(295, 22)
    put(282, 0)
    num(265, 12)
    for slot, dig in ((398, 1), (411, 9), (437, 3), (450, 2)):
        put(slot, dig)
    put(502, 8)                    # passos ~80%
    num(554, 8432)
    num(636, 72)
    if 723 in layout:
        num(723, 386)
    if 476 in layout:
        put(476, 4)
        put(489, 5)
    put(153, 9)                    # bateria ~90%
    num(205, 85)
    put(192, 0)
    return im


def build_blob18(bg, arrays, layout, extra_pos, bitmap_ff):
    arrays = dict(arrays)
    full_layout = dict(layout)
    for name, (x, y) in extra_pos.items():
        slots, w, h, cnt = EXTRA_DEFS[name]
        arrays[name] = [patch(bg, x, y, w, h)] * cnt
        for j, slot in enumerate(slots):
            full_layout[slot] = (name, x + j * w, y, 0, 1)
    # calorias real usa N4; o extra invisivel usa N1 (como v11)
    face = compose18(bg, arrays, layout)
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
    if bitmap_ff:
        manifest[114:122] = b"\xff" * 8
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
    assert len(blob) <= v11.TARGET_BLOB, len(blob)
    blob += bytes(v11.TARGET_BLOB - len(blob))
    return blob, face, sorted(full_layout)


def save_face18(slug, bg, arrays, layout, extra_pos, bitmap_ff=False):
    blob, face, slots = build_blob18(bg, arrays, layout, extra_pos,
                                     bitmap_ff)
    out = blob + struct.pack("<I", crc_new32(blob))
    assert len(blob) == v11.TARGET_BLOB == 535200
    assert len(out) == 535204
    assert struct.unpack("<I", out[-4:])[0] == crc_new32(out[:-4])
    entries = scan_entries(blob)
    assert [e["slot"] for e in entries] == slots, (
        slug, [e["slot"] for e in entries], slots)
    assert blob[114:122] == (b"\xff" * 8 if bitmap_ff
                             else packer.GLOBAL_BLOCK[14:22]), slug
    bin_path = HERE / f"kuster-{slug}-formato-v.bin"
    bin_path.write_bytes(out)
    asset = ASSETS / f"face-kuster-{slug}-v.bin"
    shutil.copyfile(bin_path, asset)
    thumb = ASSETS / f"thumb-{slug}.png"
    face.save(thumb)
    face.resize((W * 4, H * 4), Image.LANCZOS).save(
        HERE / f"validacao-{slug}.png")
    preview = Image.open(HERE / PREVIEW172[slug]).convert("RGB")
    diff = ImageStat.Stat(ImageChops.difference(face, preview)).mean
    print(f"{slug}: {len(out)} B crc={crc_new32(blob):08x} "
          f"entries={len(entries)} bitmap_ff={bitmap_ff}")
    print(f"  md5={hashlib.md5(out).hexdigest()} "
          f"sha256={hashlib.sha256(out).hexdigest()}")
    print(f"  bin={bin_path.name} asset={asset.name} thumb={thumb.name} "
          f"validacao=validacao-{slug}.png slots={slots}")
    print(f"  diff medio vs previa-172 (RGB): "
          f"{diff[0]:.2f}/{diff[1]:.2f}/{diff[2]:.2f}")
    return out


def colon(im, cy1, cy2, r, color):
    d = gf.draw(im)
    for cy in (cy1, cy2):
        d.ellipse([gf.S(86 - r), gf.S(cy - r), gf.S(86 + r), gf.S(cy + r)],
                  fill=color + (255,))


# ----------------------------------------------------------------- Minimal
def minimal_estresse():
    im = gf.bg_canvas([(0, (6, 8, 12)), (1, (0, 0, 0))], "vert")
    blue, soft, muted = (96, 180, 255), (203, 213, 225), (128, 140, 155)
    gf.card(im, (92, 18, 142, 38), 9, (13, 32, 54, 255), (30, 64, 110, 255))
    colon(im, 67, 85, 3, WHITE)
    gf.card(im, (28, 112, 144, 114), 1, (100, 116, 139, 160))
    gf.icon_heart(im, 44, 202, 34, (255, 140, 160), (255, 84, 112))
    gf.text(im, (124, 207), "bpm", gf.DISPLAY_MD, 11, muted + (255,),
            anchor="lm")
    var.icon_flame(im, 44, 252, 30, (255, 140, 0))
    gf.text(im, (72, 252), "KCAL", gf.DISPLAY_SB, 10,
            (140, 200, 180, 255), anchor="lm", tracking=1.5)
    bg_clean = finish(im, W, H)
    arrays = {
        "date_dia": digit_array(bg_clean, 35, 19, 9, 18, gf.DISPLAY_MD, 15, soft),
        "date_sep": [text_on(patch(bg_clean, 53, 19, 6, 18), "/",
                             gf.DISPLAY_MD, 15, soft)],
        "date_mes": digit_array(bg_clean, 59, 19, 9, 18, gf.DISPLAY_MD, 15, soft),
        "weekday": weekday_array(bg_clean, 95, 19, 44, 18, gf.DISPLAY_SB, 12,
                                 blue, tracking=1),
        "time_digits": digit_array(bg_clean, 24, 49, 28, 54, gf.DISPLAY_SB, 50, WHITE),
        "steps_ring": ring_array2(
            bg_clean, 16, 120, 56, [(0, base.BLUE_DEEP), (1, blue)],
            (24, 42, 66), width=5, radius=24.5, icon="steps", icon_cy=28,
            icon_size=20, icon_color=blue),
        "steps_digits": digit_array(bg_clean, 67, 133, 15, 31, gf.DISPLAY_SB, 28, WHITE),
        "heart_digits": digit_array(bg_clean, 66, 187, 15, 31, gf.DISPLAY_SB, 28, WHITE),
        "heart_dash": [text_on(patch(bg_clean, 66, 187, 45, 31), "--",
                               gf.DISPLAY_SB, 24, muted)],
        "cal_digits": digit_array(bg_clean, 105, 237, 13, 30,
                                  gf.DISPLAY_SB, 24, WHITE),
        "battery_bar": bar_array(bg_clean, 34, 288, 70, 8,
                                 [(0, (22, 163, 120)), (1, (74, 222, 160))],
                                 track=(40, 50, 66, 255)),
        "battery_digits": digit_array(bg_clean, 112, 283, 9, 18,
                                      gf.DISPLAY_MD, 15, soft),
        "percent": [text_on(patch(bg_clean, 129, 283, 13, 18), "%",
                            gf.DISPLAY_MD, 15, soft)],
    }
    bg = finish(im, W, H)
    layout = {
        295: ("date_dia", 35, 19, 0, 2), 282: ("date_sep", 53, 19, 0, 1),
        265: ("date_mes", 59, 19, 0, 2), 372: ("weekday", 95, 19, 0, 1),
        398: ("time_digits", 24, 49, 0, 1),
        411: ("time_digits", 52, 49, 0, 1),
        437: ("time_digits", 92, 49, 0, 1),
        450: ("time_digits", 120, 49, 0, 1),
        502: ("steps_ring", 16, 120, 0, 1),
        554: ("steps_digits", 67, 133, 0, 5),
        723: ("cal_digits", 105, 237, 0, 4),
        623: ("heart_dash", 66, 187, 0, 1),
        636: ("heart_digits", 66, 187, 0, 3),
        153: ("battery_bar", 34, 48, 1, 1),       # y efetivo 288
        205: ("battery_digits", 102, 43, 1, 3),   # y efetivo 283
        192: ("percent", 129, 43, 1, 1),
    }
    extra = {"ampm": (144, 140), "sec_digits": (148, 96),
             "cal_ring": (0, 178)}
    save_face18("minimal-estresse", bg, arrays, layout, extra)


# ---------------------------------------------------------------- Vibrante
def vibrante_spo2():
    im = gf.bg_canvas([(0, (43, 6, 110)), (0.42, (168, 24, 150)),
                       (0.72, (238, 62, 110)), (1, (255, 122, 24))])
    gf.glow(im, 158, 34, 62, (0, 220, 255), 90)
    gf.glow(im, 8, 300, 70, (255, 214, 0), 80)
    glass, line = (24, 8, 56, 168), (235, 225, 255, 255)
    gf.card(im, (10, 12, 84, 39), 13, glass, line)
    gf.card(im, (92, 12, 162, 39), 13, (255, 214, 0, 235))
    colon(im, 71, 89, 3, WHITE)
    gf.card(im, (44, 110, 128, 115), 2.5, (255, 255, 255, 255),
            grad_stops=[(0, (0, 229, 255)), (0.35, (0, 255, 170)),
                        (0.65, (255, 214, 0)), (1, (255, 64, 160))])
    gf.card(im, (10, 126, 82, 204), 16, glass, (0, 229, 255, 255))
    gf.text(im, (19, 140), "PASSOS", gf.DISPLAY_SB, 8.5,
            (140, 240, 255, 255), anchor="lm", tracking=1.2)
    gf.icon_steps(im, 68, 140, 17, (0, 229, 255))
    gf.card(im, (90, 126, 162, 204), 16, glass, (255, 110, 170, 255))
    gf.text(im, (99, 140), "PULSO", gf.DISPLAY_SB, 8.5,
            (255, 180, 205, 255), anchor="lm", tracking=1.2)
    gf.icon_heart(im, 148, 140, 16, (255, 170, 190), (255, 64, 110))
    gf.text(im, (133, 172), "bpm", gf.DISPLAY_MD, 10.5,
            (255, 200, 220, 255), anchor="lm")
    gf.progress_bar(im, (99, 188, 153, 195), 0.62,   # pulso sem slot
                    [(0, (255, 140, 60)), (1, (255, 64, 140))])
    gf.card(im, (10, 214, 162, 250), 17, glass, (0, 229, 255, 255))
    var.icon_flame(im, 34, 232, 24, (255, 170, 0))
    gf.text(im, (54, 232), "KCAL", gf.DISPLAY_SB, 12,
            (180, 245, 255, 255), anchor="lm", tracking=1.5)
    gf.card(im, (10, 260, 162, 290), 14, glass, line)
    gf.icon_bolt(im, 28, 275, 17, (255, 214, 0))
    gf.text(im, (86, 305), "KUSTER GAMES", gf.DISPLAY_SB, 8.5,
            (255, 255, 255, 205), tracking=3)
    bg_clean = finish(im, W, H)
    stops_time = [(0.08, (0, 229, 255)), (0.42, (255, 255, 255)),
                  (0.68, (255, 240, 170)), (0.95, (255, 196, 0))]
    arrays = {
        "date_dia": digit_array(bg_clean, 26, 17, 9, 18, gf.DISPLAY_SB, 15, WHITE),
        "date_sep": [text_on(patch(bg_clean, 44, 17, 6, 18), "/",
                             gf.DISPLAY_SB, 15, WHITE)],
        "date_mes": digit_array(bg_clean, 50, 17, 9, 18, gf.DISPLAY_SB, 15, WHITE),
        "weekday": weekday_array(bg_clean, 105, 17, 44, 18, gf.DISPLAY_XB, 14,
                                 (74, 20, 110), tracking=2),
        "time_h1": gradient_digit_array(bg_clean, 18, 51, 30, 58, gf.DISPLAY_BLK, 54, stops_time),
        "time_h2": gradient_digit_array(bg_clean, 48, 51, 30, 58, gf.DISPLAY_BLK, 54, stops_time),
        "time_m1": gradient_digit_array(bg_clean, 94, 51, 30, 58, gf.DISPLAY_BLK, 54, stops_time),
        "time_m2": gradient_digit_array(bg_clean, 124, 51, 30, 58, gf.DISPLAY_BLK, 54, stops_time),
        "steps_bar": bar_array(bg_clean, 19, 188, 54, 7,
                               [(0, (0, 180, 255)), (1, (0, 255, 190))]),
        # recorte limpo do interior (x=32), layout comeca em 4
        "steps_digits": digit_array(bg_clean, 32, 154, 14, 28, gf.DISPLAY_XB, 24, WHITE),
        "heart_digits": digit_array(bg_clean, 104, 154, 14, 28, gf.DISPLAY_XB, 24, WHITE),
        "heart_dash": [text_on(patch(bg_clean, 86, 154, 42, 28), "--",
                               gf.DISPLAY_XB, 22, (255, 200, 220))],
        "cal_digits": digit_array(bg_clean, 104, 218, 13, 28,
                                  gf.DISPLAY_XB, 21, WHITE),
        "battery_bar": bar_array(bg_clean, 42, 270, 74, 10,
                                 [(0, (0, 230, 140)), (1, (190, 255, 60))],
                                 track=(255, 255, 255, 60)),
        "battery_digits": digit_array(bg_clean, 124, 267, 9, 18,
                                      gf.DISPLAY_XB, 15, WHITE),
        "percent": [text_on(patch(bg_clean, 142, 267, 14, 18), "%",
                            gf.DISPLAY_XB, 15, WHITE)],
    }
    bg = finish(im, W, H)
    layout = {
        295: ("date_dia", 26, 17, 0, 2), 282: ("date_sep", 44, 17, 0, 1),
        265: ("date_mes", 50, 17, 0, 2), 372: ("weekday", 105, 17, 0, 1),
        398: ("time_h1", 18, 51, 0, 1), 411: ("time_h2", 48, 51, 0, 1),
        437: ("time_m1", 94, 51, 0, 1), 450: ("time_m2", 124, 51, 0, 1),
        502: ("steps_bar", 19, 188, 0, 1),
        554: ("steps_digits", 4, 154, 0, 5),
        723: ("cal_digits", 104, 218, 0, 4),
        623: ("heart_dash", 86, 154, 0, 1),
        636: ("heart_digits", 86, 154, 0, 3),
        153: ("battery_bar", 42, 30, 1, 1),       # y efetivo 270
        205: ("battery_digits", 115, 27, 1, 3),   # y efetivo 267
        192: ("percent", 142, 27, 1, 1),
    }
    extra = {"ampm": (2, 288), "sec_digits": (148, 216),
             "cal_ring": (0, 284)}
    save_face18("vibrante-spo2", bg, arrays, layout, extra)


# ---------------------------------------------------------------- Elegante
def elegante_calorias():
    im = gf.bg_canvas([(0, (21, 23, 31)), (0.55, (10, 11, 17)),
                       (1, (4, 5, 8))], "radial")
    gold, champ = (212, 175, 105), (240, 222, 180)
    soft, muted = (232, 234, 240), (150, 152, 165)
    d = gf.draw(im)
    d.rounded_rectangle([gf.S(7), gf.S(7), gf.S(W - 8), gf.S(H - 8)],
                        gf.S(18), outline=(148, 124, 74, 255), width=SS)
    gf.text(im, (80, 34), "·", gf.DISPLAY_RG, 13.5, champ + (255,))
    for x0, x1 in ((34, 76), (96, 138)):
        d.line([gf.S(x0), gf.S(54), gf.S(x1), gf.S(54)],
               fill=(138, 114, 68, 255), width=SS)
    d.polygon([(gf.S(86), gf.S(50)), (gf.S(90), gf.S(54)),
               (gf.S(86), gf.S(58)), (gf.S(82), gf.S(54))], fill=gold + (255,))
    colon(im, 90, 110, 2.6, champ)
    d.line([gf.S(34), gf.S(146), gf.S(138), gf.S(146)],
           fill=(112, 92, 56, 255), width=SS)
    gf.icon_steps(im, 48, 170, 20, gold)
    gf.icon_heart(im, 124, 170, 19, (240, 214, 160), (196, 152, 76))
    var.icon_flame(im, 48, 232, 22, (212, 150, 80), inner=champ)
    for cx, cy, label in ((48, 212, "PASSOS"), (124, 212, "BPM"),
                          (48, 274, "KCAL"), (124, 274, "BATERIA")):
        gf.text(im, (cx, cy), label, gf.DISPLAY_RG, 8, muted + (255,),
                tracking=1.6)
    d.line([gf.S(86), gf.S(160), gf.S(86), gf.S(282)],
           fill=(78, 66, 44, 255), width=SS)
    d.line([gf.S(28), gf.S(222), gf.S(144), gf.S(222)],
           fill=(78, 66, 44, 255), width=SS)
    gf.text(im, (86, 300), "KUSTER", gf.DISPLAY_RG, 9.5,
            (186, 154, 96, 255), tracking=5)
    bg = finish(im, W, H)
    stops_time = [(0.15, (255, 255, 255)), (0.85, champ)]
    arrays = {
        "weekday": weekday_array(bg, 34, 25, 36, 18, gf.DISPLAY_RG, 13.5,
                                 champ, tracking=3),
        "date_dia": digit_array(bg, 87, 25, 10, 18, gf.DISPLAY_RG, 13.5, champ),
        "date_sep": [text_on(patch(bg, 107, 25, 7, 18), "/",
                             gf.DISPLAY_RG, 13.5, champ)],
        "date_mes": digit_array(bg, 114, 25, 10, 18, gf.DISPLAY_RG, 13.5, champ),
        "time_h1": gradient_digit_array(bg, 16, 69, 31, 62, gf.DISPLAY_XL, 58, stops_time),
        "time_h2": gradient_digit_array(bg, 47, 69, 31, 62, gf.DISPLAY_XL, 58, stops_time),
        "time_m1": gradient_digit_array(bg, 94, 69, 31, 62, gf.DISPLAY_XL, 58, stops_time),
        "time_m2": gradient_digit_array(bg, 125, 69, 31, 62, gf.DISPLAY_XL, 58, stops_time),
        "steps_invisible": [patch(bg, 76, 306, 20, 6)] * 11,
        "steps_digits": digit_array(bg, 15, 181, 11, 22, gf.DISPLAY_MD, 19, soft),
        "heart_digits": digit_array(bg, 102, 181, 11, 22, gf.DISPLAY_MD, 19, soft),
        "heart_dash": [text_on(patch(bg, 102, 181, 33, 22), "--",
                               gf.DISPLAY_MD, 17, muted)],
        "cal_digits": digit_array(bg, 20, 243, 11, 22, gf.DISPLAY_MD, 19, soft),
        "battery_icon": battery_icon_array(bg, 108, 224, 32, 16, gold, champ),
        "battery_digits": digit_array(bg, 95, 243, 11, 22, gf.DISPLAY_MD, 19, soft),
        "percent": [text_on(patch(bg, 128, 243, 15, 22), "%",
                            gf.DISPLAY_MD, 19, soft)],
    }
    layout = {
        372: ("weekday", 34, 25, 0, 1),
        295: ("date_dia", 87, 25, 0, 2), 282: ("date_sep", 107, 25, 0, 1),
        265: ("date_mes", 114, 25, 0, 2),
        398: ("time_h1", 16, 69, 0, 1), 411: ("time_h2", 47, 69, 0, 1),
        437: ("time_m1", 94, 69, 0, 1), 450: ("time_m2", 125, 69, 0, 1),
        502: ("steps_invisible", 76, 306, 0, 1),
        554: ("steps_digits", 15, 181, 0, 5),
        623: ("heart_dash", 102, 181, 0, 1),
        636: ("heart_digits", 102, 181, 0, 3),
        723: ("cal_digits", 20, 243, 0, 4),
        153: ("battery_icon", 108, 224, 0, 1),
        205: ("battery_digits", 95, 3, 1, 3),     # y efetivo 243
        192: ("percent", 128, 3, 1, 1),
    }
    extra = {"ampm": (136, 282), "sec_digits": (12, 282),
             "cal_ring": (10, 274)}
    save_face18("elegante-calorias", bg, arrays, layout, extra)


# --------------------------------------------------------------- Esportiva
def esportiva_segundos():
    im = gf.bg_canvas([(0, (10, 18, 34)), (0.6, (5, 10, 20)),
                       (1, (2, 4, 10))], "vert")
    lime, cyan = (163, 255, 18), (0, 220, 255)
    orange, pink = (255, 140, 0), (255, 45, 120)
    for i, col in enumerate((lime, cyan, pink)):
        x = 76 + i * 11
        gf.translucent_polygon(im, [(x + 12, 4), (x + 18, 4), (x, 40),
                                    (x - 6, 40)], col + (215,))
    gf.card(im, (112, 12, 160, 37), 8, (163, 255, 18, 26), lime + (255,),
            width=1.3)
    colon(im, 65, 83, 3.2, (235, 246, 255))
    gf.card(im, (14, 104, 104, 109), 2.5, (255, 255, 255, 255),
            grad_stops=[(0, lime), (1, cyan)])
    gf.card(im, (110, 104, 132, 109), 2.5, pink + (255,))
    gf.ring(im, 126, 162, 38, 8, 0.62, [(0, orange), (1, pink)])  # pulso estatico
    gf.icon_heart(im, 126, 140, 17, (255, 170, 190), pink)
    gf.text(im, (126, 180), "BPM", gf.COND_SB, 8.5,
            (255, 180, 200, 255), tracking=1.6)
    gf.card(im, (10, 216, 162, 248), 10, (16, 28, 48, 225), cyan + (255,))
    var.icon_clock(im, 34, 232, 24, cyan)
    gf.text(im, (54, 232), "SEGUNDOS", gf.COND_SB, 11,
            (180, 240, 255, 255), anchor="lm", tracking=1)
    gf.icon_bolt(im, 17, 268, 16, lime)
    gf.text(im, (27, 268), "BATERIA", gf.COND_SB, 10.5,
            (170, 195, 220, 255), anchor="lm", tracking=2)
    gf.text(im, (86, 306), "KUSTER SPORT", gf.COND_SB, 9,
            (150, 175, 205, 255), tracking=3)
    bg = finish(im, W, H)
    arrays = {
        "date_dia": digit_array(bg, 10, 15, 9, 18, gf.COND_SB, 17, WHITE),
        "date_sep": [text_on(patch(bg, 28, 15, 6, 18), "/",
                             gf.COND_SB, 17, WHITE)],
        "date_mes": digit_array(bg, 34, 15, 9, 18, gf.COND_SB, 17, WHITE),
        "weekday": weekday_array(bg, 114, 16, 44, 18, gf.COND_XB_IT, 15,
                                 lime, tracking=1.5),
        "time_digits": digit_array(bg, 26, 44, 27, 60, gf.COND_XB_IT, 56,
                                   (232, 244, 255)),
        "steps_ring": ring_array2(
            bg, 4, 122, 84, [(0, lime), (1, cyan)], (32, 46, 68),
            width=8, cell_h=80, radius=37, icon="steps", icon_cy=18,
            icon_size=19, icon_color=lime, label="PASSOS", label_cy=58,
            label_font=gf.COND_SB, label_size=8.5,
            label_color=(170, 230, 160), label_tracking=1.6),
        "steps_digits": digit_array(bg, 13, 151, 11, 25, gf.COND_BD, 21, WHITE),
        "heart_digits": digit_array(bg, 100, 150, 13, 27, gf.COND_BD, 25, WHITE),
        "heart_dash": [text_on(patch(bg, 100, 150, 39, 27), "--",
                               gf.COND_BD, 22, (255, 180, 200))],
        "sec_d1": digit_array(bg, 126, 218, 12, 28, gf.COND_XB_IT, 24, WHITE),
        "sec_d2": digit_array(bg, 138, 218, 12, 28, gf.COND_XB_IT, 24, WHITE),
        "battery_bar": bar_array(bg, 12, 280, 148, 10,
                                 [(0, (0, 220, 140)), (1, lime)],
                                 track=(40, 58, 84, 255)),
        "battery_digits": digit_array(bg, 120, 259, 10, 19,
                                      gf.COND_XB_IT, 17, WHITE),
        "percent": [text_on(patch(bg, 146, 259, 14, 19), "%",
                            gf.COND_XB_IT, 17, WHITE)],
    }
    layout = {
        295: ("date_dia", 10, 15, 0, 2), 282: ("date_sep", 28, 15, 0, 1),
        265: ("date_mes", 34, 15, 0, 2), 372: ("weekday", 114, 16, 0, 1),
        398: ("time_digits", 26, 44, 0, 1),
        411: ("time_digits", 53, 44, 0, 1),
        437: ("time_digits", 92, 44, 0, 1),
        450: ("time_digits", 119, 44, 0, 1),
        476: ("sec_d1", 126, 218, 0, 1), 489: ("sec_d2", 138, 218, 0, 1),
        502: ("steps_ring", 4, 122, 0, 1),
        554: ("steps_digits", 13, 151, 0, 5),
        623: ("heart_dash", 100, 150, 0, 1),
        636: ("heart_digits", 100, 150, 0, 3),
        153: ("battery_bar", 12, 40, 1, 1),       # y efetivo 280
        205: ("battery_digits", 116, 19, 1, 3),   # y efetivo 259
        192: ("percent", 146, 19, 1, 1),
    }
    extra = {"ampm": (146, 104), "cal_ring": (0, 224),
             "cal_digits": (58, 298)}
    save_face18("esportiva-segundos", bg, arrays, layout, extra)


# -------------------------------------------------------------- Azul escuro
def azul_escuro_estresse():
    im = gf.bg_canvas([(0, (2, 10, 38)), (0.55, (3, 22, 66)),
                       (1, (1, 5, 20))], "vert")
    gf.glow(im, 150, 60, 70, (0, 180, 255), 80)
    gf.glow(im, 10, 280, 65, (120, 0, 255), 70)
    cyan, magenta = (0, 229, 255), (255, 64, 200)
    glass, line = (4, 18, 48, 190), (90, 190, 255, 255)
    gf.card(im, (10, 12, 84, 39), 13, glass, line)
    gf.card(im, (92, 12, 162, 39), 13, (0, 229, 255, 235))
    colon(im, 73, 91, 3, WHITE)
    gf.card(im, (44, 112, 128, 117), 2.5, (255, 255, 255, 255),
            grad_stops=[(0, cyan), (0.55, (80, 120, 255)), (1, magenta)])
    gf.card(im, (10, 128, 82, 206), 16, glass, cyan + (255,))
    gf.text(im, (19, 142), "PASSOS", gf.DISPLAY_SB, 8.5,
            (140, 240, 255, 255), anchor="lm", tracking=1.2)
    gf.icon_steps(im, 68, 142, 17, cyan)
    gf.card(im, (90, 128, 162, 206), 16, glass, magenta + (255,))
    gf.text(im, (99, 142), "PULSO", gf.DISPLAY_SB, 8.5,
            (255, 180, 230, 255), anchor="lm", tracking=1.2)
    gf.icon_heart(im, 148, 142, 16, (255, 170, 225), magenta)
    gf.text(im, (133, 174), "bpm", gf.DISPLAY_MD, 10.5,
            (255, 205, 240, 255), anchor="lm")
    gf.progress_bar(im, (99, 190, 153, 197), 0.62,   # pulso sem slot
                    [(0, (255, 140, 60)), (1, magenta)])
    gf.card(im, (10, 216, 162, 252), 17, glass, (80, 255, 190, 255))
    icon_stress(im, 34, 234, 26, (80, 255, 190))
    gf.text(im, (54, 234), "SEGUNDOS", gf.DISPLAY_SB, 11,
            (190, 255, 225, 255), anchor="lm", tracking=1.5)
    gf.card(im, (10, 262, 162, 292), 14, glass, line)
    gf.icon_bolt(im, 28, 277, 17, (255, 214, 0))
    gf.text(im, (86, 306), "KUSTER GAMES", gf.DISPLAY_SB, 8.5,
            (170, 220, 255, 220), tracking=3)
    bg_clean = finish(im, W, H)
    stops_time = [(0, (140, 240, 255)), (0.5, (255, 255, 255)),
                  (1, (170, 200, 255))]
    arrays = {
        "date_dia": digit_array(bg_clean, 26, 17, 9, 18, gf.DISPLAY_SB, 15, WHITE),
        "date_sep": [text_on(patch(bg_clean, 44, 17, 6, 18), "/",
                             gf.DISPLAY_SB, 15, WHITE)],
        "date_mes": digit_array(bg_clean, 50, 17, 9, 18, gf.DISPLAY_SB, 15, WHITE),
        "weekday": weekday_array(bg_clean, 105, 17, 44, 18, gf.DISPLAY_XB, 14,
                                 (2, 20, 50), tracking=2),
        "time_h1": gradient_digit_array(bg_clean, 15, 53, 31, 58, gf.DISPLAY_BLK, 55, stops_time),
        "time_h2": gradient_digit_array(bg_clean, 46, 53, 31, 58, gf.DISPLAY_BLK, 55, stops_time),
        "time_m1": gradient_digit_array(bg_clean, 95, 53, 31, 58, gf.DISPLAY_BLK, 55, stops_time),
        "time_m2": gradient_digit_array(bg_clean, 126, 53, 31, 58, gf.DISPLAY_BLK, 55, stops_time),
        "steps_bar": bar_array(bg_clean, 19, 190, 54, 7,
                               [(0, (0, 140, 255)), (1, cyan)]),
        "steps_digits": digit_array(bg_clean, 32, 156, 14, 28, gf.DISPLAY_XB, 24, WHITE),
        "heart_digits": digit_array(bg_clean, 104, 156, 14, 28, gf.DISPLAY_XB, 24, WHITE),
        "heart_dash": [text_on(patch(bg_clean, 86, 156, 42, 28), "--",
                               gf.DISPLAY_XB, 22, (255, 205, 240))],
        "sec_digits": digit_array(bg_clean, 128, 220, 14, 28,
                                  gf.DISPLAY_XB, 22, WHITE),
        "battery_bar": bar_array(bg_clean, 42, 272, 74, 10,
                                 [(0, (0, 230, 140)), (1, cyan)],
                                 track=(255, 255, 255, 55)),
        "battery_digits": digit_array(bg_clean, 124, 269, 9, 18,
                                      gf.DISPLAY_XB, 15, WHITE),
        "percent": [text_on(patch(bg_clean, 142, 269, 14, 18), "%",
                            gf.DISPLAY_XB, 15, WHITE)],
    }
    gf.text(im, (158, 234), "s", gf.DISPLAY_MD, 10, (220, 235, 245, 255), anchor="lm")
    bg = finish(im, W, H)
    layout = {
        295: ("date_dia", 26, 17, 0, 2), 282: ("date_sep", 44, 17, 0, 1),
        265: ("date_mes", 50, 17, 0, 2), 372: ("weekday", 105, 17, 0, 1),
        398: ("time_h1", 15, 53, 0, 1), 411: ("time_h2", 46, 53, 0, 1),
        437: ("time_m1", 95, 53, 0, 1), 450: ("time_m2", 126, 53, 0, 1),
        502: ("steps_bar", 19, 190, 0, 1),
        554: ("steps_digits", 4, 156, 0, 5),
        476: ("sec_digits", 128, 220, 0, 1),
        489: ("sec_digits", 142, 220, 0, 1),
        623: ("heart_dash", 86, 156, 0, 1),
        636: ("heart_digits", 86, 156, 0, 3),
        153: ("battery_bar", 42, 32, 1, 1),       # y efetivo 272
        205: ("battery_digits", 115, 29, 1, 3),   # y efetivo 269
        192: ("percent", 142, 29, 1, 1),
    }
    extra = {"ampm": (2, 290),
             "cal_ring": (0, 284), "cal_digits": (156, 292)}
    save_face18("azul-escuro-estresse", bg, arrays, layout, extra)


# -------------------------------------------------------------- Black total
def black_total_calorias():
    im = Image.new("RGBA", (W * SS, H * SS), (0, 0, 0, 255))
    lime, muted, soft = (163, 255, 18), (130, 138, 148), (210, 216, 224)
    d = gf.draw(im)
    d.rounded_rectangle([gf.S(6), gf.S(6), gf.S(W - 7), gf.S(H - 7)],
                        gf.S(20), outline=(45, 52, 60, 255), width=SS)
    gf.card(im, (112, 17, 152, 39), 10, (0, 0, 0, 255), lime + (255,),
            width=1.2)
    colon(im, 72, 92, 3.2, WHITE)
    gf.card(im, (56, 114, 116, 117), 1.5, lime + (255,))
    gf.icon_steps(im, 36, 150, 22, lime)
    gf.icon_heart(im, 36, 198, 22, (255, 170, 190), (255, 45, 95))
    var.icon_flame(im, 36, 246, 24, (255, 110, 0))
    for cy, label in ((150, "PASSOS"), (198, "BATIMENTO"),
                      (246, "CALORIAS")):
        gf.text(im, (58, cy - 11), label, gf.DISPLAY_SB, 8.5,
                muted + (255,), anchor="lm", tracking=1.8)
        if cy < 246:
            d.line([gf.S(24), gf.S(cy + 24), gf.S(148), gf.S(cy + 24)],
                   fill=(35, 40, 48, 255), width=SS)
    # sufixos estaticos apos as casas de digito (72 bpm / 386 kcal)
    gf.text(im, (88, 209), "bpm", gf.DISPLAY_XB, 21, WHITE + (255,),
            anchor="lm")
    gf.text(im, (102, 257), "kcal", gf.DISPLAY_XB, 21, WHITE + (255,),
            anchor="lm")
    gf.text(im, (86, 306), "KUSTER BLACK", gf.DISPLAY_SB, 8.5,
            muted + (255,), tracking=3)
    bg = finish(im, W, H)
    arrays = {
        "date_dia": digit_array(bg, 28, 19, 8, 18, gf.DISPLAY_MD, 14, soft),
        "date_sep": [text_on(patch(bg, 44, 19, 6, 18), "/",
                             gf.DISPLAY_MD, 14, soft)],
        "date_mes": digit_array(bg, 50, 19, 8, 18, gf.DISPLAY_MD, 14, soft),
        "weekday": weekday_array(bg, 110, 19, 44, 18, gf.DISPLAY_SB, 12,
                                 lime, tracking=1.5),
        "time_digits": digit_array(bg, 14, 52, 31, 60, gf.DISPLAY_BLK, 56, WHITE),
        "steps_invisible": [patch(bg, 76, 312, 20, 6)] * 11,
        # recorte limpo em x=58; layout com casa em branco a esquerda
        "steps_digits": digit_array(bg, 58, 150, 14, 24, gf.DISPLAY_XB, 21, WHITE),
        "heart_digits": digit_array(bg, 58, 198, 14, 24, gf.DISPLAY_XB, 21, WHITE),
        "heart_dash": [text_on(patch(bg, 58, 198, 28, 24), "--",
                               gf.DISPLAY_XB, 21, muted)],
        "cal_digits": digit_array(bg, 58, 246, 14, 24, gf.DISPLAY_XB, 21, WHITE),
        "battery_bar": bar_array(bg, 24, 282, 84, 8,
                                 [(0, (0, 220, 140)), (1, lime)],
                                 track=(35, 40, 48, 255)),
        "battery_digits": digit_array(bg, 124, 277, 8, 18,
                                      gf.DISPLAY_MD, 14, soft),
        "percent": [text_on(patch(bg, 140, 277, 9, 18), "%",
                            gf.DISPLAY_MD, 14, soft)],
    }
    layout = {
        295: ("date_dia", 28, 19, 0, 2), 282: ("date_sep", 44, 19, 0, 1),
        265: ("date_mes", 50, 19, 0, 2), 372: ("weekday", 110, 19, 0, 1),
        398: ("time_digits", 14, 52, 0, 1),
        411: ("time_digits", 45, 52, 0, 1),
        437: ("time_digits", 96, 52, 0, 1),
        450: ("time_digits", 127, 52, 0, 1),
        502: ("steps_invisible", 76, 312, 0, 1),
        554: ("steps_digits", 44, 150, 0, 5),
        623: ("heart_dash", 58, 198, 0, 1),
        636: ("heart_digits", 44, 198, 0, 3),
        723: ("cal_digits", 44, 246, 0, 4),
        153: ("battery_bar", 24, 42, 1, 1),       # y efetivo 282
        205: ("battery_digits", 116, 37, 1, 3),   # y efetivo 277
        192: ("percent", 140, 37, 1, 1),
    }
    extra = {"ampm": (0, 118), "sec_digits": (148, 118),
             "cal_ring": (0, 224)}
    save_face18("black-total-calorias", bg, arrays, layout, extra)


def verify():
    """Rele os arquivos: tamanho, CRC, scan_entries, asset, bitmap."""
    expect = {
        "minimal-estresse": (20, False), "vibrante-spo2": (20, False),
        "elegante-calorias": (20, False),
        "esportiva-segundos": (20, False),
        "azul-escuro-estresse": (20, False),
        "black-total-calorias": (20, False),
    }
    for slug, (n_entries, bitmap_ff) in expect.items():
        data = (HERE / f"kuster-{slug}-formato-v.bin").read_bytes()
        asset = (ASSETS / f"face-kuster-{slug}-v.bin").read_bytes()
        assert len(data) == 535204 and data == asset, slug
        assert struct.unpack("<I", data[-4:])[0] == crc_new32(data[:-4]), slug
        entries = scan_entries(data[:-4])
        assert len(entries) == n_entries, (slug, len(entries))
        assert data[114:122] == (b"\xff" * 8 if bitmap_ff
                                 else packer.GLOBAL_BLOCK[14:22]), slug
        assert data[:20] == packer.FACE_ID, slug
        thumb = Image.open(ASSETS / f"thumb-{slug}.png")
        valid = Image.open(HERE / f"validacao-{slug}.png")
        assert thumb.size == (172, 320) and valid.size == (688, 1280), slug
        print(f"OK {slug}: bin/asset {len(data)} B identicos, CRC confere, "
              f"scan_entries={len(entries)} bitmap_ff={bitmap_ff}, "
              f"thumb {thumb.size}, validacao {valid.size}, "
              f"md5={hashlib.md5(data).hexdigest()}")


if __name__ == "__main__":
    minimal_estresse()
    vibrante_spo2()
    elegante_calorias()
    esportiva_segundos()
    azul_escuro_estresse()
    black_total_calorias()
    verify()
