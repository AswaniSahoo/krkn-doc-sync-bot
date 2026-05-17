"""Classify upstream changes by their documentation impact."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Any


class ChangeType(Enum):
    NEW_PARAM = "new_param"
    REMOVED_PARAM = "removed_param"
    MODIFIED_PARAM = "modified_param"
    NEW_SCENARIO = "new_scenario"
    CLI_FLAG_CHANGE = "cli_flag_change"
    ENV_VAR_CHANGE = "env_var_change"
    NO_DOC_IMPACT = "no_doc_impact"


@dataclass
class ChangeEvent:
    change_type: ChangeType
    scenario: str
    source_file: str
    details: dict[str, Any] = field(default_factory=dict)

    def __str__(self) -> str:
        return f"[{self.change_type.value}] {self.scenario}: {self.details}"


SCENARIO_TO_DOCS: dict[str, str] = {
    "pod-scenarios": "pod-scenario",
    "node-scenarios": "node-scenarios",
    "container-scenarios": "container-scenario",
    "network-chaos": "network-chaos-ng-scenarios",
    "node-cpu-hog": "hog-scenarios",
    "node-memory-hog": "hog-scenarios",
    "node-io-hog": "hog-scenarios",
    "pvc-scenario": "pvc-scenario",
    "zone-outages": "zone-outage-scenarios",
    "power-outages": "power-outage-scenarios",
    "time-scenarios": "time-scenarios",
    "syn-flood": "syn-flood-scenario",
    "kubevirt-outage": "kubevirt-vm-outage-scenario",
    "service-disruption-scenarios": "service-disruption-scenarios",
    "application-outages": "application-outage-scenarios",
    "node-interface-down": "node-interface-down",
}


def parse_krknctl_input(path: Path) -> list[dict[str, str]]:
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def parse_env_sh(path: Path) -> dict[str, str]:
    params: dict[str, str] = {}
    pattern = re.compile(
        r"^export\s+(\w+)=\$\{(\w+):-?=?\"?([^\"}\s]*)\"?\}"
    )
    with open(path, encoding="utf-8") as f:
        for line in f:
            m = pattern.match(line.strip())
            if m:
                params[m.group(1)] = m.group(3)
    return params


def classify_param_changes(
    old_params: list[dict[str, str]],
    new_params: list[dict[str, str]],
    scenario: str,
    source_file: str,
) -> list[ChangeEvent]:
    events: list[ChangeEvent] = []
    old_by_name = {p["name"]: p for p in old_params}
    new_by_name = {p["name"]: p for p in new_params}

    for name in new_by_name:
        if name not in old_by_name:
            events.append(ChangeEvent(
                change_type=ChangeType.NEW_PARAM,
                scenario=scenario,
                source_file=source_file,
                details={"param": name, **new_by_name[name]},
            ))
        else:
            old_p, new_p = old_by_name[name], new_by_name[name]
            diffs = {
                k: {"old": old_p.get(k), "new": new_p.get(k)}
                for k in set(old_p) | set(new_p)
                if old_p.get(k) != new_p.get(k)
            }
            if diffs:
                events.append(ChangeEvent(
                    change_type=ChangeType.MODIFIED_PARAM,
                    scenario=scenario,
                    source_file=source_file,
                    details={"param": name, "changes": diffs},
                ))

    for name in old_by_name:
        if name not in new_by_name:
            events.append(ChangeEvent(
                change_type=ChangeType.REMOVED_PARAM,
                scenario=scenario,
                source_file=source_file,
                details={"param": name},
            ))

    return events


def detect_new_scenario(hub_dir: Path, website_content_dir: Path) -> list[ChangeEvent]:
    events: list[ChangeEvent] = []
    for scenario_dir in hub_dir.iterdir():
        if not scenario_dir.is_dir():
            continue
        krknctl_file = scenario_dir / "krknctl-input.json"
        if not krknctl_file.exists():
            continue
        scenario_name = scenario_dir.name
        docs_name = SCENARIO_TO_DOCS.get(scenario_name, scenario_name)
        docs_dir = website_content_dir / "docs" / "scenarios" / docs_name
        if not docs_dir.exists():
            events.append(ChangeEvent(
                change_type=ChangeType.NEW_SCENARIO,
                scenario=scenario_name,
                source_file=str(krknctl_file),
                details={"expected_docs_dir": str(docs_dir)},
            ))
    return events
