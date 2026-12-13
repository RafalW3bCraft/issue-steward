#!/usr/bin/env bash
set -euo pipefail
unset GITHUB_TOKEN GH_TOKEN OPENAI_API_KEY
key_cli=${GNOKEY:-gnokey}
chain=${1:-}
action=${2:-simulate}
case "$chain" in
  onyx-1) default_rpc=https://rpc.onyx.testnets.gno.land:443 ;;
  gnoland-1) default_rpc=https://rpc.gno.land:443 ;;
  *) echo 'Usage: deploy.sh {onyx-1|gnoland-1} {simulate|publish|configure}' >&2; exit 2 ;;
esac
case "$action" in
  simulate|publish|configure) ;;
  *) echo 'Expected simulate, publish or configure' >&2; exit 2 ;;
esac
: "${GNO_KEY_HOME:?set to the deployer key directory}"
: "${GNO_KEY:?set to the deployer key name}"
: "${DEPLOYER_ADDRESS:?set to the public address of that key}"
: "${GITHUB_REPOSITORY:?set to owner/repository}"
: "${REPOSITORY_ID:?set to the numeric GitHub repository ID}"
: "${WORKER_ADDRESS:?set to the public worker address}"
: "${PROPOSER_ADDRESS:=$WORKER_ADDRESS}"
[[ "$DEPLOYER_ADDRESS" =~ ^g1[a-z0-9]{38}$ && "$WORKER_ADDRESS" =~ ^g1[a-z0-9]{38}$ && "$PROPOSER_ADDRESS" =~ ^g1[a-z0-9]{38}$ ]]
[[ "$DEPLOYER_ADDRESS" != "$WORKER_ADDRESS" && "$REPOSITORY_ID" =~ ^[1-9][0-9]*$ ]]
rpc="${GNO_RPC:-$default_rpc}"
realm="gno.land/r/$DEPLOYER_ADDRESS/issuesteward"
root=$(cd "$(dirname "$0")/.." && pwd)
stage=$(mktemp -d)
trap 'rm -rf "$stage"' EXIT
rpc=$(cd "$root" && python3 -c 'import sys; from steward import checked_rpc; print(checked_rpc(sys.argv[1]))' "$rpc")
(cd "$root" && python3 -c '
import sys
from steward import Stop, verify_network
try:
    verify_network(sys.argv[1], sys.argv[2])
except OSError:
    sys.exit("Could not verify the RPC network. Check the endpoint and retry before signing.")
except Stop as error:
    sys.exit(str(error))
' "$rpc" "$chain")
# Bind the permanent address-based path to the key we will actually use.
"$key_cli" list -home "$GNO_KEY_HOME" | python3 -c '
import re, sys
for line in sys.stdin:
    key = re.fullmatch(r"\d+\. (.+) \([^)]+\) - addr: (g1[a-z0-9]+) pub: .*", line.rstrip())
    if key and key[2] == sys.argv[2] and sys.argv[1] in (key[1], key[2]):
        break
else:
    sys.exit("GNO_KEY does not match DEPLOYER_ADDRESS in this keyring")
' "$GNO_KEY" "$DEPLOYER_ADDRESS"
cp "$root/realm/steward.gno" "$stage/"
printf 'module = "%s"\ngno = "0.9"\n' "$realm" > "$stage/gnomod.toml"
common=(-home "$GNO_KEY_HOME" -remote "$rpc" -chainid "$chain" -gas-fee 20000ugnot -gas-wanted 20000000 -max-deposit 15000000ugnot)
sign() {
  if [[ -n "${GNO_PASSWORD_FILE:-}" ]]; then
    (cd "$root" && python3 -c 'import os, sys; from steward import read_passphrase; sys.stdout.write(read_passphrase(os.environ["GNO_PASSWORD_FILE"]))') |
      "$key_cli" "$@" -insecure-password-stdin "$GNO_KEY"
  else
    "$key_cli" "$@" "$GNO_KEY"
  fi
}
case "$action" in
  simulate) sign maketx addpkg "${common[@]}" -simulate only -pkgdir "$stage" -pkgpath "$realm" ;;
  publish) sign maketx addpkg "${common[@]}" -pkgdir "$stage" -pkgpath "$realm" ;;
  configure) sign maketx call "${common[@]}" -pkgpath "$realm" -func Configure -args "$GITHUB_REPOSITORY" -args "$REPOSITORY_ID" -args "$PROPOSER_ADDRESS" -args "$WORKER_ADDRESS" ;;
  *) echo 'Expected simulate, publish or configure' >&2; exit 2 ;;
esac
