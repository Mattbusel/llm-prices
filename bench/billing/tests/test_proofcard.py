"""The Python proofcard renders byte for byte what the Rust crate renders (golden files copied
from https://github.com/Mattbusel/proofcard/tree/main/tests/golden). Run: python -m pytest tests"""
import json, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import proofcard as pc  # noqa: E402

G = os.path.join(HERE, "proofcard-golden")
read = lambda n: open(os.path.join(G, n), encoding="utf-8", newline="").read().replace("\r\n", "\n")
P = json.loads(read("proof.json"))


def test_card():
    assert pc.card_svg(P) == read("card.svg")


def test_badge():
    assert pc.badge_svg(P) == read("badge.svg")


def test_markdown():
    assert pc.markdown(P, ".github/proofcard-badge.svg") == read("snippet.md")


def test_terminal():
    assert pc.terminal(P) == read("terminal.txt")


def test_check_and_escape():
    pc.check(P)
    assert "<script" not in pc.card_svg(P)
    bad = dict(P, verification={"status": "certified", "method": ""})
    try:
        pc.check(bad)
        raise AssertionError("certified accepted")
    except ValueError:
        pass
    assert pc.bar(0.0025, 600) == 2 and pc.bar(0.5, 600) == 300
    assert "\x1b" not in pc.terminal(dict(P, title="x\x1b[31mred"))


def test_score_share_never_writes_local_paths(tmp_path):
    import subprocess
    here = os.path.dirname(HERE)
    out = tmp_path / "card"
    r = subprocess.run([sys.executable, "-I", "-X", "utf8", os.path.join(here, "score.py"), "--yours",
                        "examples/typical_table.py:cost", "--libs", "tokencost", "--share", "Example table",
                        "--out-dir", str(out)], cwd=here, capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    proof = json.loads((out / "proof.json").read_text(encoding="utf-8"))
    pc.check(proof)
    assert proof["reproduce"] == "python score.py --yours examples/typical_table.py:cost"
    assert proof["verification"]["status"] == "self-reported"
    blob = "".join(p.read_text(encoding="utf-8") for p in out.iterdir())
    assert os.path.expanduser("~") not in blob and "Users" not in blob
    assert pc.sha256_hex((out / "evidence.json").read_bytes()) == proof["artifact"]["sha256"]
