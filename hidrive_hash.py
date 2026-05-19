import hashlib
from math import ceil

BLOCK_SIZE = 4096
FANOUT = 256  # Anzahl Hashes pro Aggregationsgruppe

def sha1(data: bytes) -> bytes:
    return hashlib.sha1(data).digest()  # 20 Bytes

def add160(a: bytes, b: bytes) -> bytes:
    # Addition zweier 20-Byte-Werte modulo 2^160 (LSB = letztes Byte)
    assert len(a) == 20 and len(b) == 20
    res = [0] * 20
    carry = 0
    for i in range(19, -1, -1):
        s = a[i] + b[i] + carry
        res[i] = s & 0xFF
        carry = s >> 8
    return bytes(res)

def aggregate_level(lower_level_hashes):
    """
    lower_level_hashes: Liste von Hashes oder None (für leere Slots),
    Index in der Liste = Blocknummer.
    """
    if not lower_level_hashes:
        return []

    max_index = len(lower_level_hashes)
    num_groups = ceil(max_index / FANOUT)
    upper_level = []

    for g in range(num_groups):
        start = g * FANOUT
        end = min(start + FANOUT, max_index)

        group_sum = None
        for i in range(start, end):
            h = lower_level_hashes[i]
            if h is None:
                continue
            rel_index = i - start  # 0..255 innerhalb der Gruppe
            transformed = sha1(h + bytes([rel_index]))
            if group_sum is None:
                group_sum = transformed
            else:
                group_sum = add160(group_sum, transformed)

        # Wenn alle Slots leer waren → None
        upper_level.append(group_sum)

    return upper_level

def hidrive_chash(path: str) -> str:
    # Level 0
    l0 = []
    with open(path, "rb") as f:
        while True:
            block = f.read(BLOCK_SIZE)
            if not block:
                break
            if len(block) < BLOCK_SIZE:
                block = block + b"\x00" * (BLOCK_SIZE - len(block))
            if all(b == 0 for b in block):
                l0.append(None)
            else:
                l0.append(sha1(block))

    # Nur Nullbytes?
    if not l0 or all(h is None for h in l0):
        return "0" * 40  # 20 Nullbytes in Hex

    level = l0
    while True:
        # Wenn genau ein nicht-leerer Hash existiert und alle anderen None sind,
        # ist das der Top-Level-Hash.
        non_empty = [h for h in level if h is not None]
        if len(non_empty) == 1 and sum(h is not None for h in level) == 1:
            return non_empty[0].hex()

        level = aggregate_level(level)

if __name__ == "__main__":
    import sys
    path = sys.argv[1]
    print(hidrive_chash(path))