# Rank Clip Moments Locally, Let Humans Decide

**Short answer:** build FLOW's "Find moments" as a *candidate ranker with deterministic cuts*, not an oracle. Every working system, open-source or commercial, runs the same skeleton: ASR with word timestamps, sentence-level candidate spans, an LLM judging hook / standalone / payoff / shareability, then code that snaps cuts to real word boundaries and removes near-duplicates. The evidence says the "which moment goes viral" part is weak everywhere: on 13,364 podcast episodes with YouTube Most Replayed labels, zero-shot GPT-4o scored F1 0.057 against a frequency baseline of 0.051 (random 0.039), while a small fine-tuned Llama-3.2-1B plus HuBERT audio features reached 0.197 ([Rhapsody, COLM 2025](https://arxiv.org/html/2505.19429v2)). No commercial virality score has public validation. So for an 8GB M2 beside Resolve: ffmpeg/whisper.cpp features, a heuristic prefilter, an optional 3-4B local LLM that reranks about 20-30 candidates by sentence ID (never by timestamp), deterministic snapping, and a log of your own accept/reject decisions so FLOW can learn *your* taste later. Expect to reject roughly half of what it shows, which matches what a clipping agency reports for human review ([Lumina](https://luminaclippers.com/blog/does-podcast-clipping-work), self-reported).

Evidence tags used throughout: **[E]** = measured in a paper or read in source code; **[V]** = vendor/competitor claim, unverified; **[I]** = my inference or a starting value to tune.

## Recommended FLOW design: seven steps, ten categories, one gate

### Pipeline

| # | Step | What it does | Stdlib-friendly? | Why (evidence) |
|---|---|---|---|---|
| 0 | Extract once | `ffmpeg` to 16 kHz mono WAV; every tool reads the same file | Yes (subprocess) | [I] avoids repeated decode, keeps RAM low |
| 1 | Transcribe | whisper.cpp small (Core ML if built) with **word timestamps**; filter hallucinated text in non-speech via no-speech/logprob thresholds | Yes (you have it) | [E] small ran 5 min of audio in 9 s on an M2 Air (16 GB machine, so treat as optimistic) ([AIProductivity](https://aiproductivity.ai/news/whisper-apple-silicon-local-benchmarks-2026/)); [E] Whisper hallucinated text on ~40% of non-speech clips ([arXiv 2501.11378](https://arxiv.org/html/2501.11378v1)) |
| 2 | Sentencize + index | Split into sentences, give each an integer ID, keep start/end from word times | Yes | [E] Spotify and the OSS repos work at sentence level; GDELT found LLMs are "steadfastly poor" at tying output back to timecodes ([GDELT](https://blog.gdeltproject.org/story-segmentation-of-tv-news-having-gemini-chunk-a-transcript-instead-of-following-timecodes/)) |
| 3 | Audio features per sentence | ffmpeg `ebur128` (10 Hz loudness), `astats`, `silencedetect` with short thresholds; speech rate from word times; z-score against a rolling 30-60 s baseline | Yes (parse ffmpeg output) | [E] filters exist ([ebur128](https://ayosec.github.io/ffmpeg-filters-docs/4.3/Filters/Multimedia/ebur128.html), [silencedetect](https://ayosec.github.io/ffmpeg-filters-docs/4.3/Filters/Audio/silencedetect.html)); [E] raw loudness is weak, so only use deltas |
| 4 | Candidate spans + heuristic prefilter | Spans from a sentence start to a sentence end, 15-75 s; score with the cheap feature score below; keep top ~30 per hour | Yes | [E] Rhapsody: lexical/frequency baselines are near random, so this stage is a *recall filter*, not a judge |
| 5 | Optional LLM rerank | Local 3-4B Q4 model sees the shortlisted candidates, each as numbered sentences, returns flat JSON: category, `start_id`, `end_id`, four 1-5 scores, one-line reason; then one **comparative** pass across all candidates | Yes (HTTP to Ollama/llama.cpp via `urllib`) | [E] SupoClip and OpenShorts both found independent per-window scores incomparable and added a global rerank ([ai.py](https://raw.githubusercontent.com/FujiwaraChoki/supoclip/main/backend/src/ai.py), [OpenShorts](https://raw.githubusercontent.com/mutonby/openshorts/main/gemini_worker.py)) |
| 6 | Snap + dedupe | Map IDs to word times, snap, validate, drop overlaps >25% of the shorter clip, keep best | Yes | [E] OpenShorts tightened dedupe from 0.5 to 0.25 after the same punchline shipped twice ([clip_selection.py](https://raw.githubusercontent.com/mutonby/openshorts/main/clip_selection.py)) |
| 7 | Present, never publish | Ranked list in the plugin with category, hook line, reason, first-5-seconds score; add Resolve markers; log keep/reject/edit | Yes | [E] top fine-tuned precision is only 0.266 in Rhapsody; [I] human stays the final filter |

### Categories to detect

Tags below are the union of what the repos and clipper guides name. The ranking of categories by performance is **not** evidenced anywhere; the only peer-reviewed prior is that high-arousal content (awe, anger, surprise) gets shared more than sad/low-arousal content in news articles ([Berger & Milkman 2012](https://cssh.northeastern.edu/pandemic-teaching-initiative/wp-content/uploads/sites/43/2020/09/What-Makes-Online-Content-Viral.pdf)), so treat the order as a tiebreaker only.

| Category | Detection cue | Source |
|---|---|---|
| HOT_TAKE | Contrarian claim ("everyone says... actually"), strong stance with an actual claim | [E] AI-Youtube-Shorts-Generator "opinion bombs"; PodStack "Hot Take" fails "when it is only a strong tone with no actual claim" ([process-transcript.md](https://raw.githubusercontent.com/nmbrthirteen/podcli/main/.claude/commands/process-transcript.md)) |
| ARGUMENT / PUSHBACK | Speaker switches, short turns, overlap, disagreement words | [V] AutoClip lists "disagreement where host and guest actually push back" ([AutoClip](https://autoclip.dev/blog/how-to-clip-podcast-highlights)); diarization signal is [I] |
| REVEAL | A number, failure, secret, or first-time admission | [V] AutoClip; [E] OpenShorts "number/fact shock" |
| STORY | Setup, turn, payoff in under about 60 s | [E] PodStack "story beginnings"; Lumina "beginning/middle/payoff under a minute" [V] |
| FUNNY | Punchline followed by laughter or a pause/turn change | [E] FunnyNet-W treats the 8 s before a laughter onset as the funny moment ([arXiv 2401.04210](https://arxiv.org/html/2401.04210v1)) |
| EMOTIONAL | Vulnerability, anger, excitement; speech-rate and energy jump | [E] AI-Youtube-Shorts-Generator "emotional peaks" |
| QUOTABLE | Short, declarative, self-contained line | [E] PodStack "Quotability" axis; Klap "quotable lines" [V] |
| ADVICE / INSIGHT | Counterintuitive or practical takeaway | [E] SupoClip "mistakes or lessons, frameworks" |
| SURPRISING_DATA | Specific numbers, named entities | [V] ClipSpeed |
| TEASER / CLIFFHANGER | Open loop that makes you want the rest | [V] Rizzle hook list |

For hip hop and culture content, I would add BEEF/CALL-OUT (naming a person plus a claim about them) and RANK/GOAT-DEBATE as sub-tags of ARGUMENT and HOT_TAKE. That is [I]: no source tested these genres, and I found no data on how Whisper handles slang and names, so spot-check transcripts of your own material first.

### Scoring approach

Two layers, kept separate so you can see which one is wrong.

**Layer A, heuristic prefilter (cheap, deterministic).** Normalize every feature per episode (z-score or percentile) so loud or fast speakers do not dominate. Starting weights are [I]; no source publishes validated ones.

| Feature | Starting weight | Notes |
|---|---|---|
| Hook (first sentence: number, question, contrarian/negation phrases, second-person address) | 0.25 | Score the first ~5 s separately; the engagement literature defines hook success as watching past 5 s ([VQualA 2025](https://arxiv.org/pdf/2509.02969)) |
| Arousal (energy delta vs rolling baseline, speech-rate delta, laughter evidence, exclamations) | 0.25 | Smooth over a window; raw frame predictions over-fire and fragment ([arXiv 2609.17923](https://arxiv.org/pdf/2609.17923)) |
| Standalone (no leading pronoun/connective/back-reference, entities in sentence one) | 0.20 | Heuristic version of the check every repo prompts for |
| Specificity (numbers, names) | 0.15 | |
| Payoff (ends on a short declarative sentence, then laugh/pause/turn change) | 0.15 | |
| Penalties | subtract | Sponsor/CTA/intro lexicon, filler density, long silences, off-length. SupoClip's bad-pick list: "intros, sponsor or CTA sections, vague setup, contextless quote fragments, repeated points" |

**Layer B, rubric judgment (LLM or you).** Four 1-5 axes: Standalone value, Hook strength, Relevance to your audience, Quotability (PodStack's rubric, max 20), which maps onto the Hook / Standalone / Payoff / Shareability axes that recur across SupoClip, OpenShorts and PodStack [E]. Rank by Layer B; use Layer A as the prefilter and tiebreaker. Add two hard gates: Standalone >= 3 and Hook >= 3, else drop. Do not average the layers into a single "virality" number; nobody has shown such a number predicts views.

### Boundary rules

| Rule | Value | Source |
|---|---|---|
| Cut positions come from code, not the LLM | Return sentence IDs, map to word times | [E] OpenShorts: "LLMs are bad at millisecond arithmetic"; p90 gap between model proposal and nearest word was 0.4-0.5 s |
| Snap start | Nearest word start within 1.5 s, then lead into preceding silence by min(0.35 s, gap/2) | [E] OpenShorts `snap_clip_to_words` |
| Snap end | Nearest word end, then tail min(0.45 s, gap/2) | [E] same |
| Start on | First word of a sentence a cold viewer can follow | [E] SupoClip prompt |
| Never start on | Filler (like/um/well), bare agreement (yeah/right/exactly), unseen pronoun, back-reference ("as I said"), conjunction ("But the reason...", "So that's why...") | [E] SupoClip, PodStack |
| If it is an answer | Move start back to include the question if it is short (PodStack: if the question rambles past ~8 s, cut it or drop the moment); if the moment needs earlier context, fix it by moving the start earlier, never by trimming the ending | [E] PodStack, OpenShorts |
| End on | Last word of the sentence that lands the point; cut trailing summaries | [E] SupoClip, PodStack |
| Length | Accept 15-60 s, ideal 25-50 s (SupoClip constants); default request 30-60 s (Mux); punchlines 15-25 s, takes 30-60 s, over 90 s only with a real turn (AutoClip) | [E] code constants; [V] guides conflict (OpusClip says 15-30 s, Swell 30-90 s) and none shows data |
| Validate | finite times, start >= 0, end > start, end <= duration, length >= 0.5 s | [E] Mux ([prompt](https://www.mux.com/docs/prompts/podcast-clips)) |
| Reject outright | LLM span that cannot snap within tolerance (SupoClip uses 8 s to drop) | [E] |

### Local versus LLM: what to choose

| Choice | Recommendation | Reason |
|---|---|---|
| No LLM at all | Supported as "fast mode": Layer A only, 20-30 candidates for you to scrub | [E] Rhapsody says lexical baselines are near random, so label it "candidates, unranked-ish" |
| Local LLM | Qwen3-4B-Instruct-2507, Llama 3.2 3B, Phi-4-mini or Gemma 3 4B at Q4, context set explicitly to 4-8K, one model loaded at a time | [E] Qwen3-4B-2507 card: non-thinking, IFEval 83.4 ([HF](https://huggingface.co/Qwen/Qwen3-4B-Instruct-2507)); [V] speed/size ranges come from one blog ([InsiderLLM](https://insiderllm.com/guides/8gb-apple-silicon-local-ai/)). No benchmark of any 4B model on clip selection exists |
| Structured output | Ollama `format` schema or llama.cpp GBNF; flat schema; validate anyway | [V] under-7B models are poor at JSON from prompting alone, constraints cost 30-80% speed ([InsiderLLM](https://insiderllm.com/guides/structured-output-local-llms/)) |
| Cloud LLM | Optional toggle, off by default; sends only shortlisted text | [E] all major OSS tools default to a cloud LLM; Spotify's human-rated previews used Gemini 1.5 Pro |
| Fine-tuned small model | Phase 2: train on your own accept/reject log | [E] fine-tuning beat zero-shot by about 3x F1 in Rhapsody; checkpoints not verified as released |

## What the research actually shows: replay peaks are hard to predict, and position explains a lot

The only benchmark native to talk content is Rhapsody: 13,364 YouTube podcast episodes from 90 channels, each cut into 100 segments, with highlights defined as top-20 segments over a 0.5 replay score and the inflated first-segment value replaced by the second ([Rhapsody](https://arxiv.org/html/2505.19429v2)). Its results are the best calibration of what "good" means here.

| Method (test, n=2,467 episodes with a highlight) | Hit rate | Precision | F1 | AP |
|---|---|---|---|---|
| Random | 0.220 | 0.053 | 0.039 | 0.021 |
| Frequency baseline | 0.224 | 0.072 | 0.051 | 0.031 |
| GPT-4o zero-shot (text) | 0.265 | 0.088 | 0.057 | 0.032 |
| Gemini zero-shot (text) | 0.327 | 0.082 | 0.065 | 0.037 |
| Fine-tuned Llama-3.2-1B (text) | 0.452 | 0.202 | 0.163 | 0.134 |
| + HuBERT audio | 0.490 | 0.266 | 0.197 | 0.153 |

Three conclusions follow. First, zero-shot LLMs are barely above a frequency baseline on replay-derived labels, and GPT-4o predicted about 3.8 highlights per episode against 5.3 actual. Second, in-domain fine-tuning plus speech embeddings roughly triples F1, and the model did best on Comedy and Sports and worst on News & Politics, the genre closest to interviews. Third, even the best system tops out at precision 0.27, so a tool that auto-publishes is not supported by the evidence.

The steelman for LLMs: Most Replayed is a proxy, not taste. Mr.HiSum's user study found only 64.8% of annotators agreed with the replay label ([Mr.HiSum](https://papers.neurips.cc/paper_files/paper/2023/file/7f880e3a325b06e3601af1384a653038-Paper-Datasets_and_Benchmarks.pdf)), and in Spotify's human evaluation Gemini-picked episode previews were rated better-or-equal 81.09% of the time ([Spotify, ACL 2025](https://arxiv.org/html/2505.23908v1)). That is a different task (about 62 s previews, not viral Shorts), but it says LLMs can pick *coherent, self-contained* spans that humans like even when those spans do not match replay peaks. The synthesis: use the LLM for coherence and standalone-ness, which it does well, and do not trust it for "will this pop".

Position matters more than text. A transcript-only RoBERTa beat a position-only baseline by just ~0.022-0.027 mAP across about 13,000 videos ([workshop poster, abstract only](https://neurips.cc/virtual/2026/179968)), and lecture-video replay peaks were tied to visual transitions in 61% of categorized cases ([Kim et al. 2014](https://cs.rochester.edu/hci/pubs/pdfs/edX-MOOC-in-video-dropouts-peaks_LAS-2014.pdf)). Replay spikes are partly structural, so judge FLOW against a position-only baseline too. Visual models (Moment-DETR, UMT, TR-DETR) are poor fits: they are query-driven, built on CLIP/SlowFast frames, gain little from audio (TR-DETR QVHighlights mAP 42.62 to 43.10 with audio, TVSum 88.1 down to 87.1), and a static two-person podcast shot gives them almost nothing to see ([TR-DETR](https://arxiv.org/pdf/2401.02309)). A vision-only model barely beat random at predicting Most Replayed on vlogs, and humans themselves were at chance (alpha -0.017) in that study ([YTMR500](https://ar5iv.labs.arxiv.org/html/2309.06102)).

On engagement more broadly, content features predict short-video watch-through moderately: the best SnapUGC entries reached SROCC 0.707 using an audio-visual LLM, versus 0.439 for text-plus-music-category only ([VQualA 2025](https://arxiv.org/pdf/2509.02969)). Views are different: a 2026 preprint found content-only prediction at Spearman 0.448 rising to 0.612 once external trend context was added, so reach depends heavily on things a local tool cannot see ([Shorts-Cast](https://arxiv.org/html/2605.18653v1), single unreplicated preprint). I found no rigorous study of "first 3 seconds" hooks; those numbers are all vendor blog claims.

## How the tools do it: the same skeleton, no published validation

### Open source

Four active repos define the practical state of the art. Stars and push dates are from the ecosyste.ms mirror of GitHub metadata, fetched 12 Nov 2026.

| Repo | Approach | Boundary handling | Notes |
|---|---|---|---|
| [openshorts](https://github.com/mutonby/openshorts) (7.5k stars, MIT) | Two-pass Gemini: score every ~90 s window 0-100 under a "2-second test", shortlist, then detail pass picks clips; dedupe; viewer-clip "heat" from Twitch promotes windows | Word-boundary snap (+/-1.5 s, 0.35/0.45 s lead/tail); dedupe at 0.25 overlap | Comment: "a prompt is not a contract: the model regularly returned half of it" |
| [SupoClip](https://github.com/FujiwaraChoki/supoclip) (2.6k, AGPL) | 12-min windows with 2-min overlap; four 0-25 sub-scores (hook, engagement, value, shareability); then comparative rerank (best ~80-95, filler under 50) | Snap to transcript lines within 8 s or discard; replaces LLM text with real transcript | Ollama supported per README; clip budget about 1 per 5 min |
| [AI-Youtube-Shorts-Generator](https://github.com/Anil-matcha/AI-Youtube-Shorts-Generator) (6k, MIT) | Single LLM pass, eight "virality criteria" (hook, emotional peaks, opinion bombs, revelations, conflict, quotables, story peaks, practical value); rank = LLM's self-reported 0-100 | None in code: "never cut mid-sentence" lives only in the prompt | README points to a paid API for "better results" |
| [podcli / PodStack](https://github.com/nmbrthirteen/podcli) (81, AGPL) | whisper.cpp; Claude-scored 4x1-5 rubric; five content types; episode DB to stop re-suggesting published moments | Strict start/end rules (see boundary table) | README claims energy and laughter detection; I did not read that code [README only] |

[ClipsAI](https://github.com/ClipsAI/clipsai) is the contrast case: no LLM, TextTiling over sentence embeddings at several window sizes, with no ranking at all. It finds topical chapters (minimum clip default 15 s, maximum 900 s), not "best moments", and has been dormant since January 2024 ([clipfinder.py](https://raw.githubusercontent.com/ClipsAI/clipsai/main/clipsai/clip/clipfinder.py)). The lesson for FLOW: borrow its idea for locating where a topic's context begins, not as a clip finder. Avoid `prani11/yt-heatmap-clipper`; its README is unrelated and tells users to run a downloaded .exe.

Across all of them, the shared design principle is that the LLM *chooses* and deterministic code *places the cut*. None of the rubric scores has been validated against real views; only SupoClip even feeds platform analytics back, as a "tie-breaker only".

### Commercial products

| Tool | What the vendor says | Score | Independent evidence |
|---|---|---|---|
| OpusClip | Four components: hook, flow, value, trend, 0-99 ([help](https://help.opus.pro/docs/article/virality-score)); ClipAnything adds visual/audio and is "fine-tuned" on data from ~6M users ([blog](https://www.opus.pro/blog/opusclip-celebrates-30m-in-funding-and-the-launch-of-clipanything)) | Weights unpublished; its 2026 API blog lists three components, an internal inconsistency | One competitor-run test of six videos: best real performer scored 64, worst scored 87 ([BIGVU](https://bigvu.tv/blog/opus-clip-tested-2026-where-ai-wins-40-percent-discard/), competitor with unstated methods). Vendor claim "70+ predicts above-median ~75% of the time" is unsourced [V] |
| Riverside Magic Clips | Score 70-99 is *relative to other clips in the same batch* ([support](https://support.riverside.com/hc/en-us/articles/12124048765981)) | Not comparable across tools | None |
| Klap | Self-contained moments with hook, complete thought, payoff; types: stories, punchlines, quotable lines, big calls ([Klap](https://klap.app/blog/find-highlights-in-video-ai)) | 0-100, undefined | None |
| Vizard, Submagic, Descript | "High-retention segments", "virality score", "best highlights"; none documents signals | Undefined | Reviewers call Vizard consistent for single-speaker talk and Submagic's selection weaker ([Beebom](https://beebom.com/best-ai-short-video-makers-tested/), partner-influenced) |
| Munch | Vendor says the clipping product continues as "Munch Studio"; a rival claims it is gone | Unknown | Status conflicting; skip as a benchmark |
| Eklipse (streams) | In-game action, hype moments, voice cues; explicitly *not* chat | Automatic, no formula ([help](https://eklipse.gg/help/how-do-i-know-my-clips-viral-score)) | None |

The one public architecture description is Google Cloud's write-up for Glance: Speech-to-Text with word timestamps, Gemini reads the transcript only and proposes timestamps for about 60 s segments, cuts go at word-aligned times, and face tracking is a separate CV step ([Google Cloud](https://cloud.google.com/blog/products/media-entertainment/how-glance-turns-hours-of-video-into-mobile-ready-clips-with-ai)). That is the same skeleton as the OSS repos.

Reviewer failure modes cluster into boundary errors (mid-sentence or awkward starts and ends), missed context and subtle hooks, salience bias toward loud or keyword-dense or famous passages, weak performance off talking-head content, and downstream polish (captions, B-roll, reframing) ([Tools For Humans](https://www.toolsforhumans.ai/ai-tools/opus-clip), [BIGVU compilation](https://bigvu.tv/blog/opus-clip-tested-2026-where-ai-wins-40-percent-discard/)). Most of these reports come from rivals or from vendors of human editing, so the direction is credible but the rates are not. In that same competitor-run test, 47 of 76 clips were directly publishable and 10 unusable ([BIGVU](https://bigvu.tv/blog/opus-clip-tested-2026-where-ai-wins-40-percent-discard/)), so a roughly 60% keeper rate is a plausible upper-end expectation for talking-head content. The clipper-economy consensus is that the tools "solved cutting" and selection remains the human bottleneck ([Lumina](https://luminaclippers.com/blog/does-podcast-clipping-work), [V]).

## Signals beyond the transcript: useful as soft features, unreliable as triggers

| Signal | What works | What fails | Use in FLOW |
|---|---|---|---|
| Loudness / energy | Per-speaker deltas help; FFmpeg gives 10 Hz loudness | Highlights were only ~1.5 dB louder in RMS with heavy overlap; thresholded audio predicted 21.6% highlights versus 7.5% true, and fragmented ([arXiv 2609.17923](https://arxiv.org/pdf/2609.17923)) | Z-score vs rolling baseline, smooth, never threshold alone |
| Pitch / prosody | Classic commentator-excitement work used mean F0 and spectral centroid, per-speaker normalized ([Interspeech 2010](https://personal.utdallas.edu/~hynek/pdfs/Interspeech10_SportsHighlights.pdf)) | Not in FFmpeg core; no podcast ablations found | Phase 2, only if you add a pitch tracker |
| Speech rate | Computable free from word timestamps; FunnyNet-W names rate, pauses, volume jumps as cues | No sourced thresholds | Delta vs episode baseline |
| Laughter | Best published detector (Gillick ResNet, MIT) hit F1 0.752 on clean Switchboard but only 0.608 on noisy AudioSet ([ISCA](https://www.isca-archive.org/interspeech_2021/gillick21_interspeech.pdf)); stand-up work uses laughter as free supervision ([arXiv 2504.09049](https://arxiv.org/pdf/2504.09049)) | Whisper's laughter tags are undocumented and unreliable; Gillick repo has old pins | Soft feature, averaged over 0.5-1 s [I]; optional YAMNet (3.7M params) add-on |
| Speaker turns | Pyannote community-1 and Core ML ports; features like switch rate and overlap | Conversational DER runs 11-25%, overlap handled poorly ([HF 3.1](https://huggingface.co/pyannote/speaker-diarization-3.1)) | Coarse multi-second windows for ARGUMENT vs MONOLOGUE [I] |
| Speech emotion (SER) | Small models exist (emotion2vec ~90-300M) | DistilHuBERT fell from 61.4% UA on IEMOCAP to 46.6% on RAVDESS, "happy" collapsing into "anger" ([arXiv 2512.23435](https://arxiv.org/pdf/2512.23435v2)) | Skip; use energy and transcript sentiment |
| Text vs audio for humor | Text alone F1 77.8 beat audio alone 73.7; all three modalities 88.2 ([FunnyNet-W](https://arxiv.org/html/2401.04210v1)) | | Transcript first, audio second |

For smoothing, the esports study is the best evidence: a Gaussian smoothing kernel over about 30 s lifted mAP from 0.462 to 0.511, and a ranker beat a binary classifier ([Highlight detection in LoL broadcasts](https://eprints.whiterose.ac.uk/186731/1/Highlight_Journal_MLwA_2_.pdf)). Silence thresholds for conversation (-35 to -45 dB, 0.3-0.8 s) and laughter merge/drop rules (merge gaps under 0.5-1 s, drop events under 0.3-0.5 s) are my starting values [I]; FFmpeg's defaults (-60 dB, 2 s) are tuned for dead air, not beats.

### YouTube Most Replayed

yt-dlp exposes it as `info['heatmap']`, a list of `{start_time, end_time, value}` where value is `intensityScoreNormalized`, about 100 bins per video ([yt-dlp source](https://raw.githubusercontent.com/yt-dlp/yt-dlp/master/yt_dlp/extractor/youtube/_video.py)). It is a *relative* curve and exists only for sufficiently viewed videos (Mr.HiSum kept videos with at least 50,000 views). Because there are about 100 bins, each bin on a 2-hour episode spans roughly 72 s [I, arithmetic]. Known problems: unknown handling of partial rewatches and a self-fulfilling feedback loop (Mr.HiSum authors), first-segment inflation (Rhapsody), and peaks that visuals cannot explain (YTMR500). Best use, if you clip other people's YouTube podcasts: treat peaks as *window promoters* feeding the shortlist, the same pattern as OpenShorts' `promote_hot_windows` for Twitch viewer clips, then let the sentence snap and standalone gate decide the cut. No project I read implements the YouTube version. Hobby repos that scrape the SVG are tiny and fixed-length (10 s clips) ([ytb-most-replayed](https://raw.githubusercontent.com/Dorian25/ytb-most-replayed/master/README.md)). Treat it as optional input, since your own footage and non-YouTube sources will not have it.

## What fits on an 8GB M2 beside Resolve

Roughly 5-6 GB is usable by a model after macOS, and Resolve competes for the same pool, so plan on **3-4 GB** for anything FLOW loads [I]. Claimed 8GB figures from one blog: Llama 3.2 3B Q4 about 2.5 GB at 25-35 tok/s; Qwen 3 4B about 3.2 GB at 20-35 tok/s; 7B models "memory pressure within minutes", dropping to 3-5 tok/s when swapping ([InsiderLLM](https://insiderllm.com/guides/8gb-apple-silicon-local-ai/), [V], not measured by me). Ollama preallocates KV buffers and a default giant context can inflate memory (a Mac Studio test saw 15 GB resident at 262K context, versus 5.2 GB for MLX) ([Terminal Bytes](https://terminalbytes.com/ollama-vs-llama-cpp-vs-mlx-mac-2026/)), so always set `num_ctx` explicitly.

| Tier | Contents | RAM | Verdict |
|---|---|---|---|
| 0: ffmpeg only | ebur128, astats, silencedetect | negligible | Always on |
| 1: whisper.cpp small/base | Transcript with word times | about 1 GB for tiny; large-v3 needs ~10 GB, does not fit | Run first, then unload |
| 2: embeddings | all-MiniLM-L6-v2 or bge-small (33.4M params, MIT) for redundancy dedupe and topic span | trivial | Needs a lightweight runtime beyond stdlib; optional |
| 3: local LLM 3-4B Q4 | Rerank ~20-30 candidates | ~3 GB | Run sequentially, not alongside Whisper; unload before Resolve renders |
| 4: optional add-ons | YAMNet laughter, Core ML diarizer (FluidAudio, speakrs; 24x on MPS vs 529x Core ML on M4 Pro per [speakrs](https://github.com/avencera/speakrs/wiki)) | unmeasured | Only after Tier 0-3 pass your own eval |
| Skip | Whisper large, WhisperX + pyannote on MPS, emotion2vec large, 7B+ LLMs | | Too heavy beside Resolve [I] |

A one-hour talk is roughly 9-10k words [I]. Sending only the top ~20 candidates (~150-250 words each) to the LLM means a few thousand generated tokens, which is minutes; scoring every window of a 3-hour talk with an LLM is likely too slow and hot on a fanless Air, so the heuristic prefilter is what makes local feasible. Gaps I could not close: no measured prefill speed on a base 8GB M2, no measured Resolve footprint, no quality benchmark of any 4B model on clip selection, and no peak-RAM numbers for the diarizers. Test those on your machine before committing.

For evaluation, avoid grading by vibes. Mark your own best clips on about 20 episodes; report hit rate at temporal IoU >= 0.5 for FLOW, a position-only baseline, and random, using Rhapsody's hit-rate/precision/AP as the template; add blind side-by-side preference for FLOW versus OpusClip picks if you have a paid trial. Rhapsody's label recipe (100 segments, top-K over a threshold, fix the first-segment artifact) can also build a private dataset from your channels' retention data, and this is what the evidence supports for any later fine-tuning.

## What NOT to rely on

| Don't rely on | Why |
|---|---|
| An OpusClip-style virality score (or any vendor 0-99/0-100) | Weights unpublished, components inconsistent (4 vs 3), Riverside's is batch-relative, no public correlation with views; one rival-run test saw 64 outperform 87 [V]. Use ClipSpeed-style claims like "85+ gets 3-8x views" as marketing, not data |
| Zero-shot LLM ranking of "viral" | GPT-4o F1 0.057 vs 0.051 frequency baseline; insensitive to true highlight count [E] |
| LLM-emitted timestamps | Hallucinated or imprecise; OpenShorts p90 error 0.4-0.5 s; GDELT found them "steadfastly poor" [E]. Use sentence IDs |
| Independent per-window scores | Not comparable across windows; both new OSS repos added a global rerank [E] |
| Loudness alone | ~1.5 dB difference, heavy overlap, over-firing and fragmentation [E] |
| Whisper `[laughter]`/`(laughs)` tags | No documentation they are emitted; non-speech hallucination ~40% [E] |
| Laughter detector as a hard trigger | F1 ~0.61 in noisy audio; averaged soft feature only [E] |
| Categorical speech emotion | Cross-corpus collapse; unproven on real podcasts [E] |
| Diarization for exact cut points or banter labels | DER 11-25%, overlap weak; coarse windows only [E] |
| Most Replayed as ground truth | 64.8% human agreement; self-fulfilling, first-bin inflation, relative, only popular videos [E] |
| Visual DETR/UMT models | Visual-first, query-driven, tiny audio gains; static podcast frames [E] |
| Vendor numbers ("50-60% drop in first 3 s", "75% above median", ideal length rules) | No datasets, conflicting ranges [V] |
| Munch, ClipsAI, ShortGPT as references | Munch status disputed; ClipsAI dormant and rankless; ShortGPT is a video generator, not a clip finder |

## Conclusion

The field's open secret is that selection quality has not improved as fast as cutting quality. Everything that is reliably engineered, such as word-level snapping, sentence-start rules, grounding the LLM's text back to the transcript and tighter dedupe, is about *not producing broken clips*. The part sold as "virality" is unvalidated, and the one rigorous measurement we have says a small model trained on in-domain replay data beats frontier zero-shot models by about 3x while still being right only about a quarter of the time. That is good news for FLOW: the honest, shippable value is "a ranked shortlist of clean, self-contained candidates with a reason and a category," and the long-term moat is your own accept/reject and posted-performance log, which no vendor's score can see.

Two inferences deserve testing first because they would change the design. One: whether a 4B model on a base M2 can reliably judge standalone-ness and payoff on hip hop and culture slang (nobody has benchmarked it); if it cannot, the no-LLM fast mode plus your eyes may be the better default. Two: whether Most Replayed peaks promote good windows in your niche; it is cheap to check on a handful of episodes before wiring it in.
