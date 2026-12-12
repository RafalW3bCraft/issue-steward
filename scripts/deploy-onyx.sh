#!/usr/bin/env bash
set -euo pipefail
: "${GNO_KEY_HOME:?set to the deployer key directory}"
: "${GNO_KEY:?set to the deployer key name}"
: "${DEPLOYER_ADDRESS:?set to the public address of that key}"
: "${GITHUB_REPOSITORY:?set to owner/repository}"
: "${REPOSITORY_ID:?set to the numeric GitHub repository ID}"
: "${WORKER_ADDRESS:?set to the public worker address}"
: "${PROPOSER_ADDRESS:=$WORKER_ADDRESS}"
[[ "$DEPLOYER_ADDRESS" =~ ^g1[a-z0-9]{38}$ && "$WORKER_ADDRESS" =~ ^g1[a-z0-9]{38}$ && "$PROPOSER_ADDRESS" =~ ^g1[a-z0-9]{38}$ ]]
[[ "$DEPLOYER_ADDRESS" != "$WORKER_ADDRESS" && "$REPOSITORY_ID" =~ ^[1-9][0-9]*$ ]]
rpc="${GNO_RPC:-https://rpc.onyx.testnets.gno.land:443}"
realm="gno.land/r/$DEPLOYER_ADDRESS/issuesteward"
root=$(cd "$(dirname "$0")/.." && pwd)
stage=$(mktemp -d)
trap 'rm -rf "$stage"' EXIT
rpc=$(cd "$root" && python3 -c 'import sys; from steward import checked_rpc; print(checked_rpc(sys.argv[1]))' "$rpc")
curl --max-time 25 -fsS "$rpc/status" | python3 -c 'import json,sys; network = json.load(sys.stdin)["result"]["node_info"]["network"]; sys.exit(0 if network == "onyx-1" else "Expected Onyx testnet (onyx-1)")'
cp "$root/realm/steward.gno" "$stage/"
printf 'module = "%s"\ngno = "0.9"\n' "$realm" > "$stage/gnomod.toml"
common=(-home "$GNO_KEY_HOME" -remote "$rpc" -chainid onyx-1 -gas-fee 20000ugnot -gas-wanted 20000000 -max-deposit 15000000ugnot)
case "${1:-simulate}" in
  simulate) gnokey maketx addpkg "${common[@]}" -simulate only -pkgdir "$stage" -pkgpath "$realm" "$GNO_KEY" ;;
  publish) gnokey maketx addpkg "${common[@]}" -pkgdir "$stage" -pkgpath "$realm" "$GNO_KEY" ;;
  configure) gnokey maketx call "${common[@]}" -pkgpath "$realm" -func Configure -args "$GITHUB_REPOSITORY" -args "$REPOSITORY_ID" -args "$PROPOSER_ADDRESS" -args "$WORKER_ADDRESS" "$GNO_KEY" ;;
  *) echo 'Expected simulate, publish or configure' >&2; exit 2 ;;
esac
