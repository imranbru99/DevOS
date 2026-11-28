"""App discussions must reach chat while explicit inventory questions stay actions."""

from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "components/assistant"))
import tools


@pytest.mark.parametrize("text", [
    "I am developing my custom ways so still I am working while it is some fixing "
    "and I am making another company so another company is set and also "
    "making the chrome extension something like application also the client "
    "hunter and client handler and everything in client handling by automation "
    "that's the process I am working on today",
    "I am building my application for automated client handling.",
    "What software architecture should I use for my application?",
    "Show me how to design my application.",
])
def test_app_discussion_stays_in_chat(text):
    assert tools.route(text).actions == []


@pytest.mark.parametrize("text, name, platform", [
    ("how many apps are installed?", "count_apps", ""),
    ("total applications", "count_apps", ""),
    ("list my Windows apps", "list_apps", "windows"),
    ("how many android apps do i have", "count_apps", "android"),
    ("list my software", "list_apps", ""),
    ("show all installed apps", "list_apps", ""),
    ("installed apps", "list_apps", ""),
    ("what apps do i have", "list_apps", ""),
    ("which programs are installed on this pc", "list_apps", ""),
    ("আমার কতগুলো অ্যাপ আছে", "count_apps", ""),
])
def test_explicit_inventory_requests_remain_supported(text, name, platform):
    actions = tools.route(text).actions
    assert len(actions) == 1
    assert actions[0].name == name
    assert actions[0].args["platform"] == platform
