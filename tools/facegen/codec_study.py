#!/usr/bin/env python3
"""Estudo do codec de imagem dos chunks da watch face Smart Band 8 Active.

CONCLUSAO (validada nos dois arquivos, ver main()):
  Nao ha paleta nem RLE proprietario por imagem. Cada chunk do container
  e um bloco de ate 4096 bytes do blob bruto de recursos, comprimido
  independentemente com LZO1X (compressor rapido lzo1x_1_compress).
  O blob descomprimido e: manifest estruturado + imagens cruas
  RGB565 big-endian concatenadas (sem header por imagem no fluxo;
  dimensoes/posicoes vivem no manifest).

Evidencias:
  - Todo chunk termina em 11 00 00 = marcador de fim de stream LZO1X
    (match M4 com offset especial), nao terminador proprietario.
  - Primeiro byte pequeno (0..15) = corrida literal inicial LZO1X de
    (byte+3) bytes, com extensao quando byte==0 (len += 15 + proximo,
    +255 por zero extra). Por isso a "paleta de cor repetida" no inicio
    era so o fundo solido da imagem aparecendo como literais, e a
    diferenca 03 (amostra) vs 02 (segundo arquivo) e so o tamanho da
    corrida literal inicial (6 vs 5 bytes), nao 3 vs 2 cores.
  - Descompressao LZO1X pura (abaixo) de todos os chunks: blocos de
    4096 bytes (ultimo menor: 2720 / 2216), soma == campo f4 do header
    (535200 / 309416), consumindo exatamente o tamanho de cada chunk.
  - Round-trip: re-comprimir cada bloco com lzo1x_1_compress (liblzo2
    via ctypes, se disponivel) reproduz os bytes originais identicos
    em 131/131 e 76/76 chunks. Outros niveis (1_11/1_12/1_15/999)
    nao reproduzem. Ou seja: mesmo codec e mesmo compressor nos dois
    arquivos; o que muda e o conteudo do blob bruto.
  - "Placeholders" de 44B descomprimem para 4096B de pixel unico
    (0x1082 na amostra, 0x0000 no segundo): sao blocos de 4K caindo
    inteiros dentro de regiao solida (fundo/padding), nao imagens.

Uso:
  python3 codec_study.py [arquivo.bin ...]
  Informe os arquivos como argumentos.
  Salva renders de teste em ./codec_renders/ (ao lado deste script).
  NAO gera .bin instalavel; re-encode e so em memoria, para comparacao.
"""
import collections
import hashlib
import struct
import sys
from pathlib import Path

BLOCK = 4096
DEFAULT_FILES = []


# ---------------------------------------------------------------- container
def parse_container(path):
    d = Path(path).read_bytes()
    magic, f4, f8, payload, f16, f20 = struct.unpack_from("<6I", d, 0)
    assert d[:4] == bytes.fromhex("afafaf02"), d[:4].hex()
    count = struct.unpack_from("<H", d, 0x18)[0]
    sizes = []
    for i in range(count):
        v = struct.unpack_from("<H", d, 0x1A + 2 * i)[0]
        assert v & 0x8000, (i, hex(v))
        sizes.append(v & 0x7FFF)
    header_len = 0x18 + 2 + 2 * count
    assert header_len + sum(sizes) == len(d)
    assert payload == sum(sizes)
    chunks, off = [], header_len
    for s in sizes:
        chunks.append(d[off:off + s])
        off += s
    header = dict(magic=magic, raw_size=f4, f8=f8, payload=payload,
                  f16=f16, f20=f20, count=count)
    return header, chunks


# ------------------------------------------------- LZO1X decompress (puro)
def lzo1x_decompress(src):
    """Decompressor LZO1X padrao. Retorna bytes; exige consumir src todo
    e terminar no marcador 11 00 00."""
    ip = 0
    out = bytearray()

    def copy_match(offset, length):
        start = len(out) - offset
        if start < 0:
            raise ValueError(f"match offset {offset} > saida {len(out)}")
        for i in range(length):
            out.append(out[start + i])

    def literal_run(t):
        nonlocal ip
        if t == 0:  # extensao: +255 por zero, depois +15+byte
            while src[ip] == 0:
                t += 255
                ip += 1
            t += 15 + src[ip]
            ip += 1
        n = t + 3
        out.extend(src[ip:ip + n])
        ip += n

    t = src[ip]
    ip += 1
    if t > 17:  # corrida literal inicial longa
        n = t - 17
        out.extend(src[ip:ip + n])
        ip += n
    else:  # corrida literal inicial curta (o caso de todos os chunks aqui)
        literal_run(t)

    while True:
        t = src[ip]
        ip += 1
        if t >= 64:  # match M2: len 2..8, offset <= 2048
            length = ((t >> 5) & 7) + 1
            offset = 1 + ((t >> 2) & 7) + (src[ip] << 3)
            ip += 1
            lit = t & 3
        elif t >= 32:  # match M3: len (t&31)+2, extensao se campo==0
            length = (t & 31) + 2
            if length == 2:
                while src[ip] == 0:
                    length += 255
                    ip += 1
                length += 31 + src[ip]
                ip += 1
            w = src[ip] | (src[ip + 1] << 8)
            ip += 2
            offset = 1 + (w >> 2)
            lit = w & 3
        elif t >= 16:  # match M4: offset alto; 11 00 00 = fim
            length = (t & 7) + 2
            if length == 2:
                while src[ip] == 0:
                    length += 255
                    ip += 1
                length += 7 + src[ip]
                ip += 1
            w = src[ip] | (src[ip + 1] << 8)
            ip += 2
            offset = 1 + 16384 + ((t & 8) << 11) + (w >> 2)
            lit = w & 3
            if offset == 16385:  # marcador de fim de stream
                break
        else:  # match M1 (apos corrida literal): len 2, offset +2048
            length = 2
            offset = 1 + 2048 + (t >> 2) + (src[ip] << 2)
            ip += 1
            lit = t & 3
        copy_match(offset, length)
        if lit == 0:  # proximo token <16 e corrida literal
            t = src[ip]
            ip += 1
            if t >= 16:
                ip -= 1  # nao ocorre em stream valido; trata como match
                continue
            literal_run(t)
        else:
            out.extend(src[ip:ip + lit])
            ip += lit
    if ip != len(src):
        raise ValueError(f"consumiu {ip} de {len(src)} bytes")
    return bytes(out)


def decompress_blob(chunks):
    blocks = [lzo1x_decompress(c) for c in chunks]
    return blocks, b"".join(blocks)


# --------------------------------------- re-encode opcional via liblzo2
def lzo1x_1_compress(data):
    """lzo1x_1_compress da liblzo2 do sistema (ctypes). None se ausente.
    So para o teste de round-trip em memoria; nada e gravado."""
    try:
        import ctypes
        lib = ctypes.CDLL("liblzo2.so.2")
    except OSError:
        return None
    cap = len(data) + len(data) // 16 + 67
    dst = ctypes.create_string_buffer(cap)
    dst_len = ctypes.c_size_t(cap)
    src = ctypes.create_string_buffer(data, len(data))
    wrk = ctypes.create_string_buffer(256 * 1024)
    r = lib.lzo1x_1_compress(src, len(data), dst, ctypes.byref(dst_len), wrk)
    if r != 0:
        raise RuntimeError(f"lzo1x_1_compress r={r}")
    return dst.raw[:dst_len.value]


# ------------------------------------------------------------------ renders
def rgb565be_pixel(v):
    return (((v >> 11) & 31) * 255 // 31,
            ((v >> 5) & 63) * 255 // 63,
            (v & 31) * 255 // 31)


def render_rgb565be(blob, offset, width, height, path, scale=2):
    """Renderiza regiao do blob como RGB565 BE. PNG via PIL; sem PIL, PPM."""
    px = []
    for i in range(width * height):
        j = offset + 2 * i
        v = (blob[j] << 8) | blob[j + 1] if j + 1 < len(blob) else 0xF81F
        px.append(rgb565be_pixel(v))
    path = Path(path)
    try:
        from PIL import Image
        im = Image.new("RGB", (width, height))
        im.putdata(px)
        if scale > 1:
            im = im.resize((width * scale, height * scale), Image.NEAREST)
        im.save(path)
    except ImportError:
        path = path.with_suffix(".ppm")
        with open(path, "wb") as f:
            f.write(f"P6\n{width} {height}\n255\n".encode())
            for r, g, b in px:
                f.write(bytes((r, g, b)))
    return path


def stride_autocorr(blob, seg_bytes=32768, max_lag=220):
    """Lag (em pixels) com maior igualdade vertical por segmento:
    estima a largura das imagens cruas em cada regiao do blob."""
    px = [blob[i:i + 2] for i in range(0, len(blob) - 1, 2)]
    out = []
    step = seg_bytes // 2
    for s in range(0, len(px), step):
        seg = px[s:s + step]
        if len(seg) < 2000:
            continue
        best = max(
            (sum(1 for i in range(0, len(seg) - lag, 3)
                 if seg[i] == seg[i + lag]) / max(1, (len(seg) - lag) // 3), lag)
            for lag in range(8, max_lag))
        out.append((s * 2, best[1], round(best[0], 3)))
    return out


# --------------------------------------------------------------------- main
# Regioes de render conhecidas (offset no blob, largura, altura, escala).
# Larguras vindas da autocorrelacao de stride; offsets sao aproximados
# (inicio de segmento), por isso alguns renders vem deslocados/wrap —
# servem como prova visual do RGB565 BE, nao como extracao de assets.
RENDERS = {
    0: [  # amostra oficial
        ("preview_w122", 1158, 122, 227, 2),
        ("digitos_w46", 229376, 46, 400, 4),
        ("icones_w64", 360448, 64, 400, 3),
        ("blob_w172", 0, 172, 1555, 1),
    ],
    1: [  # segundo arquivo
        ("icones_w32", 229376, 32, 400, 4),
        ("digitos_w44", 163840, 44, 400, 4),
        ("blob_w172", 0, 172, 899, 1),
    ],
}


def study(path, index, render_dir):
    header, chunks = parse_container(path)
    blocks, blob = decompress_blob(chunks)
    print(f"\n== {path} ({Path(path).stat().st_size} B)")
    print(f"header: chunks={header['count']} payload={header['payload']} "
          f"f4(raw_size)={header['raw_size']}")
    sizes = collections.Counter(len(b) for b in blocks)
    print(f"blocos descomprimidos: {dict(sizes)} soma={len(blob)} "
          f"== f4? {len(blob) == header['raw_size']}")
    print(f"blob sha256={hashlib.sha256(blob).hexdigest()}")
    print(f"terminador 11 00 00 em {sum(c.endswith(bytes.fromhex('110000')) for c in chunks)}"
          f"/{len(chunks)} chunks; primeiro byte: "
          f"{dict(sorted(collections.Counter(c[0] for c in chunks).items()))}")
    # placeholders de 44B
    ph = [blocks[i] for i, c in enumerate(chunks) if len(c) == 44]
    if ph:
        uniq = collections.Counter(
            collections.Counter(b[i:i + 2] for i in range(0, len(b), 2)).most_common(1)[0]
            for b in ph)
        print(f"chunks de 44B: {len(ph)}, bloco = 4096B de pixel unico: "
              f"{[(k[0].hex(), k[1], v) for k, v in uniq.items()]}")
    # round-trip re-encode
    re = [lzo1x_1_compress(b) for b in blocks]
    if re[0] is None:
        print("round-trip: liblzo2 ausente, nao testado")
    else:
        ident = sum(1 for a, b in zip(re, chunks) if a == b)
        print(f"round-trip lzo1x_1_compress: {ident}/{len(chunks)} chunks "
              f"byte-identicos ao original")
    # cores dominantes (RGB565 BE alinhado em offset par)
    pairs = collections.Counter(blob[i:i + 2] for i in range(0, len(blob) - 1, 2))
    print("pixels BE mais frequentes:",
          [(k.hex(), rgb565be_pixel(int.from_bytes(k, 'big')), v)
           for k, v in pairs.most_common(6)])
    print("stride por segmento (offset, largura_px, score):",
          stride_autocorr(blob))
    print(f"blob inicio: {blob[:64]!r}")
    if render_dir is not None:
        render_dir.mkdir(parents=True, exist_ok=True)
        for name, off, w, h, scale in RENDERS.get(index, []):
            p = render_rgb565be(blob, off, w, h,
                                render_dir / f"{index}_{name}.png", scale)
            print(f"render: {p} (offset={off} {w}x{h})")
    return blob


def main(argv):
    files = [Path(a) for a in argv] or DEFAULT_FILES
    render_dir = Path(__file__).resolve().parent / "codec_renders"
    blobs = [study(p, i, render_dir) for i, p in enumerate(files)]
    if len(blobs) == 2:
        a, b = blobs
        common = 0
        while common < min(len(a), len(b)) and a[common] == b[common]:
            common += 1
        print(f"\ncomparacao: blobs de {len(a)} vs {len(b)} B; "
              f"prefixo identico = {common} B (ID/nome/inicio do manifest)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
