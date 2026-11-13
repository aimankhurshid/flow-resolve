# Campaign workflow (Mike Majlak x Rebel Audio) and the drag-and-drop goal

Source: 15 short street-interview videos, downloaded at original quality to
`/Volumes/AimanTB/Resolve_Work/Campaigns/Mike_Majlak_Rebel_Audio/` (`Clips/`, `Assets/`, `Picture/`).
Resolve project name: `MajlakRebel_Campaign` (one project for all 15 videos).

## Steps today
1. Create the project, check Project Settings > Working Folders > Proxy generation location (`/Volumes/AimanTB/Resolve_Work/Proxies`).
2. Import the 15 clips, then by hand: select all > right-click > Proxy Media > Generate Proxy Media. (Resolve scripting cannot do this.) Turn on Playback > Use Proxy Media if available.
3. FLOW > Find clips > Pick video(s) > Analyze (ffmpeg and whisper run outside Resolve, one file at a time, fine on 8 GB).
4. Smart pass by Claude in chat: read `FlowTools/episodes/<key>/episode.txt` and `sheets/`, write `smart.json` per key, press Reload smart picks.
5. Review: tick clips, Make timelines (spoken / with context / reordered), then Keep / Skip / Fix in the review queue. Only Keeps get captions later.
6. Captions come later. Add the Rebel Audio logo/watermark by hand in CapCut after export.

## Campaign checks (to add to FLOW)
- Description sentence: "Rebel Audio is a podcast editing tool in your pocket it can edit your full podcast in just one click."
- #RebelAudio in the caption and tag @rebelaudioai in the description.
- Mike prominently featured (manual tick).
- Quality edit with captions, no duplicate reposts, no boosting posts, clips must stay up.

## Drag-and-drop target
Drop the folder of videos onto FLOW. FLOW creates/opens the project, imports them, checks proxies (warns, since proxies stay manual), runs Analyze per file, shows the review queue. Not built yet.
