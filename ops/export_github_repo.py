"""Export a clean, zero-secret, zero-machine-path MIT public GitHub repository for latex-evidence-build."""

import argparse
import getpass
import os
from pathlib import Path
import re
import shutil
import sys

ROOT = Path(__file__).resolve().parents[1]
REPO_URL = "https://github.com/yourhoneypomelo-cell/latex-evidence-build"

KEY_LIKE = re.compile(
    r"cpk_[A-Za-z0-9_-]{16,}|user_[A-Za-z0-9]{20,}|agt_codex_[A-Za-z0-9]{16,}|"
    r"gh[opusr]_[A-Za-z0-9]{20,}|sk-[A-Za-z0-9]{20,}|"
    r"-----BEGIN [A-Z ]*PRIVATE KEY-----|Bearer [A-Za-z0-9_\-.]{24,}"
)
FORBIDDEN_SUBMISSION = re.compile(r"cnabstract|\bn\s*=\s*5\b|MOCK-W13|mock-case|jcr\.cls|Li2024ceria", re.I)


def runtime_secret_literals():
    """Load actual secret tokens and private hostnames from docs/guides/gateway-credentials.md in memory."""
    cred = ROOT / "docs/guides/gateway-credentials.md"
    if not cred.is_file():
        return []
    txt = cred.read_text(encoding="utf-8", errors="ignore")
    tokens = set()
    for m in re.findall(r"`([^`\s]{10,})`", txt):
        if m.startswith(("cpk_", "sk-", "user_", "agt_", "gho_", "ghp_")):
            tokens.add(m)
        elif re.search(r"[%^!@#$&*]", m) and not m.startswith(("http://", "https://")):
            tokens.add(m)
    for m in re.findall(r"https?://([A-Za-z0-9.-]+(?::\d+)?)", txt):
        if not any(pub in m for pub in ("bohrium.com", "github.com", "play.bohrium.com")):
            tokens.add(m)
    return sorted(t for t in tokens if len(t) >= 8)

WHITELIST_TREES = (
    ("submission", "submission"),
    (".tmp/variants/v64-deep", "variants/v64-deep"),
    (".tmp/variants/bet1-autopipe", "variants/bet1-autopipe"),
    (".tmp/variants/bet2-visual", "variants/bet2-visual"),
    (".tmp/variants/bet3-pubwrite", "variants/bet3-pubwrite"),
    (".tmp/variants/bet4-minimal", "variants/bet4-minimal"),
    (".tmp/variants/bet5-doctor", "variants/bet5-doctor"),
    ("tests", "tests"),
)
WHITELIST_FILES = (
    ("ops/package_skill.py", "ops/package_skill.py"),
    ("ops/build_portfolio_7.py", "ops/build_portfolio_7.py"),
    ("ops/export_github_repo.py", "ops/export_github_repo.py"),
    ("ops/check_github_url.py", "ops/check_github_url.py"),
)
SKIP_DIRS = {".git", "__pycache__", ".pytest_cache", ".tmp", "node_modules"}

ROOT_GITIGNORE = """__pycache__/
*.pyc
.pytest_cache/
.tmp/
dist/
*.aux
*.log
*.fls
*.fdb_latexmk
*.synctex.gz
"""

ROOT_GITATTRIBUTES = """* text=auto eol=lf
*.png binary
*.pdf binary
"""

ROOT_README = f"""# `latex-evidence-build` (v6.5) — Scientific LaTeX Authoring, Compilation & Verification Skill

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)

`latex-evidence-build` 是一个面向 **Bohrium Playground · 写作13｜LaTeX 写作与编译**（`product-arena-07-865de7e4`）并可独立复用于任意支持 Agent Skills 的框架（DeepSeek Harness / Claude Code / Codex / Antigravity）的科研 LaTeX 写作、源数据统计审计、多错误根因编译诊断、双语学术校对与可复现交付 Skill。

**主推提交的旗舰 Skill 本体即为 [`submission/`](submission/) 目录（v6.5）**（入口 [`submission/SKILL.md`](submission/SKILL.md)，人类使用与复用手册 [`submission/README.md`](submission/README.md)，100 分自查评分表与本地对照基准摘要 [`submission/RUBRIC_CHECKLIST.md`](submission/RUBRIC_CHECKLIST.md)）。同时提供迭代基线与 5 个正交架构变体目录：
- [`variants/v64-deep/`](variants/v64-deep/)：`v6.4` 深度迭代基线（Turn 1 重复 `\\section` 与 `compile_diagnostics_seed` 预检、跨文件残留旧数字检测、双栏双图 `figure*` 检测、1–2 文件防截断保护）
- [`variants/bet1-autopipe/`](variants/bet1-autopipe/)：超精炼 3 步线性确定性流水线变体（强引导、低方差、全套 `v6.5` 零丢失自动同步脚本）
- [`variants/bet2-visual/`](variants/bet2-visual/)：安全交付后 1 轮有界多模态视觉复核变体（先完成 `deliver.py finalize` 全量落盘，再对 `previews/page-*.png` 做至多 1 轮视觉版式复查）
- [`variants/bet3-pubwrite/`](variants/bet3-pubwrite/)：期刊级学术写作、双语一致与深度溯源专精变体（写前受众/体裁/证据契约、`file:line/page/row` 全链路溯源与四分桶不确定性）
- [`variants/bet4-minimal/`](variants/bet4-minimal/)：前沿强模型高自主极简变体（去仪式化直写直编，保留 `texbuild.py` 0 错自动同步 `/app/output` 安全网与 `proof_contract.py` 硬检）
- [`variants/bet5-doctor/`](variants/bet5-doctor/)：极限编译诊疗与严格模板迁移专精变体（Turn 1 前置 `--diagnose` 多错误根因普查 + 内嵌 15 类常见 LaTeX 故障速查矩阵）

## 核心能力（六大方向）

1. **确定性源数据扫描与防伪核验（`source_audit.py`）**：Turn 1 自动将任务说明（`case.json`/`task.md`）与科研底稿隔离；精确计算 `.csv`/`.tsv` 分组 `n`/均值/样本标准差（`n - 1`）；抽取 `.pdf` 文本并对扫描件自动执行单遍 250-dpi OCR；纯 Python 解析 `.docx` 段落与表格；体检 `.bib` 键/年份/语法；自动捕获跨文件样本数冲突与缺失材料提示；交付前核验 `.cls`/`.sty`/`.bst` SHA-256 零篡改与 `result.json` 的 `sources` 文件行号真实存在。
2. **单次全量多错误根因普查（`texbuild.py`）**：编译失败或指定 `--diagnose` 时自动执行非中断扫描（`-interaction=nonstopmode`），把级联报错归并到 `file:line -> 根因 -> 修复建议`（涵盖 `.cls` 必填宏、`\resizebox` 级联错、`tabular` 列数不匹配、`%` 吞掉 `\\`、`Misplaced \\noalign`、`\ref`/`\cite` 大小写与近似键推荐、宏包加载顺序与选项冲突、XeLaTeX 静态 `.otf` 字体回退与 `hyperref` 告警）。
3. **学术写作、双语一致性与版面几何硬检（`proof_contract.py`）**：核验英文词数与中文字数上限（`writing_metrics`）、中英双语摘要数值一致性、硬页数上限、未引用的 `\label{{eq:/tab:/fig:...}}`、PyMuPDF 页面越界裁切与 `twocolumn` 首页 Abstract 顺序、AST 安全平方和根误差传播与相对百分比变化、以及 PDF 未解析 `??`/`[?]` 或缺图检测。
4. **零失败早期断点与可复现交付闭环（`deliver.py`）**：
   - `deliver.py init`：Turn 1–2 复制工程并施加 `chmod u+w`（适配只读 `/input` 挂载）、提前暴露静态故障与 `.cls` 必填宏，并立即写入合规的诚实 `status: "partial"` 骨架 `result.json`，杜绝超时归零。
   - `deliver.py finalize`：一键导出可编辑源码树、编译日志与字体清单（`build.json`、`pdf-fonts.txt`）、**独立复现清单 `build/reproducibility.md`**、纯 Python 统一差异 `changes.diff`、150-dpi PNG 预览，并串联 `source_audit.py verify` 与 `handoff.py` 四分桶 `uncertainty` 校验。

## 仓库结构

| 路径 | 说明 |
| --- | --- |
| [`submission/`](submission/) | 旗舰版 `v6.0` Skill（`SKILL.md`、`README.md`、`RUBRIC_CHECKLIST.md`、`LICENSE.txt`、`GITHUB_URL.txt`、15 个零第三方依赖 Python 脚本、5 份带目录参考手册、可运行校准示例与标明示意的 Harbor I/O 示例） |
| [`variants/autopipe/`](variants/autopipe/) | 确定性 3 步强引导流水线变体（独立 `SKILL.md` 与 `GITHUB_URL.txt`） |
| [`variants/ultralean/`](variants/ultralean/) | 极简高自主核心工具变体（独立 `SKILL.md` 与 `GITHUB_URL.txt`） |
| [`tests/`](tests/) | 完整离线单元测试套件（104 项测试，覆盖源数据统计审计、多错误根因普查、双语与字数核验、平方和根误差传播、只读权限、合同校验、打包规范与防模拟题泄露） |
| [`ops/package_skill.py`](ops/package_skill.py) / [`ops/build_variants.py`](ops/build_variants.py) | 确定性 UTF-8 Skill ZIP 打包器与多变体构建器（强制 ≤50 文件、≤2 MB、0 符号链接） |
| [`ops/export_github_repo.py`](ops/export_github_repo.py) / [`ops/check_github_url.py`](ops/check_github_url.py) | 零密钥、零本机路径白名单公开仓库导出与未登录态逐字节一致性核验脚本 |

## 本地快速复现

环境依赖：Python 3.9+ 标准库、TeX Live（2022–2026，含 `pdflatex`/`xelatex`/`lualatex`/`bibtex`/`biber`/`makeindex`）及 Poppler（`pdftotext`/`pdftoppm`/`pdfinfo`/`pdffonts`）。

```bash
# 1. 运行自带校准示例编译与确定性校验
python -B submission/scripts/texbuild.py --project submission/examples/calibration --main main.tex --out .tmp/cal-build
python -B submission/scripts/proof_contract.py --project submission/examples/calibration --target sections/result.tex \
  --log .tmp/cal-build/engine.log --pdf .tmp/cal-build/manuscript.pdf

# 2. 运行离线单元测试套件
python -B -m unittest discover -s tests -p "test_*.py" -v

# 3. 打包旗舰版与变体可安装 Skill ZIP
python -B ops/build_variants.py
```

## 边界说明

- 本仓库中的校准示例与单元测试均为本地合成材料，不包含任何官方隐藏测试案例或预制正式答案。
- 详细 100 分自查评分表、多错误分类体系与本地多模型代理对照摘要见 [`submission/RUBRIC_CHECKLIST.md`](submission/RUBRIC_CHECKLIST.md)；线上最终成绩以 Bohrium Playground 平台实际评测为准。

## 许可证

采用 MIT 开源协议，见 [`LICENSE`](LICENSE)。
"""


def private_markers():
    markers = set()
    for val in (getpass.getuser(), os.environ.get("USERNAME"), os.environ.get("COMPUTERNAME")):
        if val and len(val) >= 4:
            markers.add(val)
    for p in (str(ROOT), os.path.expanduser("~")):
        markers.add(p)
        markers.add(p.replace("\\", "/"))
        markers.add(p.replace("\\", "\\\\"))
    return sorted(m for m in markers if m)


def collect():
    items = []
    for src_dir, dst_dir in WHITELIST_TREES:
        base = ROOT / src_dir
        if not base.is_dir():
            continue
        for folder, dirs, files in os.walk(base):
            dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS)
            for name in sorted(files):
                full = Path(folder) / name
                rel = full.relative_to(base).as_posix()
                items.append((full, f"{dst_dir}/{rel}"))
    for src_rel, dst_rel in WHITELIST_FILES:
        items.append((ROOT / src_rel, dst_rel))
    return items


def check_items(items):
    problems = []
    markers = private_markers()
    cred_literals = runtime_secret_literals()
    seen = set()
    for full, rel in items:
        if rel in seen:
            problems.append(f"Duplicate destination: {rel}")
        seen.add(rel)
        if not full.is_file():
            problems.append(f"Missing source file: {rel}")
            continue
        data = full.read_bytes()
        is_binary = full.suffix.lower() in {".png", ".jpg", ".jpeg", ".pdf", ".gif"}
        if (rel.startswith("submission/") or rel.startswith("variants/")) and is_binary:
            problems.append(f"Binary file inside Skill tree: {rel}")
            continue
        if is_binary:
            continue
        try:
            text = data.decode("utf-8")
        except UnicodeDecodeError:
            problems.append(f"Non-UTF-8 file: {rel}")
            continue
        if KEY_LIKE.search(text):
            problems.append(f"Potential secret pattern detected in {rel}")
        for lit in cred_literals:
            if lit in text:
                problems.append(f"Credential literal from gateway-credentials.md detected in {rel}")
                break
        if (rel.startswith("submission/") or rel.startswith("variants/")) and FORBIDDEN_SUBMISSION.search(text):
            problems.append(f"Forbidden mock-case reference inside Skill tree: {rel}")
        low = text.lower().replace("yourhoneypomelo-cell", "")
        for m in markers:
            if m.lower() in low and not rel.startswith("tests/"):
                problems.append(f"Local machine path/user marker ({m!r}) found in {rel}")
                break
    return problems


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, help="Clean export directory (must be outside workspace or under .tmp/)")
    parser.add_argument("--list", action="store_true", help="Validate and list exported files without writing")
    args = parser.parse_args()

    items = collect()
    problems = check_items(items)
    if problems:
        print(f"EXPORT REFUSED: {len(problems)} problem(s)")
        for p in problems:
            print("  -", p)
        return 1

    virtual_files = {
        ".gitignore": ROOT_GITIGNORE,
        ".gitattributes": ROOT_GITATTRIBUTES,
        "README.md": ROOT_README,
        "LICENSE": (ROOT / "submission/LICENSE.txt").read_text(encoding="utf-8"),
    }
    if args.list or not args.out:
        for _, rel in items:
            print(rel)
        for rel in sorted(virtual_files):
            print(f"{rel} (generated)")
        total_bytes = sum(f.stat().st_size for f, _ in items) + sum(len(v.encode("utf-8")) for v in virtual_files.values())
        print(f"AUDIT OK (0 leaks): {len(items) + len(virtual_files)} files, {total_bytes} bytes")
        return 0

    out = args.out.resolve()
    if out.is_relative_to(ROOT) and not out.is_relative_to(ROOT / ".tmp"):
        print("EXPORT REFUSED: --out must be outside the workspace or under .tmp/")
        return 1
    out.mkdir(parents=True, exist_ok=True)
    wanted = {rel for _, rel in items} | set(virtual_files)
    for folder, dirs, files in os.walk(out):
        dirs[:] = [d for d in dirs if d != ".git"]
        for name in files:
            rel = (Path(folder) / name).relative_to(out).as_posix()
            if rel not in wanted:
                (Path(folder) / name).unlink()
    for full, rel in items:
        dst = out / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        if full.suffix.lower() in {".png", ".jpg", ".jpeg", ".pdf", ".gif"}:
            shutil.copyfile(full, dst)
        else:
            # Normalize to LF UTF-8
            txt = full.read_text(encoding="utf-8").replace("\r\n", "\n")
            dst.write_bytes(txt.encode("utf-8"))
    for rel, content in virtual_files.items():
        dst = out / rel
        dst.write_bytes(content.replace("\r\n", "\n").encode("utf-8"))
    print(f"EXPORT OK (0 leaks): {len(wanted)} files -> {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
