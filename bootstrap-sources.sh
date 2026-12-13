#!/bin/bash
# Clone (or pull) every source listed in sources.ini into sources/.
# Runs mxdev in fetch-only mode via uvx — no Python install needed in the
# workspace itself.
#
# Local uncommitted changes are PRESERVED: dirty checkouts get a "no" answer
# (`yes n` feeds the prompts), so mxdev skips them with a notice. Run
# manually inside the source folder to pull dirty repos.

# No pipefail: the status of the pipeline must be that of mxdev, not the
# SIGPIPE of `yes` once mxdev stops reading.
set -eu
cd "$(dirname "$0")"
yes n 2>/dev/null | uvx mxdev -f -c sources.ini "$@" || rc=$?
exit "${rc:-0}"
