#!/bin/bash
# Read only this project's logs. No network calls.
set -eu
cd "$(dirname "$0")/.."
log=Saved/Logs/Ouchverse.log
if [ ! -f "$log" ]; then
 echo 'No Ouchverse.log here yet. In Unreal use Window > Output Log.'
 exit 1
fi
grep -Ei 'Engine Version:|Ouchverse (importing|FBX preflight|build stopped)|Observatory assembled|LogPython: Error|LogFbx: Error|LogInterchange.*: Error|LogMaterial: Error' "$log" | tail -45 | sed -E 's@/Users/[^/]+/@/Users/REDACTED/@g'
