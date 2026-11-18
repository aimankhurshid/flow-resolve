#!/bin/bash
# Deploy this repo to the Mac that runs Resolve. Backs up what it replaces. Run from the repo root.
set -e
cd "$(dirname "$0")/.."
TOOLS="${FLOW_TOOLS:-/Volumes/AimanTB/Resolve_Work/FlowTools}"
PLUG="/Library/Application Support/Blackmagic Design/DaVinci Resolve/Workflow Integration Plugins/FLOW"
[ -d "$TOOLS" ] || { echo "The FLOW folder is not there ($TOOLS). Connect the SSD first."; exit 1; }
[ -d "$PLUG" ] || { echo "The FLOW plugin folder is not there ($PLUG)."; exit 1; }
PY="${FLOW_PY:-/Volumes/FlowEnv/venv/bin/python}"
[ -x "$PY" ] || hdiutil attach "$TOOLS/FlowEnv.sparseimage" -nobrowse >/dev/null 2>&1 || true
[ -x "$PY" ] || PY="$(command -v python3)"          # compile check only needs any Python 3
TS=$(date +%Y%m%d_%H%M%S); BK="$HOME/Downloads/flow_build/backup_$TS"; mkdir -p "$BK" "$TOOLS/app"
for f in engine/*.py; do "$PY" -m py_compile "$f"; done          # refuse to deploy a file that does not compile
for f in engine/*.py; do cp "$TOOLS/app/$(basename "$f")" "$BK/" 2>/dev/null || true; cp "$f" "$TOOLS/app/"; done
# only changed panel files are copied: the open panel watches this folder (reload on html/js, "reopen" on main.js)
for f in plugin/*; do cmp -s "$f" "$PLUG/$(basename "$f")" && continue; cp "$PLUG/$(basename "$f")" "$BK/" 2>/dev/null || true; cp "$f" "$PLUG/"; done
for f in data/*; do if [ -f "$f" ] && [ ! -e "$TOOLS/$(basename "$f")" ]; then cp "$f" "$TOOLS/"; fi; done   # data is only seeded, never overwritten
mkdir -p "$TOOLS/campaigns"; [ -e "$TOOLS/campaigns/campaigns.json" ] || cp data/campaigns/campaigns.json "$TOOLS/campaigns/" 2>/dev/null || true
mkdir -p "$TOOLS/bin"; if [ ! -x "$TOOLS/bin/flow_ocr" ] || [ tools/flow_ocr.swift -nt "$TOOLS/bin/flow_ocr" ]; then
  swiftc -O tools/flow_ocr.swift -o "$TOOLS/bin/flow_ocr" 2>/dev/null && echo "Built flow_ocr (Apple Vision OCR)" || echo "flow_ocr not built (no swiftc): reference library runs without on-screen text"; fi
TITLES="$HOME/Library/Application Support/Blackmagic Design/DaVinci Resolve/Fusion/Templates/Edit/Titles/FLOW"
mkdir -p "$TITLES"; cp titles/*.setting "$TITLES/"          # FLOW's own caption/hook styles (viral look)
for f in engine/*.py; do cmp -s "$f" "$TOOLS/app/$(basename "$f")" || { echo "Copy check failed for $f"; exit 1; }; done
for f in plugin/*; do cmp -s "$f" "$PLUG/$(basename "$f")" || { echo "Copy check failed for $f"; exit 1; }; done
echo "Deployed $(ls engine/*.py | wc -l | tr -d ' ') engine files + $(ls plugin/* | wc -l | tr -d ' ') plugin files + $(ls titles/*.setting | wc -l | tr -d ' ') FLOW title styles. Backup of the old files: $BK"
echo "An open FLOW panel reloads by itself (if main.js changed it asks you to close and reopen it). Not open: Workspace > Workflow Integrations > FLOW."
