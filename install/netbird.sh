# shellcheck shell=bash
# The NetBird client functions, shared by install.sh (installing and updating
# the client when the installer runs) and netbird-update.sh (the timer that
# keeps it on the release NDP supports). Sourced, never run.
#
# The caller sets netbird_pin_file (a netbird.sha256: the release and its
# checksums), netbird_sudo (empty as root, else (sudo)) and the info, ok,
# warn and interactive functions.

netbird_status() {
  # The client's own view: management connection and address, as JSON. Read
  # as the user first, which needs no sudo; through sudo if that fails or, as
  # from NetBird 0.85 (which hides the management connection from non-root
  # callers), shows no connection.
  local out
  out="$(netbird status --json 2>/dev/null)"
  if [[ "$(id -u)" != "0" && "$(netbird_field connected <<<"$out")" != "yes" ]]; then
    out="$(sudo -n netbird status --json 2>/dev/null \
      || { [[ ${#netbird_sudo[@]} -gt 0 ]] && "${netbird_sudo[@]}" netbird status --json 2>/dev/null; } \
      || printf '%s' "$out")"
  fi
  printf '%s' "$out"
}

netbird_field() {
  # netbird_field connected|ip|url — from `netbird status --json` on stdin
  python3 -c '
import json, sys
try:
    data = json.load(sys.stdin)
except ValueError:
    data = {}
management = data.get("management") or {}
print({
    "connected": "yes" if management.get("connected") else "no",
    "ip": (data.get("netbirdIp") or "").split("/")[0],
    "url": management.get("url") or "",
}[sys.argv[1]])' "$1"
}

# fetch_netbird_client -- the pinned NetBird release in install/netbird.sha256,
# downloaded into a new temporary directory and kept only once its SHA-256
# matches (issue #375). Sets netbird_work (holding the netbird binary) and
# netbird_version. EP_NETBIRD_RELEASES_URL (a mirror) defaults to GitHub's
# releases. It replaced piping NetBird's install script, unpinned and
# unverified, into a root shell.
fetch_netbird_client() {
  local arch name sum url
  [[ "$(uname -s)" == "Linux" ]] || { warn "The NetBird client can only be installed here on Linux."; return 1; }
  case "$(uname -m)" in
    x86_64|amd64)  arch="amd64" ;;
    aarch64|arm64) arch="arm64" ;;
    *) warn "No pinned NetBird client for $(uname -m); install it by hand and run this again."; return 1 ;;
  esac
  read -r sum name < <(grep -E "_linux_${arch}\.tar\.gz\$" "$netbird_pin_file")
  netbird_version="$(sed -n 's/^netbird_\([0-9.]*\)_linux_.*/\1/p' <<< "$name")"
  [[ -n "$sum" && -n "$netbird_version" ]] || { warn "install/netbird.sha256 has no entry for linux/$arch."; return 1; }
  url="${EP_NETBIRD_RELEASES_URL:-https://github.com/netbirdio/netbird/releases/download}/v${netbird_version}/${name}"
  netbird_work="$(mktemp -d)"
  if ! curl -fsSL -o "$netbird_work/$name" "$url"; then
    rm -rf "$netbird_work"; warn "Could not download $url"; return 1
  fi
  if ! (cd "$netbird_work" && printf '%s  %s\n' "$sum" "$name" | sha256sum -c --status); then
    rm -rf "$netbird_work"
    warn "The NetBird client downloaded from $url does not match its pinned checksum; not installed."
    return 1
  fi
  tar -xzf "$netbird_work/$name" -C "$netbird_work" netbird \
    || { rm -rf "$netbird_work"; warn "Could not unpack $name."; return 1; }
}

# install_netbird_client -- the pinned client on a host that has none.
# EP_NETBIRD_BIN_DIR (where the binary goes) defaults to /usr/bin.
install_netbird_client() {
  local bin_dir="${EP_NETBIRD_BIN_DIR:-/usr/bin}"
  fetch_netbird_client || return 1
  info "Installing the NetBird client $netbird_version (needs sudo)."
  "${netbird_sudo[@]}" install -m 0755 "$netbird_work/netbird" "$bin_dir/netbird" \
    && "${netbird_sudo[@]}" "$bin_dir/netbird" service install \
    && "${netbird_sudo[@]}" "$bin_dir/netbird" service start \
    || { rm -rf "$netbird_work"; warn "Could not install the NetBird client service."; return 1; }
  rm -rf "$netbird_work"
  ok "Installed the NetBird client $netbird_version (sha256 verified)."
}

# upgrade_netbird_client -- a connected client older than the pinned release
# is moved to it, so Endpoints do not fall behind the NetBird server: a client
# far behind lost its connection when the server was updated. A client from
# the NetBird apt repository is updated with apt (its signature checked), any
# other from the pinned release (its SHA-256 checked). The previous version is
# put back if the new one does not reconnect within
# EP_NETBIRD_RECONNECT_SECONDS (60). Never stops the installation.
upgrade_netbird_client() {
  local bin installed pinned waited via_apt=""
  bin="$(command -v netbird)" || return 0
  [[ "$(netbird_status | netbird_field connected)" == "yes" ]] || return 0
  installed="$(netbird version 2>/dev/null | head -n 1 | tr -d '[:space:]v')"
  pinned="$(sed -n 's/^[0-9a-f]\{64\}  netbird_\([0-9.]*\)_linux_.*/\1/p' "$netbird_pin_file" | head -n 1)"
  [[ -n "$installed" && -n "$pinned" && "$installed" != "$pinned" ]] || return 0
  [[ "$(printf '%s\n' "$installed" "$pinned" | sort -V | head -n 1)" == "$installed" ]] || return 0
  if [[ ${#netbird_sudo[@]} -gt 0 ]] && ! interactive && ! sudo -n true 2>/dev/null; then
    warn "The NetBird client $installed is older than $pinned; updating it needs sudo. Run this again where sudo can ask."
    return 0
  fi
  # apt only where it offers the pinned version (a .deb installed by hand has no repository).
  if command -v dpkg >/dev/null 2>&1 && dpkg -S "$bin" >/dev/null 2>&1; then
    "${netbird_sudo[@]}" apt-get update -qq >/dev/null 2>&1
    apt-cache madison netbird 2>/dev/null | awk -F'|' '{gsub(/ /, "", $2); print $2}' | grep -qxF "$pinned" && via_apt="yes"
  fi
  info "Updating the NetBird client $installed to $pinned (needs sudo)."
  if [[ -n "$via_apt" ]]; then
    "${netbird_sudo[@]}" env DEBIAN_FRONTEND=noninteractive apt-get install -y -qq "netbird=$pinned" >/dev/null 2>&1 \
      || { warn "apt could not install netbird=$pinned; kept $installed."; return 0; }
    "${netbird_sudo[@]}" "$bin" service stop >/dev/null 2>&1
    "${netbird_sudo[@]}" "$bin" service start >/dev/null 2>&1
  else
    fetch_netbird_client || { warn "Kept the NetBird client $installed."; return 0; }
    "${netbird_sudo[@]}" cp -p "$bin" "$netbird_work/netbird.previous" \
      && "${netbird_sudo[@]}" "$bin" service stop \
      && "${netbird_sudo[@]}" install -m 0755 "$netbird_work/netbird" "$bin" \
      && "${netbird_sudo[@]}" "$bin" service start \
      || { warn "Could not replace the NetBird client."; "${netbird_sudo[@]}" "$bin" service start >/dev/null 2>&1; rm -rf "$netbird_work"; return 0; }
  fi
  for ((waited = 0; waited < ${EP_NETBIRD_RECONNECT_SECONDS:-60}; waited += 2)); do
    [[ "$(netbird_status | netbird_field connected)" == "yes" ]] && break
    sleep 2
  done
  if [[ "$(netbird_status | netbird_field connected)" == "yes" ]]; then
    ok "Updated the NetBird client to $pinned; connected."
  else
    warn "The NetBird client $pinned did not reconnect; putting $installed back."
    "${netbird_sudo[@]}" "$bin" service stop >/dev/null 2>&1
    if [[ -n "$via_apt" ]]; then
      "${netbird_sudo[@]}" env DEBIAN_FRONTEND=noninteractive apt-get install -y -qq --allow-downgrades "netbird=$installed" >/dev/null 2>&1 \
        || warn "apt could not put netbird=$installed back; check the client."
    else
      "${netbird_sudo[@]}" install -m 0755 "$netbird_work/netbird.previous" "$bin"
    fi
    "${netbird_sudo[@]}" "$bin" service start >/dev/null 2>&1
  fi
  [[ -n "$via_apt" ]] || rm -rf "$netbird_work"
}
