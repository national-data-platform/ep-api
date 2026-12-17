"""The address CKAN is installed at skips VPN interfaces (issue #456).

`host_ip` gives the default CKAN_SITE_URL host. It used the source address of
the default route, which on a machine on a VPN is the VPN's address, so CKAN
stopped answering when the VPN disconnected.
"""

import re
import subprocess
from pathlib import Path

INSTALL = Path(__file__).resolve().parents[1] / "install.sh"


def _host_ip(tmp_path, route, addrs):
    """Run install.sh's host_ip with a stub `ip` that answers route and addr."""
    text = INSTALL.read_text(encoding="utf-8")
    regexes = "\n".join(re.findall(r"^(?:VPN|VIRTUAL)_IFACE_RE=.*$", text, re.M))
    function = re.search(r"^host_ip\(\) \{\n.*?^\}\n", text, re.S | re.M).group(0)
    stubs = tmp_path / "bin"
    stubs.mkdir()
    (stubs / "ip").write_text(
        "#!/bin/sh\n"
        'case "$*" in\n'
        f"  *route*) printf '%s\\n' '{route}' ;;\n"
        f"  *addr*) printf '%b' '{addrs}' ;;\n"
        "esac\n",
        encoding="utf-8",
    )
    (stubs / "ip").chmod(0o755)
    script = f'warn() {{ echo "[warn] $*" >&2; }}\n{regexes}\n{function}\nhost_ip\n'
    return subprocess.run(
        ["bash", "-c", script],
        capture_output=True,
        text=True,
        env={"PATH": f"{stubs}:/usr/bin:/bin"},
        timeout=30,
    )


LAN = "2: wlp0s20f3    inet 192.168.1.23/24 brd 192.168.1.255 scope global dynamic wlp0s20f3\\n"
DOCKER = "3: docker0    inet 172.17.0.1/16 brd 172.17.255.255 scope global docker0\\n"
VPN = "9: tun0    inet 10.128.4.7/22 scope global tun0\\n"


def test_without_a_vpn_the_default_route_address_is_used(tmp_path):
    result = _host_ip(
        tmp_path,
        "1.1.1.1 via 192.168.1.1 dev wlp0s20f3 src 192.168.1.23 uid 1000",
        LAN + DOCKER,
    )
    assert result.stdout.strip() == "192.168.1.23"
    assert result.stderr == ""


def test_a_vpn_default_route_uses_the_host_network_address(tmp_path):
    result = _host_ip(
        tmp_path,
        "1.1.1.1 dev tun0 src 10.128.4.7 uid 1000",
        DOCKER + VPN + LAN,
    )
    assert result.stdout.strip() == "192.168.1.23"
    assert "tun0" in result.stderr and "--ckan-site-url" in result.stderr


def test_only_a_vpn_address_is_kept_with_a_warning(tmp_path):
    result = _host_ip(
        tmp_path,
        "1.1.1.1 dev wg0 src 10.8.0.2 uid 1000",
        DOCKER + "5: wg0    inet 10.8.0.2/24 scope global wg0\\n",
    )
    assert result.stdout.strip() == "10.8.0.2"
    assert "stops answering when the VPN disconnects" in result.stderr


def test_a_netbird_default_route_is_a_vpn_too(tmp_path):
    result = _host_ip(
        tmp_path,
        "1.1.1.1 dev wt0 src 100.93.1.2 uid 1000",
        "4: wt0    inet 100.93.1.2/16 scope global wt0\\n" + LAN,
    )
    assert result.stdout.strip() == "192.168.1.23"
