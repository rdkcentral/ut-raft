# ut-raft reference

> Detail behind `SKILL.md`: modules, methods, config formats and a worked flow. Checked against the code on the branch.

## 1. Purpose

ut-raft is a Python plugin that bridges **ut-core** (C/C++ unit-test binaries running on embedded devices) and **python_raft** (the Python-based Rapid Application For Test automation framework). It lives inside the python_raft plugin directory at `framework/plugins/ut_raft/` and provides the machinery to:

- Launch a ut-core test binary on a remote device over a console session (serial or SSH).
- Navigate the CUnit interactive text menus that ut-core presents (GTest menu keys exist in `select()`, but the navigator class only builds the CUnit driver).
- Select and run individual suites or test cases by name.
- Feed prompted input values (lists, direct values, Y/N user responses) into interactive L3 tests.
- Collect pass/fail results by parsing the CUnit/GTest "Run Summary" output.
- Transfer files to/from the device (SCP, SFTP, rsync) and manage media playback for AV tests.

## 2. Dependency Chain

```
python_raft (test-runner host)
    |
    +-- ut-raft (this repo -- Python plugin inside python_raft)
    |       |
    |       +-- consoleInterface (from python_raft framework.core)
    |       +-- testController   (from python_raft framework.core)
    |       +-- logModule        (from python_raft framework.core)
    |       +-- outboundClient   (from python_raft framework.core)
    |
    +----> [console session: serial / SSH] ----> Device Under Test (DUT)
                                                    |
                                                    +-- ut-core test binary
                                                          (CUnit interactive menu)
```

- **python_raft** provides device management, session handling, logging, and the test-runner entry point.
- **ut-raft** is installed as a python_raft plugin; test scripts import from `framework.plugins.ut_raft`. Its modules import `framework.core`, so they cannot be imported outside a python_raft checkout.
- **ut-core** is the C/C++ test framework on the device that presents interactive text menus over the console.

## 3. Repository Layout

```
ut-raft/
  __init__.py                 # Exposes utHelperClass
  utSuiteNavigator.py         # Menu navigation (utCFramework + UTSuiteNavigatorClass)
  utHelper.py                 # Test helper extending python_raft testController
  configRead.py               # YAML config loader with dot-notation access
  utYamlLoader.py             # YAML loader with !include support (used by configRead)
  utBaseUtils.py              # File-transfer and device utilities
  utPlayer.py                 # GStreamer media-player control
  interactiveShell.py         # Local pexpect-based shell (consoleInterface impl)
  utUserResponse.py           # Y/N user-prompt helper
  requirements.txt            # pexpect==4.9.0 (PyYAML is imported too but not listed)
  configs/
    utPlayerConfig.yml        # Per-vendor GStreamer player profiles
  controlCommands/            # YAML command templates for vcomponent control (README.md inside)
  examples/
    example_ut_suite.yml      # Example suite config (dsAudio)
    example_ut_menu_navigator.yml  # Different shape (control.menu.groups); no code in this repo reads it
    host/
      install.sh              # Clones python_raft + ut-raft, sets up venv
      activate_venv.sh        # Activates the Python virtual environment
```

## 4. Module Reference

### 4.1 utSuiteNavigator.py

This is the core module. It contains two classes.

#### 4.1.1 utCFramework

Low-level driver that talks directly to a CUnit/GTest interactive menu over a `consoleInterface` session.

| Method | Signature | Description |
|--------|-----------|-------------|
| `__init__` | `(session: consoleInterface, log: logModule = None)` | Stores session, sets CUnit prompt patterns (`"command: "` and `") : "`), creates a `utUserResponse`. |
| `start` | `(command: str) -> str` | Writes the launch command (e.g., `./run.sh -p profile.yaml`), reads until the `command:` prompt, returns output. |
| `stop` | `() -> str` | Sends `q` to quit the menu, reads until `#`. |
| `select` | `(suite_name, test_name=None, promptWithAnswers=None, timeout=10, is_cunit=True) -> str \| None` | Navigates to a suite and optionally a specific test. Sends `x`/`m` (CUnit/GTest) then `u` to reach top menu, `s` to list suites, picks by index, then either `r` (run all) or `s` again to pick a specific test. Handles interactive prompts via `inputPrompts()`. Returns `None` if the suite is not in the menu; raises `ValueError` if the test is not in the suite. |
| `inputPrompts` | `(promptsWithAnswers: list) -> str` | Waits for each pair's `query` text, then answers. Raises `ValueError` if a `list` item is not in the menu. For `query_type: "list"`, finds the index in the menu output. For `query_type: "direct"`, sends the value directly. For `input: "user_prompt"`, asks the human operator via `utUserResponse.getUserYN()`, but the bool it gets cannot be written by python_raft's SSH or serial session, so the answer is never sent and the test stalls at the prompt ([#112](https://github.com/rdkcentral/ut-raft/issues/112)). Each wait uses the session's default 10 s timeout and returns whatever it read without raising, so a `query` that never appears (wrong text, or an unlisted prompt first) costs 10 s and the answer lands on the wrong prompt. |
| `find_index_in_output` | `(output: str, target_name: str) -> int or None` | Regex-searches for `<number>. [target_name]` pattern in menu output, returns the number. |
| `collect_results` | `(output: str, gtest: bool = False) -> bool, "SKIPPED" or None` | Parses CUnit or GTest "Run Summary" tables. Returns `True` if zero failures, `False` if failures found, `None` if output format is unexpected. With `gtest=True` it can also return the string `"SKIPPED"` (nothing failed and some tests were skipped); the CUnit path never does. |

**CUnit menu navigation sequence:**
```
command: x        (return to top -- CUnit)
command: u        (go up)
command: s        (list suites)
  1. [Suite A]
  2. [Suite B]
) : 2             (select suite by index)
command: s        (list tests in suite)
  1. [Test 1]
  2. [Test 2]
) : 1             (select test by index)
... test runs ... prompts may appear ...
command:          (back at prompt when done)
```

For GTest menus, `m` is sent instead of `x` to return to the top menu.

#### 4.1.2 UTSuiteNavigatorClass

Higher-level navigator that combines config validation with `utCFramework`.

| Method | Signature | Description |
|--------|-----------|-------------|
| `__init__` | `(config: str, startKey: str, session: consoleInterface, log: logModule = None)` | Loads YAML config via `ConfigRead`, selects framework type (`UT-C` or `C` -> `utCFramework`). Any other type is logged as an error and leaves `self.framework` unset, so `start()` and `select()` then raise `AttributeError`. Passing a `log` raises `AttributeError` in the constructor (`self.log` is only set when `log` is `None`), so pass no `log` ([#105](https://github.com/rdkcentral/ut-raft/issues/105)). |
| `start` | `() -> None` | Reads the `execute` command from config and calls `framework.start()`. Returns nothing: a binary that does not reach the `command:` prompt is only logged, and the next `select()` then returns `None`. |
| `stop` | `() -> None` | Delegates to `framework.stop()`. |
| `select` | `(suite_name, test_name=None, promptWithAnswers=None, timeout=10, is_cunit=True) -> str \| None` | Looks the test name up in the config's suite lists and only logs an info message if it is absent (it does not raise or stop), then delegates to `framework.select()`. |
| `collect_results` | `(output: str, gtest: bool = False) -> bool, "SKIPPED" or None` | Delegates to `framework.collect_results()`. |
| `run` | `(suite_name, test_name=None) -> bool` | Intended as `start()`, `select()`, `collect_results()` in one call, but it calls `self.framework.start()` without the command, which raises `TypeError`. Call `start()` and `select()` yourself. |

### 4.2 utHelper.py

Extends `testController` from python_raft. This is the base class that HAL test scripts typically inherit from.

| Method | Signature | Description |
|--------|-----------|-------------|
| `__init__` | `(testName: str, qcId: str, log: logModule = None)` | Calls `super().__init__()`, creates a `utBaseUtils` instance as `self.baseUtils`. |
| `waitForBoot` | `() -> bool` | Pings the DUT and logs a step; always returns `True`, even if the ping failed. |
| `reboot` | `(commandLine: bool = False) -> bool` | Reboots DUT via the `reboot` shell command, or `powerControl.reboot()` when `commandLine` is false. |
| `writeCommands` | `(commands: str, session=None, logOutput=True) -> str` | Splits multi-line string into individual commands, sends each, logs output. |
| `writeCommandsOnPrompt` | `(commands: str, prompt=None, session=None) -> str` | Takes one string of commands, one per line (the type hint says `list`, but it calls `commands.splitlines()`), and waits for the prompt between each. Uses device's configured prompt if none given. |
| `createDirectoryOnDevice` | `(dirPath: str, device="dut")` | Runs `mkdir` on the target device. |
| `copyFolder` | `(sourcePath, destinationPath, session=None)` | Runs `cp -r` on the target device. |
| `changeFolderPermission` | `(permission, path, session=None)` | Runs `chmod` on the target device. |
| `copyFileFromHost` | `(sourcePath, destinationPath, targetDevice="dut", use_sftp=False) -> str` | Copies a file from host to device via SCP or SFTP. |
| `downloadToDevice` | `(urls: list, target_directory: str, device="dut", use_sftp=False)` | Downloads files via `outboundClient`, then copies to device. |
| `deleteFromDevice` | `(files: list, device="dut", logOutput=True)` | Runs `rm -rf` for each file path. |
| `catFile` | `(filePath, prompt=None, session=None) -> str` | Reads a file on the device using `cat`. |
| `saveLogForAnalysis` | `(inputLog: list, filename: str)` | Writes log lines to a local file. |
| `dump_stepResults` | `(input_file, output_file)` | Parses STEP_RESULT lines from a log file and writes a CSV summary. |
| `testEndFunction` | `(powerOff=True) -> bool` | Cleanup override: calls the parent with `False` whatever `powerOff` is, then writes `step_summery.csv` (sic) beside the log. |
| `isStringInList` | `(string, searchList) -> bool` | Simple substring search across a list. |

### 4.3 configRead.py

`ConfigRead` loads YAML data (from a file path, a YAML string, or a dict) and exposes values via dot-notation attribute access.

| Method | Signature | Description |
|--------|-----------|-------------|
| `__init__` | `(data=None, start_key=None)` | `data` is a file path, a YAML string or a dict. Only a file path goes through `UtYamlLoader` (see 4.8), so `!include` works only when loading from a file; a YAML string fails today with `NameError` because `configRead.py` does not import `yaml` ([#109](https://github.com/rdkcentral/ut-raft/issues/109)), and a dict is used as it is. Optionally scopes to a sub-key. Sets `self.fields` (dict) and creates nested `ConfigRead` attributes. Numeric YAML keys are prefixed with `_` (e.g., key `0` becomes `._0`). A `start_key` that is missing from the data raises `ValueError`. |
| `get` | `(field_path: str = None)` | Dot-separated path lookup (e.g., `"test.suites"`). Supports integer indices for lists. Returns `None` if not found. |
| `fields` | attribute | Raw dict of the loaded YAML data at the current scope. |

**Access patterns:**
```python
config = ConfigRead("path/to/config.yml", "dsAudio")
config.description          # "dsAudio Device Settings testing profile for UT"
config.test.execute         # "cd bin;./run.sh"
config.test.type            # "UT-C"
config.fields['test']['suites'][0]['name']  # "L1 dsAudio - Sink"
```

### 4.4 utBaseUtils.py

Utility class for file transfer and remote device operations.

| Method | Signature | Description |
|--------|-----------|-------------|
| `scpCopy` | `(session, sourcePath, destinationPath, isRemoteSource=False) -> str` | SCP file transfer between host and device, forcing the legacy protocol (`scp -O`) and adding `-r` for a local directory. Direction controlled by `isRemoteSource`. Raises `RuntimeError` when scp exits non-zero. |
| `sftpCopy` | `(session, sourcePath, destinationPath) -> str` | SFTP upload via Paramiko with 3 retries. |
| `rsync` | `(session, sourcePath, destinationPath) -> str` | rsync over SSH; falls back to SCP per file if rsync is unavailable on the device. Needs an `ssh` session. |
| `untar` | `(session, tar_gz_path, extract_path) -> bool` | Extracts a .tar.gz on the remote device. Needs an `ssh` session. |
| `change_directory` | `(session, directory_path) -> bool` | `cd` on remote device with verification. |
| `restart_process_by_name` | `(session, process_name, binary_dir="/usr/bin") -> bool` | Kills (`pkill -f`) and restarts a named process on the device. Needs an `ssh` session. |

### 4.5 utPlayer.py

Controls GStreamer media playback on the device for AV testing scenarios.

| Method | Signature | Description |
|--------|-----------|-------------|
| `__init__` | `(session, vendor: str, log=None)` | Loads vendor-specific player config from `configs/utPlayerConfig.yml`. Runs prerequisite commands (env vars, westeros init, etc.). |
| `setMixerInput` | `(mixer_input: MixerInputTypes)` | Selects primary or secondary audio mixer input configuration. |
| `play` | `(streamFile: str)` | Launches `gst-play-1.0` with vendor-specific flags and mixer config. |
| `stop` | `()` | Sends the stop command (typically Ctrl-C `\x03`). |

`MixerInputTypes` enum: `MIXER_INPUT_PRIMARY` (1), `MIXER_INPUT_SECONDARY` (2).

### 4.6 interactiveShell.py

`InteractiveShell` implements `consoleInterface` using `pexpect` to spawn a local `/bin/bash` process. Used for local/host-side commands; also imported by `utHelper.py`, `utBaseUtils.py` and `utPlayer.py`. It cannot stand in for a device session under the navigator: its `read_until` takes no timeout, and `utCFramework.select()` passes one, which raises `TypeError` ([#113](https://github.com/rdkcentral/ut-raft/issues/113)).

| Method | Signature | Description |
|--------|-----------|-------------|
| `open` | `() -> str` | Spawns bash via pexpect, waits for prompt. |
| `write` | `(command: str)` | Sends a command line (with newline). |
| `read_until` | `(message: str) -> str` | Blocks until the literal text appears in output (the message is regex-escaped; 10s timeout, 2 attempts). |
| `read_all` | `() -> str` | Non-blocking read of all available output (1s timeout). |
| `close` | `()` | Terminates the shell process. |

### 4.7 utUserResponse.py

| Method | Signature | Description |
|--------|-----------|-------------|
| `getUserYN` | `(query="Please Enter Y or N :") -> bool` | Prompts the human operator for Y/N input via `input()`. Returns `True` for Y, `False` for N. Loops on invalid input. |

Used during L3 interactive tests when the test binary asks a question that requires a human judgment call (e.g., "Did you hear audio? Y/N").

### 4.8 utYamlLoader.py

`UtYamlLoader` (a `yaml.SafeLoader` subclass) is what `ConfigRead` uses to read YAML files.

| Method | Signature | Description |
|--------|-----------|-------------|
| `safe_load` | `(filename) -> data` | Classmethod. Loads a YAML file and resolves includes. |
| `safe_dump` | `(data, **kwargs)` | Static. Dumps data to YAML. |

Features, per its docstring: `include`, `include_0`, `include_1`... keys and `!include` tags pull in other YAML files; includes nest (limit `MAX_INCLUDE_DEPTH = 5`), circular includes are detected, dictionaries merge recursively, and duplicate keys are merged rather than dropped.

### 4.9 controlCommands/

YAML command templates, one per command, grouped by module (`hdmiinput`, `hdmicec`, `deepsleep`...). Host-side controllers patch the parameters and send them to a vcomponent (virtual HAL stub) on the device during L3 tests. `controlCommands/README.md` describes the file structure and how to send one. ut-raft itself does not load them.

## 5. Configuration Format

### 5.1 Suite Configuration (YAML)

Used by `UTSuiteNavigatorClass`. The top-level key is a module name that serves as `startKey`.

```yaml
dsAudio:                              # startKey
    description: "dsAudio testing"
    test:
        execute: "cd bin;./run.sh -p ../profiles/Sink_AudioSettings.yaml"
        type: UT-C                    # "UT-C" or "C" for CUnit, "UT-G" planned for GTest
        suites:
            0:
                name: "L1 dsAudio - Sink"
                tests:                # Optional; omit for suites run as a whole
                    - None
            1:
                name: "L2 dsAudio - Sink"
            2:
                name: "L3 dsAudio - Sink"
                tests:
                    - "Initialize dsAudio"
                    - "Enable Audio Port"
                    - "Terminate dsAudio"
```

Key fields:
- `execute`: Shell command to launch the ut-core binary on the device.
- `type`: Test framework type. `UT-C` / `C` = CUnit-based ut-core. `UT-G` (GTest) is not handled by `UTSuiteNavigatorClass` yet.
- `suites`: Numbered dict of suites. Each has a `name` matching the CUnit suite name and optional `tests` list. The `tests` list is only consulted for an info log; the name must still match the menu text exactly.

### 5.2 Player Configuration (utPlayerConfig.yml)

Per-vendor GStreamer configuration keyed by platform name:

```yaml
amlogic:
  gstreamer:
    prerequisites:              # Shell commands run before playback
      - export XDG_RUNTIME_DIR="/tmp"
      - export WAYLAND_DISPLAY=wayland-0
      - westeros-init &
    play_command: gst-play-1.0
    stop_command: "\x03"        # Ctrl-C
    primary_mixer_input_config: ""
    secondary_mixer_input_config: '--audiosink "amlhalasink direct-mode=0"'
```

Supported vendors in the shipped config: `amlogic`, `realtek`, `mediatek`, `amlogic_polaris`, `vdevice`.

### 5.3 Prompt/Answer Format

For interactive L3 tests, `promptWithAnswers` is a list of dicts:

```python
promptWithAnswers = [
    {
        "query_type": "list",       # Menu selection -- finds index by name
        "query": "Select dsAudio Port:",
        "input": "dsAUDIOPORT_TYPE_SPEAKER"
    },
    {
        "query_type": "direct",     # Direct value entry
        "query": "Select Port Index[0-10]:",
        "input": "0"
    },
    {
        "query_type": "direct",
        "query": "Did you hear audio?",
        "input": "user_prompt"      # Asks the operator; answer not sent yet (#112)
    }
]
```

## 6. Typical Usage Flow

A python_raft test script for a HAL component follows this pattern:

```python
# 1. Test class inherits from utHelperClass (python_raft's testController
#    supplies the test entry point and the device sessions; see python_raft)
class dsAudioL3Test(utHelperClass):
    def __init__(self):
        super().__init__("dsAudioL3", qcId="QC001")

    def testFunction(self):
        # 2. Get the console session to the DUT
        session = self.session  # From python_raft device management

        # 3. Create the suite navigator with a YAML config
        navigator = UTSuiteNavigatorClass(
            config="dsAudio_test_config.yml",
            startKey="dsAudio",
            session=session
        )

        # 4. Start the test binary on the device
        navigator.start()   # Sends the 'execute' command from config

        passed = False
        try:
            # 5. Select and run a specific test (raises ValueError when the
            #    test is not in the suite). List every prompt the test asks,
            #    in order, with its exact text.
            output = navigator.select(
                suite_name="L3 dsAudio - Sink",
                test_name="Enable Audio Port",
                promptWithAnswers=[
                    {"query_type": "list", "query": "Select dsAudio Port:", "input": "dsAUDIOPORT_TYPE_SPEAKER"},
                    {"query_type": "direct", "query": "Select Port Index[0-10]:", "input": "0"}
                ],
                timeout=30
            )

            # 6. Check results (select() returns None when the suite is not
            #    in the menu; None from collect_results is a failure too)
            if output is not None:
                passed = navigator.collect_results(output) is True
        finally:
            # 7. Always record the step (RAFT decides PASSED/FAILED from
            #    recorded steps, not from the return value) and stop the binary.
            self.log.stepResult(passed, "Enable Audio Port")
            navigator.stop()
        return passed
```

## 7. Key Design Patterns

- **Console-driven test execution**: All interaction with the device happens through text-based console I/O. ut-raft reads menu output, parses numbered items with regex, and writes the appropriate index.
- **Plugin architecture**: ut-raft is installed into `python_raft/framework/plugins/ut_raft/`. It imports from `framework.core` (consoleInterface, testController, logModule).
- **Config-as-code**: Suite definitions, player profiles, and prompt sequences are all YAML-driven, allowing test configurations to live alongside test code in HAL test repos.
- **L1/L2/L3 test levels**: L1 = positive/negative unit tests. L2 = functional state tests. L3 = interactive tests requiring human operator input (Y/N judgments, visual/audio verification).
- **Vendor abstraction**: The `utPlayer` and `utPlayerConfig.yml` abstract platform-specific GStreamer setup (Amlogic, Realtek, MediaTek, etc.) behind a common play/stop interface.
