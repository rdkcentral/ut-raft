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


import pytest

from conftest import SUITE_YAML, FakeLog, FakeSession, ScriptedSession

import utSuiteNavigator

MENU = "1. L1 dsAudio - Sink\n"
PASS_SUMMARY = (
    "Run Summary:    Type  Total    Ran Passed Failed Inactive\n"
    "              suites      1      1    n/a      0        0\n"
    "               tests      1      1      1      0        0\n"
    "             asserts      1      1      1      0      n/a\n"
)


def test_run_starts_with_the_execute_command_then_selects_and_collects(suite_file):
    session = ScriptedSession([
        "command: ",        # start
        "", MENU, "",       # select: x/u, s (suite list), suite chosen
        PASS_SUMMARY,       # r
    ])
    nav = utSuiteNavigator.UTSuiteNavigatorClass(suite_file(), "dsAudio", session)
    assert nav.run("L1 dsAudio - Sink") is True
    assert session.writes[0] == "cd bin;./run.sh"


def test_navigator_uses_the_log_it_was_given(suite_file):
    log = FakeLog()
    nav = utSuiteNavigator.UTSuiteNavigatorClass(suite_file(), "dsAudio", FakeSession(), log=log)
    assert nav.log is log
    assert ("info", "C Framework Selected") in log.messages


def test_navigator_rejects_an_unsupported_type_naming_it_and_the_supported_ones(suite_file):
    bad = SUITE_YAML.replace("type: UT-C", "type: UT-G")
    with pytest.raises(ValueError) as err:
        utSuiteNavigator.UTSuiteNavigatorClass(suite_file(bad), "dsAudio", FakeSession())
    text = str(err.value)
    assert "UT-G" in text and "UT-C" in text and "C" in text
