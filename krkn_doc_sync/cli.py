"""CLI entry point for krkn-doc-sync bot."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .change_classifier import (
    detect_new_scenario,
    parse_krknctl_input,
    classify_param_changes,
    SCENARIO_TO_DOCS,
)
from .doc_generator import sync_scenario


def main() -> int:
    parser = argparse.ArgumentParser(
        description="krkn-doc-sync: detect documentation drift between "
        "krkn-hub upstream sources and krkn-chaos/website docs"
    )
    parser.add_argument(
        "--hub-dir",
        type=Path,
        required=True,
        help="Path to local krkn-hub repository root",
    )
    parser.add_argument(
        "--website-dir",
        type=Path,
        required=True,
        help="Path to local krkn-chaos/website repository root",
    )
    parser.add_argument(
        "--scenario",
        type=str,
        default=None,
        help="Specific scenario to check (e.g. pod-scenarios). "
        "If omitted, checks all scenarios.",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=None,
        help="Write generated docs to this directory instead of stdout",
    )
    args = parser.parse_args()

    hub_dir: Path = args.hub_dir
    website_content: Path = args.website_dir / "content" / "en"

    if not hub_dir.exists():
        print(f"Error: hub directory not found: {hub_dir}", file=sys.stderr)
        return 1
    if not website_content.exists():
        print(f"Error: website content not found: {website_content}", file=sys.stderr)
        return 1

    scenarios_to_check: list[str] = []
    if args.scenario:
        scenarios_to_check = [args.scenario]
    else:
        for d in hub_dir.iterdir():
            if d.is_dir() and (d / "krknctl-input.json").exists():
                scenarios_to_check.append(d.name)

    print(f"krkn-doc-sync v0.1.0")
    print(f"Checking {len(scenarios_to_check)} scenarios for documentation drift...\n")

    new_scenarios = detect_new_scenario(hub_dir, website_content)
    if new_scenarios:
        print("=" * 60)
        print("NEW SCENARIOS (no documentation exists)")
        print("=" * 60)
        for event in new_scenarios:
            print(f"  {event}")
        print()

    drift_count = 0
    sync_count = 0

    for scenario in sorted(scenarios_to_check):
        result = sync_scenario(scenario, hub_dir, website_content)
        if result is None:
            continue

        if "DRIFT DETECTED" in result.diff_report:
            drift_count += 1
            print(result.diff_report)

            if args.output_dir:
                out = args.output_dir / scenario
                out.mkdir(parents=True, exist_ok=True)
                (out / "_tab-krknctl.md").write_text(
                    result.tab_krknctl, encoding="utf-8"
                )
                (out / "_tab-krkn-hub.md").write_text(
                    result.tab_krkn_hub, encoding="utf-8"
                )
                (out / "drift_report.txt").write_text(
                    result.diff_report, encoding="utf-8"
                )
                print(f"  -> Generated docs written to: {out}\n")
        else:
            sync_count += 1

    print("=" * 60)
    print(f"SUMMARY: {drift_count} drifted, {sync_count} in sync, "
          f"{len(new_scenarios)} undocumented scenarios")
    print("=" * 60)

    return 1 if drift_count > 0 or new_scenarios else 0


if __name__ == "__main__":
    sys.exit(main())
