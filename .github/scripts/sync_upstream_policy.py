#!/usr/bin/env python3
"""Conflict policy helpers for .github/workflows/sync-upstream.yml.

After merging Guovin/iptv-api into this repository, the workflow calls this
script to rewrite the three files that carry local customizations:

* main-yml   : take the upstream workflow and re-add the 6-hour schedule
* config-ini : take the upstream config.ini and re-apply local overrides
"""

import pathlib
import sys

# 本仓库当前生效的自定义配置（相对上游 3.1.0 默认值），同步后需要重新套用
CONFIG_OVERRIDES = {
    "open_update_time": "False",
    "open_auto_disable_source": "True",
    "open_history": "False",
    "open_headers": "False",
    "min_resolution": "1920x1080",
    "max_resolution": "7680x4320",
    "speed_test_limit": "30",
    "speed_test_filter_host": "True",
}

SCHEDULE_NEEDLE = "on:\n  workflow_dispatch:\n"
SCHEDULE_REPLACEMENT = (
    "on:\n"
    "  schedule:\n"
    "    # 本仓库是独立仓库（非 fork），每天自动更新 2 次（UTC 00:00 / 12:00，北京时间 08:00 / 20:00）；不需要可删除下面两行\n"
    "    - cron: '0 0,12 * * *'\n"
    "  workflow_dispatch:\n"
)


def apply_main_yml(path: pathlib.Path) -> None:
    text = path.read_text(encoding="utf-8")
    if SCHEDULE_NEEDLE in text:
        path.write_text(
            text.replace(SCHEDULE_NEEDLE, SCHEDULE_REPLACEMENT, 1), encoding="utf-8"
        )
        print("main.yml: upstream version adopted, twice-daily schedule added")
    elif "cron: '0 0,12 * * *'" in text:
        print("main.yml: upstream version adopted, schedule already present")
    else:
        raise SystemExit("Unexpected upstream main.yml structure: cannot add schedule")


def apply_config_ini(path: pathlib.Path) -> None:
    lines = path.read_text(encoding="utf-8").splitlines()
    seen = set()
    out = []
    for line in lines:
        s = line.strip()
        if s and not s.startswith(("#", ";")) and "=" in s:
            key = s.split("=", 1)[0].strip()
            if key in CONFIG_OVERRIDES:
                out.append(f"{key} = {CONFIG_OVERRIDES[key]}")
                seen.add(key)
                continue
        out.append(line)
    missing = sorted(set(CONFIG_OVERRIDES) - seen)
    if missing:
        raise SystemExit(f"config.ini missing expected keys: {missing}")
    path.write_text("\n".join(out) + "\n", encoding="utf-8")
    print(
        "config.ini: upstream version adopted; overrides applied:",
        ", ".join(sorted(seen)),
    )


def main() -> None:
    if len(sys.argv) != 3:
        raise SystemExit("usage: sync_upstream_policy.py <main-yml|config-ini> <path>")
    action, target = sys.argv[1], pathlib.Path(sys.argv[2])
    if action == "main-yml":
        apply_main_yml(target)
    elif action == "config-ini":
        apply_config_ini(target)
    else:
        raise SystemExit(f"unknown action: {action}")


if __name__ == "__main__":
    main()
