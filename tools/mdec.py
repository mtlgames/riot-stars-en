"""PS1 STR video, bitstream version 3: frame bytes <-> blocks of levels, and blocks <-> pixels.

Only what redrawing text needs: untouched blocks keep their exact levels, so they come back bit for bit.
A frame is a list of blocks in stream order (macroblocks top to bottom, then left to right; Cr Cb Y1 Y2 Y3 Y4), each
[dc, (run, level), ...].
python -X utf8 tools/mdec.py FILE.STR...    re-encode every 8th frame and compare the bytes
"""
import functools
import struct
import sys

import numpy as np

_AC = """11 0 1|011 1 1|0100 0 2|0101 2 1|00101 0 3|00110 4 1|00111 3 1|000100 7 1|000101 6 1|000110 1 2|000111 5 1|0000100 2 2
0000101 9 1|0000110 0 4|0000111 8 1|00100000 13 1|00100001 0 6|00100010 12 1|00100011 11 1|00100100 3 2|00100101 1 3
00100110 0 5|00100111 10 1|0000001000 16 1|0000001001 5 2|0000001010 0 7|0000001011 2 3|0000001100 1 4|0000001101 15 1
0000001110 14 1|0000001111 4 2"""
AC = {tuple(map(int, e.split()[1:])): e.split()[0] for e in _AC.replace("\n", "|").split("|")}
# the longer codes come in groups of 16: that many zeros, a one, four more bits
for zeros, group in ((7, "0,11 8,2 4,3 0,10 2,4 7,2 21,1 20,1 0,9 19,1 18,1 1,5 3,3 0,8 6,2 17,1"),
                     (8, "10,2 9,2 5,3 3,4 2,5 1,7 1,6 0,15 0,14 0,13 0,12 26,1 25,1 24,1 23,1 22,1"),
                     (9, " ".join(f"0,{n}" for n in range(31, 15, -1))),
                     (10, " ".join(f"0,{n}" for n in range(40, 31, -1)) + " " + " ".join(f"1,{n}" for n in range(14, 7, -1))),
                     (11, "1,18 1,17 1,16 1,15 6,3 16,2 15,2 14,2 13,2 12,2 11,2 31,1 30,1 29,1 28,1 27,1")):
    for n, pair in enumerate(group.split()):
        AC[tuple(map(int, pair.split(",")))] = "0" * zeros + f"1{n:04b}"
ESCAPE, EOB = "000001", "10"
DC_CHROMA = ["00", "01", "10", "110", "1110", "11110", "111110", "1111110", "11111110"]
DC_LUMA = ["100", "00", "01", "101", "110", "1110", "11110", "111110", "1111110"]
END = "1111111111"

ZIGZAG = sorted(range(64), key=lambda i: (i // 8 + i % 8, i // 8 if (i // 8 + i % 8) % 2 else i % 8))
QUANT = np.array([2, 16, 19, 22, 26, 27, 29, 34, 16, 16, 22, 24, 27, 29, 34, 37, 19, 22, 26, 27, 29, 34, 34, 38, 22, 22, 26, 27, 29, 34, 37,
                  40, 22, 26, 27, 29, 32, 35, 40, 48, 26, 27, 29, 32, 35, 40, 48, 58, 26, 27, 29, 34, 38, 46, 56, 69, 27, 29, 35, 38,
                  46, 56, 69, 83], float).reshape(8, 8)
_k = np.arange(8)
DCT = np.cos((2 * _k[None, :] + 1) * _k[:, None] * np.pi / 16) * np.where(_k[:, None] == 0, 8 ** -.5, .5)


@functools.cache
def _peek():
    """16 bits -> (bits used, run, level) for AC codes with their sign; (2, None, 0) for the end of a block; (6, -1, 0) escape."""
    table = [None] * 65536

    def put(code, value):
        first = int(code.ljust(16, "0"), 2)
        for i in range(first, first + (1 << 16 - len(code))):
            table[i] = (len(code), *value)
    for (run, level), code in AC.items():
        for sign, v in (("0", level), ("1", -level)):
            if len(code) < 16:
                put(code + sign, (run, v))
            else:  # 17 bits with the sign: looked at again below
                put(code, (run, 1000 + level))
    put(EOB, (None, 0))
    put(ESCAPE, (-1, 0))
    return table


@functools.cache
def _peek_dc(luma):
    table = [None] * 256
    for size, code in enumerate(DC_LUMA if luma else DC_CHROMA):
        first = int(code.ljust(8, "0"), 2)
        for i in range(first, first + (1 << 8 - len(code))):
            table[i] = (len(code), size)
    return table


def parse(data, macroblocks=300):
    """Frame bytes -> (quantiser, blocks)."""
    _, magic, q, version = struct.unpack_from("<4H", data)
    assert magic == 0x3800 and version == 3, (hex(magic), version)
    words = np.frombuffer(data, "<u2", offset=8, count=len(data) // 2 - 4)
    raw = words.byteswap().tobytes() + b"\0" * 8
    ac, dcs = _peek(), (_peek_dc(False), _peek_dc(True))
    pos, blocks, last = 0, [], [0, 0, 0]

    def bits(at, n):
        return int.from_bytes(raw[at >> 3:(at >> 3) + 5], "big") >> 40 - (at & 7) - n & (1 << n) - 1
    for i in range(macroblocks * 6):
        plane = min(i % 6, 2)
        used, size = dcs[plane == 2][bits(pos, 8)]
        pos += used
        if size:
            v = bits(pos, size)
            pos += size
            last[plane] += (v if v >> size - 1 else v - (1 << size) + 1) * 4
        block = [last[plane]]
        while True:
            used, run, level = ac[bits(pos, 16)]
            pos += used
            if run is None:
                break
            if run < 0:
                v = bits(pos, 16)
                pos += 16
                run, level = v >> 10, (v & 0x3FF) - ((v & 0x200) << 1)
            elif level > 500:
                level = 1000 - level if bits(pos, 1) else level - 1000
                pos += 1
            block.append((run, level))
        blocks.append(block)
    assert bits(pos, 10) == 0x3FF, "no end marker"
    return q, blocks


def build(q, blocks):
    """(quantiser, blocks) -> frame bytes, padded to a word."""
    out, last, codes = [], [0, 0, 0], 0
    for i, block in enumerate(blocks):
        plane = min(i % 6, 2)
        diff = (block[0] - last[plane]) // 4
        assert diff * 4 == block[0] - last[plane]
        last[plane] = block[0]
        size = abs(diff).bit_length()
        out.append((DC_LUMA if plane == 2 else DC_CHROMA)[size])
        if size:
            out.append(f"{diff if diff > 0 else diff + (1 << size) - 1:0{size}b}")
        for run, level in block[1:]:
            code = AC.get((run, abs(level)))
            out.append(code + "01"[level < 0] if code else f"{ESCAPE}{run:06b}{level & 0x3FF:010b}")
        out.append(EOB)
        codes += len(block) + 1
    text = "".join(out) + END
    text = text.ljust(-(-len(text) // 32) * 32, "0")
    body = int(text, 2).to_bytes(len(text) // 8, "big")
    return struct.pack("<4H", -(-codes // 64) * 32, 0x3800, q, 3) + np.frombuffer(body, "<u2").byteswap().tobytes()


def to_pixels(block, q):
    """8x8 samples around 0 (add 128)."""
    f = np.zeros(64)
    at = 0
    for run, level in block[1:]:
        at += run + 1
        f[ZIGZAG[at]] = level
    f = f.reshape(8, 8) * QUANT * q / 8
    f[0, 0] = block[0] * 2
    return DCT.T @ f @ DCT


def from_pixels(px, q, drop=0):
    """drop: leave out levels up to this size, to save room."""
    f = DCT @ px @ DCT.T
    levels = np.rint(f * 8 / (QUANT * q)).astype(int).clip(-511, 511).ravel()
    levels[np.abs(levels) <= drop] = 0
    block, run = [int(np.rint(f[0, 0] / 8).clip(-127, 127)) * 4], 0
    for i in ZIGZAG[1:]:
        if levels[i]:
            block.append((run, int(levels[i])))
            run = 0
        else:
            run += 1
    return block


def coarser(block, q, new_q):
    """The same block for another quantiser."""
    out, skipped = [block[0]], 0
    for run, level in block[1:]:
        level = int(np.sign(level) * ((abs(level) * q * 2 + new_q) // (new_q * 2)))
        if level:
            out.append((run + skipped, level))
            skipped = 0
        else:
            skipped += run + 1
    return out


def frames(data, sector=2048, header=0):
    """Yield (frame number, [offsets of its sectors' payloads], size field) from a STR file."""
    now, chunks, size = None, [], 0
    for o in range(header, len(data) - 2047, sector):
        magic, kind, chunk, count, number, length = struct.unpack_from("<4HII", data, o)
        if magic != 0x160 or kind != 0x8001:
            continue
        if number != now:
            now, chunks, size = number, [], length
        chunks.append(o + 32)
        if len(chunks) == count:
            yield number, chunks, size


if __name__ == "__main__":
    for name in sys.argv[1:]:
        data = open(name, "rb").read()
        same = total = 0
        for number, chunks, size in frames(data):
            if number % 8 == 1:
                old = b"".join(data[o:o + 2016] for o in chunks)
                new = build(*parse(old))
                total += 1
                same += new == old[:len(new)]
                if new != old[:len(new)] and total - same < 3:
                    bad = [i for i in range(len(new)) if new[i] != old[i]]
                    print(number, "size field", size, "built", len(new), "differs at", bad[:6], new[:8].hex(), old[:8].hex())
        print(name, same, "of", total, "frames identical")
