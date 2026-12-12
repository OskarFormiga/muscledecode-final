"""Minimal PNG encoder (8-bit grey or RGBA), so the viewer needs no imaging library."""

import struct
import zlib

import numpy as np


def _chunk(kind, data):
    return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))


def encode(pixels):
    """pixels: uint8 array (h, w) grey or (h, w, 4) RGBA."""
    pixels = np.ascontiguousarray(pixels, np.uint8)
    h, w = pixels.shape[:2]
    colour = 6 if pixels.ndim == 3 else 0
    rows = np.hstack([np.zeros((h, 1), np.uint8), pixels.reshape(h, -1)])     # filter byte 0 per row
    return (b"\x89PNG\r\n\x1a\n" + _chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, colour, 0, 0, 0))
            + _chunk(b"IDAT", zlib.compress(rows.tobytes(), 6)) + _chunk(b"IEND", b""))
