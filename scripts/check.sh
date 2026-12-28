#!/bin/bash
# Offline checks, no Resolve needed.
set -e
cd "$(dirname "$0")/.."
for f in engine/*.py; do python3 -m py_compile "$f" && echo "ok  $f"; done
python3 - <<'PY'
import re
h=open('plugin/index.html').read()
js=re.findall(r'<script>(.*?)</script>',h,re.S)
open('/tmp/_flow_inline.js','w').write("\n".join(js))
PY
for t in tests/*_test.py; do python3 "$t"; done
node --check /tmp/_flow_inline.js && echo "ok  plugin/index.html script"
node --check plugin/main.js && echo "ok  plugin/main.js"
node tests/main_run_test.js
node tests/panel_reload_test.js
if node -e "require('playwright')" >/dev/null 2>&1; then
  for t in tests/ui_mock_test.js tests/make_clip_test.js tests/tidy_test.js tests/stale_plan_test.js tests/one_click_build_test.js tests/find_clips_ui_test.js tests/short_names_ui_test.js tests/find_clips_multi_test.js tests/word_edit_test.js tests/find_best_test.js tests/source_btn_test.js tests/one_button_test.js tests/empty_timeline_step_test.js tests/live_apply_test.js tests/reopen_preview_test.js tests/plan_once_test.js tests/hook_auto_word_test.js tests/follow_test.js tests/repeat_build_test.js tests/reload_uptodate_test.js tests/remake_guard_test.js tests/rebuild_fewer_caps_test.js tests/reshape_after_captions_test.js tests/hook_preview_test.js tests/autocap_panel_test.js tests/neo_glow_panel_test.js tests/word_glow_neo_test.js tests/refresh_btn_test.js tests/use_hook_text_test.js tests/order_timeline_test.js tests/order_plan_panel_test.js tests/sync_check_panel_test.js tests/word_fix_test.js tests/word_group_edit_test.js tests/hold_panel_test.js tests/variant_pick_test.js tests/cap_on_banner_test.js tests/word_reveal_panel_test.js tests/style_fallback_test.js; do node "$t" | tail -1; [ "${PIPESTATUS[0]}" -eq 0 ] || { echo "FAILED: $t"; exit 1; }; done
else echo "skip UI mock tests (npm i playwright to run them)"; fi
