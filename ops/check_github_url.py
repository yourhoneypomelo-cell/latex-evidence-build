"""Verify without login that the public GitHub repo matches local submission/ byte-for-byte."""

import io
from pathlib import Path
import re
import sys
import urllib.error
import urllib.request
import zipfile

ROOT = Path(__file__).resolve().parents[1]
SUBMISSION = ROOT / "submission"
URL_FILE = SUBMISSION / "GITHUB_URL.txt"
LINK_RE = re.compile(r"^https://github\.com/([A-Za-z0-9_.\-]+)/([A-Za-z0-9_.\-]+?)(?:\.git)?(?:/tree/([^/\s]+)/(.+?))?/?$")


def fetch_public(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (public link verifier)"})
    opener = urllib.request.build_opener(urllib.request.ProxyHandler())
    try:
        with opener.open(req, timeout=60) as resp:
            return resp.status, resp.read()
    except urllib.error.HTTPError as exc:
        return exc.code, b""
    except Exception as exc:
        return None, str(exc).encode("utf-8", "replace")


def local_submission_bytes():
    out = {}
    for p in sorted(SUBMISSION.rglob("*")):
        if not p.is_file() or "__pycache__" in p.parts:
            continue
        rel = p.relative_to(SUBMISSION).as_posix()
        # Normalize CRLF to LF for comparison with git LF checkout
        out[rel] = p.read_bytes().replace(b"\r\n", b"\n")
    return out


def verify_tree(local_dir: Path, remote_prefix: str, remote_all: dict, url_to_check: str):
    status, _ = fetch_public(url_to_check)
    if status != 200:
        return f"PUBLIC FAIL: {url_to_check} returned HTTP {status} without login"
    local = {}
    for p in sorted(local_dir.rglob("*")):
        if not p.is_file() or "__pycache__" in p.parts:
            continue
        local[p.relative_to(local_dir).as_posix()] = p.read_bytes().replace(b"\r\n", b"\n")
    remote = {
        k[len(remote_prefix):]: v
        for k, v in remote_all.items()
        if k.startswith(remote_prefix)
    }
    differ = sorted(k for k in local if k in remote and remote[k] != local[k])
    missing = sorted(k for k in local if k not in remote)
    extra = sorted(k for k in remote if k not in local)
    if differ or missing or extra:
        return f"PUBLIC FAIL ({remote_prefix}): differ={differ}, missing={missing}, extra={extra}"
    return f"OK ({remote_prefix}: {len(local)} files byte-identical, HTTP 200)"


def main():
    if not URL_FILE.is_file():
        print("PUBLIC FAIL: submission/GITHUB_URL.txt does not exist")
        return 1
    lines = [ln.strip() for ln in URL_FILE.read_text(encoding="utf-8").splitlines() if ln.strip()]
    if len(lines) != 1:
        print(f"PUBLIC FAIL: submission/GITHUB_URL.txt must be a single line pointing to tree/main/submission, got {len(lines)} lines")
        return 1
    first_line = lines[0]
    m = LINK_RE.match(first_line)
    if not m:
        print(f"PUBLIC FAIL: invalid GitHub URL on line 1 of GITHUB_URL.txt: {first_line!r}")
        return 1
    owner, repo, branch, subpath = m[1], m[2], m[3] or "HEAD", (m[4] or "submission").strip("/")
    status, zbody = fetch_public(f"https://codeload.github.com/{owner}/{repo}/zip/{branch}")
    if status != 200:
        print(f"PUBLIC FAIL: archive download for {owner}/{repo} returned HTTP {status}")
        return 1
    remote_all = {}
    with zipfile.ZipFile(io.BytesIO(zbody)) as zf:
        for name in zf.namelist():
            parts = name.split("/", 1)
            if len(parts) == 2 and not name.endswith("/"):
                remote_all[parts[1]] = zf.read(name).replace(b"\r\n", b"\n")

    # Verify raw SKILL.md directly via blob URL too (catching any 404!)
    skill_blob = f"https://github.com/{owner}/{repo}/blob/{branch}/{subpath}/SKILL.md"
    bstatus, _ = fetch_public(skill_blob)
    if bstatus != 200:
        print(f"PUBLIC FAIL: {skill_blob} returned HTTP {bstatus} without login")
        return 1

    checks = [(SUBMISSION, f"{subpath}/", first_line)]
    for vname in ("v64-deep", "bet1-autopipe", "bet2-visual", "bet3-pubwrite", "bet4-minimal", "bet5-doctor"):
        vdir = ROOT / ".tmp/variants" / vname
        if vdir.is_dir():
            vlines = [ln.strip() for ln in (vdir / "GITHUB_URL.txt").read_text(encoding="utf-8").splitlines() if ln.strip()]
            if len(vlines) != 1:
                print(f"PUBLIC FAIL: variants/{vname}/GITHUB_URL.txt must be a single line, got {len(vlines)}")
                return 1
            vurl = vlines[0]
            vblob = f"https://github.com/{owner}/{repo}/blob/{branch}/variants/{vname}/SKILL.md"
            vbstatus, _ = fetch_public(vblob)
            if vbstatus != 200:
                print(f"PUBLIC FAIL: {vblob} returned HTTP {vbstatus} without login")
                return 1
            checks.append((vdir, f"variants/{vname}/", vurl))

    summaries = []
    for ldir, rpref, url in checks:
        res = verify_tree(ldir, rpref, remote_all, url)
        if res.startswith("PUBLIC FAIL"):
            print(res)
            return 1
        summaries.append(res)
    print(f"PUBLIC OK: {first_line} verified without login -> " + "; ".join(summaries))
    return 0


if __name__ == "__main__":
    sys.exit(main())
