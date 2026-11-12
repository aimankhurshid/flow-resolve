#!/bin/bash
# Offline checks, no Resolve needed.
set -e
cd "$(dirname "$0")/.."
for f in engine/*.py; do python3 -m py_compile "$f" && echo "ok  $f"; done
python3 - <<'PY'
import re,subprocess,sys
h=open('plugin/index.html').read()
js=re.findall(r'<script>(.*?)</script>',h,re.S)
open('/tmp/_flow_inline.js','w').write("\n".join(js))
PY
for t in tests/mtranscribe_test.py tests/moments_test.py tests/scratch_engine_test.py; do python3 "$t"; done
node --check /tmp/_flow_inline.js && echo "ok  plugin/index.html script"
node --check plugin/main.js && echo "ok  plugin/main.js"
if [ -d node_modules/playwright ] || npm ls -g playwright >/dev/null 2>&1; then node tests/ui_mock_test.js; else echo "skip UI mock test (npm i playwright to run it)"; fi
