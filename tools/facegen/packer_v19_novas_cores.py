#!/usr/bin/env python3
"""4 faces novas de cores + Esportiva 2 sem clima, formato V (2026-12-22).

Base visual: gerar_preview_novas_cores.py
(preview-novas-*.png): Aurora (autoral teal/violeta, KCAL),
Magma (vermelho/laranja, SEG.), Floresta (verde/lima, KCAL),
Sakura (rosa, SEG.). Passos (554) + batimento (636/623) fixos;
3o item real: calorias 723 N4 (Aurora/Floresta) ou segundos
476/489 (Magma/Sakura). Sem slot 583, sem clima.

Esportiva 2: mesma face esportiva anterior (packer_v11.esportiva,
que tinha pilula de clima "--°" estatica) regenerada SEM a pilula
de clima (sem cartao/icone/"--°"/"CLIMA"); todo o resto nas
mesmas posicoes, extras invisiveis no padrao v18.

Padrao packer_v18: blob cru 535200 B + CRCNew32 = 535204 B,
20 entries, bloco global original (sem bitmap FF), extras
invisiveis (recortes do fundo) p/ slots nao usados:
AM/PM 385, segundos 476/489, anel calorias 671, digitos
calorias 723 -- exceto quando o slot e o 3o item real.
Slots: data dia 295 / "/" 282 / mes 265, semana 372,
hora 398/411/437/450, passos 502/554, batimento 623/636,
bateria 153/205/192.

Desvios vs previa novas cores:
- celulas opacas sobre recorte do fundo; espacamento dos
  digitos e a largura da celula (hora 26px/digito, fonte
  NotoSans-Bold 46, celula 26px);
- sem anel/barra de progresso de passos na previa: slot 502
  invisivel (como elegante/black na v18), passos so nos digitos;
- barra de bateria cnt11: validacao mostra ~90% com digitos
  de exemplo 85% (como v18);
- 5o digito de passos / 3o de bpm / 4o de kcal / 3o de bateria
  preenchem a casa da esquerda (valor de exemplo centrado).
"""
import hashlib
import shutil
import struct
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import gerar_preview_faces as gf  # noqa: E402
import packer  # noqa: E402
import packer_v11 as v11  # noqa: E402
import packer_v18_sem_clima_variadas as v18  # noqa: E402
from manifest_study import scan_entries  # noqa: E402
from packer_v7 import crc_new32  # noqa: E402
from PIL import Image, ImageChops, ImageDraw, ImageStat  # noqa: E402

HERE = Path(__file__).resolve().parent
ASSETS = HERE / "app/app/src/main/assets"
SS, W, H = v11.SS, v11.W, v11.H
WHITE = (255, 255, 255)
BOLD = "/usr/share/fonts/truetype/noto/NotoSans-Bold.ttf"
REGULAR = "/usr/share/fonts/truetype/noto/NotoSans-Regular.ttf"
finish, patch, text_on = v11.finish, v11.patch, v11.text_on
digit_array, weekday_array, bar_array = (
    v11.digit_array, v11.weekday_array, v11.bar_array)

PREVIEW172 = {
    "aurora": "preview-novas-autoral-aurora-172.png",
    "magma": "preview-novas-magma-172.png",
    "floresta": "preview-novas-floresta-172.png",
    "sakura": "preview-novas-sakura-172.png",
    # esportiva anterior (com clima) so p/ medir o diff da remocao
    "esportiva-2": "preview-face-esportiva-172.png",
}

# slug -> (gradiente c1, c2, acento, 3o item "kcal"|"seg")
NOVAS = {
    "aurora": ((4, 30, 40), (40, 10, 70), (0, 255, 200), "kcal"),
    "magma": ((40, 4, 4), (120, 20, 0), (255, 170, 0), "seg"),
    "floresta": ((4, 40, 20), (10, 80, 40), (170, 255, 60), "kcal"),
    "sakura": ((50, 10, 40), (110, 30, 70), (255, 150, 200), "seg"),
}


def save_face19(slug, bg, arrays, layout, extra_pos):
    blob, face, slots = v18.build_blob18(bg, arrays, layout, extra_pos,
                                         bitmap_ff=False)
    out = blob + struct.pack("<I", crc_new32(blob))
    assert len(blob) == v11.TARGET_BLOB == 535200
    assert len(out) == 535204
    assert struct.unpack("<I", out[-4:])[0] == crc_new32(out[:-4])
    assert 583 not in slots, slug
    entries = scan_entries(blob)
    assert [e["slot"] for e in entries] == slots, (
        slug, [e["slot"] for e in entries], slots)
    assert len(entries) == 20, (slug, len(entries))
    assert blob[114:122] == packer.GLOBAL_BLOCK[14:22], slug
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
          f"entries={len(entries)} bitmap_ff=False")
    print(f"  md5={hashlib.md5(out).hexdigest()} "
          f"sha256={hashlib.sha256(out).hexdigest()}")
    print(f"  bin={bin_path.name} asset={asset.name} thumb={thumb.name} "
          f"validacao=validacao-{slug}.png slots={slots}")
    print(f"  diff medio vs {PREVIEW172[slug]} (RGB): "
          f"{diff[0]:.2f}/{diff[1]:.2f}/{diff[2]:.2f}")
    return out


def grad_canvas(c1, c2):
    """Gradiente diagonal da previa: t = 0.4*x/W + 0.6*y/H."""
    yy, xx = np.mgrid[0:H * SS, 0:W * SS]
    t = xx / (W * SS) * 0.4 + yy / (H * SS) * 0.6
    arr = np.stack([c1[i] + (c2[i] - c1[i]) * t for i in range(3)],
                   axis=2).astype(np.uint8)
    return Image.fromarray(arr, "RGB").convert("RGBA")


# ------------------------------------------------------- novas cores (x4)
def nova_cor(slug):
    c1, c2, accent, terceiro = NOVAS[slug]
    im = grad_canvas(c1, c2)
    # pilulas data / semana
    gf.card(im, (18, 14, 76, 34), 10, (255, 255, 255, 35))
    gf.card(im, (96, 14, 154, 34), 10, accent + (255,))
    # dois-pontos da hora + barra de acento
    d = gf.draw(im)
    for cy in (68, 88):
        d.ellipse([gf.S(86 - 2.8), gf.S(cy - 2.8),
                   gf.S(86 + 2.8), gf.S(cy + 2.8)], fill=WHITE + (255,))
    gf.card(im, (46, 108, 126, 112), 2, accent + (255,))
    # cartoes passos / pulso / 3o item / bateria
    gf.card(im, (14, 126, 82, 190), 12, (0, 0, 0, 90))
    gf.card(im, (90, 126, 158, 190), 12, (0, 0, 0, 90))
    gf.card(im, (14, 202, 158, 246), 12, (0, 0, 0, 90))
    gf.card(im, (14, 258, 158, 288), 12, (0, 0, 0, 90))
    gf.text(im, (48, 140), "PASSOS", BOLD, 9, accent + (255,))
    gf.text(im, (124, 140), "PULSO", BOLD, 9, (255, 120, 140, 255))
    gf.text(im, (124, 182), "bpm", REGULAR, 9, (200, 200, 200, 255))
    label = "KCAL" if terceiro == "kcal" else "SEG."
    gf.text(im, (52, 224), label, BOLD, 12, accent + (255,))
    gf.text(im, (86, 306), "KUSTER GAMES", BOLD, 9,
            (255, 255, 255, 180))
    bg = finish(im, W, H)

    arrays = {
        "date_dia": digit_array(bg, 29, 15, 8, 18, BOLD, 12, WHITE),
        "date_sep": [text_on(patch(bg, 45, 15, 5, 18), "/", BOLD, 12,
                             WHITE)],
        "date_mes": digit_array(bg, 50, 15, 8, 18, BOLD, 12, WHITE),
        "weekday": weekday_array(bg, 103, 15, 44, 18, BOLD, 12,
                                 (10, 10, 20), tracking=0),
        # array por posicao: recorte do gradiente no proprio x
        # (array unico deixava retangulo visivel nos minutos)
        "time_h1": digit_array(bg, 27, 51, 26, 54, BOLD, 46, WHITE),
        "time_h2": digit_array(bg, 53, 51, 26, 54, BOLD, 46, WHITE),
        "time_m1": digit_array(bg, 93, 51, 26, 54, BOLD, 46, WHITE),
        "time_m2": digit_array(bg, 119, 51, 26, 54, BOLD, 46, WHITE),
        "steps_invisible": [patch(bg, 76, 313, 20, 5)] * 11,
        # recorte limpo do interior do cartao (x=30); layout x=13
        "steps_digits": digit_array(bg, 30, 150, 12, 28, BOLD, 20, WHITE),
        "heart_digits": digit_array(bg, 100, 150, 12, 28, BOLD, 20, WHITE),
        "heart_dash": [text_on(patch(bg, 100, 150, 36, 28), "--",
                               BOLD, 18, (200, 200, 200))],
        "battery_bar": bar_array(bg, 24, 270, 80, 7,
                                 [(0, (80, 230, 120)), (1, (80, 230, 120))],
                                 track=(255, 255, 255, 60)),
        # recorte limpo em x=118; layout com casa em branco a esquerda
        "battery_digits": digit_array(bg, 118, 265, 9, 16, BOLD, 13, WHITE),
        "percent": [text_on(patch(bg, 136, 265, 11, 16), "%",
                            BOLD, 13, WHITE)],
    }
    layout = {
        295: ("date_dia", 29, 15, 0, 2), 282: ("date_sep", 45, 15, 0, 1),
        265: ("date_mes", 50, 15, 0, 2), 372: ("weekday", 103, 15, 0, 1),
        398: ("time_h1", 27, 51, 0, 1),
        411: ("time_h2", 53, 51, 0, 1),
        437: ("time_m1", 93, 51, 0, 1),
        450: ("time_m2", 119, 51, 0, 1),
        502: ("steps_invisible", 76, 313, 0, 1),
        554: ("steps_digits", 13, 150, 0, 5),
        623: ("heart_dash", 100, 150, 0, 1),
        636: ("heart_digits", 100, 150, 0, 3),
        153: ("battery_bar", 24, 30, 1, 1),       # y efetivo 270
        205: ("battery_digits", 109, 25, 1, 3),   # y efetivo 265
        192: ("percent", 136, 25, 1, 1),
    }
    if terceiro == "kcal":
        # recorte limpo em x=100; layout x=95 (386 centrado em 122)
        arrays["cal_digits"] = digit_array(bg, 100, 213, 11, 22,
                                           BOLD, 18, WHITE)
        layout[723] = ("cal_digits", 95, 213, 0, 4)
        extra = {"ampm": (0, 290), "sec_digits": (146, 290),
                 "cal_ring": (136, 284)}
    else:
        arrays["sec_digits"] = digit_array(bg, 111, 213, 11, 22,
                                           BOLD, 18, WHITE)
        layout[476] = ("sec_digits", 111, 213, 0, 1)
        layout[489] = ("sec_digits", 122, 213, 0, 1)
        extra = {"ampm": (0, 290), "cal_ring": (136, 284),
                 "cal_digits": (0, 262)}
    save_face19(slug, bg, arrays, layout, extra)


# ------------------------------------------------- Esportiva 2 (sem clima)
def esportiva_2():
    """packer_v11.esportiva sem o cartao de clima "--°"."""
    im = gf.bg_canvas([(0, (10, 18, 34)), (0.6, (5, 10, 20)),
                       (1, (2, 4, 10))], "vert")
    lime, cyan = (163, 255, 18), (0, 220, 255)
    orange, pink = (255, 140, 0), (255, 45, 120)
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
    # SEM cartao de clima (antes: cartao 10,122-162,152 + icone +
    # "--°" + "CLIMA"); area fica so com o fundo/pontinhos.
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
        "date_digits": digit_array(bg, 12, 15, 11, 20, gf.COND_SB, 16,
                                   white),
        "date_sep": [text_on(patch(bg, 34, 15, 6, 20), "/",
                             gf.COND_SB, 15, white)],
        "weekday": weekday_array(bg, 114, 15, 44, 18, gf.COND_XB_IT, 14,
                                 lime, tracking=1.5),
        "time_digits": digit_array(bg, 7, 48, 34, 54, gf.COND_XB_IT, 52,
                                   white),
        "steps_ring": v11.ring_array(
            bg, 10, 167, 72, [(0, lime), (1, cyan)], (32, 46, 68),
            width=8, icon="steps", label="PASSOS",
            label_color=(170, 230, 160)),
        "steps_digits": digit_array(
            Image.new("RGB", (W, H), (6, 11, 22)), 21, 190, 10, 22,
            gf.COND_BD, 19, white),
        "heart_digits": digit_array(bg, 108, 192, 12, 24, gf.COND_BD, 22,
                                    white),
        "heart_dash": [text_on(patch(bg, 108, 192, 36, 24), "--",
                               gf.COND_BD, 20, (255, 180, 200))],
        "battery_bar": bar_array(bg, 12, 274, 148, 10,
                                 [(0, (0, 220, 140)), (1, lime)],
                                 track=(40, 58, 84, 255)),
        "battery_digits": digit_array(bg, 118, 253, 11, 18,
                                      gf.COND_XB_IT, 16, white),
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
    save_face19("esportiva-2", bg, arrays, layout, extra)


def verify():
    """Rele os arquivos: tamanho, CRC, scan_entries, asset, bitmap."""
    for slug in ("aurora", "magma", "floresta", "sakura", "esportiva-2"):
        data = (HERE / f"kuster-{slug}-formato-v.bin").read_bytes()
        asset = (ASSETS / f"face-kuster-{slug}-v.bin").read_bytes()
        assert len(data) == 535204 and data == asset, slug
        assert struct.unpack("<I", data[-4:])[0] == crc_new32(data[:-4]), slug
        entries = scan_entries(data[:-4])
        slots = [e["slot"] for e in entries]
        assert len(entries) == 20 and 583 not in slots, (slug, slots)
        assert data[114:122] == packer.GLOBAL_BLOCK[14:22], slug
        assert data[:20] == packer.FACE_ID, slug
        thumb = Image.open(ASSETS / f"thumb-{slug}.png")
        valid = Image.open(HERE / f"validacao-{slug}.png")
        assert thumb.size == (172, 320) and valid.size == (688, 1280), slug
        print(f"OK {slug}: bin/asset {len(data)} B identicos, CRC confere, "
              f"scan_entries={len(entries)} sem 583, bitmap original, "
              f"thumb {thumb.size}, validacao {valid.size}, "
              f"md5={hashlib.md5(data).hexdigest()} "
              f"sha256={hashlib.sha256(data).hexdigest()}")


if __name__ == "__main__":
    for _slug in NOVAS:
        nova_cor(_slug)
    esportiva_2()
    verify()
