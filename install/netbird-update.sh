#!/usr/bin/env bash
# netbird-update.sh -- keeps this host's NetBird client on the release NDP
# supports, without re-running the installer. Run as root by
# ndp-netbird-update.timer, which install.sh sets up when the Endpoint joins
# NetBird (--no-netbird-updates turns it off). Run it by hand with
#   sudo systemctl start ndp-netbird-update.service
#
# The supported release is install/netbird.sha256 on ep-api's main branch
# (EP_NETBIRD_PIN_URL to read another). A client older than it is updated and
# put back if it does not reconnect (upgrade_netbird_client); a newer one, or
# a host that is not connected, is left alone.
set -uo pipefail

here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
info() { printf '%s\n' "$*"; }
ok() { printf '%s\n' "$*"; }
warn() { printf '%s\n' "$*" >&2; }
interactive() { return 1; }
netbird_sudo=()

netbird_pin_file="$(mktemp)"
trap 'rm -f "$netbird_pin_file"' EXIT
pin_url="${EP_NETBIRD_PIN_URL:-https://raw.githubusercontent.com/national-data-platform/ep-api/main/install/netbird.sha256}"
curl -fsSL -o "$netbird_pin_file" "$pin_url" || { warn "Could not read the supported NetBird release from $pin_url."; exit 1; }

# shellcheck source=install/netbird.sh
source "$here/netbird.sh"
command -v netbird >/dev/null 2>&1 || { info "No NetBird client on this host."; exit 0; }
upgrade_netbird_client
