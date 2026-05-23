#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd -P)"
TMP_DIR="$(mktemp -d)"
TARGETS="${FRESH_CLONE_SMOKE_TARGETS:-check demo}"

cleanup() {
  rm -rf "${TMP_DIR}"
}
trap cleanup EXIT

mkdir -p "${TMP_DIR}/home" "${TMP_DIR}/cache"

echo "==> cloning committed repo into isolated temp workspace"
git clone --depth 1 "file://${ROOT}" "${TMP_DIR}/repo" >/dev/null

echo "==> running fresh-clone targets: ${TARGETS}"
(
  cd "${TMP_DIR}/repo"
  export HOME="${TMP_DIR}/home"
  export XDG_CACHE_HOME="${TMP_DIR}/cache"
  export COREPACK_HOME="${TMP_DIR}/cache/corepack"
  export PNPM_HOME="${TMP_DIR}/home/.pnpm"
  export PATH="${PNPM_HOME}:${PATH}"
  for target in ${TARGETS}; do
    make "${target}"
  done
)

echo "Fresh-clone smoke passed"
