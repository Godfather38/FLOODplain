"""1-hour predictor benchmark: a small GRIB2 reader for MRMS grids (numpy plus unpng.c).
Build once: gcc -O3 -shared -fPIC -o unpng.so unpng.c"""
import ctypes, struct, zlib
from pathlib import Path
import numpy as np
LIB = ctypes.CDLL(str(Path(__file__).with_name('unpng.so')))
def _s(v, bits): return -(v & ((1 << (bits-1))-1)) if v >> (bits-1) else v
def sections(b):
    assert b[:4] == b'GRIB' and b[7] == 2
    out, i = {}, 16
    while b[i:i+4] != b'7777':
        n = struct.unpack('>I', b[i:i+4])[0]; out[b[i+4]] = b[i:i+n]; i += n
    return out
def scale(s5):
    return struct.unpack('>f', s5[11:15])[0], _s(int.from_bytes(s5[15:17],'big'),16), _s(int.from_bytes(s5[17:19],'big'),16), s5[19]
def mrms(b, r0, r1, c0, c1):
    """Rows r0..r1, cols c0..c1 (inclusive) of a 0.01 degree MRMS grid."""
    s = sections(b); ni, nj = struct.unpack('>II', s[3][30:38]); assert (ni, nj) == (7000, 3500)
    assert int.from_bytes(s[5][9:11],'big') == 41 and s[6][5] == 255
    ref, e, d, bits = scale(s[5])
    if bits == 0: return np.full((r1-r0+1, c1-c0+1), ref/10**d)
    p = s[7][5:]; i, idat = 8, []
    while i < len(p):
        n = struct.unpack('>I', p[i:i+4])[0]; t = p[i+4:i+8]
        if t == b'IHDR': w, h, depth, color, _, _, il = struct.unpack('>IIBBBBB', p[i+8:i+21])
        if t == b'IDAT': idat.append(p[i+8:i+8+n])
        i += 12+n
    bpp = depth*{0:1,2:3,4:2,6:4}[color]//8; assert bpp >= 1 and not il and (w, h) == (ni, nj)
    rb = w*bpp; want = (r1+1)*(rb+1)
    raw = bytearray(zlib.decompressobj().decompress(b''.join(idat), want)); assert len(raw) == want
    LIB.unfilter((ctypes.c_ubyte*want).from_buffer(raw), ctypes.c_long(r1+1), ctypes.c_long(rb), bpp, ctypes.c_long((c1+1)*bpp))
    a = np.frombuffer(raw, np.uint8).reshape(r1+1, rb+1)[r0:, 1:].reshape(r1-r0+1, w, bpp)[:, c0:c1+1].astype(np.int64)
    x = np.zeros(a.shape[:2], np.int64)
    for k in range(bpp): x = x*256 + a[:, :, k]
    return (ref + x*2.0**e)/10**d
