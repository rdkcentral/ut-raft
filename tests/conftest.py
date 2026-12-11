# If not stated otherwise in this file or this component's LICENSE file the
# following copyright and licenses apply:
#
# Copyright 2026 RDK Management
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
# http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

"""Stand-ins for python_raft so ut-raft's own logic runs with no device.

ut-raft is a python_raft plugin and imports ``framework.core.*``. These
tests do not install python_raft: this file puts small fakes into
``sys.modules`` and maps ``framework.plugins.ut_raft.<x>`` to the
modules in this repo.
"""
import importlib.util
import os
import sys
import types

import pytest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if REPO not in sys.path:
    sys.path.insert(0, REPO)


class FakeLog:
    """logModule stand-in that records what was logged."""
    INFO = 20
    DEBUG = 10

    def __init__(self, name="fake"):
        self.name = name
        self.level = None
        self.messages = []

    def setLevel(self, level):
        self.level = level

    def _add(self, kind, msg):
        self.messages.append((kind, msg))

    def info(self, msg, *a, **k):
        self._add("info", msg)

    def error(self, msg, *a, **k):
        self._add("error", msg)

    def debug(self, msg, *a, **k):
        self._add("debug", msg)

    def step(self, msg, *a, **k):
        self._add("step", msg)

    def stepMessage(self, msg, *a, **k):
        self._add("stepMessage", msg)


class FakeConsole:
    """consoleInterface stand-in."""


class FakeController:
    """testController stand-in; records what testEndFunction was given."""

    def __init__(self, testName, qcId, log=None):
        self.testName = testName
        self.qcId = qcId
        self.log = log
        self.testEndArgs = []

    def testEndFunction(self, powerOff=True):
        self.testEndArgs.append(powerOff)
        return True

    def pingTest(self, device, expected):
        return True


class FakeOutbound:
    pass


class FakeSession:
    """Console session that records writes and replays canned output."""

    def __init__(self, menu_output=""):
        self.writes = []
        self.menu_output = menu_output

    def write(self, text):
        self.writes.append(text)

    def read_until(self, prompt, timeout=10):
        return self.menu_output

    def read_all(self):
        return ""


def _module(name, **attrs):
    mod = types.ModuleType(name)
    mod.__dict__.update(attrs)
    sys.modules[name] = mod
    return mod


def _install_fakes():
    for pkg in ("framework", "framework.core", "framework.core.commandModules",
                "framework.plugins", "framework.plugins.ut_raft"):
        _module(pkg).__path__ = []
    _module("framework.core.logModule", logModule=FakeLog)
    _module("framework.core.commandModules.consoleInterface",
            consoleInterface=FakeConsole)
    _module("framework.core.testControl", testController=FakeController)
    _module("framework.core.outboundClient", outboundClientClass=FakeOutbound)
    for name in ("interactiveShell", "utBaseUtils", "utUserResponse",
                 "utYamlLoader", "configRead", "utSuiteNavigator", "utHelper"):
        path = os.path.join(REPO, name + ".py")
        full = "framework.plugins.ut_raft." + name
        spec = importlib.util.spec_from_file_location(full, path)
        mod = importlib.util.module_from_spec(spec)
        sys.modules[full] = mod
        spec.loader.exec_module(mod)


_install_fakes()


@pytest.fixture
def fake_log():
    return FakeLog()


@pytest.fixture
def make_session():
    return FakeSession


SUITE_YAML = """
dsAudio:
    description: "dsAudio"
    test:
        execute: "cd bin;./run.sh"
        type: UT-C
        suites:
            0:
                name: "L1 dsAudio - Sink"
"""


class ScriptedSession(FakeSession):
    """Answers each read_until with the next scripted output."""

    def __init__(self, outputs):
        super().__init__()
        self.outputs = list(outputs)

    def read_until(self, prompt, timeout=10):
        return self.outputs.pop(0) if self.outputs else ""


@pytest.fixture
def suite_file(tmp_path):
    """The suite YAML as a file. configRead's inline-string path uses
    yaml without importing it, so tests load from a file like real
    callers do."""
    def make(text=SUITE_YAML):
        path = tmp_path / "suite.yml"
        path.write_text(text)
        return str(path)
    return make
