#!/usr/bin/env python3
"""Upgrade config/alias.txt and config/demo.txt for JE668/iptv-api.

alias.txt
    Upstream Guovin/iptv-api (v3.1.0) ships a much larger alias library.  This
    script rebuilds config/alias.txt with the upstream library as the base and
    merges the repository's own custom entries into it:

    * main names present in both files: upstream aliases first, then the local
      extras (a local ``re:`` alias is dropped when upstream already has one,
      because the upstream regex is newer and stricter);
    * main names that only differ in punctuation/spacing (``CCTV-怀旧剧场`` vs
      ``怀旧剧场``, ``NewTV-超级电影`` vs ``NEWTV超级电影``, ...): the upstream
      aliases are attached to the local main name, because demo.txt uses the
      local spelling;
    * main names only present locally: appended under a custom section.

demo.txt
    The local template is already a superset of upstream's.  It only gets the
    channels that are missing locally but are well covered by the upstream
    alias library (>= 6 aliases), appended to their genre sections.
"""

import os
import re
import urllib.request
from collections import OrderedDict, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
UPSTREAM_REF = os.environ.get("UPSTREAM_REF", "3.1.0")
UPSTREAM_ALIAS_URL = os.environ.get(
    "UPSTREAM_ALIAS_URL",
    f"https://raw.githubusercontent.com/Guovin/iptv-api/{UPSTREAM_REF}/config/alias.txt",
)
MIN_ALIASES_FOR_NEW_DEMO_CHANNEL = 6

# 频道 -> 追加到的分类（频道名必须与上游 alias.txt 的主名完全一致）
DEMO_ADDITIONS = {
    "🌊港·澳·台": [
        "TVB Plus", "TVB星河", "华丽翡翠台", "HOY76", "HOY77", "HOY78",
        "ViuTVsix", "NOW新闻台", "娱乐新闻台",
        "澳视澳门", "澳视卫星", "澳门综艺", "澳门莲花",
        "三立都会台", "TVBS新闻", "中视新闻", "台视新闻", "民视综艺", "华视新闻",
        "中天新闻", "卫视中文台", "卫视电影台", "八大娱乐台", "八大综合台",
        "纬来精采", "星卫娱乐台", "龙华电影", "靖天电影", "天映频道", "美亚电影",
        "东森幼幼", "东森财经新闻", "东森新闻台", "now体育1", "千禧经典", "龙华偶像",
        "原住民族", "大爱电视", "MOMOTV", "公共电视", "莲花卫视", "AMC电影",
    ],
    "📺CHC电影频道": ["CHC影迷电影"],
}


def load_text(source: str) -> str:
    if source.startswith(("http://", "https://")):
        req = urllib.request.Request(source, headers={"User-Agent": "iptv-api-config-upgrade"})
        with urllib.request.urlopen(req, timeout=60) as resp:
            return resp.read().decode("utf-8")
    return Path(source).read_text(encoding="utf-8")


def parse_alias(text: str) -> "OrderedDict[str, list]":
    entries: "OrderedDict[str, list]" = OrderedDict()
    for raw in text.splitlines():
        s = raw.strip()
        if not s or s.startswith("#"):
            continue
        parts = [p.strip() for p in s.split(",") if p.strip() != ""]
        if not parts:
            continue
        main, aliases = parts[0], parts[1:]
        if main in entries:
            for alias in aliases:
                if alias not in entries[main]:
                    entries[main].append(alias)
        else:
            entries[main] = aliases
    return entries


def norm(name: str) -> str:
    s = name.lower()
    s = re.sub(r"[\s\-_·•．.]+/", "", s)
    return s.replace("＋", "+")


def main_candidates(name: str) -> list:
    """Normalised keys used to find an upstream main with a different spelling."""
    cands = [norm(name)]
    upper = name.upper()
    if upper.startswith("CCTV-"):
        rest = name[5:]
        cands += [norm(rest), norm("CCTV" + rest), norm("CCTV-" + rest)]
    if upper.startswith("CCTV"):
        rest = name[4:].lstrip("-")
        if rest:
            cands.append(norm(rest))
    return list(dict.fromkeys(c for c in cands if c))


def merge_aliases(base: list, extra: list) -> list:
    out = list(base)
    seen = set(out)
    base_has_regex = any(x.startswith("re:") for x in out)
    for alias in extra:
        if alias in seen:
            continue
        if alias.startswith("re:") and base_has_regex:
            continue
        out.append(alias)
        seen.add(alias)
    return out


def build_alias(upstream_text: str, local_text: str) -> str:
    upstream = parse_alias(upstream_text)
    local = parse_alias(local_text)

    norm_index = defaultdict(list)
    for main in upstream:
        norm_index[norm(main)].append(main)

    out = []
    # 保留上游的说明头
    for line in upstream_text.splitlines()[:8]:
        if line.startswith("#"):
            out.append(line)
    out.append("#")
    out.append(f"# ── 2027-01-02 升级：以上游 Guovin/iptv-api v{UPSTREAM_REF} 的 config/alias.txt 为基础，"
               "合并本仓库原有自定义别名（含主名写法不同的条目，如 CCTV-怀旧剧场 ↔ 怀旧剧场）──")
    out.append(f"# 上游条目 {len(upstream)} 个 / 别名 {sum(len(v) for v in upstream.values())} 个；"
               "其余为本仓库自定义或主名写法不同的条目，见文末“本仓库自定义补充”")
    out.append("")

    merged_common = 0
    for main, aliases in upstream.items():
        if main in local:
            aliases = merge_aliases(aliases, local[main])
            merged_common += 1
        out.append(",".join([main] + aliases))

    out.append("")
    out.append("# ── 本仓库自定义补充（上游未收录或主名写法不同的频道）──")
    custom = 0
    fuzzy = 0
    for main, aliases in local.items():
        if main in upstream:
            continue
        base = []
        matched = None
        for cand in main_candidates(main):
            hits = norm_index.get(cand, [])
            if len(hits) == 1:
                matched = hits[0]
                break
        if matched is not None:
            base = upstream[matched]
            fuzzy += 1
        merged = merge_aliases(base, aliases)
        out.append(",".join([main] + merged))
        custom += 1

    print(f"alias.txt: upstream={len(upstream)} local={len(local)} "
          f"merged_into_upstream_lines={merged_common} custom_lines={custom} (fuzzy={fuzzy})")
    return "\n".join(out) + "\n"


def update_demo(text: str) -> str:
    lines = text.splitlines()

    def demo_names():
        names = set()
        for line in lines:
            s = line.strip()
            if s and not s.startswith("#") and not s.endswith(",#genre#"):
                names.add(s)
        return names

    existing = demo_names()
    for genre, additions in DEMO_ADDITIONS.items():
        header = genre + ",#genre#"
        start = next((i for i, l in enumerate(lines) if l.strip() == header), None)
        if start is None:
            print(f"demo.txt: genre not found, skipped: {genre}")
            continue
        end = len(lines)
        for j in range(start + 1, len(lines)):
            if lines[j].strip().endswith(",#genre#"):
                end = j
                break
        insert_at = end
        while insert_at > start + 1 and lines[insert_at - 1].strip() == "":
            insert_at -= 1
        new_names = [n for n in additions if n not in existing]
        if not new_names:
            continue
        block = ["# 2027-01-02 新增：上游别名库覆盖较好（>= 6 个别名）且此前缺失的频道"] + new_names
        lines[insert_at:insert_at] = block
        existing.update(new_names)
        print(f"demo.txt: +{len(new_names)} channels -> {genre}")
    return "\n".join(lines) + "\n"


def main() -> None:
    alias_path = ROOT / "config" / "alias.txt"
    demo_path = ROOT / "config" / "demo.txt"

    upstream_text = load_text(UPSTREAM_ALIAS_URL)
    local_alias_text = alias_path.read_text(encoding="utf-8")
    alias_path.write_text(build_alias(upstream_text, local_alias_text), encoding="utf-8")

    demo_text = demo_path.read_text(encoding="utf-8")
    demo_path.write_text(update_demo(demo_text), encoding="utf-8")


if __name__ == "__main__":
    main()
