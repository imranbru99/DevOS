import os, sys
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "../../components/install-ping")))
import install_ping


def test_ipv6_default_route_counts_as_online():
    ipv6 = "00000000000000000000000000000000 00 00000000000000000000000000000000 00 00000000000000000000000000000000 ffffffff 00000001 00000001 00200200 lo\n"
    assert install_ping.has_default_route("", ipv6) is True
    assert install_ping.has_default_route("Iface Destination Gateway\neth0 00000000 0101A8C0\n", "") is True
    assert install_ping.has_default_route("", "") is False
