# Portfolio video: sources and rendering

Builds `../field-failure-spc-portfolio.mp4`, its subtitles (`.en.srt`, `.en.vtt`), the 1920x1080
thumbnail and `../field-failure-spc-portfolio.render.json` (cue timings and the narration source).
The script, with the source of every figure, is `../field-failure-spc-portfolio-script.md`.

## Files

| File | Role |
|---|---|
| `narration.json` | Script: scenes and cues. One cue is one subtitle. `caption` overrides the subtitle text (for example "1.30" for "one point three zero"). |
| `build_video.py` | Checks the spoken figures against the data, builds the timeline from the takes, draws every frame (Pillow) and encodes with ffmpeg. |
| `narration/scene_<id>.mp3` + `.json` | One ElevenLabs take per scene with its character timestamps (voice "Stephany's clone", `eleven_multilingual_v2`, speed 1.12). `voice.json` records the settings. |
| `assets/sa-monogram-1024.png` | Official SA monogram (C2), rasterized unmodified from `sa-monogram-c2-forest.svg`; same file as in the FlowForge SLP and Wire Harness Should-Cost videos. The repository's `app/assets/sa-monogram-*.svg` is the app's simplified icon and is not used here. |
| `.cache/` | Decoded audio, review stills and frames (ignored by git). |

Visual inputs: frames 0 and 3 of `docs/media/app-tour.gif` (the Streamlit app), and four report
figures in `reports/figures/` (Ishikawa, X-bar and R for machine A, capability histograms, Gage
R&R study variation). The complaints Pareto, the per-vehicle bars, the machine B X-bar chart, the
Cpk bars, the %GRR band and the control plan table are drawn from `reports/tables/*.csv`,
`data/simulated/` and `data/pfmea/control_plan.csv`, not from images.

## Requirements

- Python 3.11 or later with Pillow, numpy, pandas and imageio-ffmpeg (ffmpeg comes with
  imageio-ffmpeg).
- Fonts installed: IBM Plex Sans, IBM Plex Mono and Newsreader.
- Windows, for the draft voice only (System.Speech). Recorded takes work anywhere.
- Optional: `data/processed/` (git-ignored, rebuilt by `python -m src.data.download_nhtsa` and
  `python -m src.data.download_faa_sdr`). When present, the NHTSA and FAA counts on screen are also
  recounted from it; otherwise they are read from the README data table and the committed Pareto
  tables.

## Narration with ElevenLabs

Set the key in your own shell (it is read from the environment and never written to disk), then
generate the missing takes and render in one step:

```powershell
$env:ELEVENLABS_API_KEY = [Environment]::GetEnvironmentVariable('ELEVENLABS_API_KEY','User')
python docs/media/video/source/build_video.py --elevenlabs-voice "Stephany's clone"
```

Each scene is read as one continuous take (endpoint `with-timestamps`, `mp3_44100_128`), so the
voice keeps its rhythm across sentences; the character timestamps place each subtitle and time
the on-screen highlights. Options: `--elevenlabs-model` (default `eleven_multilingual_v2`),
`--stability` (0.55), `--similarity` (0.7), `--speed` (1.12); style 0, speaker boost off.
Existing takes are kept; delete `narration/scene_<id>.mp3` and `.json` to regenerate a scene. If a
scene's text in `narration.json` changes, the build stops until its take is regenerated.

## Rendering

```powershell
python docs/media/video/source/build_video.py              # video, subtitles, thumbnail
python docs/media/video/source/build_video.py --stills     # review frames in .cache/stills
python docs/media/video/source/build_video.py --no-captions # also a version without burned-in captions
```

Timing follows the takes: each scene adds 0.4 s before its take and 0.45 s after it (plus `hold`
where set), with 0.4 s crossfades and 30 ms fades at every audio edge. Subtitles end before the
next one starts.

Audio clean-up: high-pass at 80 Hz, a light non-local-means denoiser that removes the voice
clone's microphone hiss in pauses, and loudness normalization to −16 LUFS (true peak −1.5 dB).
The denoiser is ffmpeg's `anlmdn` (s=0.0005, p=0.002, r=0.006, m=15) reimplemented in numpy
(`nlmeans`), because `anlmdn` in the bundled ffmpeg 9.0.2 crashes intermittently with heap
corruption on Windows; the port matches `anlmdn`'s output (correlation 0.99999 on the FlowForge
SLP narration). It takes about a minute.

The MP4 uses `+faststart` for web playback. The render writes `*.partial.mp4` and then replaces
the final file; close any player that has the MP4 open first.
