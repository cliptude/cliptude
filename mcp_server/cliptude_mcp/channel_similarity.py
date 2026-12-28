"""Channel similarity measures and review sheets for the channel policy audit. Runs on the AGENT's machine, never on
Cliptude's server: channel_policy_check returns this file's source as `measure_script` for agents that can run Python
(Pillow is the only dependency).

    python channel_similarity.py <folder>

<folder>/<anything>/ holds what the agent collected for one video:
    thumb.jpg        the thumbnail (https://i.ytimg.com/vi/<id>/hqdefault.jpg is public)
    title.txt        the title
    transcript.txt   the spoken words (captions or the transcript panel), optional
    frames/*.jpg     screenshots at fixed points (5%, 15% ... 95% of the video), optional
Prints JSON (pairwise numbers, the share of video pairs over each threshold, the closest pairs) and writes two sheets
for the agent to LOOK at: <folder>/thumbs_sheet.jpg (every thumbnail with its folder name) and
<folder>/frames_sheet.jpg (one row per video, its frames left to right).

What the numbers can and cannot see (tested Nov 27 2026 on 8 recent videos each of Moon, a monetized commentary
channel, and three channels demonetized in the Nov 2026 wave: Undead Survived, Hyrion Chronicles, Finest Explainer):
- Title formula (topic words blanked, word pairs compared): share of pairs >= 0.5 was Moon 0.05, Hyrion 0.32,
  Finest 0.07, Undead Survived 0.68 ("1 Year Locked In a ___" on most uploads). Catches a title template.
- Thumbnails as pixels do NOT catch a template: all four channels scored 0 on dHash (<= 12 bits), and colour-histogram
  and edge-grid layout measures ranked Moon (black grounds) as alike as Hyrion and Undead Survived as the most varied,
  although by eye Undead Survived repeats one character with "1 YEAR" top right, Hyrion one gold-armoured hero with
  logos in the corners and Finest one round character with big text. So dHash here only flags REUSED pictures (near
  duplicates), and the template question goes to the agent's eyes on thumbs_sheet.jpg (channel_policy_check rubric).
- Openings and scripts (word 3-gram Jaccard): Moon 0 / 0 of pairs; the demonetized channels had no English
  captions to compare. Catches a reused script skeleton or recycled narration, not a shared tone.
- Frames reused (Dec 4 2026 fix): dHash alone matched different motion-graphics frames that share a dark ground and a
  centred subject. Route None (hand-made football history, navy palette; demonetized Nov 2026) scored 0.515 of pairs
  "reused" and Moon 0.214 although by eye no clip repeats. A frame now counts as reused only when dHash <= 10 bits AND
  the mean absolute grey difference at 32x18 is under 8: Route None 0.515 -> 0.03, Moon 0.214 -> 0, Finest Explainer
  (real repeats) 0.393 -> 0.25 (same at 8, 12 and 16); the other 20 Nov 27 channels stayed 0.
The thresholds are this kit's starting points, not YouTube's numbers.
"""
from __future__ import annotations

import itertools
import json
import re
import sys
from pathlib import Path

THRESHOLDS = {
    "near_duplicate_bits": 10,   # dHash 64 bits: <= 10 differing bits = the same picture, re-cropped or re-coloured
    "title_formula_min": 0.5,    # word-pair Jaccard of title formulas
    "opening_min": 0.2,          # first 40 spoken words, word 3-gram Jaccard
    "script_min": 0.12,          # whole scripts, word 3-gram Jaccard (different topics sit near 0.01-0.05)
    "frame_grey_mad_max": 8,     # and mean |grey difference| at 32x18 under 8 (dHash alone matched dark motion graphics)
    "frames_reused_min": 0.3,    # share of one video's frames that are near duplicates of another video's frames
    "risk_share": 0.5, "watch_share": 0.25,
}

# The words a title formula is made of; every other word is the topic and becomes "_". Titles are in Title Case, so
# capitalisation cannot tell a name from a formula word (first version: every Moon title matched).
FORMULA = set("""a an the of to in on for and or but is are was were be been it its this that these those why how what
who when where which you your we our i my he she they their them his her than then so as at by from with without
into out up down over after before about vs versus not no never ever always most more every all only just still now
really actually truly completely finally suddenly secretly here there inside behind real true truth secret story rise
fall dark side hidden nobody everyone anyone something nothing things thing reason reasons way ways happened
happens explained ranked top best worst biggest largest richest deadliest""".split())


def _pixels(im):
    return list(im.get_flattened_data()) if hasattr(im, "get_flattened_data") else list(im.getdata())


def dhash(path: Path, size: int = 8) -> int:
    from PIL import Image
    px = _pixels(Image.open(path).convert("L").resize((size + 1, size)))
    out = 0
    for row in range(size):
        for col in range(size):
            out = (out << 1) | (px[row * (size + 1) + col] > px[row * (size + 1) + col + 1])
    return out


def grey_small(path: Path) -> list[int]:
    from PIL import Image
    return _pixels(Image.open(path).convert("L").resize((32, 18)))


def grey_mad(a: list[int], b: list[int]) -> float:
    return sum(abs(x - y) for x, y in zip(a, b)) / len(a)


def bits(a: int, b: int) -> int:
    return bin(a ^ b).count("1")


def words(text: str) -> list[str]:
    return re.findall(r"[a-z0-9']+", text.lower())


def grams(ws: list[str], n: int = 3) -> set[tuple[str, ...]]:
    return {tuple(ws[i:i + n]) for i in range(max(0, len(ws) - n + 1))}


def jaccard(a: set, b: set) -> float:
    return len(a & b) / len(a | b) if a and b else 0.0


def title_formula(title: str) -> set[tuple[str, str]]:
    toks: list[str] = []
    for tok in re.findall(r"[\w$%#']+", title.lower()):
        t = "#" if re.fullmatch(r"[$#]?\d[\d,.]*[%kmb]?", tok) else tok if tok in FORMULA else "_"
        if not (t == "_" and toks and toks[-1] == "_"):
            toks.append(t)
    return {(a, b) for a, b in zip(["^"] + toks, toks + ["$"])}


def load(folder: Path) -> list[dict]:
    vids = []
    for d in sorted(p for p in folder.iterdir() if p.is_dir()):
        v: dict = {"id": d.name, "dir": d}
        if (d / "thumb.jpg").exists():
            v["thumb"] = dhash(d / "thumb.jpg")
        if (d / "title.txt").exists():
            v["title"] = (d / "title.txt").read_text(encoding="utf-8").strip()
        if (d / "transcript.txt").exists():
            ws = words((d / "transcript.txt").read_text(encoding="utf-8"))
            if ws:
                v["opening"], v["script"] = grams(ws[:40]), grams(ws)
        frames = sorted((d / "frames").glob("*.jpg")) if (d / "frames").exists() else []
        if frames:
            v["frame_files"], v["frames"] = frames, [(dhash(f), grey_small(f)) for f in frames]
        if len(v) > 2:
            vids.append(v)
    return vids


def sheets(folder: Path, vids: list[dict]) -> dict:
    from PIL import Image, ImageDraw
    out = {}
    thumbs = [v for v in vids if (v["dir"] / "thumb.jpg").exists()]
    if thumbs:
        cols, w, h = 4, 320, 180
        rows = (len(thumbs) + cols - 1) // cols
        sheet = Image.new("RGB", (cols * w, rows * (h + 18)), "white")
        draw = ImageDraw.Draw(sheet)
        for i, v in enumerate(thumbs):
            x, y = (i % cols) * w, (i // cols) * (h + 18)
            sheet.paste(Image.open(v["dir"] / "thumb.jpg").convert("RGB").resize((w, h)), (x, y))
            draw.text((x + 4, y + h + 3), v["id"][:40], fill="black")
        sheet.save(folder / "thumbs_sheet.jpg", quality=85)
        out["thumbs_sheet"] = str(folder / "thumbs_sheet.jpg")
    framed = [v for v in vids if v.get("frame_files")]
    if framed:
        n, w, h = max(len(v["frame_files"]) for v in framed), 192, 108
        sheet = Image.new("RGB", (n * w + 150, len(framed) * h), "white")
        draw = ImageDraw.Draw(sheet)
        for r, v in enumerate(framed):
            draw.text((4, r * h + 4), v["id"][:22], fill="black")
            for c, f in enumerate(v["frame_files"]):
                sheet.paste(Image.open(f).convert("RGB").resize((w, h)), (150 + c * w, r * h))
        sheet.save(folder / "frames_sheet.jpg", quality=85)
        out["frames_sheet"] = str(folder / "frames_sheet.jpg")
    return out


def measure(folder: Path) -> dict:
    t = THRESHOLDS
    vids = load(folder)
    rows = []
    for a, b in itertools.combinations(vids, 2):
        r: dict = {"a": a["id"], "b": b["id"]}
        if "thumb" in a and "thumb" in b:
            r["thumb_bits"] = bits(a["thumb"], b["thumb"])
        if "title" in a and "title" in b:
            r["title_formula"] = round(jaccard(title_formula(a["title"]), title_formula(b["title"])), 3)
        if "opening" in a and "opening" in b:
            r["opening"] = round(jaccard(a["opening"], b["opening"]), 3)
            r["script"] = round(jaccard(a["script"], b["script"]), 3)
        if "frames" in a and "frames" in b:
            hit = sum(1 for ha, ga in a["frames"] if any(
                bits(ha, hb) <= t["near_duplicate_bits"] and grey_mad(ga, gb) < t["frame_grey_mad_max"]
                for hb, gb in b["frames"]))
            r["frames_reused"] = round(hit / len(a["frames"]), 3)
        rows.append(r)

    def share(key, test):
        vals = [r[key] for r in rows if key in r]
        return round(sum(1 for v in vals if test(v)) / len(vals), 3) if vals else None

    shares = {
        "thumbnails_reused": share("thumb_bits", lambda v: v <= t["near_duplicate_bits"]),
        "titles_same_formula": share("title_formula", lambda v: v >= t["title_formula_min"]),
        "openings_alike": share("opening", lambda v: v >= t["opening_min"]),
        "scripts_alike": share("script", lambda v: v >= t["script_min"]),
        "frames_reused": share("frames_reused", lambda v: v >= t["frames_reused_min"]),
    }
    verdict = {k: (None if v is None else "risk" if v >= t["risk_share"] else "watch" if v >= t["watch_share"]
                   else "pass") for k, v in shares.items()}

    def closest(key, reverse):
        return sorted((r for r in rows if key in r), key=lambda r: r[key], reverse=reverse)[:3]

    return {
        "videos": len(vids), "pairs": len(rows), "thresholds": t, "share_of_pairs": shares, "verdict": verdict,
        "closest": {"thumbnails": closest("thumb_bits", False), "titles": closest("title_formula", True),
                    "openings": closest("opening", True), "scripts": closest("script", True),
                    "frames": closest("frames_reused", True)},
        "sheets_to_look_at": sheets(folder, vids),
        "not_measured_here": "whether thumbnails or frames share one TEMPLATE (character, layout, text position): "
                             "look at the sheets and answer the rubric in channel_policy_check",
    }


if __name__ == "__main__":
    print(json.dumps(measure(Path(sys.argv[1])), indent=1))
