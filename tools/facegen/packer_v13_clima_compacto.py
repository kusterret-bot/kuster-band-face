#!/usr/bin/env python3
"""Faces clima-compacto aprovadas (2026-12-22) no formato V confirmado.

Base visual: gerar_preview_sem_clima_estresse.py (previews
preview-clima-compacto-<slug>.png). Gera 4 faces, blob cru de
535.200 B + CRCNew32 anexado = 535.204 B cada:

  kuster-<slug>-clima-compacto-formato-v.bin
  app/app/src/main/assets/face-kuster-<slug>-clima-compacto-v.bin
  app/app/src/main/assets/thumb-<slug>-clima-compacto.png
  validacao-<slug>-clima-compacto.png
  (slug = minimal / vibrante / elegante / esportiva)

Fundo = desenho da previa SEM os valores dinamicos: data (dia 295,
"/" 282, mes 265), semana (372), hora (398/411/437/450), passos
(anel/barra 502 + digitos 554 N5), batimento (dash 623 + digitos
636 N3) e bateria (barra/icone 153 + digitos 205 N3 + "%" 192)
entram como arrays nos slots, nas posicoes/tamanhos das previas.
Clima (icone + "--°") e estresse (icone + rotulo + "--") ficam
ESTATICOS no fundo: placeholders honestos, nao atualizam (slots
dinamicos desconhecidos no firmware).

Reusa helpers/compose/build_blob de packer_v11.py sem altera-lo;
so o save e adaptado (nomes clima-compacto). Extras invisiveis
385/476/489/671/723 via EXTRA_LAYOUT do v11 (recortes do fundo,
posicionados sem sobrepor nenhuma celula dinamica).

Desvios inevitaveis vs previa (registrados no relatorio):
- celulas dinamicas opacas sobre recorte do fundo; espacamento dos
  digitos = largura da celula (levemente maior que o avanco da
  fonte), centros casados com a previa;
- hora em gradiente: vibrante/elegante com gradiente real por
  digito (sem a sombra suave da previa, que vazaria da celula);
  esportiva com cor solida clara (gradiente branco->azul-claro da
  previa e sutil e 4 arrays custariam ~68 KB do blob);
- anel/barra de progresso tem 11 quadros (0..100% de 10 em 10):
  a validacao (compose do v11) mostra passos 80% e bateria 90%
  com digitos de exemplo 8432/85%;
- vibrante: barra de pulso e esportiva: anel de pulso nao tem
  slot dinamico -> estaticos no fundo na fracao da previa (62%),
  como o anel de pulso da esportiva do v11;
- elegante: sem anel/barra de passos na previa -> slot 502 entra
  invisivel (recorte do fundo); o icone de bateria da grade e o
  slot 153 (array cnt11 do icone com preenchimento variavel).
"""
import hashlib
import shutil
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import gerar_preview_faces as gf  # noqa: E402
import gerar_preview_melhorada as base  # noqa: E402
import gerar_preview_sem_clima_estresse as prev  # noqa: E402
import packer_v11 as v11  # noqa: E402
from manifest_study import scan_entries  # noqa: E402
from packer_v7 import crc_new32  # noqa: E402
from PIL import Image, ImageChops, ImageDraw, ImageFont, ImageStat  # noqa: E402

HERE = Path(__file__).resolve().parent
ASSETS = HERE / "app/app/src/main/assets"
SS, W, H = v11.SS, v11.W, v11.H
WHITE = gf.WHITE
finish, patch, text_on = v11.finish, v11.patch, v11.text_on
digit_array, weekday_array, bar_array = (
    v11.digit_array, v11.weekday_array, v11.bar_array)


# ------------------------------------------------------- helpers novos
def gradient_digit_array(bg, x, y, w, h, fpath, size, stops):
    """Digitos com o gradiente horizontal da previa (largura toda).

    gerar_preview_faces.gradient_text mapeia o gradiente na largura
    inteira da tela; aqui cada celula recorta o seu trecho.
    """
    p = patch(bg, x, y, w, h)
    grad_full = gf.gradient(W * SS, h * SS, stops, "horiz").convert("RGBA")
    out = []
    for dgt in range(10):
        im = p.resize((w * SS, h * SS), Image.LANCZOS).convert("RGBA")
        mask = Image.new("L", im.size, 0)
        ImageDraw.Draw(mask).text(
            (w * SS / 2, h * SS / 2), str(dgt),
            font=ImageFont.truetype(fpath, round(size * SS)),
            fill=255, anchor="mm")
        grad = grad_full.crop((x * SS, 0, (x + w) * SS, h * SS)).copy()
        grad.putalpha(mask)
        im.alpha_composite(grad)
        out.append(finish(im, w, h))
    return out


def ring_array2(bg, x, y, size, stops, track, width, icon=None,
                icon_cy=None, icon_size=None, icon_color=None,
                label=None, label_cy=None, label_font=None,
                label_size=None, label_color=None, label_tracking=0,
                cell_h=None, radius=None):
    """Anel cnt11 com icone/rotulo em posicao livre (coords da celula).

    cell_h/radius permitem celula retangular (esportiva: 84x80,
    raio 37; h<=80 p/ scan_entries reconhecer a entrada).
    """
    cell_h = cell_h or size
    radius = radius or (size / 2 - width / 2 - 1)
    p = patch(bg, x, y, size, cell_h)
    out = []
    for k in range(11):
        im = p.resize((size * SS, cell_h * SS), Image.LANCZOS).convert("RGBA")
        gf.ring(im, size / 2, cell_h / 2, radius, width,
                k / 10, stops, track=track + (255,))
        if icon == "steps":
            gf.icon_steps(im, size / 2, icon_cy, icon_size, icon_color)
        if label:
            gf.text(im, (size / 2, label_cy), label, label_font,
                    label_size, label_color + (255,),
                    tracking=label_tracking)
        out.append(finish(im, size, cell_h))
    return out


def battery_icon_array(bg, x, y, w, h, color, fill_color):
    """Icone de bateria cnt11 (slot 153 da elegante, grade 2x2)."""
    p = patch(bg, x, y, w, h)
    out = []
    for k in range(11):
        im = p.resize((w * SS, h * SS), Image.LANCZOS).convert("RGBA")
        gf.icon_battery(im, w / 2, h / 2, 28, 14, k / 10,
                        color, fill_color)
        out.append(finish(im, w, h))
    return out


def save_face13(slug, bg, arrays, layout, extra_pos):
    """Igual ao save_face do v11, com nomes clima-compacto."""
    blob, face = v11.build_blob(bg, arrays, layout, extra_pos)
    out = blob + struct.pack("<I", crc_new32(blob))
    assert len(blob) == v11.TARGET_BLOB == 535200
    assert len(out) == 535204
    assert struct.unpack("<I", out[-4:])[0] == crc_new32(out[:-4])
    entries = scan_entries(blob)
    assert len(entries) == 20, (slug, len(entries))
    bin_path = HERE / f"kuster-{slug}-clima-compacto-formato-v.bin"
    bin_path.write_bytes(out)
    asset = ASSETS / f"face-kuster-{slug}-clima-compacto-v.bin"
    shutil.copyfile(bin_path, asset)
    thumb = ASSETS / f"thumb-{slug}-clima-compacto.png"
    face.save(thumb)
    face.resize((W * 4, H * 4), Image.LANCZOS).save(
        HERE / f"validacao-{slug}-clima-compacto.png")
    preview = Image.open(
        HERE / f"preview-clima-compacto-{slug}-172.png").convert("RGB")
    diff = ImageStat.Stat(ImageChops.difference(face, preview)).mean
    print(f"{slug}: {len(out)} B crc={crc_new32(blob):08x} "
          f"entries={len(entries)}")
    print(f"  md5={hashlib.md5(out).hexdigest()} "
          f"sha256={hashlib.sha256(out).hexdigest()}")
    print(f"  bin={bin_path.name} asset={asset.name} thumb={thumb.name} "
          f"validacao=validacao-{slug}-clima-compacto.png")
    print(f"  diff medio vs previa-172 (RGB): "
          f"{diff[0]:.2f}/{diff[1]:.2f}/{diff[2]:.2f}")
    return out


# ---------------------------------------------------------------- Minimal
def minimal():
    im = gf.bg_canvas([(0, (8, 10, 14)), (1, (0, 0, 0))], "vert")
    blue, soft, muted = (96, 180, 255), (203, 213, 225), (128, 140, 155)
    gf.card(im, (92, 20, 140, 39), 9, (13, 32, 54, 255), (30, 64, 110, 255))
    d = gf.draw(im)  # dois-pontos da hora (centro 86,72)
    for cy in (64, 80):
        d.ellipse([gf.S(83.4), gf.S(cy - 2.6), gf.S(88.6), gf.S(cy + 2.6)],
                  fill=WHITE + (255,))
    gf.icon_sun_cloud(im, 66, 104, 0.72)  # clima estatico
    gf.text(im, (102, 106), "--°", gf.DISPLAY_SB, 17, (255, 224, 150, 255))
    gf.card(im, (28, 124, 144, 126), 1, (100, 116, 139, 160))
    gf.icon_heart(im, 44, 202, 34, (255, 140, 160), (255, 84, 112))
    gf.text(im, (124, 207), "bpm", gf.DISPLAY_MD, 11, muted + (255,),
            anchor="lm")
    prev.icon_stress(im, 44, 248, 30, (74, 222, 160))  # estresse estatico
    gf.text(im, (74, 248), "ESTRESSE", gf.DISPLAY_SB, 10,
            (140, 200, 180, 255), anchor="lm", tracking=1.5)
    gf.text(im, (140, 248), "--", gf.DISPLAY_SB, 24, muted + (255,))
    bg = finish(im, W, H)

    arrays = {
        # data centro (58,30) MD15; semana pilula centro (116,30)
        "date_digits": digit_array(bg, 37, 21, 9, 18, gf.DISPLAY_MD, 15, soft),
        "date_sep": [text_on(patch(bg, 55, 21, 6, 18), "/",
                             gf.DISPLAY_MD, 15, soft)],
        "weekday": weekday_array(bg, 94, 21, 44, 18, gf.DISPLAY_SB, 12,
                                 blue, tracking=1),
        # hora centro (86,72) SB40
        "time_digits": digit_array(bg, 36, 50, 23, 44, gf.DISPLAY_SB, 40, WHITE),
        # passos: anel centro (44,152) r~23.5 + digitos centro (112,152)
        "steps_ring": ring_array2(
            bg, 17, 125, 54, [(0, base.BLUE_DEEP), (1, blue)],
            (24, 42, 66), width=5, icon="steps", icon_cy=27,
            icon_size=20, icon_color=blue),
        "steps_digits": digit_array(bg, 67, 137, 15, 31, gf.DISPLAY_SB, 27, WHITE),
        # batimento centro (96,202)
        "heart_digits": digit_array(bg, 66, 187, 15, 31, gf.DISPLAY_SB, 27, WHITE),
        "heart_dash": [text_on(patch(bg, 66, 187, 45, 31), "--",
                               gf.DISPLAY_SB, 24, muted)],
        # bateria: barra (34,282)-(104,290), valor centro (126,287)
        "battery_bar": bar_array(bg, 34, 282, 70, 8,
                                 [(0, (22, 163, 120)), (1, (74, 222, 160))],
                                 track=(40, 50, 66, 255)),
        "battery_digits": digit_array(bg, 102, 278, 9, 18, gf.DISPLAY_MD, 15, soft),
        "percent": [text_on(patch(bg, 129, 278, 13, 18), "%",
                            gf.DISPLAY_MD, 15, soft)],
    }
    layout = {
        295: ("date_digits", 37, 21, 0, 2),
        282: ("date_sep", 55, 21, 0, 1),
        265: ("date_digits", 61, 21, 0, 2),
        372: ("weekday", 94, 21, 0, 1),
        398: ("time_digits", 36, 50, 0, 1),
        411: ("time_digits", 59, 50, 0, 1),
        437: ("time_digits", 91, 50, 0, 1),
        450: ("time_digits", 114, 50, 0, 1),
        502: ("steps_ring", 17, 125, 0, 1),
        554: ("steps_digits", 67, 137, 0, 5),
        623: ("heart_dash", 66, 187, 0, 1),
        636: ("heart_digits", 66, 187, 0, 3),
        153: ("battery_bar", 34, 42, 1, 1),      # y efetivo 282
        205: ("battery_digits", 102, 38, 1, 3),  # y efetivo 278
        192: ("percent", 129, 38, 1, 1),
    }
    extra = {"ampm": (144, 140), "sec_digits": (148, 96),
             "cal_ring": (0, 0), "cal_digits": (58, 298)}
    save_face13("minimal", bg, arrays, layout, extra)


# --------------------------------------------------------------- Vibrante
def vibrante():
    im = gf.bg_canvas([(0, (43, 6, 110)), (0.42, (168, 24, 150)),
                       (0.72, (238, 62, 110)), (1, (255, 122, 24))])
    gf.glow(im, 158, 34, 62, (0, 220, 255), 90)
    gf.glow(im, 8, 300, 70, (255, 214, 0), 80)
    glass, line = (24, 8, 56, 168), (235, 225, 255, 255)
    gf.card(im, (10, 12, 84, 39), 13, glass, line)
    gf.card(im, (92, 12, 162, 39), 13, (255, 214, 0, 235))
    d = gf.draw(im)  # dois-pontos (centro 86,74)
    for cy in (65, 83):
        d.ellipse([gf.S(83), gf.S(cy - 3), gf.S(89), gf.S(cy + 3)],
                  fill=(255, 255, 255, 255))
    gf.card(im, (52, 100, 120, 104), 2, (255, 255, 255, 255),
            grad_stops=[(0, (0, 229, 255)), (0.35, (0, 255, 170)),
                        (0.65, (255, 214, 0)), (1, (255, 64, 160))])
    gf.card(im, (48, 110, 124, 134), 12, glass, line)  # clima estatico
    gf.icon_sun_cloud(im, 70, 120, 0.68)
    gf.text(im, (102, 123), "--°", gf.DISPLAY_XB, 16, (255, 236, 170, 255))
    gf.card(im, (10, 138, 82, 214), 16, glass, (0, 229, 255, 255))
    gf.text(im, (19, 152), "PASSOS", gf.DISPLAY_SB, 8.5,
            (140, 240, 255, 255), anchor="lm", tracking=1.2)
    gf.icon_steps(im, 68, 152, 17, (0, 229, 255))
    gf.card(im, (90, 138, 162, 214), 16, glass, (255, 110, 170, 255))
    gf.text(im, (99, 152), "PULSO", gf.DISPLAY_SB, 8.5,
            (255, 180, 205, 255), anchor="lm", tracking=1.2)
    gf.icon_heart(im, 148, 152, 16, (255, 170, 190), (255, 64, 110))
    gf.text(im, (133, 184), "bpm", gf.DISPLAY_MD, 10.5,
            (255, 200, 220, 255), anchor="lm")
    # barra de pulso sem slot: estatica na fracao da previa
    gf.progress_bar(im, (99, 198, 153, 205), 0.62,
                    [(0, (255, 140, 60)), (1, (255, 64, 140))])
    gf.card(im, (10, 224, 162, 258), 17, glass, (120, 255, 200, 255))
    prev.icon_stress(im, 34, 241, 26, (120, 255, 200))  # estresse estatico
    gf.text(im, (54, 241), "ESTRESSE", gf.DISPLAY_SB, 11,
            (190, 255, 225, 255), anchor="lm", tracking=1.5)
    gf.text(im, (140, 241), "--", gf.DISPLAY_XB, 22, (220, 230, 240, 255))
    gf.card(im, (10, 266, 162, 294), 14, glass, line)
    gf.icon_bolt(im, 28, 280, 17, (255, 214, 0))
    bg = finish(im, W, H)

    stops_time = [(0.08, (0, 229, 255)), (0.42, (255, 255, 255)),
                  (0.68, (255, 240, 170)), (0.95, (255, 196, 0))]
    arrays = {
        # data centro (47,26) SB15; semana centro (127,26) XB14
        "date_digits": digit_array(bg, 26, 17, 9, 18, gf.DISPLAY_SB, 15, WHITE),
        "date_sep": [text_on(patch(bg, 44, 17, 6, 18), "/",
                             gf.DISPLAY_SB, 15, WHITE)],
        "weekday": weekday_array(bg, 105, 17, 44, 18, gf.DISPLAY_XB, 14,
                                 (74, 20, 110), tracking=2),
        # hora centro (86,74) BLK46 em gradiente
        "time_h1": gradient_digit_array(bg, 29, 49, 27, 50, gf.DISPLAY_BLK, 46, stops_time),
        "time_h2": gradient_digit_array(bg, 56, 49, 27, 50, gf.DISPLAY_BLK, 46, stops_time),
        "time_m1": gradient_digit_array(bg, 90, 49, 27, 50, gf.DISPLAY_BLK, 46, stops_time),
        "time_m2": gradient_digit_array(bg, 117, 49, 27, 50, gf.DISPLAY_BLK, 46, stops_time),
        # passos centro (46,180) XB24 + barra (19,198)-(73,205)
        "steps_bar": bar_array(bg, 19, 198, 54, 7,
                               [(0, (0, 180, 255)), (1, (0, 255, 190))]),
        "steps_digits": digit_array(bg, 4, 166, 14, 28, gf.DISPLAY_XB, 24, WHITE),
        # pulso centro (114,180)
        "heart_digits": digit_array(bg, 86, 166, 14, 28, gf.DISPLAY_XB, 24, WHITE),
        "heart_dash": [text_on(patch(bg, 86, 166, 42, 28), "--",
                               gf.DISPLAY_XB, 22, (255, 200, 220))],
        # bateria: barra (42,275)-(116,285), valor centro (140,281)
        "battery_bar": bar_array(bg, 42, 275, 74, 10,
                                 [(0, (0, 230, 140)), (1, (190, 255, 60))],
                                 track=(255, 255, 255, 60)),
        "battery_digits": digit_array(bg, 115, 272, 9, 18, gf.DISPLAY_XB, 15, WHITE),
        "percent": [text_on(patch(bg, 142, 272, 14, 18), "%",
                            gf.DISPLAY_XB, 15, WHITE)],
    }
    layout = {
        295: ("date_digits", 26, 17, 0, 2),
        282: ("date_sep", 44, 17, 0, 1),
        265: ("date_digits", 50, 17, 0, 2),
        372: ("weekday", 105, 17, 0, 1),
        398: ("time_h1", 29, 49, 0, 1),
        411: ("time_h2", 56, 49, 0, 1),
        437: ("time_m1", 90, 49, 0, 1),
        450: ("time_m2", 117, 49, 0, 1),
        502: ("steps_bar", 19, 198, 0, 1),
        554: ("steps_digits", 4, 166, 0, 5),
        623: ("heart_dash", 86, 166, 0, 1),
        636: ("heart_digits", 86, 166, 0, 3),
        153: ("battery_bar", 42, 35, 1, 1),      # y efetivo 275
        205: ("battery_digits", 115, 32, 1, 3),  # y efetivo 272
        192: ("percent", 142, 32, 1, 1),
    }
    extra = {"ampm": (2, 288), "sec_digits": (148, 216),
             "cal_ring": (0, 284), "cal_digits": (58, 296)}
    save_face13("vibrante", bg, arrays, layout, extra)


# --------------------------------------------------------------- Elegante
def elegante():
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
    for cy in (82, 102):  # dois-pontos (centro 86,92)
        d.ellipse([gf.S(83.4), gf.S(cy - 2.6), gf.S(88.6), gf.S(cy + 2.6)],
                  fill=champ + (255,))
    gf.icon_sun_cloud(im, 68, 132, 0.68, sun=(232, 196, 120),  # clima estatico
                      sun_deep=(196, 152, 76), cloud=(244, 240, 232),
                      cloud_sh=(196, 190, 175))
    gf.text(im, (102, 134), "--°", gf.DISPLAY_LT, 17, champ + (255,))
    d.line([gf.S(34), gf.S(152), gf.S(138), gf.S(152)],
           fill=(112, 92, 56, 255), width=SS)
    # grade 2x2: icones e rotulos estaticos, valores dinamicos
    gf.icon_steps(im, 48, 178, 20, gold)
    gf.icon_heart(im, 124, 178, 19, (240, 214, 160), (196, 152, 76))
    prev.icon_stress(im, 48, 232, 22, gold)
    gf.text(im, (48, 264), "--", gf.DISPLAY_MD, 18, soft + (255,))
    for cx, cy, label in ((48, 222, "PASSOS"), (124, 222, "BPM"),
                          (48, 284, "ESTRESSE"), (124, 284, "BATERIA")):
        gf.text(im, (cx, cy), label, gf.DISPLAY_RG, 8, muted + (255,),
                tracking=1.6)
    d.line([gf.S(86), gf.S(166), gf.S(86), gf.S(286)],
           fill=(78, 66, 44, 255), width=SS)
    d.line([gf.S(28), gf.S(230), gf.S(144), gf.S(230)],
           fill=(78, 66, 44, 255), width=SS)
    gf.text(im, (86, 300), "KUSTER", gf.DISPLAY_RG, 9.5,
            (186, 154, 96, 255), tracking=5)
    bg = finish(im, W, H)

    stops_time = [(0.15, (255, 255, 255)), (0.85, champ)]
    arrays = {
        # topo "TER · 22/12" centro (86,34) RG13.5 tracking 3
        "weekday": weekday_array(bg, 34, 25, 36, 18, gf.DISPLAY_RG, 13.5,
                                 champ, tracking=3),
        "date_digits": digit_array(bg, 87, 25, 10, 18, gf.DISPLAY_RG, 13.5, champ),
        "date_sep": [text_on(patch(bg, 107, 25, 7, 18), "/",
                             gf.DISPLAY_RG, 13.5, champ)],
        # hora centro (86,92) XL48 em gradiente
        "time_h1": gradient_digit_array(bg, 27, 66, 27, 52, gf.DISPLAY_XL, 48, stops_time),
        "time_h2": gradient_digit_array(bg, 54, 66, 27, 52, gf.DISPLAY_XL, 48, stops_time),
        "time_m1": gradient_digit_array(bg, 91, 66, 27, 52, gf.DISPLAY_XL, 48, stops_time),
        "time_m2": gradient_digit_array(bg, 118, 66, 27, 52, gf.DISPLAY_XL, 48, stops_time),
        # passos sem progresso na previa: slot 502 invisivel
        "steps_bar": [patch(bg, 76, 306, 20, 6)] * 11,
        "steps_digits": digit_array(bg, 15, 191, 11, 22, gf.DISPLAY_MD, 18, soft),
        "heart_digits": digit_array(bg, 102, 191, 11, 22, gf.DISPLAY_MD, 18, soft),
        "heart_dash": [text_on(patch(bg, 102, 191, 33, 22), "--",
                               gf.DISPLAY_MD, 16, muted)],
        # bateria: icone da grade (124,232) + valor centro (124,264)
        "battery_bar": battery_icon_array(bg, 108, 224, 32, 16, gold, champ),
        "battery_digits": digit_array(bg, 95, 253, 11, 22, gf.DISPLAY_MD, 18, soft),
        "percent": [text_on(patch(bg, 128, 253, 15, 22), "%",
                            gf.DISPLAY_MD, 18, soft)],
    }
    layout = {
        372: ("weekday", 34, 25, 0, 1),
        295: ("date_digits", 87, 25, 0, 2),
        282: ("date_sep", 107, 25, 0, 1),
        265: ("date_digits", 114, 25, 0, 2),
        398: ("time_h1", 27, 66, 0, 1),
        411: ("time_h2", 54, 66, 0, 1),
        437: ("time_m1", 91, 66, 0, 1),
        450: ("time_m2", 118, 66, 0, 1),
        502: ("steps_bar", 76, 306, 0, 1),
        554: ("steps_digits", 15, 191, 0, 5),
        623: ("heart_dash", 102, 191, 0, 1),
        636: ("heart_digits", 102, 191, 0, 3),
        153: ("battery_bar", 108, 224, 0, 1),
        205: ("battery_digits", 95, 13, 1, 3),  # y efetivo 253
        192: ("percent", 128, 13, 1, 1),
    }
    extra = {"ampm": (136, 282), "sec_digits": (12, 282),
             "cal_ring": (10, 274), "cal_digits": (58, 290)}
    save_face13("elegante", bg, arrays, layout, extra)


# -------------------------------------------------------------- Esportiva
def esportiva():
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
    d = gf.draw(im)  # dois-pontos claros como na previa (centro 86,70)
    for cy in (60, 80):
        d.ellipse([gf.S(82.6), gf.S(cy - 3.4), gf.S(89.4), gf.S(cy + 3.4)],
                  fill=(235, 246, 255, 255))
    gf.card(im, (14, 98, 104, 103), 2.5, (255, 255, 255, 255),
            grad_stops=[(0, lime), (1, cyan)])
    gf.card(im, (110, 98, 132, 103), 2.5, pink + (255,))
    gf.card(im, (52, 108, 120, 130), 9, (16, 28, 48, 225),
            (90, 140, 200, 255))  # clima estatico
    gf.icon_sun_cloud(im, 70, 117, 0.66)
    gf.text(im, (100, 120), "--°", gf.COND_XB_IT, 16, (255, 224, 130, 255))
    # anel de pulso sem slot: estatico na fracao da previa
    gf.ring(im, 126, 172, 38, 8, 0.62, [(0, orange), (1, pink)])
    gf.icon_heart(im, 126, 150, 17, (255, 170, 190), pink)
    gf.text(im, (126, 190), "BPM", gf.COND_SB, 8.5,
            (255, 180, 200, 255), tracking=1.6)
    gf.card(im, (10, 224, 162, 254), 10, (16, 28, 48, 225),
            (90, 200, 160, 255))  # estresse estatico
    prev.icon_stress(im, 34, 239, 24, (120, 255, 200))
    gf.text(im, (56, 239), "ESTRESSE", gf.COND_SB, 12,
            (190, 255, 225, 255), anchor="lm", tracking=2)
    gf.text(im, (146, 239), "--", gf.COND_XB_IT, 22,
            (220, 230, 240, 255), anchor="rm")
    gf.icon_bolt(im, 17, 274, 16, lime)
    gf.text(im, (27, 274), "BATERIA", gf.COND_SB, 10.5,
            (170, 195, 220, 255), anchor="lm", tracking=2)
    gf.text(im, (86, 310), "KUSTER SPORT", gf.COND_SB, 9,
            (150, 175, 205, 255), tracking=3)
    bg = finish(im, W, H)

    arrays = {
        # data a partir de x=12 (centro ~31,24) COND_SB17
        "date_digits": digit_array(bg, 10, 15, 9, 18, gf.COND_SB, 17, WHITE),
        "date_sep": [text_on(patch(bg, 28, 15, 6, 18), "/",
                             gf.COND_SB, 17, WHITE)],
        "weekday": weekday_array(bg, 114, 16, 44, 18, gf.COND_XB_IT, 15,
                                 lime, tracking=1.5),
        # hora centro (86,70) COND_XB_IT50, cor solida clara
        "time_digits": digit_array(bg, 31, 48, 26, 44, gf.COND_XB_IT, 50,
                                   (232, 244, 255)),
        # passos: anel centro (46,172) r37 (previa r38; celula
        # 84x80 p/ scan_entries h<=80) + digitos centro (46,173)
        "steps_ring": ring_array2(
            bg, 4, 132, 84, [(0, lime), (1, cyan)], (32, 46, 68),
            width=8, cell_h=80, radius=37,
            icon="steps", icon_cy=18, icon_size=19,
            icon_color=lime, label="PASSOS", label_cy=58,
            label_font=gf.COND_SB, label_size=8.5,
            label_color=(170, 230, 160), label_tracking=1.6),
        "steps_digits": digit_array(bg, 13, 161, 11, 25, gf.COND_BD, 21, WHITE),
        # pulso centro (126,173)
        "heart_digits": digit_array(bg, 100, 159, 13, 29, gf.COND_BD, 25, WHITE),
        "heart_dash": [text_on(patch(bg, 100, 159, 39, 29), "--",
                               gf.COND_BD, 22, (255, 180, 200))],
        # bateria: barra (12,286)-(160,296), valor a direita x=160,274
        "battery_bar": bar_array(bg, 12, 286, 148, 10,
                                 [(0, (0, 220, 140)), (1, lime)],
                                 track=(40, 58, 84, 255)),
        "battery_digits": digit_array(bg, 119, 264, 9, 21, gf.COND_XB_IT, 17, WHITE),
        "percent": [text_on(patch(bg, 146, 264, 14, 21), "%",
                            gf.COND_XB_IT, 17, WHITE)],
    }
    layout = {
        295: ("date_digits", 10, 15, 0, 2),
        282: ("date_sep", 28, 15, 0, 1),
        265: ("date_digits", 34, 15, 0, 2),
        372: ("weekday", 114, 16, 0, 1),
        398: ("time_digits", 31, 48, 0, 1),
        411: ("time_digits", 57, 48, 0, 1),
        437: ("time_digits", 89, 48, 0, 1),
        450: ("time_digits", 115, 48, 0, 1),
        502: ("steps_ring", 4, 132, 0, 1),
        554: ("steps_digits", 13, 161, 0, 5),
        623: ("heart_dash", 100, 159, 0, 1),
        636: ("heart_digits", 100, 159, 0, 3),
        153: ("battery_bar", 12, 46, 1, 1),      # y efetivo 286
        205: ("battery_digits", 119, 24, 1, 3),  # y efetivo 264
        192: ("percent", 146, 24, 1, 1),
    }
    extra = {"ampm": (2, 38), "sec_digits": (148, 104),
             "cal_ring": (0, 224), "cal_digits": (58, 298)}
    save_face13("esportiva", bg, arrays, layout, extra)


def verify():
    """Rele os arquivos gravados: tamanho, CRC, scan_entries, asset."""
    for slug in ("minimal", "vibrante", "elegante", "esportiva"):
        data = (HERE / f"kuster-{slug}-clima-compacto-formato-v.bin").read_bytes()
        asset = (ASSETS / f"face-kuster-{slug}-clima-compacto-v.bin").read_bytes()
        assert len(data) == 535204 and data == asset, slug
        assert struct.unpack("<I", data[-4:])[0] == crc_new32(data[:-4]), slug
        assert len(scan_entries(data[:-4])) == 20, slug
        thumb = Image.open(ASSETS / f"thumb-{slug}-clima-compacto.png")
        valid = Image.open(HERE / f"validacao-{slug}-clima-compacto.png")
        print(f"OK {slug}: bin/asset {len(data)} B identicos, CRC confere, "
              f"scan_entries=20, thumb {thumb.size}, validacao {valid.size}")


if __name__ == "__main__":
    minimal()
    vibrante()
    elegante()
    esportiva()
    verify()
