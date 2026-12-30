#!/usr/bin/env python3
"""Publish a TapDesk release: CHANGELOG -> notes -> gh release -> verify asset digest.

Usage:
    py -3 build-custom/release.py [--dry-run]

Assumes TapDesk-v<version>.apk is already in the repo root (build_and_install.py --no-install).
Reads the version from flutter/pubspec.yaml, takes that version's section from
CHANGELOG.md as the release notes, checks versionCode/versionName/signature when the
Android build-tools are available, creates (or updates) the GitHub release, then pulls
the release JSON back and compares the asset digest with the local SHA-256.
"""
import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REPO = "sctale/tapdesk-client"
APK_STEM = "TapDesk"
EXPECTED_PACKAGE = "com.tapdesk.client"

INTRO = (
    "自家/家人用的 RustDesk 定制 Android 主控端（fork 自 rustdesk 1.5.1）。"
    "只主控端；电脑端装官方 RustDesk 就能用。"
)
INSTALL = (
    "### 安装\n"
    "覆盖安装即可（签名与前几版相同）。arm64 设备专用。\n"
)


def force_utf8_output():
    # Windows 默认 stdout 是 gbk；--dry-run 打印的 notes 里有 ⋮ 这类字符会直接崩。
    for stream in (sys.stdout, sys.stderr):
        try:
            enc = (stream.encoding or "").lower().replace("-", "")
            if enc != "utf8":
                stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass


def check_icon_sources():
    # flutter_launcher_icons 0.13.1 的 adaptive 模板不带 monochrome，重跑生成器会把这行删掉。
    xml = os.path.join(ROOT, "flutter", "android", "app", "src", "main", "res",
                       "mipmap-anydpi-v26", "ic_launcher.xml")
    if not os.path.isfile(xml):
        sys.exit("missing %s" % xml)
    if "<monochrome" not in open(xml, encoding="utf-8").read():
        sys.exit('ic_launcher.xml has no <monochrome> layer -- flutter_launcher_icons 0.13.1 '
                 'drops it on regenerate; add <monochrome android:drawable="@drawable/'
                 'ic_launcher_foreground"/> back before releasing')


def run(args, check=True, env=None):
    p = subprocess.run(args, cwd=ROOT, capture_output=True, text=True,
                       encoding="utf-8", errors="replace", env=env)
    if check and p.returncode != 0:
        sys.exit("command failed: %s\n%s%s" % (" ".join(args), p.stdout, p.stderr))
    return p


def read_version():
    pub = open(os.path.join(ROOT, "flutter", "pubspec.yaml"), encoding="utf-8").read()
    m = re.search(r"(?m)^version:\s*([0-9]+\.[0-9]+\.[0-9]+)\+([0-9]+)\s*$", pub)
    if not m:
        sys.exit("cannot parse version from flutter/pubspec.yaml")
    return m.group(1), int(m.group(2))


def sha256_of(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def find_build_tools():
    candidates = []
    for base in (os.environ.get("ANDROID_HOME"), os.environ.get("ANDROID_SDK_ROOT"),
                 os.path.expanduser("~/AppData/Local/Android/Sdk"),
                 os.path.expanduser("~/Library/Android/sdk")):
        if base:
            candidates.append(os.path.join(base, "build-tools"))
    for d in candidates:
        if os.path.isdir(d):
            for ver in sorted(os.listdir(d), reverse=True):
                p = os.path.join(d, ver)
                if os.path.isfile(os.path.join(p, "aapt2.exe")) or \
                        os.path.isfile(os.path.join(p, "aapt2")):
                    return p
    return None


def verify_apk(apk, version, build):
    bt = find_build_tools()
    if not bt:
        print("  ! Android build-tools not found, skipping version/signature checks")
        return
    aapt2 = os.path.join(bt, "aapt2.exe" if os.name == "nt" else "aapt2")
    out = run([aapt2, "dump", "badging", apk], check=False).stdout
    first = out.splitlines()[0] if out else ""
    m = re.search(r"package: name='([^']+)' versionCode='(\d+)' versionName='([^']+)'", first)
    if not m:
        sys.exit("aapt2 badging failed for %s" % apk)
    name, code, vname = m.group(1), int(m.group(2)), m.group(3)
    want_code = 2000 + build
    problems = []
    if name != EXPECTED_PACKAGE:
        problems.append("package %s != %s" % (name, EXPECTED_PACKAGE))
    if vname != version:
        problems.append("versionName %s != %s" % (vname, version))
    if code != want_code:
        problems.append("versionCode %s != %s (2000 + build %s)" % (code, want_code, build))
    apksigner = os.path.join(bt, "apksigner.bat" if os.name == "nt" else "apksigner")
    if os.path.isfile(apksigner):
        if run([apksigner, "verify", apk], check=False).returncode != 0:
            problems.append("apksigner verify failed")
    if problems:
        sys.exit("APK check failed: " + "; ".join(problems))
    print("  APK ok: %s %s (versionCode %s, signature ok)" % (name, vname, code))


def changelog_section(version):
    text = open(os.path.join(ROOT, "CHANGELOG.md"), encoding="utf-8").read()
    m = re.search(
        r"(?m)^## \[%s\][^\n]*\n(.*?)(?=^## \[(?:Unreleased|[0-9]+\.[0-9]+\.[0-9]+)\]|\Z)"
        % re.escape(version),
        text,
        re.S,
    )
    if not m:
        sys.exit("CHANGELOG.md has no section for %s" % version)
    body = m.group(1).strip()
    if not body:
        sys.exit("CHANGELOG section for %s is empty" % version)
    return body


def build_notes(version, section, sha):
    return "%s\n\n%s\n\n%s\nSHA-256: `%s`\n" % (INTRO, section, INSTALL, sha)


def release_exists(tag):
    return run(["gh", "release", "view", tag, "--repo", REPO], check=False).returncode == 0


def verify_release(tag, apk_name, sha):
    out = run(["gh", "api", "repos/%s/releases/tags/%s" % (REPO, tag)]).stdout
    data = json.loads(out)
    assets = {a["name"]: a for a in data.get("assets", [])}
    asset = assets.get(apk_name)
    if not asset:
        sys.exit("release %s has no asset %s (has: %s)" % (tag, apk_name, list(assets)))
    digest = (asset.get("digest") or "").replace("sha256:", "")
    if digest != sha:
        sys.exit("asset digest mismatch: github=%s local=%s" % (digest or "<none>", sha))
    if sha not in (data.get("body") or ""):
        sys.exit("release notes do not contain the local SHA-256")
    print("  verified: %s / %s bytes / digest matches / notes carry the SHA" % (
        apk_name, asset.get("size")))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true",
                    help="print notes and stop before calling gh")
    args = ap.parse_args()
    force_utf8_output()
    check_icon_sources()

    version, build = read_version()
    tag = "v" + version
    apk_name = "%s-v%s.apk" % (APK_STEM, version)
    apk = os.path.join(ROOT, apk_name)
    if not os.path.isfile(apk):
        sys.exit("missing %s -- run build_and_install.py --no-install first" % apk_name)
    if not shutil.which("gh") and not args.dry_run:
        sys.exit("gh CLI not found")

    print("release %s (build %s, versionCode %s)" % (tag, build, 2000 + build))
    sha = sha256_of(apk)
    print("  local sha256: %s" % sha)
    verify_apk(apk, version, build) if not args.dry_run else None
    notes = build_notes(version, changelog_section(version), sha)

    if args.dry_run:
        print("\n----- notes -----\n" + notes)
        return

    fd, notes_path = tempfile.mkstemp(suffix=".md", prefix="tapdesk-notes-")
    with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as f:
        f.write(notes)
    try:
        if release_exists(tag):
            print("  release %s already exists, uploading asset + updating notes" % tag)
            run(["gh", "release", "upload", tag, apk, "--repo", REPO, "--clobber"])
            run(["gh", "release", "edit", tag, "--repo", REPO, "--notes-file", notes_path])
        else:
            print("  creating release %s" % tag)
            run(["gh", "release", "create", tag, apk, "--repo", REPO,
                 "--title", "TapDesk %s" % tag, "--notes-file", notes_path])
    finally:
        try:
            os.remove(notes_path)
        except OSError:
            pass

    verify_release(tag, apk_name, sha)
    print("https://github.com/%s/releases/tag/%s" % (REPO, tag))


if __name__ == "__main__":
    main()
