#!/usr/bin/env python3
"""FAQ 自检脚本：校验 docs/faq.md 的结构、字数与必答覆盖。

用法：
    python tools/check_faq.py
    python tools/check_faq.py --file docs/faq.md --log docs/checks/check-faq.log

退出码：0 = 全部通过（RESULT: PASS），1 = 存在不通过项（RESULT: FAIL）。
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

# 五类名称 -> 期望题数（顺序即文档中的展现顺序）
CATEGORIES = {
    "会籍与权益": 10,
    "会员档案与数据": 8,
    "匹配与对接": 8,
    "背书与承诺边界": 6,
    "企业微信与员工 AI 助手": 8,
}

TOTAL_QUESTIONS = sum(CATEGORIES.values())

# 5 个必答问题：标签 -> 关键词组（同组关键词须全部命中同一问的标题或字段）
REQUIRED_QUESTIONS = [
    ("其他会员的联系方式", ["其他会员的联系方式"]),
    ("担保合作方履约", ["担保合作方履约"]),
    ("企业微信离职继承", ["离职继承"]),
    ("会话存档须双方同意", ["会话存档", "双方同意"]),
    ("副驾话术复核", ["副驾", "复核队列", "不得直接发送"]),
]

FIELDS = [
    ("标准答复", re.compile(r"^\s*[-*]\s*\*\*标准答复\*\*[：:]\s*(.+?)\s*$")),
    ("依据", re.compile(r"^\s*[-*]\s*\*\*依据\*\*[：:]\s*(.+?)\s*$")),
    ("升级条件", re.compile(r"^\s*[-*]\s*\*\*升级条件\*\*[：:]\s*(.+?)\s*$")),
    ("升级岗位", re.compile(r"^\s*[-*]\s*\*\*升级岗位\*\*[：:]\s*(.+?)\s*$")),
]
FIELD_NAMES = [name for name, _ in FIELDS]

MAX_ANSWER_CHARS = 150
QUESTION_RE = re.compile(r"^###\s*Q(\d+)\s+(.+?)\s*$")
CATEGORY_RE = re.compile(r"^##\s*[一二三四五六七八九十]+、\s*(.+?)\s*[（(](\d+)\s*问[）)]\s*$")


class Report:
    def __init__(self) -> None:
        self.lines: list[str] = []
        self.failures: list[str] = []

    def info(self, text: str) -> None:
        self.lines.append(text)

    def fail(self, text: str) -> None:
        self.failures.append(text)
        self.lines.append(text)

    def check(self, ok: bool, ok_text: str, bad_text: str) -> bool:
        if ok:
            self.info(ok_text)
        else:
            self.fail(bad_text)
        return ok


def parse(markdown: str) -> list[dict]:
    """把 Markdown 解析成 [{no, title, category, fields}] 的条目列表。"""
    entries: list[dict] = []
    category = None
    current = None
    for raw in markdown.splitlines():
        line = raw.rstrip()
        cat = CATEGORY_RE.match(line)
        if cat:
            category = cat.group(1).strip()
            current = None
            continue
        q = QUESTION_RE.match(line)
        if q:
            current = {
                "no": int(q.group(1)),
                "title": q.group(2).strip(),
                "category": category,
                "fields": {},
            }
            entries.append(current)
            continue
        if current is None:
            continue
        for name, pattern in FIELDS:
            m = pattern.match(line)
            if m:
                current["fields"][name] = m.group(1).strip()
                break
    return entries


def char_count(text: str) -> int:
    """字数：去掉空白字符后按字符计（中文按字、英文与数字按字符）。"""
    return len(re.sub(r"\s+", "", text))


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description="FAQ 结构、字数与必答覆盖自检")
    ap.add_argument("--file", default="docs/faq.md")
    ap.add_argument("--log", default="docs/checks/check-faq.log")
    ap.add_argument("--stats", default="docs/answer-stats.md")
    args = ap.parse_args(argv)

    path = Path(args.file)
    rep = Report()
    rep.info(f"FILE: {path}")
    if not path.exists():
        rep.fail(f"FILE MISSING: {path}")
        return finish(rep, args.log)

    markdown = path.read_text(encoding="utf-8")
    entries = parse(markdown)
    rep.info(f"TOTAL QUESTIONS: {len(entries)} LIMIT={TOTAL_QUESTIONS}")

    # AC1：总数与五类数量精确匹配
    rep.check(
        len(entries) == TOTAL_QUESTIONS,
        f"AC1 TOTAL {len(entries)}/{TOTAL_QUESTIONS} OK",
        f"AC1 TOTAL {len(entries)}/{TOTAL_QUESTIONS} (数量不符)",
    )
    for name, expected in CATEGORIES.items():
        actual = sum(1 for e in entries if e["category"] == name)
        rep.check(
            actual == expected,
            f"AC1 CATEGORY {name} {actual}/{expected} OK",
            f"AC1 CATEGORY {name} {actual}/{expected} (数量不符)",
        )
    unknown = sorted({str(e["category"]) for e in entries if e["category"] not in CATEGORIES})
    rep.check(
        not unknown,
        "AC1 CATEGORY 名称均落在预期五类内",
        f"AC1 CATEGORY 出现未知分类: {unknown}",
    )

    # AC2：每问 4 项齐全
    missing = []
    for e in entries:
        lack = [k for k in FIELD_NAMES if not e["fields"].get(k)]
        if lack:
            missing.append((e["no"], lack))
    rep.check(
        not missing,
        f"AC2 FIELDS {len(entries)} 问全部 4 项齐全",
        "AC2 FIELDS 缺项: " + "; ".join(f"Q{n} 缺 {','.join(l)}" for n, l in missing),
    )

    # AC3：标准答复字数 <= 150
    lengths: list[int] = []
    over: list[tuple[int, int]] = []
    for e in entries:
        answer = e["fields"].get("标准答复", "")
        if not answer:
            continue
        n = char_count(answer)
        lengths.append(n)
        if n > MAX_ANSWER_CHARS:
            over.append((e["no"], n))
    lo = min(lengths) if lengths else 0
    hi = max(lengths) if lengths else 0
    rep.info(f"AC3 ANSWER CHARS min={lo} max={hi} limit={MAX_ANSWER_CHARS}")
    rep.check(
        not over,
        f"AC3 OVER LIMIT COUNT=0 (limit={MAX_ANSWER_CHARS})",
        f"AC3 OVER LIMIT COUNT={len(over)} " + "; ".join(f"Q{n}={c}" for n, c in over),
    )

    # AC4：5 个必答问题可按关键词检索到
    for label, keywords in REQUIRED_QUESTIONS:
        hits = []
        for e in entries:
            blob = e["title"] + " " + " ".join(e["fields"].values())
            if all(k in blob for k in keywords):
                hits.append((e["no"], e["title"]))
        if hits:
            rep.info(f"AC4 REQUIRED {label}: HIT Q{hits[0][0]} {hits[0][1]} (共 {len(hits)} 问)")
        else:
            rep.fail(f"AC4 REQUIRED {label}: MISS (关键词 {keywords})")

    # 附：逐条字数统计（供验收留档，脚本生成，避免与正文脱节）
    stats_path = write_stats(entries, args.stats, lengths)
    rep.info(f"STATS WRITTEN: {stats_path}")

    return finish(rep, args.log)


def write_stats(entries: list[dict], stats_path: str, lengths: list[int]) -> str:
    rows = ["| 题号 | 分类 | 答复字数 | 上限 | 结论 |", "| --- | --- | --- | --- | --- |"]
    for e in entries:
        answer = e["fields"].get("标准答复", "")
        n = char_count(answer) if answer else 0
        verdict = "OK" if n <= MAX_ANSWER_CHARS else "OVER"
        rows.append(f"| Q{e['no']} | {e['category']} | {n} | {MAX_ANSWER_CHARS} | {verdict} |")
    lo = min(lengths) if lengths else 0
    hi = max(lengths) if lengths else 0
    over = sum(1 for n in lengths if n > MAX_ANSWER_CHARS)
    body = [
        "# 标准答复字数统计",
        "",
        "本文件由 tools/check_faq.py 生成，请勿手工编辑；重新运行脚本即刷新。",
        "",
        f"- 统计条数：{len(lengths)}",
        f"- 最少字数：{lo}",
        f"- 最多字数：{hi}",
        f"- 上限：{MAX_ANSWER_CHARS}",
        f"- 超限条数：{over}",
        "",
        "## 汇总",
        "",
        f"40 条标准答复，最短 {lo} 字，最长 {hi} 字，上限 {MAX_ANSWER_CHARS} 字，超限 {over} 条。",
        "逐条字数：" + "，".join(f"Q{i+1} {n}" for i, n in enumerate(lengths)) + "。",
        "",
        "## 逐条明细",
        "",
        *rows,
        "",
    ]
    out = Path(stats_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(body), encoding="utf-8")
    return stats_path


def finish(rep: Report, log_path: str) -> int:
    verdict = "PASS" if not rep.failures else "FAIL"
    rep.info("")
    rep.info(f"FAILURES: {len(rep.failures)}")
    rep.info(f"RESULT: {verdict}")
    text = "\n".join(rep.lines)
    print(text)
    out = Path(log_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(text + "\n", encoding="utf-8")
    return 0 if verdict == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
