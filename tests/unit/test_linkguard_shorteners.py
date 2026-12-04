import os, sys
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "../../components/security")))
import linkguard


def test_extra_shorteners_warn():
    for host in ("t.ly", "tiny.one", "v.gd", "short.io", "cutt.us", "bit.ly"):
        result = linkguard.inspect_url("https://%s/abc" % host)
        assert result["level"] == linkguard.WARN, host
