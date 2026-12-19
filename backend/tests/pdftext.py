"""The text a PDF draws, read back for tests.

The report embeds its own fonts (Archivo and Source Sans 3), so fpdf2 writes each string as two-byte glyph codes. Each
font carries a ToUnicode map from those codes to characters; this reads the maps, follows the font switches in each
page stream, and turns every drawn string back into text, one string per line.
"""
import re
import zlib

OBJ = re.compile(rb"(\d+) 0 obj\s*(.*?)\s*endobj", re.S)


def _objects(data: bytes) -> dict[int, tuple[bytes, bytes | None]]:
    found = {}
    for m in OBJ.finditer(data):
        body = m.group(2)
        stream = None
        s = re.search(rb"/Length (\d+)\s*>>\s*stream\r?\n", body)
        if s:
            raw = body[s.end(): s.end() + int(s.group(1))]
            try:
                stream = zlib.decompress(raw)
            except zlib.error:
                stream = raw
            body = body[: s.start()]
        found[int(m.group(1))] = (body, stream)
    return found


def _cmap(stream: bytes) -> dict[int, str]:
    text = stream.decode("latin-1")
    out: dict[int, str] = {}
    for block in re.findall(r"beginbfchar(.*?)endbfchar", text, re.S):
        for src, dst in re.findall(r"<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]+)>", block):
            out[int(src, 16)] = bytes.fromhex(dst).decode("utf-16-be")
    for block in re.findall(r"beginbfrange(.*?)endbfrange", text, re.S):
        for lo, hi, dst in re.findall(r"<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]+)>", block):
            start = int(dst, 16)
            for k, code in enumerate(range(int(lo, 16), int(hi, 16) + 1)):
                out[code] = chr(start + k)
    return out


def _strings(content: bytes):
    """Yields ("font", name) and ("text", raw bytes) in drawing order."""
    i, n = 0, len(content)
    while i < n:
        ch = content[i:i + 1]
        if ch == b"(":
            depth, j, buf = 1, i + 1, bytearray()
            while j < n and depth:
                c = content[j:j + 1]
                if c == b"\\":
                    nxt = content[j + 1:j + 2]
                    buf += {b"n": b"\n", b"r": b"\r", b"t": b"\t"}.get(nxt, nxt)
                    j += 2
                    continue
                if c == b"(":
                    depth += 1
                elif c == b")":
                    depth -= 1
                    if not depth:
                        break
                buf += c
                j += 1
            yield ("text", bytes(buf))
            i = j + 1
            continue
        m = re.match(rb"/(F\d+)\s+[\d.]+\s+Tf", content[i:i + 40])
        if m:
            yield ("font", m.group(1).decode())
            i += m.end()
            continue
        i += 1


def pdf_text(data: bytes) -> str:
    assert data.startswith(b"%PDF")
    objs = _objects(data)
    fonts: dict[str, dict[int, str]] = {}
    for body, _ in objs.values():
        for name, num in re.findall(rb"/(F\d+) (\d+) 0 R", body):
            font = objs.get(int(num))
            if not font:
                continue
            ref = re.search(rb"/ToUnicode (\d+) 0 R", font[0])
            if ref and objs[int(ref.group(1))][1]:
                fonts[name.decode()] = _cmap(objs[int(ref.group(1))][1])
    lines = []
    for body, stream in objs.values():
        if not stream or b"Tf" not in stream:
            continue
        current: dict[int, str] = {}
        for kind, value in _strings(stream):
            if kind == "font":
                current = fonts.get(value, {})
                continue
            codes = [int.from_bytes(value[k:k + 2], "big") for k in range(0, len(value) - 1, 2)]
            lines.append("".join(current.get(c, "") for c in codes))
    text = "\n".join(lines)
    assert text.strip(), "no drawn text found"
    return text
