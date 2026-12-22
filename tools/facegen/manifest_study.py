#!/usr/bin/env python3
"""Estudo do manifest DESCOMPRIMIDO e do header — Smart Band 8 Active.

Contexto (codec_study.py): cada chunk e um bloco de ate 4096 B de um blob
bruto unico, comprimido com LZO1X padrao. O blob e:
    manifest (1136 B) + preview 122x224 RGB565BE (54656 B)
    + fundo 172x320 RGB565BE (110080 B) + arrays de imagens dos widgets
    1136 + 54656 = 55792; 55792 + 110080 = 165872 (inicio dos arrays).

Gramatica do manifest (inferida comparando os dois arquivos):
  [0:20]   ID ASCII, [20]=0x17, [21:44] nome ASCII, padding zeros
  [100:153] bloco global identico nos dois (contem 00 ac 01 40 = 172x320
           em u16 BE a partir de 130; resto opaco)
  [153:1136] entradas de widget em slots de offset fixo (mesmos offsets
           nos dois arquivos; slot vazio = zeros). Entrada:
             x u16LE (byte alto 0/1 = flag, ver abaixo), y u16LE,
             w u16LE, h u8, cnt u8 (nº de imagens no array),
             N copias identicas do offset u32BE do array de imagens,
             terminador 0x00. N = nº de posicoes de digito/caractere.
           Imagem k do array fica em offset + k*w*h*2 (RGB565 BE).
           Nao ha campo de fonte: a fonte e implicita pelo slot.
  Flag x>>8==1: nos dois arquivos marca entradas da faixa inferior
  (bateria/data/dia-da-semana/coracao em A; bateria em B) com y pequeno;
  hipotese: y efetivo = y+240 (confere com o preview de A). Confianca
  media-alta; alternativa: tema/pagina.

Uso: python3 manifest_study.py <amostra.bin> <segundo.bin>
Somente leitura; nao gera .bin.
"""
import hashlib
import struct
import sys
import zlib
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from codec_study import parse_container, decompress_blob  # noqa: E402

MANIFEST_LEN = 1136
PREVIEW_OFF, PREVIEW_W, PREVIEW_H = 1136, 122, 224
BG_OFF, BG_W, BG_H = 55792, 172, 320
ARRAYS_OFF = 165872
SOURCES_GEN2 = {"hour": 0x0811, "minute": 0x1011, "steps": 0x0821,
                "heart": 0x0822, "weather_temp": 0x2031,
                "weather_type": 0x3031}
# Rotulo inferido por slot (conteudo renderizado das imagens + posicao/N).
# Confianca alta salvo onde indicado. NENHUM slot e clima nesta face.
SLOT_LABELS = {
    153: "bateria: barra/anel de progresso (cnt11)",
    192: "bateria: icone % (cnt1)",
    205: "bateria: digitos (N=3)",
    265: "data parte 1 (N=2)",
    282: "data separador (cnt1)",
    295: "data parte 2 (N=2)",
    372: "dia da semana (cnt21 = 7 dias x 3 idiomas)",
    385: "AM/PM (cnt6; so em A)",
    398: "hora digito 1 / tempo digito 1",
    411: "hora digito 2 / tempo digito 2",
    437: "minuto digito 1 / tempo digito 3",
    450: "minuto digito 2 / tempo digito 4",
    476: "segundos digito 1 (inferido)",
    489: "segundos digito 2 (inferido)",
    502: "passos: anel de progresso (cnt11)",
    554: "passos: digitos (N=5)",
    623: "batimento: icone/placeholder (cnt1)",
    636: "batimento: digitos (N=3)",
    671: "calorias: anel de progresso (cnt11)",
    723: "calorias: digitos (N=4)",
}


def load(path):
    header, chunks = parse_container(path)
    _, blob = decompress_blob(chunks)
    assert len(blob) == header["raw_size"]
    return header, blob


def scan_entries(blob):
    """Varre [153:1136] atras de entradas retangulo+offset(s)+terminador."""
    hits, i = [], 153
    while i < MANIFEST_LEN - 12:
        xv, yv, wv = (struct.unpack_from("<H", blob, i + 2 * k)[0]
                      for k in range(3))
        h, cnt = blob[i + 6], blob[i + 7]
        off = int.from_bytes(blob[i + 8:i + 12], "big")
        if ((xv & 0xFF) < 172 and xv >> 8 <= 1 and yv < 320
                and 0 < wv <= 172 and 0 < h <= 80 and 1 <= cnt <= 25
                and ARRAYS_OFF <= off < len(blob)
                and off + cnt * wv * h * 2 <= len(blob)):
            n = 1
            while blob[i + 8 + 4 * n:i + 12 + 4 * n] == blob[i + 8:i + 12]:
                n += 1
            if blob[i + 8 + 4 * n] == 0:
                hits.append(dict(slot=i, x=xv, y=yv, w=wv, h=h, cnt=cnt,
                                 off=off, n=n))
                i = i + 8 + 4 * n + 1
                continue
        i += 1
    return hits


def fnv1a(d):
    h = 2166136261
    for c in d:
        h = ((h ^ c) * 16777619) & 0xFFFFFFFF
    return h


def header_report(files):
    print("== HEADER / CONTAINER ==")
    for name, (hdr, blob) in files.items():
        print(f"{name}: chunks={hdr['count']} payload={hdr['payload']} "
              f"f4(raw)={hdr['raw_size']} blob={len(blob)} "
              f"f8={hdr['f8']:#010x} f16={hdr['f16']:#010x} f20={hdr['f20']}")
    (ha, a), (hb, b) = files.values()
    print(f"f8/f16 identicos: {ha['f8'] == hb['f8'] and ha['f16'] == hb['f16']}"
          " (nao sao checksum do conteudo, que difere)")
    targets = {ha["f8"]: "f8", ha["f16"]: "f16"}
    hits = []
    for hdr, blob in files.values():
        regions = {"id": blob[:20], "name": blob[21:44],
                   "manifest": blob[:MANIFEST_LEN], "blob": blob,
                   "arrays": blob[ARRAYS_OFF:]}
        for rname, r in regions.items():
            vals = {"crc32": zlib.crc32(r) & 0xFFFFFFFF,
                    "adler32": zlib.adler32(r) & 0xFFFFFFFF,
                    "fnv1a": fnv1a(r), "sum32": sum(r) & 0xFFFFFFFF}
            for algo in ("md5", "sha1", "sha256"):
                dig = hashlib.new(algo, r).digest()
                for off in range(len(dig) - 3):
                    vals[f"{algo}[{off}]le"] = struct.unpack_from("<I", dig, off)[0]
                    vals[f"{algo}[{off}]be"] = struct.unpack_from(">I", dig, off)[0]
            hits += [(rname, k, targets[v]) for k, v in vals.items()
                     if v in targets]
    print(f"hash/checksum casando f8/f16: {hits or 'nenhum'}")
    print("f4 = tamanho do blob descomprimido (exato nos dois). Um packer "
          "escreveria: magic, f4=len(blob), payload=len(comprimido), "
          "tabela de tamanhos com flag 0x8000; f8/f16 seguem opacos "
          "(constante de modelo/identidade ou copiados).")


def manifest_report(files):
    print("\n== BLOB / MANIFEST ==")
    print(f"layout: manifest[0:{MANIFEST_LEN}] preview122x224@{PREVIEW_OFF} "
          f"fundo172x320@{BG_OFF} arrays@{ARRAYS_OFF} "
          f"(aritmetica exata: {PREVIEW_OFF}+{PREVIEW_W*PREVIEW_H*2}={BG_OFF}, "
          f"{BG_OFF}+{BG_W*BG_H*2}={ARRAYS_OFF})")
    a, b = files["A"][1], files["B"][1]
    cp = 0
    while a[cp] == b[cp]:
        cp += 1
    print(f"prefixo identico dos blobs: {cp} B; global[100:153] identico: "
          f"{a[100:153] == b[100:153]}")
    print(f"global[100:153]={a[100:153].hex(' ')}")
    print(f"id={a[:20]!r} nome_len={a[20]} nome={a[21:44]!r}")
    # codigos de fonte Gen2 no manifest bruto?
    man = a[:MANIFEST_LEN] + b[:MANIFEST_LEN]
    for sname, code in SOURCES_GEN2.items():
        for pat in (struct.pack("<H", code), struct.pack(">H", code)):
            idx = [i for i in range(len(man) - 1) if man[i:i + 2] == pat]
            if idx:
                print(f"codigo {sname} {pat.hex()} em {idx} "
                      "(3031='01' ASCII do ID; resto = acaso)")
    print("=> fonte nao e campo da entrada; e implicita pelo slot.")


def entries_report(files):
    print("\n== ENTRADAS POR SLOT ==")
    all_hits = {name: scan_entries(blob) for name, (_, blob) in files.items()}
    slots = sorted({h["slot"] for hits in all_hits.values() for h in hits})
    for slot in slots:
        print(f"slot@{slot} {SLOT_LABELS.get(slot, '?')}")
        for name, hits in all_hits.items():
            for h in hits:
                if h["slot"] == slot:
                    flag = h["x"] >> 8
                    print(f"  {name}: x={h['x'] & 255} flag={flag} y={h['y']}"
                          f"{' (+240?)' if flag else ''} w={h['w']} h={h['h']} "
                          f"cnt={h['cnt']} N={h['n']} off={h['off']} "
                          f"array=[{h['off']},{h['off'] + h['cnt']*h['w']*h['h']*2})")
    print("\n== CADEIA DE ARRAYS DE IMAGENS ==")
    for name, (_, blob) in files.items():
        arrays = sorted({(h["off"], h["off"] + h["cnt"] * h["w"] * h["h"] * 2)
                         for h in all_hits[name]})
        ok = all(arrays[i][1] == arrays[i + 1][0]
                 for i in range(len(arrays) - 1))
        print(f"{name}: {len(arrays)} arrays unicos, contiguos sem buraco: "
              f"{ok}, primeiro={arrays[0][0]} ultimo_fim={arrays[-1][1]} "
              f"blob={len(blob)}")
        for s, e in arrays:
            print(f"  [{s},{e}) {e - s} B")


def main(argv):
    if len(argv) != 2:
        print(__doc__)
        return 2
    files = {"A": load(argv[0]), "B": load(argv[1])}
    header_report(files)
    manifest_report(files)
    entries_report(files)
    print("\nCLIMA: nenhum slot desta face e clima (cnt21=dia da semana; "
          "demais slots identificados acima). Codigo/slot de clima segue "
          "desconhecido sem uma amostra que tenha clima.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
