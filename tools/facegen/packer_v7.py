#!/usr/bin/env python3
"""Sondas v0.13: f8/f16 pelo algoritmo do SDK M65A do Mi Fitness
(com.zjw.m65Acustomdialsdk.LzoUtils + g6u.getCRCNew32, tabela customizada
de 500 entradas, init/xorout FFFFFFFF, refletido).
f8 = CRCNew32(blob), f16 = CRCNew32(payload comprimido).
Nota: NAO casa com f8/f16 das oficiais Complex/Tetris (ver README);
a sonda na pulseira decide se e o algoritmo que o firmware valida."""
import struct, ctypes, hashlib, os
TABLE_STR = open(os.path.join(os.path.dirname(__file__), 'crcnew32_table.txt')).read().strip()
TABLE = [int(x) for x in TABLE_STR.split(',')]
assert len(TABLE) == 500
def crc_new32(data):
    c = 0xFFFFFFFF
    for b in data:
        c = TABLE[((c ^ b) & 0xFF)] ^ ((c >> 8) & 0xFFFFFF)
    return (~c) & 0xFFFFFFFF
lzo = ctypes.CDLL('liblzo2.so.2')
def parse(path):
    d = open(path,'rb').read()
    magic,raw,f8,payload,f16,zero = struct.unpack_from('<6I',d,0)
    count = struct.unpack_from('<H',d,24)[0]
    sizes = struct.unpack_from('<%dH'%count,d,26)
    p = 26+2*count; blob=b''; comp=b''
    for x in sizes:
        sz=x&0x7FFF; ch=d[p:p+sz]; p+=sz; comp+=ch
        if x&0x8000:
            out=ctypes.create_string_buffer(4096); n=ctypes.c_size_t(4096)
            assert lzo.lzo1x_decompress_safe(ch,len(ch),out,ctypes.byref(n),None)==0
            blob+=out.raw[:n.value]
        else: blob+=ch
    assert len(blob)==raw and len(comp)==payload
    return d,f8,f16,blob,comp
def make(src, dst):
    d,f8,f16,blob,comp = parse(src)
    out = bytearray(d)
    struct.pack_into('<I', out, 8, crc_new32(blob))
    struct.pack_into('<I', out, 16, crc_new32(comp))
    open(dst,'wb').write(out)
    # valida round-trip
    d2,f8b,f16b,blob2,comp2 = parse(dst)
    assert blob2==blob and comp2==comp
    assert f8b==crc_new32(blob) and f16b==crc_new32(comp)
    print(dst, len(out), 'f8=%08x f16=%08x'%(f8b,f16b),
          'md5',hashlib.md5(out).hexdigest(),'sha256',hashlib.sha256(out).hexdigest())
if __name__=='__main__':
    base=os.path.dirname(__file__)
    make(os.path.join(base,'teste-minimo-original.bin'),
         os.path.join(base,'teste-t-crcnew32-minimo.bin'))
    make(os.path.join(base,'kuster-minimal-v2.bin'),
         os.path.join(base,'teste-u-crcnew32-kuster.bin'))
