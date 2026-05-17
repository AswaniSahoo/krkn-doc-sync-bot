"""Tests for change classification logic."""

import json
import tempfile
from pathlib import Path

import pytest

from krkn_doc_sync.change_classifier import (
    ChangeType,
    classify_param_changes,
    parse_krknctl_input,
    parse_env_sh,
    detect_new_scenario,
)


@pytest.fixture
def sample_params_v1():
    return [
        {"name": "namespace", "description": "Target namespace", "type": "string",
         "variable": "NAMESPACE", "default": "openshift-.*", "required": "false"},
        {"name": "pod-label", "description": "Pod label selector", "type": "string",
         "variable": "POD_LABEL", "default": "", "required": "false"},
        {"name": "kill-timeout", "description": "Kill timeout in seconds", "type": "number",
         "variable": "KILL_TIMEOUT", "default": "180", "required": "false"},
    ]


@pytest.fixture
def sample_params_v2():
    return [
        {"name": "namespace", "description": "Target namespace (supports regex)", "type": "string",
         "variable": "NAMESPACE", "default": "openshift-.*", "required": "false"},
        {"name": "pod-label", "description": "Pod label selector", "type": "string",
         "variable": "POD_LABEL", "default": "", "required": "false"},
        {"name": "kill-timeout", "description": "Kill timeout in seconds", "type": "number",
         "variable": "KILL_TIMEOUT", "default": "300", "required": "false"},
        {"name": "grace-period", "description": "Grace period before kill", "type": "number",
         "variable": "GRACE_PERIOD", "default": "30", "required": "false"},
    ]


class TestClassifyParamChanges:
    def test_detect_new_param(self, sample_params_v1, sample_params_v2):
        events = classify_param_changes(
            sample_params_v1, sample_params_v2, "pod-scenarios", "krknctl-input.json"
        )
        new_params = [e for e in events if e.change_type == ChangeType.NEW_PARAM]
        assert len(new_params) == 1
        assert new_params[0].details["param"] == "grace-period"

    def test_detect_modified_param(self, sample_params_v1, sample_params_v2):
        events = classify_param_changes(
            sample_params_v1, sample_params_v2, "pod-scenarios", "krknctl-input.json"
        )
        modified = [e for e in events if e.change_type == ChangeType.MODIFIED_PARAM]
        assert len(modified) == 2
        param_names = {e.details["param"] for e in modified}
        assert "kill-timeout" in param_names
        assert "namespace" in param_names

    def test_detect_removed_param(self, sample_params_v1):
        reduced = [p for p in sample_params_v1 if p["name"] != "pod-label"]
        events = classify_param_changes(
            sample_params_v1, reduced, "pod-scenarios", "krknctl-input.json"
        )
        removed = [e for e in events if e.change_type == ChangeType.REMOVED_PARAM]
        assert len(removed) == 1
        assert removed[0].details["param"] == "pod-label"

    def test_no_changes(self, sample_params_v1):
        events = classify_param_changes(
            sample_params_v1, sample_params_v1, "pod-scenarios", "krknctl-input.json"
        )
        assert len(events) == 0

    def test_empty_to_new(self):
        new = [{"name": "timeout", "description": "Timeout", "type": "number",
                "default": "60", "required": "false"}]
        events = classify_param_changes([], new, "test-scenario", "test.json")
        assert len(events) == 1
        assert events[0].change_type == ChangeType.NEW_PARAM


class TestParseKrknctlInput:
    def test_parse_valid_json(self, tmp_path):
        data = [{"name": "test", "description": "A test param", "type": "string",
                 "default": "val", "required": "false"}]
        f = tmp_path / "krknctl-input.json"
        f.write_text(json.dumps(data), encoding="utf-8")
        result = parse_krknctl_input(f)
        assert len(result) == 1
        assert result[0]["name"] == "test"


class TestParseEnvSh:
    def test_parse_env_file(self, tmp_path):
        content = (
            '#!/bin/bash\n'
            'export NAMESPACE=${NAMESPACE:="openshift-.*"}\n'
            'export POD_LABEL=${POD_LABEL:=""}\n'
            'export KILL_TIMEOUT=${KILL_TIMEOUT:=180}\n'
        )
        f = tmp_path / "env.sh"
        f.write_text(content, encoding="utf-8")
        result = parse_env_sh(f)
        assert result["NAMESPACE"] == "openshift-.*"
        assert result["KILL_TIMEOUT"] == "180"


class TestDetectNewScenario:
    def test_detect_undocumented_scenario(self, tmp_path):
        hub = tmp_path / "hub"
        website = tmp_path / "website" / "docs" / "scenarios"
        (hub / "new-scenario").mkdir(parents=True)
        (hub / "new-scenario" / "krknctl-input.json").write_text("[]")
        website.mkdir(parents=True)

        events = detect_new_scenario(hub, tmp_path / "website")
        assert len(events) == 1
        assert events[0].change_type == ChangeType.NEW_SCENARIO
        assert events[0].scenario == "new-scenario"

    def test_no_new_when_docs_exist(self, tmp_path):
        hub = tmp_path / "hub"
        website = tmp_path / "website" / "docs" / "scenarios"
        (hub / "pod-scenarios").mkdir(parents=True)
        (hub / "pod-scenarios" / "krknctl-input.json").write_text("[]")
        (website / "pod-scenario").mkdir(parents=True)

        events = detect_new_scenario(hub, tmp_path / "website")
        assert len(events) == 0
