#!/bin/bash
set -eu
cd "$(dirname "$0")/.."
version=$(python3 -c 'import json; print(json.load(open("Ouchverse.uproject","rb"))["EngineAssociation"])')
editor="${1:-/Users/Shared/Epic Games/UE_${version}/Engine/Binaries/Mac/UnrealEditor.app}"
if [ ! -d "$editor" ]; then
 echo "Editor not found. Launch UE $version from Epic Games Launcher, choose Browse and select Ouchverse.uproject."
 exit 1
fi
args=()
if [ -s Content/ARing/Observatory.umap ]; then args+=('/Game/ARing/Observatory'); fi
open -n "$editor" --args "$PWD/Ouchverse.uproject" "${args[@]}" -NoHMD -windowed -ResX=1440 -ResY=900
