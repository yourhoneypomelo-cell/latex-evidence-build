# `latex-evidence-build` (v6.5) — Scientific LaTeX Authoring, Compilation & Verification Skill

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)

`latex-evidence-build` 是一个面向 **Bohrium Playground · 写作13｜LaTeX 写作与编译**（`product-arena-07-865de7e4`）并可独立复用于任意支持 Agent Skills 的框架（DeepSeek Harness / Claude Code / Codex / Antigravity）的科研 LaTeX 写作、源数据统计审计、多错误根因编译诊断、双语学术校对与可复现交付 Skill。

**主推提交的旗舰 Skill 本体即为 [`submission/`](submission/) 目录（v6.5）**（入口 [`submission/SKILL.md`](submission/SKILL.md)，人类使用与复用手册 [`submission/README.md`](submission/README.md)，100 分自查评分表与本地对照基准摘要 [`submission/RUBRIC_CHECKLIST.md`](submission/RUBRIC_CHECKLIST.md)）。同时提供迭代基线与 5 个正交架构变体目录：
- [`variants/v64-deep/`](variants/v64-deep/)：`v6.4` 深度迭代基线（Turn 1 重复 `\section` 与 `compile_diagnostics_seed` 预检、跨文件残留旧数字检测、双栏双图 `figure*` 检测、1–2 文件防截断保护）
- [`variants/bet1-autopipe/`](variants/bet1-autopipe/)：超精炼 3 步线性确定性流水线变体（强引导、低方差、全套 `v6.5` 零丢失自动同步脚本）
- [`variants/bet2-visual/`](variants/bet2-visual/)：安全交付后 1 轮有界多模态视觉复核变体（先完成 `deliver.py finalize` 全量落盘，再对 `previews/page-*.png` 做至多 1 轮视觉版式复查）
- [`variants/bet3-pubwrite/`](variants/bet3-pubwrite/)：期刊级学术写作、双语一致与深度溯源专精变体（写前受众/体裁/证据契约、`file:line/page/row` 全链路溯源与四分桶不确定性）
- [`variants/bet4-minimal/`](variants/bet4-minimal/)：前沿强模型高自主极简变体（去仪式化直写直编，保留 `texbuild.py` 0 错自动同步 `/app/output` 安全网与 `proof_contract.py` 硬检）
- [`variants/bet5-doctor/`](variants/bet5-doctor/)：极限编译诊疗与严格模板迁移专精变体（Turn 1 前置 `--diagnose` 多错误根因普查 + 内嵌 15 类常见 LaTeX 故障速查矩阵）

## 核心能力（六大方向）

1. **确定性源数据扫描与防伪核验（`source_audit.py`）**：Turn 1 自动将任务说明（`case.json`/`task.md`）与科研底稿隔离；精确计算 `.csv`/`.tsv` 分组 `n`/均值/样本标准差（`n - 1`）；抽取 `.pdf` 文本并对扫描件自动执行单遍 250-dpi OCR；纯 Python 解析 `.docx` 段落与表格；体检 `.bib` 键/年份/语法；自动捕获跨文件样本数冲突与缺失材料提示；交付前核验 `.cls`/`.sty`/`.bst` SHA-256 零篡改与 `result.json` 的 `sources` 文件行号真实存在。
2. **单次全量多错误根因普查（`texbuild.py`）**：编译失败或指定 `--diagnose` 时自动执行非中断扫描（`-interaction=nonstopmode`），把级联报错归并到 `file:line -> 根因 -> 修复建议`（涵盖 `.cls` 必填宏、`esizebox` 级联错、`tabular` 列数不匹配、`%` 吞掉 `\`、`Misplaced \noalign`、`ef`/`\cite` 大小写与近似键推荐、宏包加载顺序与选项冲突、XeLaTeX 静态 `.otf` 字体回退与 `hyperref` 告警）。
3. **学术写作、双语一致性与版面几何硬检（`proof_contract.py`）**：核验英文词数与中文字数上限（`writing_metrics`）、中英双语摘要数值一致性、硬页数上限、未引用的 `\label{eq:/tab:/fig:...}`、PyMuPDF 页面越界裁切与 `twocolumn` 首页 Abstract 顺序、AST 安全平方和根误差传播与相对百分比变化、以及 PDF 未解析 `??`/`[?]` 或缺图检测。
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
python -B submission/scripts/proof_contract.py --project submission/examples/calibration --target sections/result.tex   --log .tmp/cal-build/engine.log --pdf .tmp/cal-build/manuscript.pdf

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
