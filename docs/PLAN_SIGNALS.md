# Plan: signals track B (2026-11-18)

Goal: FLOW learns from more than Aiman's ~15 Shorts. It uses other channels' winners (outlier views) plus richer
signals (audio, vision, text meaning), all joined on one per-second timeline that feeds the hold curve
(docs/PLAN_RETENTION.md).

Decisions (Aiman): downloading others' Shorts for local research is OK, 10 GB of disk is OK, use Claude in chat
(no local LLM), B1 first.

| Step | What | Status |
|---|---|---|
| B1 | Reference library: `refs_pull {channels, per}` → `FlowTools/data/refs/<id>/` (meta, low.mp4, transcript, frames + Apple Vision OCR, scene cuts, feats.json). `refs_report` → winners (top 25% by outlier = views / channel median, Shorts under 3 days left out) vs the rest → `refs/report.md` | built, first pull running |
| B1b | Sound finder: `sounds_find` uses Demucs to take the voice out, then finds hits (short bursts) and beds (chromaprint). Sounds reused in 3+ Shorts go to `FlowTools/sounds/{sfx,beds}/` + index.json | built |
| B2 | Audio: pitch / energy / speech rate (parselmouth), speech emotion (emotion2vec), laughter / applause (PANNs) → `engine/flow_audio.py` → `cache/<key>/audio_sig.json`, small `aud` term in `flow_hold.line_value`; speakers via open wespeaker embeddings + clustering | done |
| B3 | Vision on the source: faces / framing (OpenCV YuNet), motion, shot cuts, on-screen text (Apple Vision) → `engine/flow_vision.py` → `cache/<key>/vision_sig.json`, small `vis` term in `flow_hold.line_value`. CLIP skipped (size) | done (CLIP left) |
| B4 | Text meaning: sentence embeddings (all-MiniLM-L6-v2: setup ↔ payoff links, topic jumps) → `engine/flow_text.py` → `cache/<key>/text_sig.json`, small `txt` term in `flow_hold.line_value`. GoEmotions skipped (text emotion already in `emo`; ~500 MB) | done (GoEmotions left) |
| B5 | Fuse everything per second into the hold curve. Weights come from own retention (exact) + the refs' outliers (rough) | |

Channels (Aiman): @CodyHasClips @ThePinkLighter @Jibreelchannel @SparkRays @navyseal6 @rs_clips65.
Tools: `tools/flow_ocr.swift` (install.sh compiles it to `FlowTools/bin/flow_ocr`), `fpcalc` (brew chromaprint),
`demucs` (uv pip into FlowEnv venv). Copyright: refs and sounds belong to their owners: reference / own edits only.
