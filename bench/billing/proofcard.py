"""proofcard/1 records and their renderings, in Python.

A port of the `proofcard` Rust crate (https://github.com/Mattbusel/proofcard): the same record
renders to the same bytes (test_proofcard.py checks this against the crate's golden files), so
a card made here and one made with `cargo install proofcard` are identical. PNG output needs the
crate (`proofcard render proof.json`) or any SVG rasterizer.
"""
import hashlib
import math

SCHEMA = "proofcard/1"
STATUSES = ("reproducible", "verified", "self-reported")


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def check(p: dict) -> None:
    if p.get("schema") != SCHEMA:
        raise ValueError(f"schema is {p.get('schema')!r}, expected {SCHEMA!r}")
    for path in ("project", "version", "project_url", "title", "reproduce", "badge_label"):
        if not str(p.get(path, "")).strip():
            raise ValueError(f"{path} is empty")
    if not str(p["result"].get("headline", "")).strip():
        raise ValueError("result.headline is empty")
    for name, s in [("result", p["result"]["score"])] + [(c["name"], c["score"]) for c in p.get("comparisons", [])]:
        if not 0.0 <= s <= 1.0:
            raise ValueError(f"{name} score {s} is not between 0 and 1")
    if p["verification"]["status"] not in STATUSES:
        raise ValueError(f"verification status {p['verification']['status']!r} is not one of {STATUSES}")
    h = p["artifact"]["sha256"]
    if len(h) != 64 or any(c not in "0123456789abcdef" for c in h):
        raise ValueError(f"artifact sha256 {h!r} is not 64 lowercase hex digits")


def esc(s: str, max_chars: int) -> str:
    if len(s) > max_chars:
        s = s[: max(max_chars - 1, 0)] + "…"
    out = []
    for ch in s:
        if ch == "&":
            out.append("&amp;")
        elif ch == "<":
            out.append("&lt;")
        elif ch == ">":
            out.append("&gt;")
        elif ch == '"':
            out.append("&quot;")
        elif ch == "'":
            out.append("&#39;")
        elif ord(ch) < 0x20:
            out.append(" ")
        else:
            out.append(ch)
    return "".join(out)


def colour(score: float) -> str:
    return "#2ea44f" if score >= 0.99 else "#dfb317" if score >= 0.8 else "#e05d44"


def bar(score: float, full: int) -> int:
    v = min(max(score, 0.0), 1.0) * full
    return int(math.floor(v + 0.5))  # half away from zero, like Rust's f64::round for v >= 0


def _w(s: str) -> int:
    return 7 * len(s)


def badge_svg(p: dict) -> str:
    l, r = esc(p["badge_label"], 40), esc(p["result"]["headline"], 24)
    lw = _w(p["badge_label"][:40]) + 12
    rw = _w(p["result"]["headline"][:24]) + 12
    w, c = lw + rw, colour(p["result"]["score"])
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="20" role="img" aria-label="{l}: {r}">'
        f"<title>{l}: {r}</title>"
        f'<rect width="{lw}" height="20" fill="#555"/>'
        f'<rect x="{lw}" width="{rw}" height="20" fill="{c}"/>'
        '<g fill="#fff" text-anchor="middle" font-family="Verdana,Geneva,DejaVu Sans,sans-serif" font-size="11">'
        f'<text x="{lw // 2}" y="14">{l}</text><text x="{lw + rw // 2}" y="14">{r}</text></g></svg>\n'
    )


def card_svg(p: dict) -> str:
    sans = 'font-family="Inter,Segoe UI,Helvetica,Arial,sans-serif"'
    mono = 'font-family="JetBrains Mono,Consolas,Menlo,monospace"'
    col = colour(p["result"]["score"])
    s = ['<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="630" viewBox="0 0 1200 630">',
         '<rect width="1200" height="630" fill="#0f172a"/>',
         f'<rect x="0" y="0" width="12" height="630" fill="{col}"/>',
         f'<text x="80" y="92" {sans} font-size="24" fill="#94a3b8">{esc(p["objective"], 80)}</text>']
    by = p.get("by")
    title = f'{p["title"]} · {by}' if by and by.strip() else p["title"]
    s.append(f'<text x="80" y="156" {sans} font-size="48" font-weight="700" fill="#f8fafc">{esc(title, 44)}</text>')
    s.append(f'<text x="80" y="300" {sans} font-size="120" font-weight="800" fill="{col}">{esc(p["result"]["headline"], 16)}</text>')
    s.append(f'<text x="80" y="350" {sans} font-size="30" fill="#cbd5e1">{esc(p["result"]["label"], 60)}</text>')
    y = 410
    for c in p.get("comparisons", [])[:4]:
        s.append(f'<text x="80" y="{y + 18}" {sans} font-size="22" fill="#94a3b8">{esc(c["name"], 22)}</text>')
        s.append(f'<rect x="360" y="{y}" width="600" height="22" rx="4" fill="#1e293b"/>')
        s.append(f'<rect x="360" y="{y}" width="{bar(c["score"], 600)}" height="22" rx="4" fill="#475569"/>')
        s.append(f'<text x="980" y="{y + 18}" {sans} font-size="22" fill="#cbd5e1">{esc(c["headline"], 14)}</text>')
        y += 34
    s.append(f'<text x="80" y="578" {mono} font-size="19" fill="#e2e8f0">$ {esc(p["reproduce"], 88)}</text>')
    s.append(
        f'<text x="80" y="610" {sans} font-size="17" fill="#64748b">{esc(p["verification"]["status"], 20)} · '
        f'{esc(p["timestamp"][:10], 10)} · sha256 {esc(p["artifact"]["sha256"][:12], 12)} · '
        f'measured with {esc(p["project"], 30)} {esc(p["version"], 16)}</text>'
    )
    s.append("</svg>\n")
    return "".join(s)


def markdown(p: dict, badge_path: str) -> str:
    md = lambda t: t.replace("[", "\\[").replace("]", "\\]")
    return (
        f"[![{md(p['badge_label'])}: {md(p['result']['headline'])}]({badge_path})]({p['project_url']})\n\n"
        f"{md(p['title'])}: **{md(p['result']['headline'])}** {md(p['result']['label'])} "
        f"({md(p['conditions'])}; {p['verification']['status']}). Reproduce: `{p['reproduce'].replace('`', chr(39))}`\n"
    )


def terminal(p: dict) -> str:
    s = f"{p['title']}\n  {p['result']['headline']} {p['result']['label']}\n"
    for c in p.get("comparisons", []):
        s += f"  {c['name']:<16} {c['headline']}\n"
    s += (f"  {p['verification']['status']} · {p['conditions']} · sha256 {p['artifact']['sha256'][:12]}\n"
          f"  reproduce: {p['reproduce']}\n")
    return "".join(" " if (ch != "\n" and (ord(ch) < 0x20 or 0x7F <= ord(ch) <= 0x9F)) else ch for ch in s)
