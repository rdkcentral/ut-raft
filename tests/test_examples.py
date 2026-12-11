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


import os

from conftest import REPO, FakeSession

import utSuiteNavigator


def test_example_menu_navigator_yml_loads_with_the_navigator_and_finds_its_suites():
    path = os.path.join(REPO, "examples", "example_ut_menu_navigator.yml")
    nav = utSuiteNavigator.UTSuiteNavigatorClass(path, "tvsettings", FakeSession())
    assert nav.config.test.execute
    assert nav.config.test.type == "UT-C"
    names = [s["name"] for s in nav.config.fields["test"]["suites"].values()]
    assert "L1 plat_power" in names and "L2 plat_power" in names

