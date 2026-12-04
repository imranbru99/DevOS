import os, sys
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "../../components/apps")))
import apps_manager as am


def test_thousands_comma_and_decimal_comma():
    assert am.parse_human_size("1,234 MB") == 1234 * 1000 ** 2
    assert am.parse_human_size("352,6 MB") == 352600000
    assert am.parse_human_size("1,234.5 KB") == int(1234.5 * 1000)
