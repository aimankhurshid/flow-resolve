#!/bin/bash
# Deploy this repo to the Mac that runs Resolve. Backs up what it replaces. Run from the repo root.
set -e
TOOLS="/Volumes/AimanTB/Resolve_Work/FlowTools"
PLUG="/Library/Application Support/Blackmagic Design/DaVinci Resolve/Workflow Integration Plugins/FLOW"
PY="/Volumes/FlowEnv/venv/bin/python"
TS=$(date +%Y%m%d_%H%M%S); BK="$HOME/Downloads/flow_build/backup_$TS"; mkdir -p "$BK"
for f in engine/*.py; do $PY -m py_compile "$f"; done          # refuse to deploy a file that does not compile
for f in engine/*.py; do cp "$TOOLS/app/$(basename $f)" "$BK/" 2>/dev/null || true; cp "$f" "$TOOLS/app/"; done
for f in plugin/*; do cp "$PLUG/$(basename $f)" "$BK/" 2>/dev/null || true; cp "$f" "$PLUG/"; done
for f in data/*; do [ -f "$f" ] && { [ -e "$TOOLS/$(basename $f)" ] || cp "$f" "$TOOLS/"; }; done   # data is only seeded, never overwritten
mkdir -p "$TOOLS/campaigns"; [ -e "$TOOLS/campaigns/campaigns.json" ] || cp data/campaigns/campaigns.json "$TOOLS/campaigns/" 2>/dev/null || true
echo "Deployed. Backup of the old files: $BK"
echo "In Resolve: Workspace > Workflow Integrations > FLOW, then Cmd+R inside the panel to reload."
