---
name: ut-raft
description: Use when writing or running tests with ut-raft, the python_raft plugin that drives ut-core test binaries (CUnit menus) on a device over a console session.
---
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

# ut-raft

ut-raft is a plugin for python_raft. It lets a Python test start a ut-core test binary on a device (serial or SSH console), walk its interactive CUnit menu, run a suite or one test, answer its prompts, and read pass or fail from the "Run Summary". It also has helpers for copying files to the device and for GStreamer playback. It installs as `framework/plugins/ut_raft/` inside python_raft, and tests import from `framework.plugins.ut_raft`.

## Entry points

- `utHelperClass` (`utHelper.py`): base class for a test script; extends python_raft's `testController` with device file, command and reboot helpers.
- `UTSuiteNavigatorClass` (`utSuiteNavigator.py`): reads a suite YAML, then `start()`, `select()`, `collect_results()`, `stop()`.
- `utCFramework` (`utSuiteNavigator.py`): the low-level menu driver the navigator uses.
- `ConfigRead` (`configRead.py`): YAML loader with dot access (`config.test.execute`); `utYamlLoader.py` adds `!include` support.
- `utBaseUtils` (`utBaseUtils.py`): scp, sftp, rsync, untar, restart a process on the device.
- `utPlayer` (`utPlayer.py`): GStreamer play and stop, with per-vendor profiles.
- `InteractiveShell` (`interactiveShell.py`) and `utUserResponse` (`utUserResponse.py`): local shell session and Y/N operator prompt.

## Typical flow of a test

1. Subclass `utHelperClass` and get the device console session from python_raft.
2. Write the suite YAML: the `execute` command, `type: UT-C`, and the suites (and tests) by their exact ut-core names.
3. Build `UTSuiteNavigatorClass(config, startKey, session)`, then `start()`.
4. `select(suite_name, test_name, promptWithAnswers, timeout)` for each test; it returns the console output.
5. `collect_results(output)` gives `True`, `False`, or `None` when the output has no usable summary (treat `None` as a failure). With `gtest=True` it can also give `"SKIPPED"`.
6. Record the result with `self.log.stepResult(passed, name)` and call `stop()` in a `finally`, so a missing test (`ValueError`) still records a failure and quits the binary. Then let `testEndFunction()` clean up.

Known traps:

- `select()` returns `None` when the suite is not in the menu, and raises `ValueError` when the test is not in the suite.
- `UTSuiteNavigatorClass.run()` raises `TypeError` ([#103](https://github.com/rdkcentral/ut-raft/issues/103)); use `start()` and `select()` yourself.
- Only `UT-C` and `C` types work; any other type, or passing `log=` to the navigator, ends in `AttributeError` ([#105](https://github.com/rdkcentral/ut-raft/issues/105)). Pass the config as a file path: a YAML string fails ([#109](https://github.com/rdkcentral/ut-raft/issues/109)).
- List every prompt a test asks, in order, with its exact text: a missed prompt waits 10 s and the answers shift. `"input": "user_prompt"` is never sent to the device yet ([#112](https://github.com/rdkcentral/ut-raft/issues/112)).
- Drive the navigator with python_raft's SSH or serial session; `InteractiveShell` cannot run `select()` ([#113](https://github.com/rdkcentral/ut-raft/issues/113)).

## Testing well

- Say which level a test belongs at, and split by role: ut-core is the test code that runs on the target (L1 to L3, and the target side of L4); python_raft is host control where a test needs it; ut-raft bridges the two. L5 belongs to the Layer Release Manager at image assembly, not to developers. See ut-core's [3.2 Requirements for building testing suites](https://github.com/rdkcentral/ut-core/wiki/3.2.-Standards:-Requirements-for-building-testing-suites) and the [Brick Model test strategy](https://github.com/rdkcentral/rdk-halif-aidl/wiki/Whitepaper:-Test-strategy-in-the-Brick-Model-%E2%80%94-a-failure-becomes-a-brick-test).
- Name each test as a sentence of what it checks; one behaviour per test.
- Reproduce a bug as a failing test first, then fix it.
- Keep tests deterministic: no fixed ports, no shared temp folders.
- Run suites through xts (see its [skill](https://github.com/rdkcentral/xts_core/tree/develop/skills/xts)) rather than by hand. A repo's own tests get a `test.xts`, laid out as the xts skill says, that passes `xts validate`.
- Projects install raft with `examples/host/install.sh`; see [Guide for Setting up the Python RAFT Testing Suite](https://github.com/rdkcentral/ut-raft/wiki/Guide-for-Setting-up-the-Python-RAFT-Testing-Suite). It does not yet register the `raft` alias or install the skills when xts is present; that waits on python_raft's `raft.xts` ([python_raft #246](https://github.com/rdkcentral/python_raft/issues/246)).

## Which file to read

[reference.md](reference.md) holds the method tables, YAML formats and a full example.

- Driving the menu, prompts and results: sections 4.1, 5.3 and 6.
- Writing the suite YAML or the player profile: section 5.
- Device file transfer and commands: sections 4.2 and 4.4.
- Media playback: sections 4.5 and 5.2.
- Dependencies, install and `controlCommands/`: sections 2, 3 and 4.9.

## Cross-references

- [rdkcentral/xts_core](https://github.com/rdkcentral/xts_core) and its [xts skill](https://github.com/rdkcentral/xts_core/tree/develop/skills/xts): suites are declared per module in `test.xts` and run, listed and validated through xts.
- [rdkcentral/xts_allocator_server](https://github.com/rdkcentral/xts_allocator_server), used through xts_core's allocator client: book a device or rack slot before hardware tests and release it after. The flow is book a slot, run the suite through xts, release the slot.
- [rdkcentral/ut-core](https://github.com/rdkcentral/ut-core): the C/C++ test framework whose binaries ut-raft drives. Its skill is coming (ut-core #271).
- [rdkcentral/python_raft](https://github.com/rdkcentral/python_raft): the framework ut-raft builds on. Its skill is coming (python_raft #245).
