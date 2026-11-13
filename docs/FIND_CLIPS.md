# Find clips (first pane of the panel)

Goal (Aiman, 2026-11-13): the main job is finding the interesting moments in a long video and making the cuts or
rearrangements. Captions come second. The panel opens on **Find clips**.

## Flow
1. **Analyze episode** (`episode` command): whisper.cpp transcript (saved), loudness, rule-based shortlist (`flow_moments`),
   then `flow_signals`: laughs/applause (loud with no words), pauses, low-confidence words, scene cuts, speaker turns
   (only if whisper ran tinydiarize), tags per clip (hot take, Q&A, story, funny, number, debate, reaction), and
   context flags (clip leans on something said earlier -> likely setup, with high/medium/unclear confidence).
   Contact sheets (5 frames per clip) go to `FlowTools/episodes/<key>/sheets/`. Optional: YouTube link via yt-dlp
   (title, chapters, Most Replayed) and a hand-typed title/keywords.
2. **Smart pass (Claude, in chat):** Aiman says "smart pass". Claude reads `FlowTools/episodes/<key>/episode.txt`
   (whole transcript with markers + shortlist) and the contact sheets, then writes `episodes/<key>/smart.json`.
   Aiman presses "Load smart picks". Not for sale as-is: later an optional API-key version could do the same.
3. **Make timelines** (`clips_make`): one timeline per clip and variant, in the media pool bin `FLOW clips / To review`.
   Variants: A as spoken (dead air cut with `flow_tighten`), B with context (setup first), C reordered (needs `order`
   from the smart pass). They reference the media pool clip, so they use its proxies; nothing is rendered.
4. **Review** (`clip_review`): Keep / Skip / Fix moves the timeline to its bin (nothing deleted) and logs to
   `FlowTools/data/reference/notes/clip_reviews.jsonl`. `flow_episode.review_bias` turns the log into a small score
   adjustment per tag/why-chip (needs 3+ reviews of a chip).
5. **Proxy check** (`proxy_check`): reports whether the source has proxy media. Resolve scripting cannot generate
   proxies (only `LinkProxyMedia`), so Aiman right-clicks > Proxy Media > Generate by hand.

## smart.json (written by Claude)
```json
{"clips": [{
  "id": "S01", "start": 394.0, "end": 418.5, "title": "short hook line", "why": "setup -> twist -> payoff",
  "tags": ["story","number"], "score": 9,
  "setup": {"start": 120.0, "end": 127.5},
  "order": [[410.0, 418.5], [394.0, 409.0]],
  "note": "optional note shown under the row"}]}
```
- Times are seconds in the source video. `setup` and `order` are optional. `order` = play order of pieces (variant C).
- Smart picks are listed first, marked "smart pick".

## Not verified live yet
`clips_make`, `clip_review`, `proxy_check` (which clip-property key holds the proxy path), `clip_open` are tested only
against a fake Resolve (`tests/clips_engine_test.py`). Check on the real Resolve: the timeline frame rate vs source,
bins created, `GetClipProperty()` keys containing "proxy", scene-cut run time on a 4K HEVC file.

## Several videos (folder of short clips)
Pick more than one file and press Analyze. FLOW runs one `episode` pass per file (top 6 clips each), then merges them into one list. Clip ids get a file prefix (`F01-C01`, `F02-C01`, ...) and each row shows its file name. Make timelines calls `clips_make` once per video, and review items carry the video key. The proxy banner reads "N of M have proxies". Test: `tests/find_clips_multi_test.js`. Not yet run on real footage.
