<!--
If not stated otherwise in this file or this component's LICENSE file the
following copyright and licenses apply:

Copyright 2026 RDK Management

Licensed under the Apache License, Version 2.0 (the "License");
you may not use this file except in compliance with the License.
You may obtain a copy of the License at

http://www.apache.org/licenses/LICENSE-2.0

Unless required by applicable law or agreed to in writing, software
distributed under the License is distributed on an "AS IS" BASIS,
WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
See the License for the specific language governing permissions and
limitations under the License.
-->

# AGENTS.md

Guidance for agents working on ut-raft itself. To write or run tests with ut-raft, load the skill in `skills/ut-raft/` instead.

## Technical debt and test gaps

- Don't leave technical debt. Fix what you find in the code you touch. If it's too big for this change, raise an issue for it before you finish and link it in the PR.
- Every bug is a test gap. Before fixing a bug, write a test that fails because of it, at the lowest level that can catch it, then fix the bug and keep the test. If the bug crossed a boundary no test exercises (for example a client calling a server), add a test at that boundary. If the jig can't show the fault, extend the jig first.
- New code brings new tests and coverage in the same change.
- Interface first: a change that needs a new or changed interface waits until the interface is upgraded and its tests are updated.
- The Brick Model test strategy is the source of truth: https://github.com/rdkcentral/rdk-halif-aidl/wiki/Whitepaper:-Test-strategy-in-the-Brick-Model-%E2%80%94-a-failure-becomes-a-brick-test

## What it is

ut-raft is a python_raft plugin that drives ut-core test binaries on a device through a console session. It is installed as `framework/plugins/ut_raft/` inside python_raft, so its modules import from `framework.core` and `framework.plugins.ut_raft`; they run only inside a python_raft checkout.

## Layout

- `utSuiteNavigator.py`: menu navigation (`utCFramework`, `UTSuiteNavigatorClass`).
- `utHelper.py`: `utHelperClass`, the test base class. `__init__.py` exports only this.
- `configRead.py`, `utYamlLoader.py`, `utBaseUtils.py`, `utPlayer.py`, `interactiveShell.py`, `utUserResponse.py`: support modules.
- `configs/utPlayerConfig.yml`: per-vendor GStreamer profiles.
- `controlCommands/`: YAML command templates for vcomponent control; see its README.
- `examples/`: example suite YAML and `host/install.sh` (clones python_raft and ut-raft, sets up a venv).
- `skills/ut-raft/`: the usage skill (`SKILL.md`) and `reference.md`. Keep it true to the code when you change a class, method or config key.

## Setup and checks

- Install: `pip install -r requirements.txt` (pexpect; PyYAML is imported but not listed), inside a python_raft checkout with ut-raft under `framework/plugins/ut_raft/`. `examples/host/install.sh` sets this up.
- There is no test suite and no linter configuration in this repo. A change is checked by `python3 -m py_compile` on the files touched, plus a run against a python_raft checkout where it applies. Say so in the PR rather than claiming tests passed.

## Workflow

- Raise an issue first, then branch from `develop` as `feature/<issue>-<synopsis>` (or `bugfix/...`).
- Open the PR into `develop`, referencing the issue. `main` holds releases only.
- Commit subjects follow the 50/72 rule: `<Verb> #<n>: <what>`, at most 50 characters.
