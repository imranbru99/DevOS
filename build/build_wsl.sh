#!/bin/bash
# Use the same source tree and verification path as make iso.
set -euo pipefail
here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
exec bash "$here/build-iso.sh" "$@"
