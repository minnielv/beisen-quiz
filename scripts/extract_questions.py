# -*- coding: utf-8 -*-
"""Extract Beisen quiz bank from PDF into JSON + images."""

from __future__ import annotations

import json
import re
from pathlib import Path

import pymupdf as fitz

PDF_PATH = Path(r"c:\Users\minnielv\Desktop\北森测评题库353页（含答案）.pdf")
ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "public" / "data"
IMG_DIR = ROOT / "public" / "images"

SECTIONS = [
    {
        "id": "verbal",
        "name": "言语理解推理题",
        "start": 1,  # 0-based, page 2
        "end": 99,  # exclusive end page index for content (page 100 is last verbal)
    },
    {
        "id": "data",
        "name": "资料分析题",
        "start": 100,  # page 101
        "end": 264,
    },
    {
        "id": "graph",
        "name": "图形推理题",
        "start": 264,  # page 265
        "end": 353,
    },
]

ANSWER_RE = re.compile(r"(?:正确答案|答案)\s*[:：]\s*([A-Ea-e])")
OPTION_START_RE = re.compile(r"(?m)^([A-Ea-e])\s*[:：]\s*")
SECTION_TITLE_RE = re.compile(r"^(言语理解推理题|资料分析题|图形推理题|图形题选项.*)$", re.M)
NUM_ONLY_RE = re.compile(r"(?m)^\s*(\d{1,3})\s*$")
# Explanation often ends with these phrases before the next stem begins.
# Use \s* so PDF line-breaks inside words (所\n以) still match.
EXP_END_RE = re.compile(
    r"(?:"
    r"本\s*题\s*选|答\s*案\s*选|所\s*以(?:\s*答\s*案)?\s*选\s*择?|因\s*此(?:\s*[，,])?\s*选\s*择?|故\s*选|"
    r"所\s*以\s*本\s*题\s*选|因\s*此\s*本\s*题\s*选|故\s*本\s*题\s*选|"
    r"综\s*上(?:\s*所\s*述)?\s*选|据\s*此\s*选|由\s*此\s*选|故\s*答\s*案\s*选|"
    r"所\s*以\s*答\s*案\s*为|答\s*案\s*为|应\s*选|所\s*以\s*选\s*择|"
    r"正\s*确\s*答\s*案\s*(?:是|为)"
    r")\s*[A-Ea-e](?:\s*选\s*项)?\s*[。．\.]?"
    r"|(?:所\s*以|故|因\s*此)\s*[A-Ea-e]\s*(?:正\s*确|对)\s*[。．\.]?"
    r"|本\s*题\s*答\s*案\s*(?:为|是|:|：)?\s*[A-Ea-e]\s*[。．\.]?"
)
SOFT_EXP_END_RE = re.compile(
    r"(?:选\s*[A-Ea-e]|[A-Ea-e]\s*正\s*确|[A-Ea-e]\s*对|排除)[。．；;]?"
)
EXP_START_HINT_RE = re.compile(
    r"^\s*(?:[A-Ea-e]\s*项|[A-Ea-e]\s*选项|选项\s*[A-Ea-e]|由(?:题意|文中|原文|材料)|根据(?:题意|原文|材料|上述)|第一步|解析)"
)
STEM_PROMPT_RE = re.compile(
    r"(?:推断出|推测出|说明了?|意思是|核心思想是|主旨(?:是)?|复述是|"
    r"正确的一项是|正确的是|恰当的是|主要问题是|指的是|"
    r"不符合的是|符合的是|接下来的图片应该是|下一个图形应该是|"
    r"空缺处的图形应当是|问号处的图形应该是|不同于其他图形的一项是|"
    r"呈现一定的规律性)\s*[：:（\(\?？]?\s*$",
    re.M,
)
PARSE_LEAD_RE = re.compile(r"^\s*解析\s*[:：]\s*")


def clean_text(s: str) -> str:
    s = s.replace("\u3000", " ")
    s = re.sub(r"[ \t]+\n", "\n", s)
    s = re.sub(r"\n{3,}", "\n\n", s)
    return s.strip()


def find_last_option_run(matches: list[re.Match]) -> int | None:
    """Return index of the final A/B/C/D(/E) option run's starting 'A' match."""
    if not matches:
        return None
    keys = [m.group(1).upper() for m in matches]
    for i in range(len(keys) - 1, -1, -1):
        if keys[i] != "A":
            continue
        run = keys[i:]
        # Require at least A-B-C-D in order as a prefix, allow trailing E/F
        if len(run) >= 4 and run[0] == "A" and run[1] == "B" and run[2] == "C" and run[3] == "D":
            return i
        if run == ["A", "B", "C", "D"] or run == ["A", "B", "C", "D", "E"]:
            return i
    # Fallback: trailing 4–5 consecutive rising letters starting at A
    for i in range(len(keys) - 1, -1, -1):
        if keys[i] != "A":
            continue
        run = keys[i:]
        expected = [chr(ord("A") + k) for k in range(len(run))]
        if run == expected and len(run) >= 4:
            return i
    return None


def options_from_run(block: str, matches: list[re.Match], start_idx: int) -> list[dict]:
    options = []
    run = matches[start_idx:]
    for i, m in enumerate(run):
        start = m.end()
        end = run[i + 1].start() if i + 1 < len(run) else len(block)
        text = clean_text(block[start:end])
        text = re.split(r"(?:正确答案|答案)\s*[:：]", text)[0].strip()
        options.append({"key": m.group(1).upper(), "text": text})
    return options


def split_stem_and_options(pre: str) -> tuple[str, list[dict]]:
    """Split a stem+options chunk (no previous explanation)."""
    matches = list(OPTION_START_RE.finditer(pre))
    run_idx = find_last_option_run(matches)
    if run_idx is None:
        stem = clean_text(pre)
        stem = re.sub(r"^\d{1,3}\s*\n", "", stem)
        return stem, []

    opt_start = matches[run_idx].start()
    stem = clean_text(pre[:opt_start])
    stem = re.sub(r"^\d{1,3}\s*\n", "", stem)
    options = options_from_run(pre, matches, run_idx)
    return stem, options


def find_next_stem_offset(between: str) -> int:
    """
    `between` is: [explanation][next_stem][next_options].
    Return the character offset where next_stem begins.
    """
    matches = list(OPTION_START_RE.finditer(between))
    run_idx = find_last_option_run(matches)

    if run_idx is not None:
        opt_start = matches[run_idx].start()
        before_opts = between[:opt_start]

        ends = list(EXP_END_RE.finditer(before_opts))
        if ends:
            pos = ends[-1].end()
            if len(before_opts[pos:].strip()) >= 20 or not before_opts[pos:].strip():
                return pos

        nums = list(NUM_ONLY_RE.finditer(before_opts))
        if nums:
            return nums[-1].start()

        # Soft endings like "选B。" / "D正确。" — cut only if a real stem follows
        soft = list(SOFT_EXP_END_RE.finditer(before_opts))
        if soft:
            pos = soft[-1].end()
            rest = before_opts[pos:].strip()
            if len(rest) >= 40 and not re.match(
                r"^(?:但|然而|不过|另外|其次|此外|同时|因此|所以|故|其中|综上)",
                rest,
            ):
                return pos

        # Explanation-like prefix then a new passage stem
        if EXP_START_HINT_RE.search(before_opts):
            soft = list(SOFT_EXP_END_RE.finditer(before_opts))
            if soft:
                return soft[-1].end()

        prompts = list(STEM_PROMPT_RE.finditer(before_opts))
        if prompts and (
            EXP_START_HINT_RE.search(before_opts) or soft
        ):
            prompt_start = prompts[-1].start()
            region = before_opts[:prompt_start]
            soft2 = list(SOFT_EXP_END_RE.finditer(region))
            if soft2:
                return soft2[-1].end()
            blanks = list(re.finditer(r"\n\s*\n", region))
            if blanks:
                return blanks[-1].end()

        if len(before_opts.strip()) <= 60:
            return 0

        parts = re.split(r"\n\s*\n+", before_opts)
        if len(parts) >= 2:
            stem_part = parts[-1]
            if len(stem_part) < 80 and len(parts) >= 3:
                stem_part = "\n\n".join(parts[-2:])
                prefix = "\n\n".join(parts[:-2])
            else:
                prefix = "\n\n".join(parts[:-1])
            if prefix.strip() and (
                EXP_START_HINT_RE.search(prefix)
                or EXP_END_RE.search(prefix)
                or SOFT_EXP_END_RE.search(prefix)
            ):
                return len(before_opts) - len(stem_part)

        return 0

    ends = list(EXP_END_RE.finditer(between))
    if ends:
        return ends[-1].end()
    soft = list(SOFT_EXP_END_RE.finditer(between))
    if soft and len(between[soft[-1].end() :].strip()) >= 40:
        return soft[-1].end()
    nums = list(NUM_ONLY_RE.finditer(between))
    if nums:
        return nums[-1].start()
    return len(between)


def save_image(doc: fitz.Document, xref: int, rel_name: str) -> str | None:
    try:
        pix = fitz.Pixmap(doc, xref)
        if pix.n - pix.alpha >= 5:  # CMYK
            pix = fitz.Pixmap(fitz.csRGB, pix)
        out_path = IMG_DIR / rel_name
        out_path.parent.mkdir(parents=True, exist_ok=True)
        if pix.width < 20 or pix.height < 20:
            return None
        # skip tiny icons
        if pix.width * pix.height < 800:
            return None
        pix.save(str(out_path))
        return f"images/{rel_name.replace(chr(92), '/')}"
    except Exception:
        return None


def render_page_image(doc: fitz.Document, page_index: int, rel_name: str, zoom: float = 1.5) -> str:
    page = doc[page_index]
    mat = fitz.Matrix(zoom, zoom)
    pix = page.get_pixmap(matrix=mat, alpha=False)
    out_path = IMG_DIR / rel_name
    out_path.parent.mkdir(parents=True, exist_ok=True)
    pix.save(str(out_path))
    return f"images/{rel_name.replace(chr(92), '/')}"


def collect_page_blocks(doc: fitz.Document, start: int, end: int, section_id: str):
    """Collect ordered text/image blocks across pages."""
    blocks = []
    for pi in range(start, end):
        page = doc[pi]
        # get text blocks with positions
        text_dict = page.get_text("dict")
        page_items = []
        for b in text_dict.get("blocks", []):
            if b.get("type") == 0:  # text
                lines = []
                for line in b.get("lines", []):
                    span_text = "".join(span.get("text", "") for span in line.get("spans", []))
                    lines.append(span_text)
                text = "\n".join(lines).strip()
                if text:
                    page_items.append(
                        {
                            "kind": "text",
                            "y": b["bbox"][1],
                            "text": text,
                            "page": pi + 1,
                        }
                    )
            elif b.get("type") == 1:  # image
                # image block; resolve xref via page images near bbox is hard — use get_images order later
                pass

        # embedded images with placement
        img_infos = page.get_image_info(xrefs=True)
        for idx, info in enumerate(img_infos):
            xref = info.get("xref")
            if not xref:
                continue
            bbox = info.get("bbox")
            y = bbox[1] if bbox else idx * 10
            rel = f"{section_id}/p{pi+1}_img{idx+1}_{xref}.png"
            saved = save_image(doc, xref, rel)
            if saved:
                page_items.append(
                    {
                        "kind": "image",
                        "y": y,
                        "src": saved,
                        "page": pi + 1,
                        "w": info.get("width"),
                        "h": info.get("height"),
                    }
                )

        page_items.sort(key=lambda x: (x["y"], 0 if x["kind"] == "text" else 1))
        blocks.extend(page_items)
    return blocks


def blocks_to_stream(blocks) -> list[dict]:
    """Merge consecutive text; keep images as markers."""
    stream = []
    buf = []
    pages = set()
    for b in blocks:
        if b["kind"] == "text":
            buf.append(b["text"])
            pages.add(b["page"])
        else:
            if buf:
                stream.append({"kind": "text", "text": "\n".join(buf), "pages": sorted(pages)})
                buf, pages = [], set()
            stream.append(b)
    if buf:
        stream.append({"kind": "text", "text": "\n".join(buf), "pages": sorted(pages)})
    return stream


def sanitize_stem(stem: str) -> str:
    """Remove a leading leftover explanation accidentally glued onto the stem."""
    if not stem:
        return stem
    if not EXP_START_HINT_RE.search(stem):
        return stem

    ends = list(EXP_END_RE.finditer(stem))
    ends += list(SOFT_EXP_END_RE.finditer(stem))
    ends.sort(key=lambda m: m.end())
    for m in reversed(ends):
        cut = clean_text(stem[m.end() :])
        if len(cut) >= 25 and not EXP_START_HINT_RE.search(cut):
            return cut

    # Short leading analysis clause: "A 选项在文中有明确提到，" + real stem
    lead = re.match(r"^.{0,100}?[，,。．；;]\s*", stem, re.S)
    if lead and EXP_START_HINT_RE.search(lead.group(0)):
        cut = clean_text(stem[lead.end() :])
        if len(cut) >= 40 and not EXP_START_HINT_RE.search(cut):
            return cut

    # Fallback: drop the leading analysis paragraph before a blank line / book title
    m = re.search(r"(?:\n\s*\n+|。\s*\n+)(?=《|[^\sA-Ea-e项选]{8,})", stem)
    if m:
        cut = clean_text(stem[m.end() :])
        if len(cut) >= 25:
            return cut
    return stem


def sanitize_explanation(exp: str) -> str:
    """Drop a following question that leaked into the explanation."""
    if not exp:
        return exp

    ends = list(EXP_END_RE.finditer(exp))
    if ends:
        pos = ends[-1].end()
        rest = exp[pos:].strip()
        if len(rest) >= 40:
            return clean_text(exp[:pos])

    soft = list(SOFT_EXP_END_RE.finditer(exp))
    if soft:
        pos = soft[-1].end()
        rest = exp[pos:].strip()
        if len(rest) >= 40 and not re.match(
            r"^(?:但|然而|不过|另外|其次|此外|同时|因此|所以|故|其中|综上)",
            rest,
        ):
            return clean_text(exp[:pos])

    matches = list(OPTION_START_RE.finditer(exp))
    # Accept A-B-C or A-B-C-D runs as leaked next-question options
    if matches:
        keys = [m.group(1).upper() for m in matches]
        for i in range(len(keys) - 1, -1, -1):
            if keys[i] != "A":
                continue
            run = keys[i:]
            if run[:3] == ["A", "B", "C"]:
                opt_start = matches[i].start()
                before = exp[:opt_start]
                ends2 = list(EXP_END_RE.finditer(before)) or list(SOFT_EXP_END_RE.finditer(before))
                if ends2:
                    return clean_text(before[: ends2[-1].end()])
                # Whole block is actually the next question (empty real explanation)
                if not re.search(
                    r"(?:本题|正确|选项|[A-Ea-e]\s*项|解析|由题意|根据)",
                    before[:100],
                ):
                    return ""
                if len(before.strip()) <= 40 or re.search(r"[。．]\s*$", before.strip()):
                    return clean_text(before)
                # Cut before a question prompt line if present
                prompts = list(STEM_PROMPT_RE.finditer(before))
                if prompts:
                    region = before[: prompts[-1].start()]
                    soft2 = list(SOFT_EXP_END_RE.finditer(region))
                    if soft2:
                        return clean_text(before[: soft2[-1].end()])
                    if region.strip():
                        return clean_text(region)
                return ""
            break

    # Leaked next passage after a short one-liner explanation
    m = re.match(r"^(.{0,40}?[。．])\s*\n+\S", exp, re.S)
    if m and len(exp) - m.end() > 80:
        return clean_text(m.group(1))

    return exp


def parse_section_from_text(full_text: str, section: dict, image_map: dict[int, list[str]]) -> list[dict]:
    """Parse questions by answer markers with clean stem/explanation boundaries."""
    del image_map  # reserved
    text = clean_text(full_text)
    text = SECTION_TITLE_RE.sub("", text)
    text = re.sub(r"图形题选项从上往下数，分别为A，B，C，D，E\s*\.{0,3}", "", text)

    matches = list(ANSWER_RE.finditer(text))
    questions: list[dict] = []
    cursor = 0

    for i, m in enumerate(matches):
        answer = m.group(1).upper()
        pre = text[cursor : m.start()]
        pre = PARSE_LEAD_RE.sub("", pre)
        stem, options = split_stem_and_options(pre)
        stem = sanitize_stem(stem)

        if i + 1 < len(matches):
            nxt = matches[i + 1]
            between = text[m.end() : nxt.start()]
            between = PARSE_LEAD_RE.sub("", between, count=1)
            stem_off = find_next_stem_offset(between)
            exp_text = clean_text(between[:stem_off])
            raw_between = text[m.end() : nxt.start()]
            lead = PARSE_LEAD_RE.match(raw_between)
            lead_len = lead.end() if lead else 0
            cursor = m.end() + lead_len + stem_off
        else:
            after = PARSE_LEAD_RE.sub("", text[m.end() :], count=1)
            exp_text = clean_text(after)
            cursor = len(text)

        exp_text = sanitize_explanation(exp_text)
        exp_text = re.sub(r"(?m)^\s*\d{1,3}\s*$", "", exp_text).strip()

        q_num = i + 1
        num_at_stem = re.match(r"^(\d{1,3})\s*\n", pre.strip() + "\n")
        if num_at_stem:
            q_num = int(num_at_stem.group(1))

        questions.append(
            {
                "id": f"{section['id']}-{q_num}-{i + 1}",
                "sectionId": section["id"],
                "sectionName": section["name"],
                "number": q_num,
                "stem": stem,
                "options": options,
                "answer": answer,
                "explanation": exp_text,
                "images": [],
            }
        )
    return questions


def attach_images_by_page_order(doc, section, questions):
    """Walk pages, collect images in order, assign to questions as they appear."""
    start, end = section["start"], section["end"]
    q_idx = 0
    pending_images: list[str] = []
    zoom = 3.0 if section["id"] == "data" else 2.8
    for pi in range(start, end):
        page = doc[pi]
        text = page.get_text()
        infos = sorted(page.get_image_info(xrefs=True), key=lambda x: x.get("bbox", [0, 0])[1])
        page_imgs = []
        for idx, info in enumerate(infos):
            bbox = info.get("bbox")
            if not bbox:
                continue
            # Skip tiny decorations
            bw = abs(bbox[2] - bbox[0])
            bh = abs(bbox[3] - bbox[1])
            if bw < 40 or bh < 30:
                continue
            rel = f"{section['id']}/p{pi+1}_{idx+1}_{info.get('xref')}.png"
            saved = render_page_clip(page, bbox, rel, zoom=zoom)
            if not saved:
                xref = info.get("xref")
                if xref:
                    saved = save_image(doc, xref, rel)
            if saved:
                enhance_png(ROOT / "public" / saved, mode="chart")
                page_imgs.append(saved)

        answers_on_page = list(ANSWER_RE.finditer(text))
        if not answers_on_page:
            pending_images.extend(page_imgs)
            continue

        pool = pending_images + page_imgs
        pending_images = []
        n = len(answers_on_page)
        if n == 1 and q_idx < len(questions):
            questions[q_idx]["images"].extend(pool)
            q_idx += 1
        else:
            if not pool:
                q_idx = min(q_idx + n, len(questions))
            else:
                chunk = max(1, len(pool) // n)
                for j in range(n):
                    if q_idx >= len(questions):
                        break
                    part = pool[j * chunk : (j + 1) * chunk] if j < n - 1 else pool[j * chunk :]
                    questions[q_idx]["images"].extend(part)
                    q_idx += 1

    if pending_images and questions:
        questions[-1]["images"].extend(pending_images)

    return questions


def enhance_png(path: Path, mode: str = "chart") -> None:
    """Clean PNGs in place. Avoid sharpening and hard binarize (both create artifacts)."""
    try:
        from PIL import Image, ImageFilter, ImageEnhance, ImageOps
    except ImportError:
        return
    try:
        if not path.exists():
            return
        im = Image.open(path).convert("RGB")

        if mode == "line":
            # Soft cleanup only: kill speckles, whiten paper, keep stroke grays
            g = ImageOps.grayscale(im)
            g = g.filter(ImageFilter.MedianFilter(size=3))

            def fix(p: int) -> int:
                if p >= 238:
                    return 255
                if p <= 100:
                    return max(0, p - 15)
                return p

            g = g.point(fix)
            g = ImageEnhance.Contrast(g).enhance(1.08)
            im = g.convert("RGB")
        else:
            im = im.filter(ImageFilter.MedianFilter(size=3))
            im = ImageEnhance.Contrast(im).enhance(1.04)

        im.save(path, optimize=True)
    except Exception:
        return


def collect_answer_anchors(doc: fitz.Document, start: int, end: int) -> list[dict]:
    title_hits = doc[start].search_for("图形推理题")
    title_y = title_hits[0].y0 if title_hits else None
    anchors = []
    for pi in range(start, end):
        page = doc[pi]
        for block in page.get_text("dict").get("blocks", []):
            if block.get("type") != 0:
                continue
            for line in block.get("lines", []):
                text = "".join(span.get("text", "") for span in line.get("spans", []))
                m = re.search(r"正确答案\s*[:：]\s*([A-Ea-e])", text)
                if not m:
                    m = re.search(r"(?<![正确])答案\s*[:：]\s*([A-Ea-e])", text)
                if not m:
                    continue
                y = line["bbox"][1]
                # Skip leftover data-analysis answer above graph title
                if pi == start and title_y is not None and y < title_y:
                    continue
                anchors.append(
                    {
                        "page": pi,
                        "y": y,
                        "answer": m.group(1).upper(),
                    }
                )
    return anchors


def render_page_clip(
    page: fitz.Page,
    bbox,
    rel_name: str,
    zoom: float = 2.2,
) -> str | None:
    try:
        rect = fitz.Rect(bbox)
        # pad slightly
        rect = fitz.Rect(rect.x0 - 1, rect.y0 - 1, rect.x1 + 1, rect.y1 + 1)
        pix = page.get_pixmap(matrix=fitz.Matrix(zoom, zoom), clip=rect, alpha=False)
        if pix.width < 12 or pix.height < 12:
            return None
        out_path = IMG_DIR / rel_name
        out_path.parent.mkdir(parents=True, exist_ok=True)
        pix.save(str(out_path))
        return f"images/{rel_name.replace(chr(92), '/')}"
    except Exception:
        return None


def _ink_profile(im, axis: str) -> list[int]:
    """Count near-black pixels along rows (axis=y) or columns (axis=x)."""
    gray = im.convert("L")
    w, h = gray.size
    thr = 235
    if axis == "y":
        profile = []
        for y in range(h):
            ink = 0
            for x in range(w):
                if gray.getpixel((x, y)) < thr:
                    ink += 1
            profile.append(ink)
        return profile
    profile = []
    for x in range(w):
        ink = 0
        for y in range(h):
            if gray.getpixel((x, y)) < thr:
                ink += 1
        profile.append(ink)
    return profile


def _content_bands(profile: list[int], n: int, min_ink: int) -> list[tuple[int, int]] | None:
    """Find up to n content bands from an ink profile; merge/split to exactly n."""
    length = len(profile)
    if length == 0:
        return None

    # mark content rows
    is_content = [v >= min_ink for v in profile]
    # close small gaps (<=2px) inside figures
    for i in range(1, length - 1):
        if not is_content[i] and is_content[i - 1] and is_content[i + 1]:
            is_content[i] = True

    bands: list[tuple[int, int]] = []
    i = 0
    while i < length:
        if not is_content[i]:
            i += 1
            continue
        j = i
        while j < length and is_content[j]:
            j += 1
        if j - i >= 4:  # ignore tiny noise
            bands.append((i, j))
        i = j

    if not bands:
        return None

    # Merge nearest bands until == n
    while len(bands) > n:
        # merge the pair with smallest gap
        best = 0
        best_gap = 10**9
        for k in range(len(bands) - 1):
            gap = bands[k + 1][0] - bands[k][1]
            if gap < best_gap:
                best_gap = gap
                best = k
        a0, _ = bands[best]
        _, b1 = bands[best + 1]
        bands = bands[:best] + [(a0, b1)] + bands[best + 2 :]

    # Split largest bands until == n
    while len(bands) < n:
        sizes = [(b[1] - b[0], idx) for idx, b in enumerate(bands)]
        sizes.sort(reverse=True)
        _, idx = sizes[0]
        a0, a1 = bands[idx]
        mid = (a0 + a1) // 2
        if mid <= a0 + 2 or mid >= a1 - 2:
            break
        bands = bands[:idx] + [(a0, mid), (mid, a1)] + bands[idx + 1 :]

    if len(bands) != n:
        # equal fallback bounds
        step = length / n
        return [(int(i * step), int((i + 1) * step)) for i in range(n)]
    return bands


def slice_option_strip(src_rel: str, n: int, qid: str, orientation: str) -> list[str]:
    """Slice a vertical/horizontal option strip into N option images using ink gaps."""
    try:
        from PIL import Image, ImageFilter, ImageEnhance, ImageOps
    except ImportError:
        return []

    src_path = ROOT / "public" / src_rel
    if not src_path.exists():
        return []

    im = Image.open(src_path).convert("RGB")
    # Despeckle first — do NOT sharpen (creates black dots)
    im = im.filter(ImageFilter.MedianFilter(size=3))
    w, h = im.size
    out_dir = IMG_DIR / "graph" / "options"
    out_dir.mkdir(parents=True, exist_ok=True)

    if orientation == "vertical":
        profile = _ink_profile(im, "y")
        min_ink = max(2, int(w * 0.015))
        bands = _content_bands(profile, n, min_ink) or [
            (int(i * h / n), int((i + 1) * h / n)) for i in range(n)
        ]
    else:
        profile = _ink_profile(im, "x")
        min_ink = max(2, int(h * 0.015))
        bands = _content_bands(profile, n, min_ink) or [
            (int(i * w / n), int((i + 1) * w / n)) for i in range(n)
        ]

    paths: list[str] = []
    pad = 3
    for i, (a, b) in enumerate(bands[:n]):
        key = chr(ord("A") + i)
        if orientation == "vertical":
            y0 = max(0, a - pad)
            y1 = min(h, b + pad)
            crop = im.crop((0, y0, w, y1))
        else:
            x0 = max(0, a - pad)
            x1 = min(w, b + pad)
            crop = im.crop((x0, 0, x1, h))

        # Trim outer whitespace
        try:
            gray = crop.convert("L")
            inv = gray.point(lambda p: 255 if p < 245 else 0)
            bbox = inv.getbbox()
            if bbox:
                l, t, r, b2 = bbox
                l = max(0, l - 8)
                t = max(0, t - 8)
                r = min(crop.width, r + 8)
                b2 = min(crop.height, b2 + 8)
                crop = crop.crop((l, t, r, b2))
        except Exception:
            pass

        # Soft cleanup — no hard threshold (destroys thin gray strokes)
        crop = crop.filter(ImageFilter.MedianFilter(size=3))
        g = ImageOps.grayscale(crop)

        def fix(p: int) -> int:
            if p >= 238:
                return 255
            if p <= 100:
                return max(0, p - 15)
            return p

        g = g.point(fix)
        g = ImageEnhance.Contrast(g).enhance(1.08)
        crop = g.convert("RGB")

        rel = f"graph/options/{qid}_{key}.png"
        out_file = IMG_DIR / rel
        crop.save(out_file, optimize=True)
        paths.append(f"images/{rel}")
    return paths


def classify_graph_images(img_metas: list[dict], n_options: int, qid: str) -> tuple[list[str], list[str]]:
    """
    Split question images into stem images and per-option images.
    Returns (stem_images, option_images_in_order).
    """
    if not img_metas:
        return [], []

    def ratio(m):
        w, h = max(m["w"], 1), max(m["h"], 1)
        return w / h

    stems: list[str] = []
    option_imgs: list[str] = []

    # Only vertical strips are treated as option stacks (PDF: top→bottom = A,B,C…)
    # Wide images are usually stem sequences, not options.
    vertical_strips = []
    others = []
    for m in img_metas:
        r = ratio(m)
        if r <= 0.72 and m["h"] >= 90:
            vertical_strips.append(m)
        else:
            others.append(m)

    if vertical_strips:
        vertical_strips.sort(key=lambda m: m["h"], reverse=True)
        strip = vertical_strips[0]
        sliced = slice_option_strip(strip["src"], n_options, qid, "vertical")
        if sliced:
            option_imgs = sliced
            others.extend(vertical_strips[1:])
        else:
            others.extend(vertical_strips)
    elif len(others) >= n_options:
        if len(others) == n_options:
            option_imgs = [m["src"] for m in others]
            others = []
        elif len(others) == n_options + 1:
            by_area = sorted(others, key=lambda m: m["w"] * m["h"], reverse=True)
            stem = by_area[0]
            stems.append(stem["src"])
            option_imgs = [m["src"] for m in others if m is not stem]
            others = []

    for m in others:
        stems.append(m["src"])
    # de-dupe preserve order
    def uniq(xs):
        seen = set()
        out = []
        for x in xs:
            if x not in seen:
                seen.add(x)
                out.append(x)
        return out

    return uniq(stems), uniq(option_imgs)


def attach_graph_images(doc: fitz.Document, section: dict, questions: list[dict]) -> list[dict]:
    """Attach graph images by answer-anchor Y ranges, then split stem/options."""
    start, end = section["start"], section["end"]
    anchors = collect_answer_anchors(doc, start, end)
    print(f"  graph anchors={len(anchors)} questions={len(questions)}")

    title_hits = doc[start].search_for("图形推理题")
    title_y = title_hits[0].y0 if title_hits else None

    page_imgs: dict[int, list[dict]] = {}
    for pi in range(start, end):
        page = doc[pi]
        items = []
        infos = sorted(page.get_image_info(xrefs=True), key=lambda x: x.get("bbox", [0, 0])[1])
        for idx, info in enumerate(infos):
            bbox = info.get("bbox")
            if not bbox:
                continue
            # Skip leftover data-analysis chart above the graph section title
            if pi == start and title_y is not None and bbox[1] < title_y - 5:
                continue
            rel = f"graph/p{pi+1}_{idx+1}_{info.get('xref')}.png"
            saved = render_page_clip(page, bbox, rel, zoom=2.8)
            if not saved:
                xref = info.get("xref")
                if xref:
                    saved = save_image(doc, xref, rel)
            if not saved:
                continue
            enhance_png(IMG_DIR / rel, mode="line")
            items.append(
                {
                    "page": pi,
                    "y": bbox[1],
                    "w": info.get("width") or 1,
                    "h": info.get("height") or 1,
                    "src": saved,
                    "bbox": bbox,
                }
            )
        page_imgs[pi] = items

    def in_range(img: dict, prev: dict | None, curr: dict) -> bool:
        if prev is None:
            if img["page"] < curr["page"]:
                return True
            if img["page"] == curr["page"]:
                return img["y"] <= curr["y"] + 8
            return False
        if img["page"] < prev["page"] or img["page"] > curr["page"]:
            return False
        if img["page"] == prev["page"] and img["page"] == curr["page"]:
            return prev["y"] < img["y"] <= curr["y"] + 8
        if img["page"] == prev["page"]:
            return img["y"] > prev["y"]
        if img["page"] == curr["page"]:
            return img["y"] <= curr["y"] + 8
        return True

    n = min(len(questions), len(anchors))
    for i in range(n):
        q = questions[i]
        curr = anchors[i]
        prev = anchors[i - 1] if i > 0 else None
        metas = []
        for pi in range(start, end):
            for img in page_imgs.get(pi, []):
                if in_range(img, prev, curr):
                    metas.append(img)
        metas.sort(key=lambda m: (m["page"], m["y"]))

        n_opts = max(len(q.get("options") or []), 4)
        if q.get("answer") == "E":
            n_opts = max(n_opts, 5)
        stems, opt_imgs = classify_graph_images(metas, n_opts, q["id"])

        q["images"] = stems
        # Ensure options exist
        if not q.get("options"):
            letters = [chr(ord("A") + k) for k in range(n_opts)]
            q["options"] = [{"key": k, "text": f"选项 {k}"} for k in letters]
        q["optionsAreImages"] = True
        # Attach images onto options
        for j, opt in enumerate(q["options"]):
            if j < len(opt_imgs):
                opt["image"] = opt_imgs[j]
            else:
                opt.pop("image", None)

        # If we only got option images and no stem, keep a note
        if not stems and not opt_imgs and metas:
            q["images"] = [m["src"] for m in metas]

    return questions


def postprocess_graph_options(questions: list[dict]) -> None:
    """Graph questions often have image options; ensure A-E choices exist."""
    for q in questions:
        if q["sectionId"] != "graph":
            continue
        if not q["options"]:
            max_letter = q["answer"]
            if q["answer"] == "E":
                letters = ["A", "B", "C", "D", "E"]
            else:
                letters = ["A", "B", "C", "D"]
                if max_letter not in letters:
                    letters = [chr(c) for c in range(ord("A"), ord(max_letter) + 1)]
            q["options"] = [{"key": k, "text": f"选项 {k}"} for k in letters]
        q["optionsAreImages"] = True
        # Ensure option text stays compact when image exists
        for opt in q["options"]:
            if opt.get("image"):
                opt["text"] = opt.get("text") or f"选项 {opt['key']}"


def extract_section(doc: fitz.Document, section: dict) -> list[dict]:
    print(f"Extracting {section['name']} pages {section['start']+1}-{section['end']}...")
    texts = []
    for pi in range(section["start"], section["end"]):
        texts.append(doc[pi].get_text())
    full = "\n".join(texts)

    # Trim leading content before section title for data/graph
    title = section["name"]
    idx = full.find(title)
    if idx >= 0:
        full = full[idx + len(title) :]

    questions = parse_section_from_text(full, section, {})
    print(f"  parsed {len(questions)} questions, extracting images...")
    if section["id"] == "data":
        attach_images_by_page_order(doc, section, questions)
    elif section["id"] == "graph":
        # Temporary stable ids for option slice filenames
        for i, q in enumerate(questions, 1):
            q["id"] = f"graph-{i}"
        attach_graph_images(doc, section, questions)
    postprocess_graph_options(questions)

    # Clean empty stems
    cleaned = []
    for q in questions:
        has_opt_img = any(o.get("image") for o in q.get("options") or [])
        if not q["stem"] and not q["images"] and not has_opt_img:
            continue
        if not q["stem"]:
            q["stem"] = "请根据图片选择正确答案"
        # dedupe images
        seen = set()
        imgs = []
        for src in q["images"]:
            if src not in seen:
                seen.add(src)
                imgs.append(src)
        q["images"] = imgs
        cleaned.append(q)
    print(f"  kept {len(cleaned)} questions")
    return cleaned


def main():
    IMG_DIR.mkdir(parents=True, exist_ok=True)
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    doc = fitz.open(PDF_PATH)
    all_questions = []
    meta = {"sections": [], "total": 0}

    for section in SECTIONS:
        qs = extract_section(doc, section)
        # re-id sequentially per section
        for i, q in enumerate(qs, 1):
            q["id"] = f"{section['id']}-{i}"
            q["number"] = i
        all_questions.extend(qs)
        meta["sections"].append(
            {"id": section["id"], "name": section["name"], "count": len(qs)}
        )

    meta["total"] = len(all_questions)
    payload = {"meta": meta, "questions": all_questions}

    out_file = OUT_DIR / "questions.json"
    with open(out_file, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)

    print(f"Wrote {out_file} with {meta['total']} questions")
    for s in meta["sections"]:
        print(f"  - {s['name']}: {s['count']}")


if __name__ == "__main__":
    main()
