#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把架構卡編成目錄、網頁資料，以及給 AI 的入口檔。

在倉庫根目錄執行：

    python3 tools/build_index.py

會更新：
  - INDEX.md
  - docs/cards.json      （正式卡完整內容）
  - docs/llms.txt        （給 AI 的入口索引）
  - docs/AGENT.md        （給 AI 的工作流程）

加新卡：把 Markdown 放到 hooks/、structures/、endings/、styles/ 後重跑這支腳本。
不要手改上面這些自動產生的檔。

sample/ 裡的範例卡不會進入正式 cards.json，也不會寫進網站要發布的檔案。
本機若要預覽範例，可另加 --sample-json，只會在本機寫出 docs/sample-cards.json（此檔不進網站正式內容，也不應提交）。
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
SITE_BASE = "https://neilskilltree.github.io/video-structure-library"

FOLDER_POS = {
    "hooks": "開頭",
    "structures": "中段",
    "endings": "結尾",
    "styles": "風格",
}
POS_LABEL = {
    "開頭": "開頭",
    "中段": "中段骨架",
    "結尾": "結尾",
    "風格": "風格",
}
POS_ORDER = ["開頭", "中段", "結尾", "風格"]
FOLDER_ORDER = ["hooks", "structures", "endings", "styles"]

VALID_TYPES = {"教人做", "解釋為什麼", "說故事", "分享想法", "整理別人的內容", "通用"}
VALID_LENGTHS = {"短", "中", "長"}

SECTION_ALIASES = {
    "一句可貼給 AI 的指令": "instruction",
    "一句指令": "instruction",
    "一條系統規則": "rule",
    "系統規則": "rule",
    "骨架（順序）": "steps",
    "骨架": "steps",
    "感覺標籤": "feeling_body",
}


def fail(msg: str) -> None:
    print(f"錯誤：{msg}", file=sys.stderr)


def parse_scalar_list(raw: str):
    raw = raw.strip()
    if not raw:
        return []
    if raw.startswith("[") and raw.endswith("]"):
        inner = raw[1:-1].strip()
        if not inner:
            return []
        return [item.strip().strip("'\"") for item in inner.split(",") if item.strip()]
    if raw == "通用":
        return ["通用"]
    return [raw.strip().strip("'\"")]


def parse_front_matter(text: str):
    if not text.startswith("---"):
        return {}, text
    end = text.find("\n---", 3)
    if end == -1:
        return {}, text
    fm_text = text[3:end].strip("\n")
    body = text[end + 4 :]
    if body.startswith("\n"):
        body = body[1:]

    data = {}
    current_key = None
    for line in fm_text.splitlines():
        if re.match(r"^-\s+", line) and current_key:
            item = re.sub(r"^-\s+", "", line).strip().strip("'\"")
            if not isinstance(data[current_key], list):
                data[current_key] = [data[current_key]] if data[current_key] else []
            data[current_key].append(item)
            continue
        m = re.match(r"^([A-Za-z0-9_]+)\s*:\s*(.*)$", line)
        if not m:
            continue
        key, val = m.group(1), m.group(2).strip()
        current_key = key
        if val == "" or val == "|" or val == ">":
            data[key] = []
        elif key in ("types", "length", "feeling") or (val.startswith("[") and val.endswith("]")):
            data[key] = parse_scalar_list(val)
        else:
            data[key] = val.strip("'\"")
    return data, body


def split_sections(body: str):
    sections = {}
    current = "_preamble"
    chunks = {current: []}
    for line in body.splitlines():
        if line.startswith("## "):
            current = line[3:].strip()
            chunks[current] = []
        else:
            chunks.setdefault(current, []).append(line)
    for title, lines in chunks.items():
        sections[title] = "\n".join(lines).strip()
    return sections


def first_paragraph(text: str) -> str:
    parts = re.split(r"\n\s*\n", text.strip())
    if not parts:
        return ""
    return re.sub(r"\s+", " ", parts[0]).strip()


def parse_steps(text: str):
    steps = []
    for line in text.splitlines():
        m = re.match(r"^\s*(?:\d+[\.、\)]\s+|[-*]\s+)(.+)$", line)
        if m:
            steps.append(m.group(1).strip())
    if not steps and text.strip():
        steps = [re.sub(r"\s+", " ", text.strip())]
    return steps


def parse_feeling(value, body_section: str):
    items = []
    if isinstance(value, list):
        items.extend(value)
    elif isinstance(value, str) and value:
        items.extend(parse_scalar_list(value) if value.startswith("[") else [value])
    if not items and body_section:
        items = [p.strip() for p in re.split(r"[、,，]", body_section) if p.strip()]
    seen = set()
    out = []
    for item in items:
        if item not in seen:
            seen.add(item)
            out.append(item)
    return out


def card_from_file(path: Path, folder: str | None, is_sample: bool):
    text = path.read_text(encoding="utf-8")
    fm, body = parse_front_matter(text)
    sections = split_sections(body)

    mapped = {}
    for title, content in sections.items():
        key = SECTION_ALIASES.get(title)
        if key:
            mapped[key] = content

    if folder in FOLDER_POS:
        position = FOLDER_POS[folder]
        rel = f"{folder}/{path.name}"
    else:
        raw_pos = str(fm.get("position") or "").strip()
        position = "中段"
        for label in POS_ORDER:
            if raw_pos.startswith(label) or label in raw_pos:
                position = label
                break
        rel = str(path.relative_to(REPO)).replace("\\", "/")

    types = fm.get("types") if isinstance(fm.get("types"), list) else parse_scalar_list(str(fm.get("types") or ""))
    length = fm.get("length") if isinstance(fm.get("length"), list) else parse_scalar_list(str(fm.get("length") or ""))
    types = [t for t in types if t]
    length = [x for x in length if x]

    unknown_t = [t for t in types if t not in VALID_TYPES]
    unknown_l = [x for x in length if x not in VALID_LENGTHS]

    instruction = first_paragraph(mapped.get("instruction") or "")
    rule = first_paragraph(mapped.get("rule") or "")
    steps = parse_steps(mapped.get("steps") or "")
    feeling = parse_feeling(fm.get("feeling"), mapped.get("feeling_body") or "")

    card = {
        "id": str(fm.get("id") or path.stem),
        "name": str(fm.get("name") or path.stem),
        "position": position,
        "position_label": POS_LABEL.get(position, position),
        "position_raw": str(fm.get("position") or position),
        "types": types,
        "length": length,
        "feeling": feeling,
        "instruction": instruction,
        "rule": rule,
        "steps": steps,
        "file": rel,
        "sample": bool(is_sample),
    }
    warnings = []
    if unknown_t:
        warnings.append(f"{rel} 有未登記的類型標籤：{unknown_t}")
    if unknown_l:
        warnings.append(f"{rel} 有未登記的長短標籤：{unknown_l}")
    if not instruction:
        warnings.append(f"{rel} 缺少「一句指令」")
    if not rule:
        warnings.append(f"{rel} 缺少「系統規則」")
    if not steps:
        warnings.append(f"{rel} 缺少「骨架」步驟")
    return card, warnings


def collect_official():
    cards = []
    warnings = []
    for folder in FOLDER_ORDER:
        d = REPO / folder
        if not d.is_dir():
            continue
        for path in sorted(d.glob("*.md")):
            card, warns = card_from_file(path, folder, is_sample=False)
            cards.append(card)
            warnings.extend(warns)
    return cards, warnings


def collect_samples():
    cards = []
    warnings = []
    d = REPO / "sample"
    if not d.is_dir():
        return cards, warnings
    pos_order = {name: i for i, name in enumerate(FOLDER_POS.values())}
    for path in sorted(d.glob("*.md")):
        if path.name.lower() == "readme.md":
            continue
        card, warns = card_from_file(path, None, is_sample=True)
        card["file"] = f"sample/{path.name}"
        cards.append(card)
        warnings.extend(warns)
    cards.sort(key=lambda c: (pos_order.get(c["position"], 9), c["id"]))
    return cards, warnings


def inventory(cards):
    groups = {pos: [] for pos in POS_ORDER}
    for card in cards:
        groups.setdefault(card["position"], []).append(card)
    return groups


def render_index(cards):
    lines = ["# INDEX（自動產生）"]
    for card in cards:
        types = ", ".join(card["types"])
        length = ", ".join(card["length"])
        feeling = ", ".join(card["feeling"])
        lines.append(
            f"- {card['file']} | {card['name']} | 類型 [{types}] | 長短 [{length}] | [{feeling}]"
        )
    if len(cards) == 0:
        lines.append("- （還沒有卡）")
    lines.append("")
    return "\n".join(lines)


def inventory_lines(cards, heading_level=2):
    groups = inventory(cards)
    mark = "#" * heading_level
    lines = [f"{mark} 目前庫存", "", f"目前共 {len(cards)} 張卡。", ""]
    for pos in POS_ORDER:
        label = POS_LABEL[pos]
        items = groups.get(pos) or []
        if not items:
            lines.append(f"- {label}：還沒有卡")
        else:
            names = "、".join(c["name"] for c in items)
            lines.append(f"- {label}：{len(items)} 張（{names}）")
    lines.append("")
    return lines


def render_llms_txt(cards):
    lines = [
        "# Video Library 影片架構庫",
        "",
        "> 這是一個公開的影片骨架圖書館。只收「怎麼講」，不收題材點子，也不決定最後要輸出成什麼格式。",
        "",
        f"本站：{SITE_BASE}/",
        "",
        "## 給 AI 讀的檔案",
        "",
        f"- [AGENT.md]({SITE_BASE}/AGENT.md)：工作流程",
        f"- [cards.json]({SITE_BASE}/cards.json)：全部正式卡片的完整內容（一句指令、系統規則、骨架步驟）",
        "",
        *inventory_lines(cards, heading_level=2),
        "## 工作流程（摘要）",
        "",
        f"1. 先讀 {SITE_BASE}/cards.json",
        "2. 分析使用者貼的想法、文案或腳本（可能是口述轉文字，可能很雜），判斷它是什麼類型、大概多長",
        "3. 依類型和長短標籤篩選，組出三組「開頭＋中段＋結尾」搭配，每組說明為什麼適合；若某類還沒有卡，要誠實說明，不要編造",
        "4. 讓使用者選一組",
        "5. 把選定的卡片內容和使用者的想法交給下一步。輸出格式由使用者決定，不要預設",
        "",
        "只能判斷骨架適不適合，不得保證流量或成效。",
        "",
    ]
    return "\n".join(lines)


def render_agent_md(cards):
    lines = [
        "# 影片架構庫：給 AI 的工作流程",
        "",
        "你正在使用一個公開的影片骨架圖書館。這裡只收「怎麼講」的骨架，不收題材點子，也不幫使用者決定最後要輸出成什麼格式。",
        "",
        f"本站：{SITE_BASE}/",
        "",
        "## 你要讀的資料",
        "",
        f"先讀這一份完整卡片資料，一次讀完，不要只看書名：",
        "",
        f"{SITE_BASE}/cards.json",
        "",
        "每張卡都包含：名稱、位置（開頭／中段骨架／結尾／風格）、類型、長短、感覺標籤、一句指令、系統規則、骨架步驟。",
        "",
        *inventory_lines(cards, heading_level=2),
        "## 工作流程",
        "",
        "請按下面五步做，不要跳過，也不要自行增加輸出格式的預設。",
        "",
        f"① 先讀 {SITE_BASE}/cards.json。",
        "",
        "② 分析使用者貼上來的想法、文案或腳本。這份文字可能是口述轉成的，可能很雜、沒有整理。先判斷它大概是什麼類型（教人做、解釋為什麼、說故事、分享想法、整理別人的內容），以及大概有多長（短：90 秒內；中：1–5 分鐘；長：5 分鐘以上）。不確定時，把你的判斷講明白，讓使用者改正。",
        "",
        "③ 依類型和長短標籤，從庫裡篩出適合的卡。組出三組「開頭＋中段＋結尾」的搭配，每組用白話說明為什麼適合這次的想法。",
        "",
        "若某一類（例如開頭或結尾）還沒有卡，要直接說「這個庫目前還沒有這類卡」，不要編造庫裡不存在的骨架，也不要假裝已經搭配完整。可以就現有的卡給出不完整的組合，並標出缺的是哪一部分。風格卡是選用的，不是三組搭配的必要條件。",
        "",
        "④ 讓使用者選一組。等他選定後再往下做。",
        "",
        "⑤ 把選定的卡片完整內容（一句指令、系統規則、骨架步驟）和使用者原本的想法，一起交給下一步。輸出格式由使用者自己決定，不要在這裡預設。",
        "",
        "## 請遵守",
        "",
        "- 只能判斷這副骨架適不適合這次的想法，不得保證流量、觀看數或成效。",
        "- 不要編造本庫沒有的卡片。",
        "- 不要把題材點子寫進這個庫。",
        "- 不要替使用者決定輸出格式。",
        "",
    ]
    return "\n".join(lines)


def write_json(path: Path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(data, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


def official_payload(cards):
    # 給網站和 AI 用的正式內容，不含 sample 標記噪音，但保留完整欄位
    out = []
    for card in cards:
        item = dict(card)
        item.pop("sample", None)
        out.append(item)
    return out


def main():
    parser = argparse.ArgumentParser(description="產生影片架構庫目錄與 AI 入口檔")
    parser.add_argument(
        "--sample-json",
        action="store_true",
        help="本機預覽用：另寫 docs/sample-cards.json（不要提交，也不會當作網站正式內容）",
    )
    args = parser.parse_args()

    official, warns1 = collect_official()
    samples, warns2 = collect_samples()
    for w in warns1 + warns2:
        fail(w)

    if any(c.get("sample") or str(c.get("file", "")).startswith("sample/") for c in official):
        fail("正式卡混入了範例卡，已中止寫入。")
        return 1

    payload = official_payload(official)
    (REPO / "INDEX.md").write_text(render_index(official), encoding="utf-8")
    write_json(REPO / "docs" / "cards.json", payload)
    (REPO / "docs" / "llms.txt").write_text(render_llms_txt(official), encoding="utf-8")
    (REPO / "docs" / "AGENT.md").write_text(render_agent_md(official), encoding="utf-8")

    sample_path = REPO / "docs" / "sample-cards.json"
    if args.sample_json:
        write_json(sample_path, samples)
        print(f"本機預覽用範例卡 {len(samples)} 張 → docs/sample-cards.json（不要提交）")
    elif sample_path.exists():
        sample_path.unlink()
        print("已移除 docs/sample-cards.json，避免進入網站正式內容")

    print(f"正式卡 {len(official)} 張 → INDEX.md、docs/cards.json、docs/llms.txt、docs/AGENT.md")
    return 0


if __name__ == "__main__":
    sys.exit(main())
