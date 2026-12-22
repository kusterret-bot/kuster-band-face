#!/usr/bin/env python3
"""Prévias sem clima: passos + batimento fixos, 3º item variado.

Pedido Everson 2026-12-22: tirar clima das faces; sempre passos +
batimento; variar o terceiro (estresse/SpO2/calorias/segundos);
cores neon/vívidas, uma azul escuro e uma toda preta bem black,
além das existentes. Só PRÉVIAS — nenhum .bin/APK.

Honestidade dos slots:
- passos 502/554, batimento 623/636, bateria 153/192/205,
  calorias 671/723 e segundos 476/489: slots conhecidos/dinâmicos.
- estresse e SpO2: slot 583 é só CANDIDATO (dígito variando 7->9 nas
  sondas; pode ser dezena de SpO2/estresse ou outra fonte). Na prévia
  entram como "--"/"--%" placeholder, sem número inventado.
Valores 22/12 TER 19:32, 8432 passos, 72 bpm, 386 kcal, 45 s,
85% são exemplos de prévia.
"""
import math
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

import gerar_preview_faces as f
import gerar_preview_melhorada as base
from gerar_preview_sem_clima_estresse import icon_stress

HERE = Path(__file__).resolve().parent
W, H, SS = 172, 320, f.SS
WHITE = f.WHITE


def icon_drop(im, cx, cy, size, color):
    """Gota de oxigênio (SpO2)."""
    d = f.draw(im)
    r = size / 2
    d.polygon([(f.S(cx), f.S(cy - r)), (f.S(cx - r * 0.72), f.S(cy + r * 0.25)),
               (f.S(cx + r * 0.72), f.S(cy + r * 0.25))], fill=color + (255,))
    d.ellipse([f.S(cx - r * 0.78), f.S(cy - r * 0.45),
               f.S(cx + r * 0.78), f.S(cy + r)], fill=color + (255,))
    d.ellipse([f.S(cx - r * 0.38), f.S(cy + r * 0.05),
               f.S(cx - r * 0.05), f.S(cy + r * 0.55)],
              fill=(255, 255, 255, 170))


def icon_flame(im, cx, cy, size, color, inner=(255, 214, 0)):
    """Chama de calorias."""
    d = f.draw(im)
    r = size / 2
    pts = [(cx, cy - r), (cx + r * 0.62, cy - r * 0.05),
           (cx + r * 0.78, cy + r * 0.45), (cx + r * 0.35, cy + r),
           (cx - r * 0.45, cy + r), (cx - r * 0.78, cy + r * 0.35),
           (cx - r * 0.30, cy - r * 0.25)]
    d.polygon([(f.S(x), f.S(y)) for x, y in pts], fill=color + (255,))
    pts2 = [(cx + r * 0.05, cy - r * 0.05), (cx + r * 0.42, cy + r * 0.42),
            (cx + r * 0.18, cy + r * 0.88), (cx - r * 0.30, cy + r * 0.82),
            (cx - r * 0.42, cy + r * 0.30)]
    d.polygon([(f.S(x), f.S(y)) for x, y in pts2], fill=inner + (255,))


def icon_clock(im, cx, cy, size, color):
    d = f.draw(im)
    r = size / 2
    d.ellipse([f.S(cx - r), f.S(cy - r), f.S(cx + r), f.S(cy + r)],
              outline=color + (255,), width=round(f.S(2)))
    d.line([f.S(cx), f.S(cy), f.S(cx), f.S(cy - r * 0.62)],
           fill=color + (255,), width=round(f.S(2.2)))
    d.line([f.S(cx), f.S(cy), f.S(cx + r * 0.48), f.S(cy + r * 0.30)],
           fill=color + (255,), width=round(f.S(2.2)))
    d.ellipse([f.S(cx - 1.6), f.S(cy - 1.6), f.S(cx + 1.6), f.S(cy + 1.6)],
              fill=color + (255,))


# --------------------------------------------------------------- minimal
def minimal():
    """Minimal preta — 3º item: ESTRESSE (candidato 583, placeholder)."""
    im = f.bg_canvas([(0, (6, 8, 12)), (1, (0, 0, 0))], "vert")
    blue, soft, muted = (96, 180, 255), (203, 213, 225), (128, 140, 155)
    f.text(im, (56, 28), "22/12", f.DISPLAY_MD, 15, soft + (255,))
    f.card(im, (92, 18, 142, 38), 9, (13, 32, 54, 255), (30, 64, 110, 255))
    f.text(im, (117, 28), "TER", f.DISPLAY_SB, 12, blue + (255,), tracking=1)
    f.text(im, (86, 76), "19:32", f.DISPLAY_SB, 50, WHITE + (255,), tracking=1)
    f.card(im, (28, 112, 144, 114), 1, (100, 116, 139, 160))
    f.ring(im, 44, 148, 25, 5, 0.84, [(0, base.BLUE_DEEP), (1, blue)],
           track=(24, 42, 66, 255))
    f.icon_steps(im, 44, 148, 20, blue)
    f.text(im, (112, 148), "8432", f.DISPLAY_SB, 28, WHITE + (255,))
    f.icon_heart(im, 44, 202, 34, (255, 140, 160), (255, 84, 112))
    f.text(im, (96, 202), "72", f.DISPLAY_SB, 28, WHITE + (255,))
    f.text(im, (124, 207), "bpm", f.DISPLAY_MD, 11, muted + (255,), anchor="lm")
    icon_stress(im, 44, 252, 30, (74, 222, 160))
    f.text(im, (72, 252), "ESTRESSE", f.DISPLAY_SB, 10, (140, 200, 180, 255),
           anchor="lm", tracking=1.5)
    f.text(im, (142, 252), "--", f.DISPLAY_SB, 24, muted + (255,))
    f.progress_bar(im, (34, 288, 104, 296), 0.85,
                   [(0, (22, 163, 120)), (1, (74, 222, 160))],
                   track=(40, 50, 66, 255))
    f.text(im, (126, 292), "85%", f.DISPLAY_MD, 15, soft + (255,))
    return im


# -------------------------------------------------------------- vibrante
def vibrante():
    """Vibrante neon — 3º item: SpO2 (candidato 583, placeholder)."""
    im = f.bg_canvas([(0, (43, 6, 110)), (0.42, (168, 24, 150)),
                      (0.72, (238, 62, 110)), (1, (255, 122, 24))])
    f.glow(im, 158, 34, 62, (0, 220, 255), 90)
    f.glow(im, 8, 300, 70, (255, 214, 0), 80)
    glass, line = (24, 8, 56, 168), (235, 225, 255, 255)
    f.card(im, (10, 12, 84, 39), 13, glass, line)
    f.text(im, (47, 26), "22/12", f.DISPLAY_SB, 15, WHITE + (255,))
    f.card(im, (92, 12, 162, 39), 13, (255, 214, 0, 235))
    f.text(im, (127, 26), "TER", f.DISPLAY_XB, 14, (74, 20, 110, 255),
           tracking=2)
    f.gradient_text(im, (86, 80), "19:32", f.DISPLAY_BLK, 54,
                    [(0.08, (0, 229, 255)), (0.42, (255, 255, 255)),
                     (0.68, (255, 240, 170)), (0.95, (255, 196, 0))])
    f.card(im, (44, 110, 128, 115), 2.5, (255, 255, 255, 255),
           grad_stops=[(0, (0, 229, 255)), (0.35, (0, 255, 170)),
                       (0.65, (255, 214, 0)), (1, (255, 64, 160))])
    f.card(im, (10, 126, 82, 204), 16, glass, (0, 229, 255, 255))
    f.text(im, (19, 140), "PASSOS", f.DISPLAY_SB, 8.5, (140, 240, 255, 255),
           anchor="lm", tracking=1.2)
    f.icon_steps(im, 68, 140, 17, (0, 229, 255))
    f.text(im, (46, 168), "8432", f.DISPLAY_XB, 24, WHITE + (255,))
    f.progress_bar(im, (19, 188, 73, 195), 0.84,
                   [(0, (0, 180, 255)), (1, (0, 255, 190))])
    f.card(im, (90, 126, 162, 204), 16, glass, (255, 110, 170, 255))
    f.text(im, (99, 140), "PULSO", f.DISPLAY_SB, 8.5, (255, 180, 205, 255),
           anchor="lm", tracking=1.2)
    f.icon_heart(im, 148, 140, 16, (255, 170, 190), (255, 64, 110))
    f.text(im, (114, 168), "72", f.DISPLAY_XB, 24, WHITE + (255,))
    f.text(im, (133, 172), "bpm", f.DISPLAY_MD, 10.5, (255, 200, 220, 255),
           anchor="lm")
    f.progress_bar(im, (99, 188, 153, 195), 0.62,
                   [(0, (255, 140, 60)), (1, (255, 64, 140))])
    f.card(im, (10, 214, 162, 250), 17, glass, (0, 229, 255, 255))
    icon_drop(im, 34, 232, 24, (0, 229, 255))
    f.text(im, (54, 232), "SpO2", f.DISPLAY_SB, 12, (180, 245, 255, 255),
           anchor="lm", tracking=1.5)
    f.text(im, (140, 232), "--%", f.DISPLAY_XB, 21, (220, 230, 240, 255))
    f.card(im, (10, 260, 162, 290), 14, glass, line)
    f.icon_bolt(im, 28, 275, 17, (255, 214, 0))
    f.progress_bar(im, (42, 270, 116, 280), 0.85,
                   [(0, (0, 230, 140)), (1, (190, 255, 60))],
                   track=(255, 255, 255, 60))
    f.text(im, (140, 276), "85%", f.DISPLAY_XB, 15, WHITE + (255,))
    f.text(im, (86, 305), "KUSTER GAMES", f.DISPLAY_SB, 8.5,
           (255, 255, 255, 205), tracking=3)
    return im


# -------------------------------------------------------------- elegante
def elegante():
    """Elegante dourada — 3º item: CALORIAS (slot 671/723, dinâmico)."""
    im = f.bg_canvas([(0, (21, 23, 31)), (0.55, (10, 11, 17)),
                      (1, (4, 5, 8))], "radial")
    gold, champ = (212, 175, 105), (240, 222, 180)
    soft, muted = (232, 234, 240), (150, 152, 165)
    d = f.draw(im)
    d.rounded_rectangle([f.S(7), f.S(7), f.S(W - 8), f.S(H - 8)], f.S(18),
                        outline=(148, 124, 74, 255), width=SS)
    f.text(im, (86, 34), "TER · 22/12", f.DISPLAY_RG, 13.5, champ + (255,),
           tracking=3)
    for x0, x1 in ((34, 76), (96, 138)):
        d.line([f.S(x0), f.S(54), f.S(x1), f.S(54)],
               fill=(138, 114, 68, 255), width=SS)
    d.polygon([(f.S(86), f.S(50)), (f.S(90), f.S(54)), (f.S(86), f.S(58)),
               (f.S(82), f.S(54))], fill=gold + (255,))
    f.gradient_text(im, (86, 100), "19:32", f.DISPLAY_XL, 58,
                    [(0.15, (255, 255, 255)), (0.85, champ)], tracking=1,
                    shadow=(0, 0, 0, 120))
    d.line([f.S(34), f.S(146), f.S(138), f.S(146)],
           fill=(112, 92, 56, 255), width=SS)
    # grade 2x2: passos, bpm, calorias, bateria
    f.icon_steps(im, 48, 170, 20, gold)
    f.icon_heart(im, 124, 170, 19, (240, 214, 160), (196, 152, 76))
    icon_flame(im, 48, 232, 22, (212, 150, 80), inner=champ)
    f.icon_battery(im, 124, 232, 28, 14, 0.85, gold, champ)
    cells = [(48, 192, "8432", "PASSOS"), (124, 192, "72", "BPM"),
             (48, 254, "386", "KCAL"), (124, 254, "85%", "BATERIA")]
    for cx, cy, val, label in cells:
        f.text(im, (cx, cy), val, f.DISPLAY_MD, 19, soft + (255,))
        f.text(im, (cx, cy + 20), label, f.DISPLAY_RG, 8, muted + (255,),
               tracking=1.6)
    d.line([f.S(86), f.S(160), f.S(86), f.S(282)],
           fill=(78, 66, 44, 255), width=SS)
    d.line([f.S(28), f.S(222), f.S(144), f.S(222)],
           fill=(78, 66, 44, 255), width=SS)
    f.text(im, (86, 300), "KUSTER", f.DISPLAY_RG, 9.5, (186, 154, 96, 255),
           tracking=5)
    return im


# ------------------------------------------------------------- esportiva
def esportiva():
    """Esportiva neon — 3º item: SEGUNDOS (slot 476/489, dinâmico)."""
    im = f.bg_canvas([(0, (10, 18, 34)), (0.6, (5, 10, 20)),
                      (1, (2, 4, 10))], "vert")
    lime, cyan = (163, 255, 18), (0, 220, 255)
    orange, pink = (255, 140, 0), (255, 45, 120)
    for i, col in enumerate((lime, cyan, pink)):
        x = 76 + i * 11
        f.translucent_polygon(im, [(x + 12, 4), (x + 18, 4), (x, 40),
                                   (x - 6, 40)], col + (215,))
    f.text(im, (12, 24), "22/12", f.COND_SB, 17, WHITE + (255,), anchor="lm")
    f.card(im, (112, 12, 160, 37), 8, (163, 255, 18, 26), lime + (255,),
           width=1.3)
    f.text(im, (136, 25), "TER", f.COND_XB_IT, 15, lime + (255,), tracking=1.5)
    f.gradient_text(im, (86, 74), "19:32", f.COND_XB_IT, 56,
                    [(0, (255, 255, 255)), (1, (210, 235, 255))],
                    shadow=(0, 0, 0, 130))
    f.card(im, (14, 104, 104, 109), 2.5, (255, 255, 255, 255),
           grad_stops=[(0, lime), (1, cyan)])
    f.card(im, (110, 104, 132, 109), 2.5, pink + (255,))
    f.ring(im, 46, 162, 38, 8, 0.84, [(0, lime), (1, cyan)])
    f.icon_steps(im, 46, 140, 19, lime)
    f.text(im, (46, 163), "8432", f.COND_BD, 21, WHITE + (255,))
    f.text(im, (46, 180), "PASSOS", f.COND_SB, 8.5, (170, 230, 160, 255),
           tracking=1.6)
    f.ring(im, 126, 162, 38, 8, 0.62, [(0, orange), (1, pink)])
    f.icon_heart(im, 126, 140, 17, (255, 170, 190), pink)
    f.text(im, (126, 163), "72", f.COND_BD, 25, WHITE + (255,))
    f.text(im, (126, 180), "BPM", f.COND_SB, 8.5, (255, 180, 200, 255),
           tracking=1.6)
    f.card(im, (10, 216, 162, 248), 10, (16, 28, 48, 225), cyan + (255,))
    icon_clock(im, 34, 232, 24, cyan)
    f.text(im, (54, 232), "SEGUNDOS", f.COND_SB, 11, (180, 240, 255, 255),
           anchor="lm", tracking=1)
    f.text(im, (150, 232), "45", f.COND_XB_IT, 24, WHITE + (255,), anchor="rm")
    f.icon_bolt(im, 17, 268, 16, lime)
    f.text(im, (27, 268), "BATERIA", f.COND_SB, 10.5, (170, 195, 220, 255),
           anchor="lm", tracking=2)
    f.text(im, (160, 268), "85%", f.COND_XB_IT, 17, WHITE + (255,), anchor="rm")
    f.progress_bar(im, (12, 280, 160, 290), 0.85,
                   [(0, (0, 220, 140)), (1, lime)], track=(40, 58, 84, 255))
    f.text(im, (86, 306), "KUSTER SPORT", f.COND_SB, 9, (150, 175, 205, 255),
           tracking=3)
    return im


# ------------------------------------------------------------ azul escuro
def azul_escuro():
    """Nova Azul Escuro neon — 3º item: ESTRESSE (candidato, placeholder)."""
    im = f.bg_canvas([(0, (2, 10, 38)), (0.55, (3, 22, 66)),
                      (1, (1, 5, 20))], "vert")
    f.glow(im, 150, 60, 70, (0, 180, 255), 80)
    f.glow(im, 10, 280, 65, (120, 0, 255), 70)
    cyan, magenta = (0, 229, 255), (255, 64, 200)
    glass, line = (4, 18, 48, 190), (90, 190, 255, 255)
    f.card(im, (10, 12, 84, 39), 13, glass, line)
    f.text(im, (47, 26), "22/12", f.DISPLAY_SB, 15, WHITE + (255,))
    f.card(im, (92, 12, 162, 39), 13, (0, 229, 255, 235))
    f.text(im, (127, 26), "TER", f.DISPLAY_XB, 14, (2, 20, 50, 255), tracking=2)
    f.gradient_text(im, (86, 82), "19:32", f.DISPLAY_BLK, 55,
                    [(0, (140, 240, 255)), (0.5, (255, 255, 255)),
                     (1, (170, 200, 255))])
    f.card(im, (44, 112, 128, 117), 2.5, (255, 255, 255, 255),
           grad_stops=[(0, cyan), (0.55, (80, 120, 255)), (1, magenta)])
    f.card(im, (10, 128, 82, 206), 16, glass, cyan + (255,))
    f.text(im, (19, 142), "PASSOS", f.DISPLAY_SB, 8.5, (140, 240, 255, 255),
           anchor="lm", tracking=1.2)
    f.icon_steps(im, 68, 142, 17, cyan)
    f.text(im, (46, 170), "8432", f.DISPLAY_XB, 24, WHITE + (255,))
    f.progress_bar(im, (19, 190, 73, 197), 0.84,
                   [(0, (0, 140, 255)), (1, cyan)])
    f.card(im, (90, 128, 162, 206), 16, glass, magenta + (255,))
    f.text(im, (99, 142), "PULSO", f.DISPLAY_SB, 8.5, (255, 180, 230, 255),
           anchor="lm", tracking=1.2)
    f.icon_heart(im, 148, 142, 16, (255, 170, 225), magenta)
    f.text(im, (114, 170), "72", f.DISPLAY_XB, 24, WHITE + (255,))
    f.text(im, (133, 174), "bpm", f.DISPLAY_MD, 10.5, (255, 205, 240, 255),
           anchor="lm")
    f.progress_bar(im, (99, 190, 153, 197), 0.62,
                   [(0, (255, 140, 60)), (1, magenta)])
    f.card(im, (10, 216, 162, 252), 17, glass, (80, 255, 190, 255))
    icon_stress(im, 34, 234, 26, (80, 255, 190))
    f.text(im, (54, 234), "ESTRESSE", f.DISPLAY_SB, 11, (190, 255, 225, 255),
           anchor="lm", tracking=1.5)
    f.text(im, (142, 234), "--", f.DISPLAY_XB, 22, (220, 235, 245, 255))
    f.card(im, (10, 262, 162, 292), 14, glass, line)
    f.icon_bolt(im, 28, 277, 17, (255, 214, 0))
    f.progress_bar(im, (42, 272, 116, 282), 0.85,
                   [(0, (0, 230, 140)), (1, cyan)], track=(255, 255, 255, 55))
    f.text(im, (140, 278), "85%", f.DISPLAY_XB, 15, WHITE + (255,))
    f.text(im, (86, 306), "KUSTER GAMES", f.DISPLAY_SB, 8.5,
           (170, 220, 255, 220), tracking=3)
    return im


# ------------------------------------------------------------ black total
def black_total():
    """Nova Black Total (fundo preto puro) — 3º item: CALORIAS dinâmico."""
    im = Image.new("RGBA", (W * SS, H * SS), (0, 0, 0, 255))
    lime, muted, soft = (163, 255, 18), (130, 138, 148), (210, 216, 224)
    d = f.draw(im)
    d.rounded_rectangle([f.S(6), f.S(6), f.S(W - 7), f.S(H - 7)], f.S(20),
                        outline=(45, 52, 60, 255), width=SS)
    f.text(im, (30, 28), "22/12", f.DISPLAY_MD, 14, soft + (255,), anchor="lm")
    f.card(im, (112, 17, 152, 39), 10, (0, 0, 0, 255), lime + (255,), width=1.2)
    f.text(im, (132, 28), "TER", f.DISPLAY_SB, 12, lime + (255,), tracking=1.5)
    f.text(im, (86, 82), "19:32", f.DISPLAY_BLK, 56, WHITE + (255,), tracking=1)
    f.card(im, (56, 114, 116, 117), 1.5, lime + (255,))
    rows = [
        (150, "PASSOS", "8432"),
        (198, "BATIMENTO", "72 bpm"),
        (246, "CALORIAS", "386 kcal"),
    ]
    f.icon_steps(im, 36, 150, 22, lime)
    f.icon_heart(im, 36, 198, 22, (255, 170, 190), (255, 45, 95))
    icon_flame(im, 36, 246, 24, (255, 110, 0))
    for cy, label, val in rows:
        f.text(im, (58, cy - 11), label, f.DISPLAY_SB, 8.5, muted + (255,),
               anchor="lm", tracking=1.8)
        f.text(im, (58, cy + 11), val, f.DISPLAY_XB, 21, WHITE + (255,),
               anchor="lm")
        if cy < 246:
            d.line([f.S(24), f.S(cy + 24), f.S(148), f.S(cy + 24)],
                   fill=(35, 40, 48, 255), width=SS)
    f.progress_bar(im, (24, 282, 108, 290), 0.85,
                   [(0, (0, 220, 140)), (1, lime)], track=(35, 40, 48, 255))
    f.text(im, (132, 286), "85%", f.DISPLAY_MD, 14, soft + (255,))
    f.text(im, (86, 306), "KUSTER BLACK", f.DISPLAY_SB, 8.5, muted + (255,),
           tracking=3)
    return im


FACES = [
    ("preview-semclima-minimal-estresse", "Minimal · estresse", minimal),
    ("preview-semclima-vibrante-spo2", "Vibrante neon · SpO2", vibrante),
    ("preview-semclima-elegante-calorias", "Elegante · calorias", elegante),
    ("preview-semclima-esportiva-segundos", "Esportiva · segundos", esportiva),
    ("preview-semclima-azulescuro-estresse", "Azul escuro · estresse",
     azul_escuro),
    ("preview-semclima-blacktotal-calorias", "Black total · calorias",
     black_total),
]


def sheet(images):
    """Folha 3x2 com legenda sob cada face (para aprovação numa imagem)."""
    cols, rows = 3, 2
    fw, fh, cap = 344, 640, 44
    sheet_im = Image.new("RGB", (cols * fw + (cols + 1) * 12,
                                  rows * (fh + cap) + (rows + 1) * 12),
                         (12, 14, 18))
    d = ImageDraw.Draw(sheet_im)
    font_cap = ImageFont.truetype(f.DISPLAY_SB, 26)
    for i, (label, im) in enumerate(images):
        face = f.quantize565(im.resize((W, H), Image.LANCZOS))
        face = face.resize((fw, fh), Image.LANCZOS)
        x = 12 + (i % cols) * (fw + 12)
        y = 12 + (i // cols) * (fh + cap + 12)
        sheet_im.paste(face, (x, y))
        tw = d.textlength(label, font=font_cap)
        d.text((x + (fw - tw) / 2, y + fh + 8), label, font=font_cap,
               fill=(225, 232, 240))
    sheet_im.save(HERE / "preview-semclima-todas.png")
    print("preview-semclima-todas.png (folha 3x2 com legendas)")


def main():
    rendered = []
    for name, label, fn in FACES:
        im = fn()
        f.save_face(name, im)
        rendered.append((label, im))
    sheet(rendered)


if __name__ == "__main__":
    main()
