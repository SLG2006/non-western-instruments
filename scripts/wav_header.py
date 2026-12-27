"""Rewrite WAVE_FORMAT_EXTENSIBLE headers as plain PCM. Standard library only.

ffmpeg writes the extensible header for sample rates above 48 kHz. Python before 3.12 cannot open it
("unknown format: 65534"). Only the header changes: the audio samples are copied byte for byte.
"""
import struct
from pathlib import Path

PCM_GUID = bytes.fromhex("0100000000001000800000aa00389b71")


def plain_pcm(data: bytes):
    """The same WAV with a plain PCM header, or None if the header is already plain."""
    if data[:4] != b"RIFF" or data[8:12] != b"WAVE":
        raise ValueError("not a WAV file")
    pos, fmt, audio = 12, None, None
    while pos + 8 <= len(data) and audio is None:
        cid, size = data[pos:pos + 4], struct.unpack("<I", data[pos + 4:pos + 8])[0]
        body = data[pos + 8:pos + 8 + size]
        if len(body) != size:
            raise ValueError("truncated WAV file")
        if cid == b"fmt ":
            fmt = body
        elif cid == b"data":
            audio = body
        pos += 8 + size + (size & 1)
    if fmt is None or audio is None:
        raise ValueError("no fmt or data chunk")
    if struct.unpack("<H", fmt[:2])[0] == 1:
        return None
    if struct.unpack("<H", fmt[:2])[0] != 0xFFFE or fmt[24:40] != PCM_GUID:
        raise ValueError("not PCM audio")
    out = b"WAVEfmt " + struct.pack("<IH", 16, 1) + fmt[2:16] + b"data" + struct.pack("<I", len(audio)) + audio
    out += b"\0" * (len(audio) & 1)
    return b"RIFF" + struct.pack("<I", len(out)) + out


def fix_file(path):
    """Rewrite one file in place if needed. Returns True if it changed."""
    path = Path(path)
    new = plain_pcm(path.read_bytes())
    if new is None:
        return False
    tmp = path.with_name(path.name + ".part")
    tmp.write_bytes(new)
    tmp.replace(path)
    return True
