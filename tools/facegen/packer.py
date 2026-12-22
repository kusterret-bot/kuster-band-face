#!/usr/bin/env python3
"""Packer da watch face minimalista (sem clima) — Xiaomi Smart Band 8 Active.

Formato (decodificado em codec_study.py / manifest_study.py):
  container = header 24B + u16 count + tabela de tamanhos (flag 0x8000)
              + chunks LZO1X, cada um comprimindo um bloco de ate 4096 B
              de um blob bruto unico.
  blob      = manifest[1136] + preview 122x224 RGB565BE
              + fundo 172x320 RGB565BE + arrays de imagens RGB565BE.
  manifest  = ID ASCII(20) + 0x17 + nome(23) + padding + bloco global
              [100:153] + entradas em slots de offset fixo:
              x u16LE (byte alto 1 => y efetivo = y+240), y u16LE,
              w u16LE, h u8, cnt u8, N copias do offset u32BE, 0x00.
              A fonte de dados e implicita pelo slot.

Design (assets 100% proprios, desenhados aqui com PIL/DejaVu):
  fundo preto, data + dia da semana, hora moderada HH:MM, passos
  (anel de progresso + digitos), batimento (coracao no fundo + digitos;
  placeholder "--" do slot quando nao ha leitura) e bateria discreta
  embaixo. Sem clima: nenhuma face oficial tem clima e o slot e
  desconhecido (decisao do Everson em 2026-12-21).

Header: magic/f4(len blob)/payload/contagem/tabela calculados.
f8/f16 sao identicos nas duas amostras de conteudo diferente e nao
sao checksum calculavel; copiamos os valores das amostras junto com
ID, nome e bloco global do manifest — a estrategia que maximiza a
chance de aceitacao (se forem hash de identidade, a identidade e a
mesma; se forem constantes do modelo, tambem). Incerteza documentada
no README: aceitacao pelo firmware ainda nao foi testada em aparelho.

Compressor: lzo1x_1_compress da liblzo2 do sistema via ctypes — o
mesmo compressor que reproduz byte a byte os 207 chunks das duas
amostras. LZO e GPL; o .bin gerado e para uso pessoal do dono da
pulseira. A validacao usa o decompressor LZO1X puro de codec_study.py.

Uso:
  python3 packer.py            # gera kuster-minimal-sem-clima.bin + previa
  python3 packer.py --check F  # valida um .bin gerado (parse+round-trip)
"""
import hashlib
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from codec_study import (parse_container, decompress_blob,  # noqa: E402
                         lzo1x_decompress, lzo1x_1_compress,
                         rgb565be_pixel)
from manifest_study import scan_entries  # noqa: E402
from PIL import Image, ImageDraw, ImageFont  # noqa: E402

HERE = Path(__file__).resolve().parent
OUT_BIN = HERE / "kuster-minimal-sem-clima.bin"
OUT_PREVIEW = HERE / "preview-sem-clima.png"

MANIFEST_LEN, PREVIEW_W, PREVIEW_H = 1136, 122, 224
BG_W, BG_H = 172, 320
ARRAYS_OFF = MANIFEST_LEN + PREVIEW_W * PREVIEW_H * 2 + BG_W * BG_H * 2

# Identidade copiada das amostras (ver docstring): ID, nome, bloco
# global do manifest e campos constantes f8/f16 do header.
FACE_ID = b"00150201130080000200"
FACE_NAME = b"Complex Multifunctional"
GLOBAL_BLOCK = bytes.fromhex(
    "01 00 80 80 40 40 40 00 00 00 00 04 70 40 98 e0 00 c0 db 88 30 88 "
    "00 00 10 00 00 00 00 00 00 ac 01 40 01 00 00 d9 f0 00 00 00 00 00 "
    "00 00 00 00 00 00 00 00 00")
assert len(GLOBAL_BLOCK) == 53
HEADER_F8, HEADER_F16 = 0x5E8D55B7, 0xED30A300

FONT_BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
FONT_REG = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
WHITE, SOFT = (255, 255, 255), (205, 212, 220)
MUTED, LINE = (150, 160, 172), (52, 58, 66)
BLUE, RED, GREEN = (110, 190, 255), (255, 90, 110), (120, 230, 170)


# ---------------------------------------------------------------- desenho
def font(path, size):
    return ImageFont.truetype(path, size)


def text_cell(w, h, text, fnt, color, dy=0):
    """Imagem w x h preta com texto centrado (assets sao opacos: o
    formato nao tem alfa, fundo preto = transparente visual)."""
    im = Image.new("RGB", (w, h), (0, 0, 0))
    d = ImageDraw.Draw(im)
    box = d.textbbox((0, 0), text, font=fnt)
    tw, th = box[2] - box[0], box[3] - box[1]
    d.text(((w - tw) / 2 - box[0], (h - th) / 2 - box[1] + dy),
           text, font=fnt, fill=color)
    return im


def digit_array(w, h, size, color=WHITE, bold=True):
    f = font(FONT_BOLD if bold else FONT_REG, size)
    return [text_cell(w, h, str(d), f, color) for d in range(10)]


def ring_array(size=36, steps=11):
    """Anel de progresso de passos com pegadas no centro (cnt=11)."""
    imgs = []
    for k in range(steps):
        im = Image.new("RGB", (size, size), (0, 0, 0))
        d = ImageDraw.Draw(im)
        d.arc([2, 2, size - 3, size - 3], 0, 360, fill=(28, 52, 72), width=4)
        if k:
            d.arc([2, 2, size - 3, size - 3], -90, -90 + 360 * k / (steps - 1),
                  fill=BLUE, width=4)
        # pegadas: duas elipses desencontradas
        d.ellipse([13, 9, 18, 17], fill=BLUE)
        d.ellipse([18, 19, 23, 27], fill=BLUE)
        imgs.append(im)
    return imgs


def battery_bar_array(w=48, h=8, steps=11):
    imgs = []
    for k in range(steps):
        im = Image.new("RGB", (w, h), (0, 0, 0))
        d = ImageDraw.Draw(im)
        d.rounded_rectangle([0, 1, w - 1, h - 2], 3, outline=LINE, width=1)
        if k:
            fill_w = max(3, round((w - 4) * k / (steps - 1)))
            d.rounded_rectangle([2, 3, 1 + fill_w, h - 4], 2, fill=GREEN)
        imgs.append(im)
    return imgs


def heart(d, cx, cy, s, color):
    d.ellipse([cx - s, cy - s * 0.72, cx - 1, cy + s * 0.28], fill=color)
    d.ellipse([cx + 1, cy - s * 0.72, cx + s, cy + s * 0.28], fill=color)
    d.polygon([(cx - s + 1, cy), (cx + s - 1, cy), (cx, cy + s)], fill=color)


def background():
    """Fundo 172x320: colon da hora, divisor, coracao e rotulos."""
    im = Image.new("RGB", (BG_W, BG_H), (0, 0, 0))
    d = ImageDraw.Draw(im)
    for cy in (80, 98):  # dois pontos entre HH e MM (hora em y=62..110)
        d.ellipse([82, cy - 4, 89, cy + 3], fill=WHITE)
    d.line([26, 132, 146, 132], fill=LINE, width=1)
    heart(d, 48, 219, 11, RED)
    f = font(FONT_REG, 11)
    d.text((132, 222), "bpm", font=f, fill=MUTED, anchor="mm")
    return im


# Layout: slot -> (x, y, flag_y240, imagens, N posicoes)
# Posicoes dos digitos: x + i*w (N copias do offset no manifest);
# valores com menos digitos sao alinhados a direita pelo firmware
# (inferido do preview oficial: "6000" ocupa as 4 ultimas de 5 casas).
def build_arrays():
    weekday = [text_cell(44, 18, t, font(FONT_BOLD, 13), BLUE)
               for t in ("SEG", "TER", "QUA", "QUI", "SEX", "SAB", "DOM")] * 3
    return {
        "weekday": weekday,                                   # 44x18 cnt21
        "date_digits": digit_array(10, 18, 15, SOFT),         # 10x18 cnt10
        "date_sep": [text_cell(6, 18, "/", font(FONT_REG, 14), MUTED)],
        "time_digits": digit_array(32, 48, 44),               # 32x48 cnt10
        "steps_ring": ring_array(36),                         # 36x36 cnt11
        "small_digits": digit_array(14, 22, 20),              # 14x22 cnt10
        "heart_dash": [text_cell(42, 22, "--", font(FONT_BOLD, 18), MUTED)],
        "battery_bar": battery_bar_array(),                   # 48x8 cnt11
        "battery_digits": digit_array(10, 16, 14, SOFT),      # 10x16 cnt10
        "percent": [text_cell(12, 16, "%", font(FONT_REG, 13), MUTED)],
    }


# slot: (array, x, y, flag, N)
LAYOUT = {
    372: ("weekday", 90, 24, 0, 1),
    265: ("date_digits", 38, 24, 0, 2),    # DD
    282: ("date_sep", 58, 24, 0, 1),
    295: ("date_digits", 64, 24, 0, 2),    # MM
    398: ("time_digits", 10, 62, 0, 1),    # H1
    411: ("time_digits", 44, 62, 0, 1),    # H2
    437: ("time_digits", 96, 62, 0, 1),    # M1
    450: ("time_digits", 130, 62, 0, 1),   # M2
    502: ("steps_ring", 30, 148, 0, 1),
    554: ("small_digits", 76, 155, 0, 5),   # passos (5 casas, dir.)
    623: ("heart_dash", 76, 208, 0, 1),     # "--" sem leitura
    636: ("small_digits", 76, 208, 0, 3),   # batimento (3 casas)
    153: ("battery_bar", 34, 29, 1, 1),     # y efetivo 269
    205: ("battery_digits", 90, 25, 1, 3),  # y efetivo 265
    192: ("percent", 122, 25, 1, 1),
}
ARRAY_ORDER = ["weekday", "date_digits", "date_sep", "time_digits",
               "steps_ring", "small_digits", "heart_dash", "battery_bar",
               "battery_digits", "percent"]


# ------------------------------------------------------------------ blob
def rgb565be_bytes(im):
    out = bytearray()
    for r, g, b in im.convert("RGB").getdata():
        v = ((r >> 3) << 11) | ((g >> 2) << 5) | (b >> 3)
        out += struct.pack(">H", v)
    return bytes(out)


def compose_preview(bg, arrays):
    """Render fiel do design com valores de exemplo (19:32, 8432
    passos, 72 bpm, 85%, ter 22/12) — vira preview 122x224 do blob
    e a previa PNG ampliada para aprovacao."""
    im = bg.copy()

    def put(name, idx, x, y):
        im.paste(arrays[name][idx], (x, y))

    def put_number(name, value, x, y, places):
        s = str(value).rjust(places)
        w = arrays[name][0].width
        for i, ch in enumerate(s):
            if ch != " ":
                put(name, int(ch), x + i * w, y)

    put("weekday", 1, 90, 24)                       # TER
    put_number("date_digits", 22, 38, 24, 2)
    put("date_sep", 0, 58, 24)
    put_number("date_digits", 12, 64, 24, 2)
    for slot, digit in ((398, 1), (411, 9), (437, 3), (450, 2)):
        _, x, y, _, _ = LAYOUT[slot]
        put("time_digits", digit, x, y)
    put("steps_ring", 8, 30, 148)
    put_number("small_digits", 8432, 76, 155, 5)
    put_number("small_digits", 72, 76, 208, 3)
    put("battery_bar", 9, 34, 269)
    put_number("battery_digits", 85, 90, 265, 3)
    put("percent", 0, 122, 265)
    return im


def build_blob():
    arrays = build_arrays()
    bg = background()
    face = compose_preview(bg, arrays)
    preview = face.resize((PREVIEW_W, PREVIEW_H), Image.LANCZOS)

    offsets, blob_arrays = {}, bytearray()
    for name in ARRAY_ORDER:
        offsets[name] = ARRAYS_OFF + len(blob_arrays)
        for im in arrays[name]:
            blob_arrays += rgb565be_bytes(im)

    manifest = bytearray(MANIFEST_LEN)
    manifest[0:20] = FACE_ID
    manifest[20] = len(FACE_NAME)
    manifest[21:21 + len(FACE_NAME)] = FACE_NAME
    manifest[100:153] = GLOBAL_BLOCK
    for slot, (name, x, y, flag, n) in LAYOUT.items():
        imgs = arrays[name]
        w, h, cnt = imgs[0].width, imgs[0].height, len(imgs)
        entry = struct.pack("<HHHBB", x | (flag << 8), y, w, h, cnt)
        entry += struct.pack(">I", offsets[name]) * n + b"\x00"
        assert slot + len(entry) <= MANIFEST_LEN, slot
        assert not any(manifest[slot:slot + len(entry)]), f"slot {slot} colide"
        manifest[slot:slot + len(entry)] = entry

    blob = (bytes(manifest) + rgb565be_bytes(preview)
            + rgb565be_bytes(bg) + bytes(blob_arrays))
    return blob, face


def pack(blob):
    chunks = []
    for i in range(0, len(blob), 4096):
        comp = lzo1x_1_compress(blob[i:i + 4096])
        if comp is None:
            raise RuntimeError("liblzo2 nao disponivel nesta VM")
        assert len(comp) < 0x8000
        chunks.append(comp)
    payload = sum(len(c) for c in chunks)
    header = struct.pack("<6I", 0x02AFAFAF, len(blob), HEADER_F8,
                         payload, HEADER_F16, 0)
    table = struct.pack("<H", len(chunks)) + b"".join(
        struct.pack("<H", len(c) | 0x8000) for c in chunks)
    return header + table + b"".join(chunks)


# -------------------------------------------------------------- validacao
def validate(path, expect_blob=None):
    """Parse + descompressao + round-trip + render a partir do blob."""
    header, chunks = parse_container(path)  # asserts de soma/payload
    blocks = [lzo1x_decompress(c) for c in chunks]
    blob = b"".join(blocks)
    checks = []
    checks.append(("soma blocos == f4", len(blob) == header["raw_size"]))
    checks.append(("blocos de 4096 (ultimo menor)",
                   all(len(b) == 4096 for b in blocks[:-1])
                   and 0 < len(blocks[-1]) <= 4096))
    checks.append(("terminador LZO 11 00 00 em todos os chunks",
                   all(c.endswith(b"\x11\x00\x00") for c in chunks)))
    re = [lzo1x_1_compress(b) for b in blocks]
    checks.append(("round-trip recompressao byte-identica",
                   re == chunks))
    if expect_blob is not None:
        checks.append(("blob identico ao construido", blob == expect_blob))
    entries = scan_entries(blob)
    checks.append((f"entradas do manifest legiveis ({len(entries)})",
                   len(entries) == len(LAYOUT)))
    arrays = sorted({(e["off"], e["off"] + e["cnt"] * e["w"] * e["h"] * 2)
                     for e in entries})
    checks.append(("arrays contiguos de 165872 ao fim do blob",
                   arrays[0][0] == ARRAYS_OFF
                   and all(arrays[i][1] == arrays[i + 1][0]
                           for i in range(len(arrays) - 1))
                   and arrays[-1][1] == len(blob)))
    for slot, (name, x, y, flag, n) in LAYOUT.items():
        e = next((e for e in entries if e["slot"] == slot), None)
        ok = (e and (e["x"] & 255) == x and (e["x"] >> 8) == flag
              and e["y"] == y and e["n"] == n)
        checks.append((f"slot {slot} ({name}) confere", bool(ok)))
    # render do fundo+preview a partir do blob gerado
    for label, off, w, h in (("preview", MANIFEST_LEN, PREVIEW_W, PREVIEW_H),
                             ("fundo", MANIFEST_LEN + PREVIEW_W * PREVIEW_H * 2,
                              BG_W, BG_H)):
        im = Image.new("RGB", (w, h))
        im.putdata([rgb565be_pixel(int.from_bytes(
            blob[off + 2 * i:off + 2 * i + 2], "big"))
            for i in range(w * h)])
        out = HERE / f"validacao-{label}.png"
        im.resize((w * 3, h * 3), Image.NEAREST).save(out)
        checks.append((f"render {label} salvo ({out.name})", True))
    return header, blob, checks


def main(argv):
    if argv[:1] == ["--check"]:
        header, blob, checks = validate(Path(argv[1]))
    else:
        blob, face = build_blob()
        data = pack(blob)
        OUT_BIN.write_bytes(data)
        face.resize((BG_W * 4, BG_H * 4), Image.NEAREST).save(OUT_PREVIEW)
        print(f"gerado: {OUT_BIN} ({len(data)} B) "
              f"sha256={hashlib.sha256(data).hexdigest()}")
        print(f"previa: {OUT_PREVIEW} (172x320 ampliada 4x, valores exemplo)")
        header, blob2, checks = validate(OUT_BIN, expect_blob=blob)
    print(f"header: chunks={header['count']} payload={header['payload']} "
          f"blob={header['raw_size']} f8={header['f8']:#010x} "
          f"f16={header['f16']:#010x}")
    failed = 0
    for label, ok in checks:
        print(f"  [{'OK' if ok else 'FALHOU'}] {label}")
        failed += not ok
    print("validacao:", "TODAS OK" if not failed else f"{failed} FALHAS")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
