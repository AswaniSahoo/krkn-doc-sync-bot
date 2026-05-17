# krkn-doc-sync

Automated documentation drift detection and sync for [krkn-chaos](https://github.com/krkn-chaos) projects.

Parses upstream source files (`krknctl-input.json`, `env.sh`) from [krkn-hub](https://github.com/krkn-chaos/krkn-hub) and detects documentation drift against the [krkn-chaos/website](https://github.com/krkn-chaos/website) Hugo/Docsy site.

## What it does

1. **Change Classification** - Detects new, modified, and removed parameters by comparing upstream `krknctl-input.json` against existing website docs
2. **Doc Generation** - Generates Hugo-compatible `_tab-krknctl.md` and `_tab-krkn-hub.md` files matching the website's existing conventions (parameter tables, podman/docker commands, shortcodes)
3. **Drift Detection** - Diffs generated docs against existing website content and reports parameter-level differences
4. **New Scenario Detection** - Identifies upstream scenarios that have no corresponding documentation

## Usage

```bash
# Install
pip install -e .

# Run against local clones
krkn-doc-sync \
  --hub-dir /path/to/krkn-hub \
  --website-dir /path/to/krkn-chaos-website

# Check a specific scenario
krkn-doc-sync \
  --hub-dir /path/to/krkn-hub \
  --website-dir /path/to/krkn-chaos-website \
  --scenario pod-scenarios

# Generate updated docs to a directory
krkn-doc-sync \
  --hub-dir /path/to/krkn-hub \
  --website-dir /path/to/krkn-chaos-website \
  --output-dir ./generated-docs
```

## Sample Output

```
krkn-doc-sync v0.1.0
Checking 26 scenarios for documentation drift...

NEW SCENARIOS (no documentation exists)
  [new_scenario] application-outages
  [new_scenario] http-load
  [new_scenario] node-interface-down
  ...

=== pod-scenarios ===
krknctl tab: DRIFT DETECTED
Parameter differences detected:
  ~ MODIFIED: namespace
    upstream: Targeted namespace in the cluster ( supports regex )
    docs:     Targeted namespace in the cluster
  ~ MODIFIED: exclude-label
    upstream: Label for excluding one or more pods from chaos
    docs:     Pods matching this label will be excluded...

SUMMARY: 26 drifted, 0 in sync, 12 undocumented scenarios
```

## Architecture

```
Upstream PR merged (krkn-hub)
        |
        v
[Change Classifier] - parse krknctl-input.json + env.sh
        |
        v
[Doc Generator] - generate _tab-krknctl.md + _tab-krkn-hub.md
        |
        v
[Drift Detector] - diff against existing website docs
        |
        v
[Report / Draft PR] - parameter-level diff report
```

This PoC implements the core detection and generation pipeline. The full bot (GitHub Action trigger, LLM-assisted generation for `_index.md` narrative content, and review comment interaction) is the scope of the LFX mentorship project ([krkn-chaos/website#320](https://github.com/krkn-chaos/website/issues/320)).

## Tests

```bash
pip install pytest
python -m pytest tests/ -v
```

22 tests covering change classification, parameter parsing, doc generation, and drift detection.

## Related

- [krkn-chaos/website#320](https://github.com/krkn-chaos/website/issues/320) - Automated Documentation Sync Bot for Krkn-Chaos Projects
- [krkn-chaos/website](https://github.com/krkn-chaos/website) - Hugo/Docsy documentation site
- [krkn-chaos/krkn-hub](https://github.com/krkn-chaos/krkn-hub) - Upstream scenario definitions
