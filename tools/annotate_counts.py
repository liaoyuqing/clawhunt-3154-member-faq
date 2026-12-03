"""为 docs/faq.md 的每条标准答复补写「字数」标注行（幂等，可重复运行）。

标注行缩进两格、不带列表符号，因而不会被计为第五个字段：
    - **标准答复**：……
      字数：96 字（上限 150）

用法：python tools/annotate_counts.py [--file docs/faq.md]
"""
from __future__ import annotations

import argparse
import re
from pathlib import Path

MAX = 150
QUESTION_RE = re.compile(r"^###\s*Q(\d+)\s+")
ANSWER_RE = re.compile(r"^(\s*[-*]\s*\*\*标准答复\*\*[：:]\s*)(.+?)\s*$")
NOTE_RE = re.compile(r"^\s{2,}字数：\d+ 字（上限 \d+）\s*$")


def count(text: str) -> int:
    return len(re.sub(r"\s+", "", text))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--file", default="docs/faq.md")
    args = ap.parse_args()
    path = Path(args.file)
    lines = path.read_text(encoding="utf-8").splitlines()

    out: list[str] = []
    current_answer = None
    inserted = 0
    for line in lines:
        m = ANSWER_RE.match(line)
        if m:
            current_answer = m.group(2)
            out.append(line)
            continue
        if NOTE_RE.match(line) and current_answer is not None:
            # 已有的标注行：按当前字数重写，保证幂等
            n = count(current_answer)
            out.append(f"  字数：{n} 字（上限 {MAX}）")
            inserted += 1
            current_answer = None
            continue
        if current_answer is not None and line.strip() and not line.startswith("  "):
            # 标准答复后紧跟其它字段：先补标注再输出
            n = count(current_answer)
            out.append(f"  字数：{n} 字（上限 {MAX}）")
            inserted += 1
            current_answer = None
        out.append(line)
    if current_answer is not None:
        n = count(current_answer)
        out.append(f"  字数：{n} 字（上限 {MAX}）")
        inserted += 1

    path.write_text("\n".join(out) + "\n", encoding="utf-8")
    print(f"ANNOTATED: {inserted} 条标准答复已写入字数标注 -> {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
