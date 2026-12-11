#!/usr/bin/env python3
"""Build the static course catalog from data/**/*.json using the Python standard library."""

import hashlib
import json
import math
import os
import re
import sys
import tempfile
import unicodedata
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
FIELDS = (
    "kcmc skbjdm xf zxs kkdw kclbmc jsxm skdd zc zj jcxl cdmc skfs "
    "xkrssx syrs pkrs xks xkmtrs skbh dwjc uuid jc"
).split()
LEGACY = {
    ("统计学院", "2024级", "统计学", "2026-2027学年第二学期"): 1,
    ("统计学院", "2024级", "经济学-统计学双学位", "2026-2027学年第二学期"): 2,
}
RELEASE_MARKER = "__PRESET_RELEASE_JSON__"


class BuildError(ValueError):
    pass


def compact(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"), allow_nan=False)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def check_label(value, field):
    if (not isinstance(value, str) or not value.strip() or value != value.strip()
            or any(unicodedata.category(c) in {"Cc", "Cs"} for c in value)):
        raise BuildError(field + "须为有效的非空文字，且首尾不能有空白")
    return unicodedata.normalize("NFC", value)


def cohort_from_filename(path):
    stem = unicodedata.normalize("NFC", path.stem)
    if "__" in stem:
        parts = stem.split("__")
        if len(parts) != 3:
            raise BuildError("明确分隔格式为 年级__学院__专业.json")
        grade, college, major = parts
    else:
        m = re.fullmatch(r"([0-9]{4}级)(.+?学院)(.+)", stem)
        if not m or stem.count("学院") != 1:
            raise BuildError("文件名无法唯一确定院系和专业，请使用 年级__学院__专业.json")
        grade, college, major = m.groups()
    if not re.fullmatch(r"[0-9]{4}级", grade):
        raise BuildError("年级应为四位年份加“级”")
    return check_label(college, "学院"), grade, check_label(major, "专业")


def unique_properties(pairs):
    obj = {}
    for k, v in pairs:
        if k in obj:
            raise BuildError("JSON 对象含重复属性名，请修正源文件")
        obj[k] = v
    return obj


def reject_number(_):
    raise BuildError("JSON 含非有限数字")


def read_batch(path):
    college, grade, major = cohort_from_filename(path)
    obj = json.loads(path.read_text(encoding="utf-8-sig"), object_pairs_hook=unique_properties,
                     parse_constant=reject_number)
    data = obj.get("data") if isinstance(obj, dict) else None
    if not isinstance(data, dict):
        raise BuildError("缺少 data 对象")
    semester = check_label(data.get("xnxq"), "data.xnxq 学期")
    source = data.get("jslist")
    if not isinstance(source, list):
        raise BuildError("data.jslist 必须是排课数组")
    if not source:
        raise BuildError("data.jslist 为空，每份课表至少需要一条排课。要撤下整份课表，请删除源文件")
    records, classes = [], set()
    for ix, row in enumerate(source):
        label = f"data.jslist[{ix}]"
        if (not isinstance(row, dict) or not isinstance(row.get("kcmc"), str)
                or not row["kcmc"].strip()):
            raise BuildError(f"{label} 缺少有效的课程名称 kcmc")
        # Publish only fields needed for course queries. Ignore any unrelated columns or wrappers.
        keep = {k: row[k] for k in FIELDS if k in row}
        for k, v in keep.items():
            if v is not None and not isinstance(v, (bool, int, float, str)):
                raise BuildError(f"{label}.{k} 使用了不支持的类型")
            if isinstance(v, float) and not math.isfinite(v):
                raise BuildError(f"{label}.{k} 不是有限数值")
            if isinstance(v, str) and ("\x00" in v or any(0xD800 <= ord(c) <= 0xDFFF for c in v)):
                raise BuildError(f"{label}.{k} 含无效字符")
        records.append(keep)
        if keep.get("skbjdm"):
            classes.add(("code", compact(keep["skbjdm"])))
        elif keep.get("uuid"):
            classes.add(("uuid", compact(keep["uuid"])))
        else:
            classes.add(("row", ix))
    labels = dict(college=college, grade=grade, major=major, semester=semester)
    # Identical field ordering and JSON encoding to the original seven downloadable batches.
    key = digest(compact(list(labels.values())).encode("utf-8"))[:24]
    b = {"key": key, **labels, "records": records}
    revision = digest(compact(b).encode("utf-8"))[:24]
    item = {"key": key, "revision": revision, "count": len(records), "classCount": len(classes), **labels}
    legacy = LEGACY.get(tuple(labels.values()))
    if legacy:
        item.update(legacyId=legacy, legacyKey=f"original-{legacy}")
    return item, {"revision": revision, **b}


def gather(data, root):
    items, batches, owners = [], [], {}
    if data.is_symlink() or (data.exists() and not data.is_dir()):
        raise BuildError("data/ 必须为真实目录")
    for path in sorted(data.rglob("*"), key=lambda p: unicodedata.normalize("NFC", str(p))):
        if path.is_symlink():
            raise BuildError(f"{path.relative_to(root)}：不支持符号链接")
        if path.suffix.lower() != ".json" or not path.is_file():
            continue
        rel = str(path.relative_to(root))
        try:
            item, batch = read_batch(path)
        except (ValueError, OSError, RecursionError) as e:
            raise BuildError(f"{rel}：{e}") from e
        key = item["key"]
        if key in owners:
            raise BuildError(f"{rel} 与 {owners[key]} 的学院、年级、专业和学期相同，请合并或移除重复文件")
        owners[key] = rel
        items.append(item)
        batches.append(batch)
    return items, batches


def env_int(name, default):
    value = os.getenv(name, str(default))
    if not value.isascii() or not value.isdecimal():
        raise BuildError(name + " 须为非负整数")
    return int(value)


def inline_json(obj):
    # Prevent any course metadata from closing a script element, even in a JSON-only script tag.
    text = compact(obj)
    for literal, escaped in [("<", "\\u003c"), (">", "\\u003e"), ("&", "\\u0026"),
                             ("\u2028", "\\u2028"), ("\u2029", "\\u2029")]:
        text = text.replace(literal, escaped)
    return text


def build(root=ROOT):
    items, batches = gather(root / "data", root)
    raw = (compact({"schema": 1, "batches": batches}) + "\n").encode("utf-8")
    catalog_hash = digest(raw)
    asset = f"presets-{catalog_hash[:16]}.json"
    release = {"schema": 1, "url": "./" + asset, "catalogHash": catalog_hash,
               "generation": env_int("GITHUB_RUN_NUMBER", 0),
               "attempt": env_int("GITHUB_RUN_ATTEMPT", 1), "items": items}
    web = root / "web"
    html, js = (web / "index.html").read_text(encoding="utf-8"), (web / "shared.js").read_bytes()
    if html.count(RELEASE_MARKER) != 1:
        raise BuildError("web/index.html 中缺少唯一的目录占位符")
    html = html.replace(RELEASE_MARKER, inline_json(release))
    # Only this explicit set of public assets is included in the Pages artifact.
    site = root / "_site"
    if site.is_symlink() or (site.exists() and not site.is_dir()):
        raise BuildError("_site 必须是普通构建目录")
    with tempfile.TemporaryDirectory(prefix=".course-build-", dir=root) as tmp:
        temp = Path(tmp)
        stage = temp / "site"
        stage.mkdir()
        (stage / asset).write_bytes(raw)
        (stage / "preset-manifest.json").write_bytes((compact(release) + "\n").encode("utf-8"))
        (stage / "index.html").write_bytes(html.encode("utf-8"))
        (stage / "shared.js").write_bytes(js)
        old = temp / "previous"
        if site.exists():
            site.rename(old)
        try:
            stage.rename(site)
        except OSError:
            if old.exists():
                old.rename(site)
            raise
    return release


if __name__ == "__main__":
    try:
        manifest = build()
        print(f"已构建 {len(manifest['items'])} 份课表，"
              f"共 {sum(i['count'] for i in manifest['items'])} 条排课。产物位于 _site/")
    except (BuildError, OSError) as error:
        print(f"构建失败：{error}", file=sys.stderr)
        sys.exit(1)
