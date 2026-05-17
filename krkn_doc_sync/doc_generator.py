"""Generate Hugo-compatible documentation from upstream source files."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from .change_classifier import parse_krknctl_input, parse_env_sh


@dataclass
class GeneratedDocs:
    scenario: str
    tab_krknctl: str
    tab_krkn_hub: str
    diff_report: str


def generate_krknctl_tab(params: list[dict[str, str]], scenario_slug: str) -> str:
    lines: list[str] = []
    lines.append(f"```bash")
    lines.append(f"krknctl run {scenario_slug} [--<parameter> <value>]")
    lines.append(f"```")
    lines.append("")
    lines.append(
        'Can also set any global variable listed [here](../all-scenario-env-krknctl.md)'
    )
    lines.append("")
    lines.append("")
    lines.append("Scenario specific parameters:")
    lines.append(
        "| Parameter      | Description    | Type      | Required |  Default |"
    )
    lines.append(
        "| ----------------------- | ----------------------    "
        "| ----------------  | :------: | ------------------------------------ |"
    )

    for p in params:
        name = p.get("name", "")
        desc = p.get("description", "")
        ptype = p.get("type", "string")
        required = "Yes" if p.get("required", "false").lower() == "true" else "No"
        default = p.get("default", "")
        lines.append(f"`--{name}` | {desc} | {ptype} | {required} | {default}")

    lines.append("")
    lines.append("To see all available scenario options")
    lines.append("```bash")
    lines.append(f"krknctl run {scenario_slug} --help")
    lines.append("```")

    return "\n".join(lines)


def generate_krkn_hub_tab(
    params: list[dict[str, str]],
    scenario_slug: str,
    env_defaults: dict[str, str] | None = None,
) -> str:
    lines: list[str] = []
    lines.append(
        f"This scenario can be run using the krkn-hub container image."
    )
    lines.append("")
    lines.append("#### Run")
    lines.append("")
    lines.append(
        'If enabling [Cerberus](/docs/cerberus/) to monitor the cluster and '
        'pass/fail the scenario post chaos, refer [docs](/docs/cerberus/). '
        'Make sure to start it before injecting the chaos and set '
        '`CERBERUS_ENABLED` environment variable for the chaos injection '
        'container to autoconnect.'
    )
    lines.append("")
    lines.append("```bash")
    lines.append("$ podman run \\")
    lines.append("  --name=<container_name> \\")
    lines.append("  --net=host \\")
    lines.append("  --pull=always \\")
    lines.append("  --env-host=true \\")
    lines.append(
        "  -v <path-to-kube-config>:/home/krkn/.kube/config:Z \\"
    )
    lines.append(
        f"  -d containers.krkn-chaos.dev/krkn-chaos/krkn-hub:{scenario_slug}"
    )
    lines.append(
        "$ podman logs -f <container_name or container_id> # Streams Kraken logs"
    )
    lines.append("```")
    lines.append("")
    lines.append("#### Supported parameters")
    lines.append("")
    lines.append(
        "The following environment variables can be set on the host running "
        "the container to tweak the scenario/faults being injected:"
    )
    lines.append("")
    lines.append(
        'See list of variables that apply to all scenarios '
        '[here](/docs/scenarios/all-scenario-env.md) that can be used/set '
        'in addition to these scenario specific variables'
    )
    lines.append("")
    lines.append(
        "Parameter               | Description"
        "                                                           "
        "| Type | Default"
    )
    lines.append(
        "----------------------- | -----------------------------------------------------------------"
        "     | ---- | ------------------------------------ |"
    )

    for p in params:
        var_name = p.get("variable", p.get("name", "").upper().replace("-", "_"))
        desc = p.get("description", "")
        ptype = p.get("type", "string")
        default = p.get("default", "")
        if env_defaults and var_name in env_defaults:
            default = env_defaults[var_name]
        lines.append(f"{var_name}               | {desc} | {ptype} | {default}")

    return "\n".join(lines)


def diff_docs(
    generated_content: str, existing_path: Path
) -> tuple[bool, str]:
    if not existing_path.exists():
        return True, "File does not exist — new documentation needed"

    existing = existing_path.read_text(encoding="utf-8")

    gen_params = _extract_table_params(generated_content)
    existing_params = _extract_table_params(existing)

    if gen_params == existing_params:
        return False, "No parameter differences detected"

    report_lines = ["Parameter differences detected:"]
    all_names = set(gen_params) | set(existing_params)
    for name in sorted(all_names):
        if name not in existing_params:
            report_lines.append(f"  + NEW: {name}")
        elif name not in gen_params:
            report_lines.append(f"  - REMOVED: {name}")
        elif gen_params[name] != existing_params[name]:
            report_lines.append(f"  ~ MODIFIED: {name}")
            report_lines.append(f"    upstream: {gen_params[name]}")
            report_lines.append(f"    docs:     {existing_params[name]}")

    return True, "\n".join(report_lines)


def _extract_table_params(content: str) -> dict[str, str]:
    params: dict[str, str] = {}
    in_table = False
    for line in content.splitlines():
        stripped = line.strip()
        if "|" in stripped and ("Parameter" in stripped or "Description" in stripped):
            in_table = True
            continue
        if in_table and stripped.startswith("---"):
            continue
        if in_table and "|" in stripped:
            cols = [c.strip().strip("`").strip("-") for c in stripped.split("|")]
            cols = [c for c in cols if c]
            if len(cols) >= 2:
                params[cols[0]] = stripped
        elif in_table and not stripped:
            in_table = False
    return params


def sync_scenario(
    scenario_slug: str,
    hub_dir: Path,
    website_content_dir: Path,
) -> GeneratedDocs | None:
    krknctl_file = hub_dir / scenario_slug / "krknctl-input.json"
    env_file = hub_dir / scenario_slug / "env.sh"

    if not krknctl_file.exists():
        return None

    params = parse_krknctl_input(krknctl_file)
    env_defaults = parse_env_sh(env_file) if env_file.exists() else None

    tab_krknctl = generate_krknctl_tab(params, scenario_slug)
    tab_krkn_hub = generate_krkn_hub_tab(params, scenario_slug, env_defaults)

    from .change_classifier import SCENARIO_TO_DOCS
    docs_name = SCENARIO_TO_DOCS.get(scenario_slug, scenario_slug)
    docs_dir = website_content_dir / "docs" / "scenarios" / docs_name

    has_krknctl_diff, krknctl_report = diff_docs(
        tab_krknctl, docs_dir / "_tab-krknctl.md"
    )
    has_hub_diff, hub_report = diff_docs(
        tab_krkn_hub, docs_dir / "_tab-krkn-hub.md"
    )

    diff_report = f"=== {scenario_slug} ===\n"
    diff_report += f"krknctl tab: {'DRIFT DETECTED' if has_krknctl_diff else 'IN SYNC'}\n"
    diff_report += f"{krknctl_report}\n\n"
    diff_report += f"krkn-hub tab: {'DRIFT DETECTED' if has_hub_diff else 'IN SYNC'}\n"
    diff_report += f"{hub_report}\n"

    return GeneratedDocs(
        scenario=scenario_slug,
        tab_krknctl=tab_krknctl,
        tab_krkn_hub=tab_krkn_hub,
        diff_report=diff_report,
    )
