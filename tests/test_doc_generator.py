"""Tests for documentation generation logic."""

import json
from pathlib import Path

import pytest

from krkn_doc_sync.doc_generator import (
    generate_krknctl_tab,
    generate_krkn_hub_tab,
    diff_docs,
    sync_scenario,
)


@pytest.fixture
def sample_params():
    return [
        {"name": "namespace", "description": "Target namespace", "type": "string",
         "variable": "NAMESPACE", "default": "openshift-.*", "required": "false"},
        {"name": "pod-label", "description": "Pod label selector", "type": "string",
         "variable": "POD_LABEL", "default": "", "required": "false"},
        {"name": "disruption-count", "description": "Number of pods to disrupt",
         "type": "number", "variable": "DISRUPTION_COUNT", "default": "1",
         "required": "false"},
    ]


class TestGenerateKrknctlTab:
    def test_contains_command(self, sample_params):
        result = generate_krknctl_tab(sample_params, "pod-scenarios")
        assert "krknctl run pod-scenarios" in result

    def test_contains_all_params(self, sample_params):
        result = generate_krknctl_tab(sample_params, "pod-scenarios")
        assert "`--namespace`" in result
        assert "`--pod-label`" in result
        assert "`--disruption-count`" in result

    def test_contains_table_header(self, sample_params):
        result = generate_krknctl_tab(sample_params, "pod-scenarios")
        assert "| Parameter" in result
        assert "| Description" in result

    def test_contains_help_command(self, sample_params):
        result = generate_krknctl_tab(sample_params, "pod-scenarios")
        assert "krknctl run pod-scenarios --help" in result

    def test_contains_global_vars_link(self, sample_params):
        result = generate_krknctl_tab(sample_params, "pod-scenarios")
        assert "all-scenario-env-krknctl.md" in result


class TestGenerateKrknHubTab:
    def test_contains_podman_command(self, sample_params):
        result = generate_krkn_hub_tab(sample_params, "pod-scenarios")
        assert "podman run" in result
        assert "krkn-hub:pod-scenarios" in result

    def test_contains_env_var_params(self, sample_params):
        result = generate_krkn_hub_tab(sample_params, "pod-scenarios")
        assert "NAMESPACE" in result
        assert "POD_LABEL" in result
        assert "DISRUPTION_COUNT" in result

    def test_contains_cerberus_reference(self, sample_params):
        result = generate_krkn_hub_tab(sample_params, "pod-scenarios")
        assert "Cerberus" in result

    def test_uses_env_defaults(self, sample_params):
        env_defaults = {"NAMESPACE": "kube-system", "DISRUPTION_COUNT": "3"}
        result = generate_krkn_hub_tab(sample_params, "pod-scenarios", env_defaults)
        assert "kube-system" in result


class TestDiffDocs:
    def test_new_file_detected(self, tmp_path):
        nonexistent = tmp_path / "nonexistent.md"
        has_diff, report = diff_docs("some content", nonexistent)
        assert has_diff is True
        assert "does not exist" in report

    def test_identical_content(self, tmp_path):
        content = "| Parameter | Description | Type | Default |\n| --- | --- | --- | --- |\n`--namespace` | Target ns | string | default\n"
        f = tmp_path / "existing.md"
        f.write_text(content, encoding="utf-8")
        has_diff, report = diff_docs(content, f)
        assert has_diff is False

    def test_param_added(self, tmp_path):
        old = "| Parameter | Description |\n| --- | --- |\n`--namespace` | Target ns\n"
        new = "| Parameter | Description |\n| --- | --- |\n`--namespace` | Target ns\n`--timeout` | Timeout val\n"
        f = tmp_path / "existing.md"
        f.write_text(old, encoding="utf-8")
        has_diff, report = diff_docs(new, f)
        assert has_diff is True
        assert "NEW" in report
        assert "timeout" in report


class TestSyncScenario:
    def test_sync_real_scenario(self, tmp_path):
        hub = tmp_path / "hub" / "pod-scenarios"
        hub.mkdir(parents=True)
        params = [
            {"name": "namespace", "description": "Target namespace", "type": "string",
             "variable": "NAMESPACE", "default": "openshift-.*", "required": "false"},
        ]
        (hub / "krknctl-input.json").write_text(json.dumps(params), encoding="utf-8")
        (hub / "env.sh").write_text(
            '#!/bin/bash\nexport NAMESPACE=${NAMESPACE:="openshift-.*"}\n',
            encoding="utf-8",
        )
        website = tmp_path / "website" / "content" / "en"
        (website / "docs" / "scenarios" / "pod-scenario").mkdir(parents=True)

        result = sync_scenario("pod-scenarios", tmp_path / "hub", website)
        assert result is not None
        assert result.scenario == "pod-scenarios"
        assert "krknctl run pod-scenarios" in result.tab_krknctl
        assert "NAMESPACE" in result.tab_krkn_hub
