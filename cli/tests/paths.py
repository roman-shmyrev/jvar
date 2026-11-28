"""Where the test data lives. The same tests run in two layouts:

- the working copy (verify/tests/): full data, including the private recording of registry responses built from
  an unpublished manuscript (never published);
- the published package (site/cli/tests/): public data only — the recorded responses for the control set and the
  demo manuscript, which are also published on the website.
"""
from __future__ import annotations

from pathlib import Path

HERE = Path(__file__).resolve().parent
PUBLIC = (HERE.parent / "examples" / "demo_flawed.md").exists()   # cli/tests next to cli/examples

if PUBLIC:
    DEMO = HERE.parent / "examples" / "demo_flawed.md"
    REGISTRY = HERE / "fixtures" / "registry.json"
    CONTROL = HERE / "fixtures" / "control_set.json"
    LABELED = None
    REPO = None
else:
    REPO = HERE.parents[1]
    DEMO = REPO / "examples" / "demo_flawed.md"
    REGISTRY = HERE / "fixtures" / "registry_full.json"
    CONTROL = REPO / "site" / "tests" / "control_set.json"
    LABELED = HERE / "fixtures" / "labeled_set.json"
