#!/usr/bin/env bash
# Default: stop the VM. --delete destroys this profile and its data only.
. "$(dirname "$0")/lib.sh"
if [ "${1:-}" = "--delete" ]; then colima delete "$PROFILE" --data; else colima stop "$PROFILE"; fi
