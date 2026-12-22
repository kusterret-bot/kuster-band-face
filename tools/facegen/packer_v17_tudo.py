#!/usr/bin/env python3
"""Face completa 'tudo que da' aprovada (preview-tudo.png) — formato V.

Dinamicos conhecidos: data dia/mes (295/282/265), semana (372),
hora (398/411/437/450), segundos (476/489), passos (554 N5),
batimento (623 dash + 636 N3), calorias (723 N4),
bateria (153 barra cnt11 + 205 N3 + 192 %).
v0.27: slot 583 removido (desenhava so 1 digito parcial na
pulseira — numero enganoso). O 4o card vira SEGUNDOS grande
(476/489 dinamico); bloco global original, sem bitmap FF.
Blob cru 535200 B + CRCNew32 = 535204 B.
"""
import hashlib
import shutil
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import gerar_preview_faces as gf  # noqa: E402
import packer  # noqa: E402
import packer_v11 as v11  # noqa: E402
from gerar_preview_sem_clima_estresse import icon_stress  # noqa: E402
from gerar_preview_sem_clima_variadas import icon_flame  # noqa: E402
from manifest_study import scan_entries  # noqa: E402
from packer_v7 import crc_new32  # noqa: E402
from PIL import Image, ImageChops, ImageStat  # noqa: E402

HERE = Path(__file__).resolve().parent
ASSETS = HERE / "app/app/src/main/assets"
W, H = 172, 320
WHITE = gf.WHITE
finish, patch, text_on = v11.finish, v11.patch, v11.text_on
digit_array, weekday_array, bar_array = (
    v11.digit_array, v11.weekday_array, v11.bar_array)

CYAN, LIME, PINK, ORANGE = (0, 229, 255), (163, 255, 18), (255, 64, 140), (255, 140, 0)
GLASS, LINE = (4, 16, 44, 190), (90, 190, 255, 255)


def background():
    """Fundo sem valores dinamicos (segundos no 4o card)."""
    im = gf.bg_canvas([(0, (2, 8, 28)), (0.55, (3, 18, 54)), (1, (0, 0, 0))], "vert")
    gf.glow(im, 155, 40, 60, (0, 180, 255), 70)
    gf.glow(im, 8, 300, 60, (140, 0, 255), 60)
    gf.card(im, (10, 10, 84, 36), 12, GLASS, LINE)
    gf.card(im, (92, 10, 162, 36), 12, (0, 229, 255, 235))
    # dois-pontos da hora
    d = gf.draw(im)
    for cy in (63, 81):
        d.ellipse([gf.S(63), gf.S(cy - 3), gf.S(69), gf.S(cy + 3)],
                  fill=WHITE + (255,))
    gf.card(im, (44, 102, 128, 107), 2.5, (255, 255, 255, 255),
            grad_stops=[(0, CYAN), (0.35, LIME), (0.65, (255, 214, 0)), (1, PINK)])
    cells = [(10, 118, 82, 188, CYAN, "PASSOS"), (90, 118, 162, 188, PINK, "PULSO"),
             (10, 196, 82, 266, ORANGE, "KCAL"), (90, 196, 162, 266, LIME, "SEG.")]
    for x0, y0, x1, y1, col, label in cells:
        gf.card(im, (x0, y0, x1, y1), 15, GLASS, col + (255,))
        gf.text(im, (x0 + 9, y0 + 13), label, gf.DISPLAY_SB, 8.5,
                col + (255,), anchor="lm", tracking=1.1)
    gf.icon_steps(im, 68, 131, 16, CYAN)
    gf.icon_heart(im, 148, 131, 15, (255, 170, 205), PINK)
    icon_flame(im, 68, 209, 18, ORANGE)
    icon_stress(im, 148, 209, 20, LIME)
    gf.card(im, (10, 274, 162, 302), 13, GLASS, LINE)
    gf.icon_bolt(im, 28, 288, 16, (255, 214, 0))
    gf.text(im, (86, 313), "KUSTER GAMES", gf.DISPLAY_SB, 8,
            (170, 220, 255, 220), tracking=3)
    return finish(im, W, H)


def build():
    bg = background()
    arrays = {
        "date_digits": digit_array(bg, 28, 15, 9, 18, gf.DISPLAY_SB, 14, WHITE),
        "date_sep": [text_on(patch(bg, 46, 15, 6, 18), "/", gf.DISPLAY_SB, 14, WHITE)],
        "weekday": weekday_array(bg, 94, 12, 66, 24, gf.DISPLAY_XB, 13,
                                 (2, 20, 50), tracking=2),
        "hour_digits": digit_array(bg, 10, 46, 26, 52, gf.DISPLAY_BLK, 48, WHITE),
        "sec_digits": digit_array(bg, 108, 222, 18, 32, gf.DISPLAY_XB, 26, LIME),
        "steps_digits": digit_array(bg, 16, 144, 12, 32, gf.DISPLAY_XB, 24, WHITE),
        "heart_digits": digit_array(bg, 108, 144, 12, 32, gf.DISPLAY_XB, 24, WHITE),
        "heart_dash": [text_on(patch(bg, 108, 144, 36, 32), "--",
                               gf.DISPLAY_XB, 24, WHITE)],
        "cal_digits": digit_array(bg, 22, 222, 12, 32, gf.DISPLAY_XB, 24, WHITE),
        "battery_bar": bar_array(bg, 42, 283, 74, 10,
                                 [(0, (0, 230, 140)), (1, LIME)],
                                 track=(255, 255, 255, 55)),
        "battery_digits": digit_array(bg, 122, 279, 9, 18, gf.DISPLAY_XB, 14, WHITE),
        "percent": [text_on(patch(bg, 149, 279, 11, 18), "%",
                            gf.DISPLAY_XB, 14, WHITE)],
    }
    # slot -> (array, x, y, N)
    layout = {
        295: ("date_digits", 28, 15, 2),    # dia
        282: ("date_sep", 46, 15, 1),
        265: ("date_digits", 52, 15, 2),    # mes
        372: ("weekday", 94, 12, 1),
        398: ("hour_digits", 10, 46, 1),
        411: ("hour_digits", 36, 46, 1),
        437: ("hour_digits", 70, 46, 1),
        450: ("hour_digits", 96, 46, 1),
        476: ("sec_digits", 108, 222, 1),
        489: ("sec_digits", 126, 222, 1),
        554: ("steps_digits", 16, 144, 5),
        623: ("heart_dash", 108, 144, 1),
        636: ("heart_digits", 108, 144, 3),
        723: ("cal_digits", 22, 222, 4),
        153: ("battery_bar", 42, 283, 1),
        205: ("battery_digits", 122, 279, 3),
        192: ("percent", 149, 279, 1),
    }
    # render de exemplo (valores da previa; 583 fica "--")
    face = bg.copy()

    def put(slot, idx, dx=0):
        name, x, y, _n = layout[slot]
        face.paste(arrays[name][idx], (x + dx, y))

    def num(slot, value):
        name, x, y, n = layout[slot]
        w = arrays[name][0].width
        for i, ch in enumerate(str(value).rjust(n)):
            if ch != " ":
                face.paste(arrays[name][int(ch)], (x + i * w, y))

    num(295, 22); put(282, 0); num(265, 12); put(372, 1)
    for slot, dig in ((398, 1), (411, 9), (437, 3), (450, 2)):
        put(slot, dig)
    put(476, 4); put(489, 5)
    num(554, 8432); num(636, 72); num(723, 386)
    put(153, 8)  # barra ~80-85%
    num(205, 85); put(192, 0)

    preview = face.resize((packer.PREVIEW_W, packer.PREVIEW_H), Image.LANCZOS)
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

    def entry_len(n):
        return 8 + 4 * n + 1

    ranges = sorted((s, s + entry_len(n)) for s, (_nm, _x, _y, n) in layout.items())
    for (a0, a1), (b0, _b1) in zip(ranges, ranges[1:]):
        assert a1 <= b0, f"sobreposicao manifest {a0}-{a1} x {b0}"
    for slot, (name, x, y, n) in layout.items():
        imgs = arrays[name]
        w, h, cnt = imgs[0].width, imgs[0].height, len(imgs)
        entry = struct.pack("<HHHBB", x, y, w, h, cnt)
        entry += struct.pack(">I", offsets[name]) * n + b"\x00"
        assert len(entry) == entry_len(n)
        assert not any(manifest[slot:slot + len(entry)]), slot
        assert x + w * n <= W and y + h <= H, slot
        manifest[slot:slot + len(entry)] = entry

    blob = (bytes(manifest) + packer.rgb565be_bytes(preview)
            + packer.rgb565be_bytes(bg) + bytes(blob_arrays))
    assert len(blob) <= v11.TARGET_BLOB, len(blob)
    arrays_end = len(blob)
    blob += bytes(v11.TARGET_BLOB - len(blob))
    return blob, face, layout, arrays, offsets, arrays_end


def main():
    blob, face, layout, arrays, offsets, arrays_end = build()
    out = blob + struct.pack("<I", crc_new32(blob))
    assert len(out) == 535204
    assert struct.unpack("<I", out[-4:])[0] == crc_new32(out[:-4])
    entries = scan_entries(blob)
    by_slot = {e["slot"]: e for e in entries}
    assert set(by_slot) == set(layout), (sorted(by_slot), sorted(layout))
    for slot, (name, x, y, n) in layout.items():
        e = by_slot[slot]
        imgs = arrays[name]
        assert (e["x"] & 255, e["y"], e["w"], e["h"], e["cnt"], e["n"], e["off"]) == \
               (x, y, imgs[0].width, imgs[0].height, len(imgs), n, offsets[name]), slot
    assert blob[114:122] == packer.GLOBAL_BLOCK[14:22]
    bin_path = HERE / "kuster-tudo-formato-v.bin"
    bin_path.write_bytes(out)
    asset = ASSETS / "face-kuster-tudo-v.bin"
    shutil.copyfile(bin_path, asset)
    face.save(ASSETS / "thumb-tudo.png")
    face.save(HERE / "thumb-tudo.png")
    face.resize((W * 4, H * 4), Image.LANCZOS).save(HERE / "validacao-tudo.png")
    preview = Image.open(HERE / "preview-tudo-172.png").convert("RGB")
    diff = ImageStat.Stat(ImageChops.difference(face, preview)).mean
    print(f"tudo: {len(out)} B crc={crc_new32(blob):08x} entries={len(entries)} "
          f"arrays_end={arrays_end} padding={v11.TARGET_BLOB - arrays_end}")
    print(f"  md5={hashlib.md5(out).hexdigest()} sha256={hashlib.sha256(out).hexdigest()}")
    print(f"  slots={sorted(layout)}")
    print(f"  diff medio vs previa-172 (RGB): {diff[0]:.2f}/{diff[1]:.2f}/{diff[2]:.2f}")


if __name__ == "__main__":
    main()
