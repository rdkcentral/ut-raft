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

import utHelper


def test_wait_for_boot_returns_false_when_the_ping_fails(fake_log):
    helper = utHelper.utHelperClass("t", "1", log=fake_log)
    helper.pingTest = lambda device, expected: False
    assert helper.waitForBoot() is False


def test_wait_for_boot_returns_true_when_the_ping_succeeds(fake_log):
    helper = utHelper.utHelperClass("t", "1", log=fake_log)
    helper.pingTest = lambda device, expected: True
    assert helper.waitForBoot() is True
