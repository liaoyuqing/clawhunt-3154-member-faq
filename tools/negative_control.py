"""反向对照：故意破坏 FAQ 副本，验证 check_faq.py 会真实变红。

用法：python tools/negative_control.py
输出写入 docs/checks/negative-control.log；退出码 0 表示预期中的每一项都失败（脚本判定有效）。
"""
from __future__ import annotations

import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOC = ROOT / "docs" / "faq.md"
LOG = ROOT / "docs" / "checks" / "negative-control.log"

CASES = [
    ("删掉一问（总数与分类数量应不符）", lambda t: t.replace("### Q40 会员要求删掉企业微信里的聊天记录，能删吗？", "### ")),
    ("删除某问的升级岗位（4 项应缺一）", lambda t: t.replace("- **升级岗位**：企业微信管理员\n", "")),
    ("把一条答复加长到 150 字以上（应报超限）", lambda t: t.replace(
        "- **标准答复**：普票和专票都能开。",
        "- **标准答复**：" + "补充说明" * 40 + "普票和专票都能开。",
    )),
    ("移除会话存档的「双方同意」（必答项应 MISS）", lambda t: t.replace("双方同意", "单方确认")),
]


def run_case(title: str, mutate) -> tuple[bool, str]:
    original = DOC.read_text(encoding="utf-8")
    broken = mutate(original)
    if broken == original:
        return False, f"{title}: 未产生变更，用例无效"
    with tempfile.TemporaryDirectory() as tmp:
        tmp_doc = Path(tmp) / "faq.md"
        tmp_doc.write_text(broken, encoding="utf-8")
        tmp_log = Path(tmp) / "check.log"
        proc = subprocess.run(
            [sys.executable, str(ROOT / "tools" / "check_faq.py"),
             "--file", str(tmp_doc), "--log", str(tmp_log),
             "--stats", str(Path(tmp) / "stats.md")],
            capture_output=True, text=True, encoding="utf-8",
        )
        out = (proc.stdout or "") + (proc.stderr or "")
        detected = proc.returncode != 0 and "RESULT: FAIL" in out
        keys = ("不符", "缺项", "OVER", "MISS", "FAILURES")
        detail = [line for line in out.splitlines() if any(k in line for k in keys)][:3]
        return detected, f"{title}: exit={proc.returncode} detected={detected}\n    " + "\n    ".join(detail)


def main() -> int:
    lines = ["# 反向对照：故意破坏后 check_faq.py 应变红", ""]
    ok_all = True
    for title, mutate in CASES:
        ok, detail = run_case(title, mutate)
        ok_all = ok_all and ok
        lines.append(("PASS " if ok else "FAIL ") + detail)
        lines.append("")
    lines.append(f"RESULT: {'PASS' if ok_all else 'FAIL'}")
    text = "\n".join(lines)
    print(text)
    LOG.parent.mkdir(parents=True, exist_ok=True)
    LOG.write_text(text + "\n", encoding="utf-8")
    return 0 if ok_all else 1


if __name__ == "__main__":
    sys.exit(main())
