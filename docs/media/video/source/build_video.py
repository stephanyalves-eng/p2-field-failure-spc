"""Render the Field Failure & SPC portfolio video (1920x1080, 30 fps, H.264 + AAC).

Run from the repository root:

    python docs/media/video/source/build_video.py            # full render
    python docs/media/video/source/build_video.py --stills   # key frames only, as PNG, for review

Inputs: narration.json (script); the committed analysis tables in reports/tables, the simulated
crimp data and its truth file in data/simulated, the control plan in data/pfmea and the README
(every chart and figure on screen is read from them, and the spoken figures are checked against
them); the analysis figures in reports/figures; the app GIF in docs/media; and
assets/sa-monogram-1024.png (SA monogram). When the git-ignored data/processed files exist, the
NHTSA and FAA counts are also recounted from them.

Narration: for each scene, narration/scene_<id>.mp3 with its character timings is used when
present (ElevenLabs take). Otherwise a draft clip per cue is made with the Windows System.Speech
voice named by --draft-voice. Timing, subtitles and motion follow the takes.

Needs: Python 3.11+, Pillow, numpy, pandas, imageio-ffmpeg; IBM Plex Sans, IBM Plex Mono and
Newsreader installed (Windows font folders are searched).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import re
import subprocess
import sys
import wave
from dataclasses import dataclass, field
from pathlib import Path

import imageio_ffmpeg
import numpy as np
import pandas as pd
from PIL import Image, ImageDraw, ImageFont

SRC = Path(__file__).resolve().parent
OUT = SRC.parent
ROOT = SRC.parents[3]
TABLES = ROOT / "reports" / "tables"
FIGS = ROOT / "reports" / "figures"
SIM = ROOT / "data" / "simulated"
PROCESSED = ROOT / "data" / "processed"
MEDIA = ROOT / "docs" / "media"
CACHE = SRC / ".cache"
NARR = SRC / "narration"
FF = imageio_ffmpeg.get_ffmpeg_exe()

W, H, FPS, SR = 1920, 1080, 30, 48000
NAME = "field-failure-spc-portfolio"
PROJECT = "Field Failure & SPC"

# SA Design System 2.0 (brief values; text, muted and grid from the design system tokens)
FOREST, SAGE, IVORY, BRONZE = "#06402B", "#8FAF9E", "#F6F3E8", "#C97A3A"
TEXT, MUTED, GRID, APPBG = "#2B2F2E", "#4F615A", "#E2DCCB", "#FBF9F4"
MINUS = "−"

# timing (seconds)
LEAD, GAP, TAIL, XFADE = 0.4, 0.25, 0.45, 0.4
# narration clean-up: rumble high-pass at 80 Hz, light non-local-means denoise (removes the
# clone's mic hiss in pauses without dulling speech), loudness to -16 LUFS. The denoiser is
# ffmpeg's anlmdn (s=0.0005, p=0.002, r=0.006, m=15) reimplemented in numpy (`nlmeans`), because
# anlmdn in the bundled ffmpeg 9.0.2 crashes intermittently with heap corruption on Windows.
NLM = {"s": 0.0005, "p": 0.002, "r": 0.006, "m": 15.0}


# ----------------------------------------------------------------------------- helpers
def hexrgb(h: str) -> tuple[int, int, int]:
    h = h.lstrip("#")
    return tuple(int(h[i : i + 2], 16) for i in (0, 2, 4))  # type: ignore[return-value]


def mix(c1: str, c2: str, a: float) -> tuple[int, int, int]:
    """Colour c1 blended over c2 with opacity a."""
    a = max(0.0, min(1.0, a))
    x, y = hexrgb(c1), hexrgb(c2)
    return tuple(round(y[i] + (x[i] - y[i]) * a) for i in range(3))  # type: ignore[return-value]


def ease(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return t * t * t * (t * (6 * t - 15) + 10)  # smootherstep


def fade(t: float, t0: float, dur: float = 0.45) -> float:
    return ease((t - t0) / dur)


def lerp(a: float, b: float, e: float) -> float:
    return a + (b - a) * e


def ffpipe(args: list, data: np.ndarray | None) -> bytes:
    """Run ffmpeg with mono float32 PCM on stdin (when data is given) or stdout (when not)."""
    cmd = [FF, "-y", "-hide_banner", "-loglevel", "error"]
    if data is not None:
        cmd += ["-f", "f32le", "-ar", str(SR), "-ac", "1", "-i", "-", *map(str, args)]
        stdin = data.astype(np.float32).tobytes()
    else:
        cmd += [*map(str, args), "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"]
        stdin = None
    return subprocess.run(cmd, input=stdin, capture_output=True, check=True).stdout


def nlmeans(
    x: np.ndarray,
    s: float = NLM["s"],
    p: float = NLM["p"],
    r: float = NLM["r"],
    m: float = NLM["m"],
) -> np.ndarray:
    """Audio non-local means, as ffmpeg's anlmdn computes it (libavfilter/af_anlmdn.c).

    Each sample becomes a weighted mean of the samples within +/- r seconds whose surrounding
    patch (+/- p seconds) is similar: weight exp(-ssd * sw), sw = 65536 / (4K + 2) / sqrt(s),
    dropped when ssd * sw >= m. Checked against anlmdn's own output on the FlowForge narration:
    correlation 0.99999, residual -52 dB, same pause noise (anlmdn adds an 8 ms delay, this
    does not).
    """
    k, srch = round(p * SR), round(r * SR)
    sw = (65536.0 / (4 * k + 2)) / math.sqrt(s)
    pad = k + srch
    xp = np.concatenate([np.zeros(pad), x.astype(np.float64), np.zeros(pad)])
    n = len(xp)
    num, den = xp.copy(), np.ones(n)
    for d in range(1, srch + 1):
        c = np.concatenate([[0.0], np.cumsum((xp[: n - d] - xp[d:]) ** 2)])
        i = np.arange(k, n - d - k)
        w = np.zeros(n - d)
        ssd = (c[i + k + 1] - c[i - k]) * sw
        w[k : n - d - k] = np.where(ssd < m, np.exp(-np.minimum(ssd, m)), 0.0)
        num[: n - d] += w * xp[d:]
        den[: n - d] += w
        num[d:] += w * xp[: n - d]
        den[d:] += w
    return (num / den)[pad : pad + len(x)].astype(np.float32)


def ffrun(*args: object) -> None:
    subprocess.run([FF, "-y", "-hide_banner", "-loglevel", "error", *map(str, args)], check=True)


_FONT_DIRS = [
    Path(os.environ.get("LOCALAPPDATA", "")) / "Microsoft" / "Windows" / "Fonts",
    Path("C:/Windows/Fonts"),
    Path.home() / ".fonts",
    Path("/usr/share/fonts"),
    Path("/Library/Fonts"),
]
_font_cache: dict[tuple[str, int], ImageFont.FreeTypeFont] = {}


def font(file: str, size: int) -> ImageFont.FreeTypeFont:
    key = (file, size)
    if key not in _font_cache:
        for d in _FONT_DIRS:
            hits = list(d.rglob(file)) if d.is_dir() else []
            if hits:
                _font_cache[key] = ImageFont.truetype(str(hits[0]), size)
                break
        else:
            sys.exit(f"Font {file} not found; install IBM Plex Sans/Mono and Newsreader.")
    return _font_cache[key]


def serif(s: int) -> ImageFont.FreeTypeFont:
    return font("Newsreader-Medium.ttf", s)


def serif_i(s: int) -> ImageFont.FreeTypeFont:
    return font("Newsreader-Italic.ttf", s)


def sans(s: int) -> ImageFont.FreeTypeFont:
    return font("IBMPlexSans-Regular.ttf", s)


def sans_m(s: int) -> ImageFont.FreeTypeFont:
    return font("IBMPlexSans-Medium.ttf", s)


def sans_sb(s: int) -> ImageFont.FreeTypeFont:
    return font("IBMPlexSans-SemiBold.ttf", s)


def mono(s: int) -> ImageFont.FreeTypeFont:
    return font("IBMPlexMono-Regular.ttf", s)


def mono_m(s: int) -> ImageFont.FreeTypeFont:
    return font("IBMPlexMono-Medium.ttf", s)


def wrap(text: str, f: ImageFont.FreeTypeFont, width: int) -> list[str]:
    lines, cur = [], ""
    for w in text.split():
        trial = f"{cur} {w}".strip()
        if f.getlength(trial) <= width or not cur:
            cur = trial
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def tracked(d: ImageDraw.ImageDraw, xy, text, f, fill, track=0.12, anchor="l"):
    """Letter-spaced text (mono kickers). anchor: l, m or r on the x axis; y is the top."""
    x, y = xy
    total = sum(f.getlength(c) for c in text) + track * f.size * (len(text) - 1)
    x = x - total / 2 if anchor == "m" else x - total if anchor == "r" else x
    for c in text:
        d.text((x, y), c, font=f, fill=fill)
        x += f.getlength(c) + track * f.size
    return total


# ----------------------------------------------------------------------------- data
@dataclass
class Facts:
    vehicles: pd.DataFrame  # README data table: complaints and recall campaigns per model
    n_complaints: int
    n_recalls: int
    n_sdr: int
    recounted: bool  # NHTSA and FAA counts also recounted from data/processed
    compl: pd.DataFrame  # complaints Pareto by component group
    recalls: pd.DataFrame
    modes: pd.DataFrame  # electrical complaints by failure mode
    sdr_part: pd.DataFrame
    crimp: pd.DataFrame
    truth: dict
    cap: pd.DataFrame
    limits: pd.DataFrame
    signals: pd.DataFrame
    rshift: pd.DataFrame
    gauge: pd.DataFrame
    ndc: int
    plan: pd.DataFrame
    target: float  # Cpk acceptance target
    readme: str
    eight_d: str

    def share(self, df: pd.DataFrame, label: str) -> float:
        return float(df.set_index("label").loc[label, "share"])

    @property
    def grr(self) -> float:
        return float(self.gauge.set_index("source").loc["Total Gage R&R", "pct_study_var"])

    def cpk(self, ds: str, col: str = "cpk") -> float:
        return float(self.cap.loc[ds, col])

    @property
    def xbar_b(self) -> pd.Series:
        """Subgroup means of machine B, indexed by subgroup (production order)."""
        b = self.crimp[self.crimp.machine == "B"]
        return b.groupby("subgroup").crimp_height_mm.mean()

    @property
    def sig_b(self) -> list[int]:
        s = self.signals
        return sorted(s[(s.machine == "B") & (s.chart == "X-bar")].subgroup)


def load_facts() -> Facts:
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    rows = re.findall(
        r"^\| (Tesla Model 3|Hyundai Ioniq 5|Chevrolet Bolt EV|Ford Mustang Mach-E) \| ([\d,]+) \| "
        r"(\d+) \|$",
        readme,
        flags=re.M,
    )
    vehicles = pd.DataFrame(rows, columns=["model", "complaints", "recalls"])
    vehicles[["complaints", "recalls"]] = vehicles[["complaints", "recalls"]].map(
        lambda v: int(v.replace(",", ""))
    )
    tot = re.search(r"\| \*\*Total\*\* \| \*\*([\d,]+)\*\* \| \*\*(\d+)\*\* \|", readme)
    if tot is None or len(vehicles) != 4:
        sys.exit("README data table (complaints and recalls per vehicle) not found.")
    n_compl, n_rec = int(tot[1].replace(",", "")), int(tot[2])
    sdr_part = pd.read_csv(TABLES / "faa_sdr_a320_ata24_part_pareto.csv")
    n_sdr = int(sdr_part["count"].sum())

    recounted = False
    pc, pr = (PROCESSED / n for n in ("nhtsa_complaints.csv", "nhtsa_recalls.csv"))
    pf = PROCESSED / "faa_sdr_a320_ata24.csv"
    if pc.exists() and pr.exists() and pf.exists():
        c = pd.read_csv(pc, usecols=["ODINO", "MODELTXT"], low_memory=False)
        r = pd.read_csv(pr, usecols=["CAMPNO", "MODELTXT"], low_memory=False)
        names = {
            "MODEL 3": "Tesla Model 3",
            "IONIQ 5": "Hyundai Ioniq 5",
            "BOLT EV": "Chevrolet Bolt EV",
            "MUSTANG MACH E": "Ford Mustang Mach-E",
        }
        cc = c.groupby("MODELTXT").ODINO.nunique().rename(index=names)
        rc = r.groupby("MODELTXT").CAMPNO.nunique().rename(index=names)
        v = vehicles.set_index("model")
        if not (
            (cc.reindex(v.index) == v.complaints).all()
            and (rc.reindex(v.index) == v.recalls).all()
            and c.ODINO.nunique() == n_compl
            and r.CAMPNO.nunique() == n_rec
            and len(pd.read_csv(pf, usecols=[0])) == n_sdr
        ):
            sys.exit("data/processed no longer matches the README counts.")
        recounted = True

    return Facts(
        vehicles=vehicles,
        n_complaints=n_compl,
        n_recalls=n_rec,
        n_sdr=n_sdr,
        recounted=recounted,
        compl=pd.read_csv(TABLES / "nhtsa_complaints_pareto.csv"),
        recalls=pd.read_csv(TABLES / "nhtsa_recalls_pareto.csv"),
        modes=pd.read_csv(TABLES / "nhtsa_electrical_failure_modes_pareto.csv"),
        sdr_part=sdr_part,
        crimp=pd.read_csv(SIM / "crimp_height.csv"),
        truth=json.loads((SIM / "crimp_truth.json").read_text(encoding="utf-8")),
        cap=pd.read_csv(TABLES / "capability.csv").set_index("data set"),
        limits=pd.read_csv(TABLES / "spc_limits.csv", index_col=0),
        signals=pd.read_csv(TABLES / "spc_signal_log.csv"),
        rshift=pd.read_csv(TABLES / "spc_range_by_shift.csv"),
        gauge=pd.read_csv(TABLES / "msa_gage_evaluation.csv"),
        ndc=int(pd.read_csv(TABLES / "msa_vs_truth.csv", index_col=0).loc["ndc", "estimated"]),
        plan=pd.read_csv(ROOT / "data" / "pfmea" / "control_plan.csv"),
        target=float(re.search(r"\| ≥ (\d\.\d+) to accept", readme)[1]),
        readme=readme,
        eight_d=(ROOT / "reports" / "8D.md").read_text(encoding="utf-8"),
    )


def check_narration(f: Facts) -> None:
    """The narration states these figures in words; stop if the data no longer supports them."""
    sb = f.sig_b
    b_ids = sorted(f.crimp.loc[f.crimp.machine == "B", "subgroup"].unique())
    first = f.truth["special_causes"][0]["first_subgroup"]
    plan = f.plan.set_index("char_no")
    sp = f.cpk("All data, before", "cpk_low_95"), f.cpk("All data, before", "cpk_high_95")
    checks = {
        "four electric vehicles": len(f.vehicles) == 4,
        "7,483 complaints, 87 recalls (on screen)": (f.n_complaints, f.n_recalls) == (7483, 87),
        "154 FAA SDRs, A320 family (on screen)": f.n_sdr == 154,
        "1,800 simulated parts (on screen)": len(f.crimp) == 1800,
        "two planted special causes": len(f.truth["special_causes"]) == 2,
        "electrical system leads complaints": f.compl.label.iloc[0] == "Electrical system",
        "electrical system leads recalls": f.recalls.label.iloc[0] == "Electrical system",
        "21% of complaints, 31% of recalls (on screen)": (
            round(f.share(f.compl, "Electrical system") * 100),
            round(f.share(f.recalls, "Electrical system") * 100),
        )
        == (21, 31),
        "wiring 6% of EV electrical, 10% of A320 (on screen)": (
            round(f.share(f.modes, "Wiring, connector or terminal") * 100),
            round(f.share(f.sdr_part, "Wiring, connector or terminal") * 100),
        )
        == (6, 10),
        "8D on recall 22V-317, swapped cavities, 7 vehicles": "22V-317" in f.eight_d
        and "7 vehicles in the final report" in f.eight_d
        and "installed into each other's cavities" in f.readme,
        "tool change caught at once (first shifted subgroup)": sb[0] == first,
        "90 of 90 later B subgroups flagged, none before": sb == [s for s in b_ids if s >= first]
        and len(sb) == 90,
        "Cpk 1.30": round(f.cpk("All data, before"), 2) == 1.30,
        "target 1.33": f.target == 1.33,
        "95% interval 1.26 to 1.35 (on screen)": tuple(round(v, 2) for v in sp) == (1.26, 1.35),
        "1.61 without the special causes": round(f.cpk("All data, after removal"), 2) == 1.61,
        "app Cpk 1.20 on machine B (on screen)": round(f.cpk("Machine B, before"), 2) == 1.20,
        "24 percent R and R, conditional": round(f.grr) == 24 and 10 <= f.grr <= 30,
        "24.2% and ndc 5 (on screen)": round(f.grr, 1) == 24.2 and f.ndc == 5,
        "control plan: charts per machine and shift": "per machine and shift"
        in plan.loc[1, "control_method"],
        "control plan: first-off check after tool changes": "First-off"
        in plan.loc[2, "control_method"]
        and "tool" in plan.loc[2, "frequency"],
        "not released as is (on screen)": "should not be released as is" in f.readme,
    }
    bad = [k for k, ok in checks.items() if not ok]
    if bad:
        sys.exit(f"Narration no longer matches the data: {bad}")
    extra = " and data/processed" if f.recounted else ""
    print(f"narration figures verified against the tables{extra} ({len(checks)} checks)")


# ----------------------------------------------------------------------------- audio
def draft_tts(text: str, voice: str, rate: int) -> Path:
    key = hashlib.sha1(f"{voice}|{rate}|{text}".encode()).hexdigest()[:16]
    out = CACHE / f"tts_{key}.wav"
    if out.exists():
        return out
    CACHE.mkdir(exist_ok=True)
    txt = CACHE / f"tts_{key}.txt"
    txt.write_text(text, encoding="utf-8")
    ps = (
        "Add-Type -AssemblyName System.Speech;"
        "$s=New-Object System.Speech.Synthesis.SpeechSynthesizer;"
        f"$s.SelectVoice('{voice}');$s.Rate={rate};"
        f"$s.SetOutputToWaveFile('{out}');"
        f"$s.Speak([IO.File]::ReadAllText('{txt}'));$s.Dispose()"
    )
    subprocess.run(["powershell", "-NoProfile", "-Command", ps], check=True)
    return out


def decode(path: Path) -> np.ndarray:
    """Decode any audio file to 48 kHz mono float32 (cached)."""
    key = hashlib.sha1(f"{path}|{path.stat().st_mtime_ns}".encode()).hexdigest()[:16]
    wav = CACHE / f"pcm_{key}.wav"
    if not wav.exists():
        CACHE.mkdir(exist_ok=True)
        ffrun("-i", path, "-ac", 1, "-ar", SR, "-sample_fmt", "s16", wav)
    with wave.open(str(wav)) as w:
        return (
            np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32768
        )


def edge_fades(a: np.ndarray, ms: float = 25) -> np.ndarray:
    """Short raised-cosine fades so no clip starts or stops on a non-zero sample."""
    n = min(int(SR * ms / 1000), len(a) // 2)
    if n:
        r = 0.5 - 0.5 * np.cos(np.linspace(0, np.pi, n, dtype=np.float32))
        a = a.copy()
        a[:n] *= r
        a[-n:] *= r[::-1]
    return a


def trim_quiet(a: np.ndarray, thr_db: float = -50, pad: float = 0.12) -> np.ndarray:
    """Trim leading/trailing silence with a low threshold and a generous pad (draft clips)."""
    loud = np.flatnonzero(np.abs(a) > 10 ** (thr_db / 20))
    if len(loud):
        p = int(pad * SR)
        a = a[max(0, loud[0] - p) : loud[-1] + p]
    return edge_fades(a)


@dataclass
class Cue:
    id: str
    text: str
    caption: str
    start: float = 0.0
    end: float = 0.0
    show_end: float = 0.0  # subtitle end: 0.15 s after speech, never past the next cue


@dataclass
class Scene:
    id: str
    cues: list[Cue]
    start: float = 0.0
    end: float = 0.0
    segments: list[tuple[float, np.ndarray]] = field(default_factory=list)
    text: str = ""
    char_t: list[float] = field(default_factory=list)  # absolute start time of each character

    def c(self, i: int) -> float:
        """Start time of the scene's i-th cue, relative to the scene."""
        return self.cues[i].start - self.start

    def at(self, word: str) -> float:
        """Start time of the first occurrence of `word` in the scene's narration, relative."""
        return self.char_t[self.text.index(word)] - self.start


def scene_text(scene: dict) -> str:
    return " ".join(c["text"] for c in scene["cues"])


def recorded_label() -> str:
    meta = NARR / "voice.json"
    if meta.exists():
        m = json.loads(meta.read_text(encoding="utf-8"))
        return f"{m['provider']} voice '{m['voice']}' ({m['model_id']}, one take per scene)"
    return "recorded takes"


def elevenlabs_takes(
    voice_name: str, model: str, stability: float, similarity: float, speed: float
) -> None:
    """Write narration/scene_<id>.mp3 and its character timings for scenes that have no take yet.

    One continuous take per scene keeps the prosody natural; the character timestamps place the
    subtitles. The API key is read from ELEVENLABS_API_KEY and never stored. Delete a scene's
    .mp3 and .json to regenerate it.
    """
    import base64
    import urllib.error
    import urllib.request

    key = os.environ.get("ELEVENLABS_API_KEY")
    if not key:
        sys.exit("Set ELEVENLABS_API_KEY in this shell to generate ElevenLabs narration.")
    hdr = {
        "xi-api-key": key,
        "Content-Type": "application/json",
        "User-Agent": "portfolio-video/1.0",
    }

    def call(req):
        try:
            with urllib.request.urlopen(req) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            sys.exit(
                f"ElevenLabs {e.code} on {req.full_url.split('?')[0]}: "
                f"{e.read().decode(errors='replace')[:500]}"
            )

    voices = json.loads(
        call(urllib.request.Request("https://api.elevenlabs.io/v1/voices", headers=hdr))
    )["voices"]
    match = [v for v in voices if v["name"].strip().lower() == voice_name.strip().lower()]
    if not match:
        sys.exit(f"Voice {voice_name!r} not found. Voices: {[v['name'] for v in voices]}")
    vid = match[0]["voice_id"]
    scenes = json.loads((SRC / "narration.json").read_text(encoding="utf-8"))["scenes"]
    texts = [scene_text(sc) for sc in scenes]
    NARR.mkdir(exist_ok=True)
    settings = {
        "stability": stability,
        "similarity_boost": similarity,
        "style": 0.0,
        "use_speaker_boost": False,
        "speed": speed,
    }
    for i, sc in enumerate(scenes):
        mp3, js = NARR / f"scene_{sc['id']}.mp3", NARR / f"scene_{sc['id']}.json"
        if mp3.exists() and js.exists():
            continue
        body = {
            "text": texts[i],
            "model_id": model,
            "voice_settings": settings,
            "previous_text": texts[i - 1] if i else None,
            "next_text": texts[i + 1] if i + 1 < len(texts) else None,
        }
        url = f"https://api.elevenlabs.io/v1/text-to-speech/{vid}/with-timestamps?output_format=mp3_44100_128"
        res = json.loads(
            call(
                urllib.request.Request(
                    url, data=json.dumps(body).encode(), headers=hdr, method="POST"
                )
            )
        )
        mp3.write_bytes(base64.b64decode(res["audio_base64"]))
        js.write_text(
            json.dumps({"text": texts[i], "alignment": res["alignment"]}), encoding="utf-8"
        )
        print(f"  ElevenLabs take for scene {sc['id']} written")
    (NARR / "voice.json").write_text(
        json.dumps(
            {
                "provider": "ElevenLabs",
                "voice": voice_name,
                "model_id": model,
                **settings,
                "takes": "one per scene, with character timestamps",
            },
            indent=2,
        ),
        encoding="utf-8",
    )


def build_timeline(voice: str, rate: int) -> tuple[list[Scene], float, str]:
    spec = json.loads((SRC / "narration.json").read_text(encoding="utf-8"))
    scenes, t, sources = [], 0.0, set()
    for s in spec["scenes"]:
        cues = [Cue(c["id"], c["text"], c.get("caption", c["text"])) for c in s["cues"]]
        sc = Scene(s["id"], cues, start=t)
        t += LEAD
        mp3, js = NARR / f"scene_{s['id']}.mp3", NARR / f"scene_{s['id']}.json"
        if mp3.exists() and js.exists():
            sources.add(recorded_label())
            al = json.loads(js.read_text(encoding="utf-8"))
            text, st, en = (
                al["text"],
                al["alignment"]["character_start_times_seconds"],
                al["alignment"]["character_end_times_seconds"],
            )
            if text != scene_text(s):
                sys.exit(
                    f"Scene {s['id']}: narration.json changed; "
                    f"delete {mp3.name} and {js.name} to regenerate."
                )
            audio = decode(mp3)
            t0 = max(0.0, st[0] - 0.15)
            t1 = min(len(audio) / SR, en[-1] + 0.35)
            seg = edge_fades(audio[int(t0 * SR) : int(t1 * SR)], 30)
            pos = 0
            for cue, c in zip(cues, s["cues"], strict=True):
                i = text.index(c["text"], pos)
                j = i + len(c["text"]) - 1
                pos = j + 1
                cue.start, cue.end = t + st[i] - t0, t + en[j] - t0
            sc.text, sc.char_t = text, [t + x - t0 for x in st]
            sc.segments.append((t, seg))
            t += len(seg) / SR
        else:
            for cue, c in zip(cues, s["cues"], strict=True):
                rec = next(
                    (p for e in ("wav", "mp3", "m4a") if (p := NARR / f"{c['id']}.{e}").exists()),
                    None,
                )
                sources.add("recorded clips" if rec else f"draft ({voice})")
                seg = trim_quiet(decode(rec or draft_tts(c["text"], voice, rate)))
                cue.start, cue.end = t + 0.1, t + len(seg) / SR - 0.1
                k = len(c["text"]) + 1
                sc.char_t += [cue.start + (cue.end - cue.start) * q / k for q in range(k)]
                sc.text += c["text"] + " "
                sc.segments.append((t, seg))
                t += len(seg) / SR + GAP
            t -= GAP
        t += TAIL + float(s.get("hold", 0))
        sc.end = t
        scenes.append(sc)
    allc = [c for sc in scenes for c in sc.cues]
    for c, nxt in zip(allc, [*allc[1:], None], strict=True):
        c.show_end = c.end + 0.15 if nxt is None else min(c.end + 0.15, nxt.start - 0.04)
    return scenes, t, " + ".join(sorted(sources))


def write_narration(scenes: list[Scene], total: float) -> Path:
    buf = np.zeros(int(math.ceil(total * SR)) + SR, dtype=np.float32)
    for s in scenes:
        for t, seg in s.segments:
            i = int(round(t * SR))
            buf[i : i + len(seg)] += seg
    pcm = (np.clip(buf[: int(total * SR)], -1, 1) * 32767).astype(np.int16)
    out = CACHE / "narration_raw.wav"
    with wave.open(str(out), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())
    clean = CACHE / "narration.wav"
    hp = ffpipe(["-i", out, "-af", "highpass=f=80"], None)
    den = nlmeans(np.frombuffer(hp, np.float32))
    ffpipe(["-af", "loudnorm=I=-16:TP=-1.5:LRA=11", "-ar", SR, "-c:a", "pcm_s16le", clean], den)
    return clean


def ts(t: float, sep: str) -> str:
    ms = round(t * 1000)
    h, ms = divmod(ms, 3_600_000)
    m, ms = divmod(ms, 60_000)
    s, ms = divmod(ms, 1000)
    return f"{h:02}:{m:02}:{s:02}{sep}{ms:03}"


def write_subtitles(scenes: list[Scene]) -> None:
    """SRT and VTT: at most two lines of about 46 characters; longer cues are split in time."""
    import textwrap

    srt, vtt, n = [], ["WEBVTT", ""], 0
    for c in (c for s in scenes for c in s.cues):
        lines = textwrap.wrap(c.caption, 46)
        chunks = [lines[i : i + 2] for i in range(0, len(lines), 2)]
        total = sum(len(" ".join(ch)) for ch in chunks)
        t0, span = c.start, c.show_end - c.start
        for ch in chunks:
            t1 = t0 + span * len(" ".join(ch)) / total
            n += 1
            srt += [str(n), f"{ts(t0, ',')} --> {ts(t1, ',')}", *ch, ""]
            vtt += [f"{ts(t0, '.')} --> {ts(t1, '.')}", *ch, ""]
            t0 = t1
    (OUT / f"{NAME}.en.srt").write_text("\n".join(srt), encoding="utf-8")
    (OUT / f"{NAME}.en.vtt").write_text("\n".join(vtt), encoding="utf-8")


# ----------------------------------------------------------------------------- visuals
_img_cache: dict[str, Image.Image] = {}
PAD = 600


def source(name: str) -> Image.Image:
    """An app capture (a frame of docs/media/app-tour.gif) or a report figure, padded with its own
    edge colour so the camera can leave its edges. Names: 'tour:<frame>' or 'fig:<file stem>'."""
    if name not in _img_cache:
        kind, ref = name.split(":")
        if kind == "tour":
            gif = Image.open(MEDIA / "app-tour.gif")
            gif.seek(int(ref))
            im = gif.convert("RGB")
        else:
            im = Image.open(FIGS / f"{ref}.png").convert("RGB")
        edge = im.getpixel((im.width - 4, im.height - 4))
        bg = Image.new("RGB", (im.width + 2 * PAD, im.height + 2 * PAD), edge)
        bg.paste(im, (PAD, PAD))
        _img_cache[name] = bg
    return _img_cache[name]


LOGO = Image.open(SRC / "assets" / "sa-monogram-1024.png").convert("RGBA")
LOGO = LOGO.crop(LOGO.getbbox())
_logo_cache: dict[int, Image.Image] = {}


def logo(h: int) -> Image.Image:
    if h not in _logo_cache:
        _logo_cache[h] = LOGO.resize((round(LOGO.width * h / LOGO.height), h), Image.LANCZOS)
    return _logo_cache[h]


# panel (image viewport) geometry
PX, PY, PW, PH = 688, 168, 1136, 720
LX, LW = 96, 520  # left text column


@dataclass
class Cam:
    cx: float
    cy: float
    w: float


def cam_at(a: Cam, b: Cam, e: float) -> Cam:
    return Cam(lerp(a.cx, b.cx, e), lerp(a.cy, b.cy, e), lerp(a.w, b.w, e))


def panel_view(name: str, cam: Cam, hl: list[tuple[tuple, float]]) -> Image.Image:
    """Image viewport with highlight boxes given in source pixels and opacity."""
    src = source(name)
    h = cam.w * PH / PW
    x0, y0 = cam.cx - cam.w / 2 + PAD, cam.cy - h / 2 + PAD
    view = src.resize((PW, PH), Image.BICUBIC, box=(x0, y0, x0 + cam.w, y0 + h))
    if any(a > 0 for _, a in hl):
        ov = Image.new("RGBA", (PW, PH), (0, 0, 0, 0))
        od = ImageDraw.Draw(ov)
        k = PW / cam.w
        for (bx0, by0, bx1, by1), a in hl:
            if a <= 0:
                continue
            r = [(bx0 + PAD - x0) * k, (by0 + PAD - y0) * k]
            r += [(bx1 + PAD - x0) * k, (by1 + PAD - y0) * k]
            od.rounded_rectangle(r, radius=10, outline=(*hexrgb(BRONZE), round(255 * a)), width=5)
        view = Image.alpha_composite(view.convert("RGBA"), ov).convert("RGB")
    return view


def frame_panel(img: Image.Image) -> None:
    ImageDraw.Draw(img).rectangle((PX - 1, PY - 1, PX + PW, PY + PH), outline=GRID, width=1)


def chrome(img: Image.Image, d: ImageDraw.ImageDraw) -> None:
    lg = logo(46)
    img.paste(lg, (LX, 52), lg)
    x = LX + lg.width + 18
    d.text((x, 50), PROJECT, font=sans_sb(23), fill=FOREST)
    tracked(d, (x, 82), "SIGNAL & STRUCTURE", mono(15), MUTED, 0.18)
    label, f = "PUBLIC FIELD DATA  ·  SIMULATED PROCESS DATA", mono_m(16)
    wch = f.getlength(label) + 0.16 * 16 * (len(label) - 1) + 40
    d.rounded_rectangle((W - 96 - wch, 56, W - 96, 92), radius=18, outline=BRONZE, width=2)
    tracked(d, (W - 96 - wch / 2, 64), label, f, BRONZE, 0.16, anchor="m")


def kicker(d, t, t0, num, label, y=210):
    a = fade(t, t0)
    tracked(d, (LX, y), f"{num}  {label}", mono_m(18), mix(BRONZE, IVORY, a), 0.2)


def vis(t: float, t0: float, t1: float | None = None, dur: float = 0.5) -> float:
    """Opacity: fade in at t0 and, when t1 is given, fade out at t1."""
    a = fade(t, t0, dur)
    return a * (1 - fade(t, t1, 0.35)) if t1 is not None else a


def text_block(d, t, t0, xy, text, f, color, width, lh=1.22, rise=14, t1=None, bg=IVORY):
    a = vis(t, t0, t1)
    if a <= 0:
        return xy[1]
    x, y = xy
    y += (1 - fade(t, t0, 0.5)) * rise
    for line in wrap(text, f, width):
        d.text((x, y), line, font=f, fill=mix(color, bg, a))
        y += f.size * lh
    return y


def stat(d, t, t0, x, y, value, label, color=FOREST, size=64, width=LW, t1=None):
    a = vis(t, t0, t1)
    if a <= 0:
        return
    y += (1 - fade(t, t0, 0.5)) * 12
    d.text((x, y), value, font=serif(size), fill=mix(color, IVORY, a))
    yy = y + size * 1.08
    for line in wrap(label, sans(21), width):
        d.text((x, yy), line, font=sans(21), fill=mix(MUTED, IVORY, a))
        yy += 28


def caption(d: ImageDraw.ImageDraw, scenes: list[Scene], T: float) -> None:
    for s in scenes:
        for c in s.cues:
            if c.start - 0.05 <= T <= c.show_end:
                a = min(fade(T, c.start - 0.05, 0.12), 1 - fade(T, c.show_end - 0.12, 0.12))
                f = sans_m(36)
                lines = wrap(c.caption, f, 1500)
                y = 1012 - len(lines) * 46
                for ln in lines:
                    d.text((W / 2, y), ln, font=f, fill=mix(FOREST, IVORY, a), anchor="ma")
                    y += 46
                return


def card(d, box, a: float, fill=APPBG) -> None:
    d.rectangle(box, fill=mix(fill, IVORY, a), outline=mix(GRID, IVORY, a))


def dashed(d, x0, y0, x1, y1, fill, width=2, dash=10, gap=8) -> None:
    n = math.hypot(x1 - x0, y1 - y0)
    k = 0.0
    while k < n:
        e = min(k + dash, n)
        d.line(
            (
                x0 + (x1 - x0) * k / n,
                y0 + (y1 - y0) * k / n,
                x0 + (x1 - x0) * e / n,
                y0 + (y1 - y0) * e / n,
            ),
            fill=fill,
            width=width,
        )
        k += dash + gap


# ---- charts drawn from the committed tables
def pareto_chart(d, f: Facts, box, grow: float, hl: float) -> None:
    """Complaints by component group (NHTSA, four EV models)."""
    x0, y0, x1, y1 = box
    d.text((x0, y0), "Complaints by component group", font=serif(32), fill=FOREST)
    n = int(f.compl["count"].sum())
    d.text(
        (x0, y0 + 46),
        f"Four EV models, {n:,} complaint-group mentions. NHTSA, public data.",
        font=sans(19),
        fill=MUTED,
    )
    rows = f.compl[f.compl["count"] >= 100]
    lx, bx0, bx1 = x0, x0 + 330, x1 - 90
    ry0, ry1 = y0 + 112, y1 - 34
    step = (ry1 - ry0) / len(rows)
    vmax = 0.25
    xs = lambda v: bx0 + (bx1 - bx0) * v / vmax  # noqa: E731
    for v in (0, 0.05, 0.10, 0.15, 0.20, 0.25):
        d.line((xs(v), ry0 - 6, xs(v), ry1), fill=GRID, width=1)
        d.text((xs(v), ry1 + 6), f"{v * 100:.0f}%", font=mono(16), fill=MUTED, anchor="ma")
    for i, r in enumerate(rows.itertuples()):
        g = ease((grow - i * 0.05) / 0.5)
        yc = ry0 + step * (i + 0.5)
        bh = step * 0.6
        elec = r.label == "Electrical system"
        col = mix(BRONZE, SAGE, hl) if elec else (GRID if r.label.startswith("Unknown") else SAGE)
        fnt = sans_sb(19) if elec and hl > 0.5 else sans(19)
        d.text((lx, yc), r.label, font=fnt, fill=TEXT, anchor="lm")
        if g > 0:
            d.rectangle((bx0, yc - bh / 2, xs(r.share * g), yc + bh / 2), fill=col)
            d.text(
                (xs(r.share * g) + 10, yc),
                f"{r.share * 100:.1f}%",
                font=mono_m(17),
                fill=TEXT,
                anchor="lm",
            )


def vehicles_panel(d, f: Facts, box, a1: float, a2: float) -> None:
    x0, y0, x1, y1 = box
    if a1 > 0:
        c = lambda col: mix(col, APPBG, a1)  # noqa: E731
        tracked(d, (x0, y0), "PUBLIC  ·  FIELD DATA", mono_m(16), c(FOREST), 0.18)
        d.text((x0, y0 + 30), "NHTSA complaints and recalls", font=serif(30), fill=c(FOREST))
        d.text(
            (x0, y0 + 72),
            "Flat files extracted 2026-11-26. Complaints are owner reports, not failure rates.",
            font=sans(18),
            fill=c(MUTED),
        )
        v = f.vehicles.sort_values("complaints", ascending=False)
        bx0, bx1 = x0 + 250, x1 - 210
        vmax = v.complaints.max()
        for i, r in enumerate(v.itertuples()):
            y = y0 + 128 + i * 46
            d.text((x0, y + 16), r.model, font=sans(19), fill=c(TEXT), anchor="lm")
            w = (bx1 - bx0) * r.complaints / vmax * ease(a1)
            d.rectangle((bx0, y + 4, bx0 + w, y + 28), fill=c(SAGE))
            d.text(
                (bx0 + w + 10, y + 16),
                f"{r.complaints:,}",
                font=mono_m(17),
                fill=c(TEXT),
                anchor="lm",
            )
            d.text((x1, y + 16), f"{r.recalls} recalls", font=mono(17), fill=c(MUTED), anchor="rm")
        y = y0 + 128 + 4 * 46 + 10
        d.text(
            (x0, y),
            f"FAA Service Difficulty Reports: {f.n_sdr} for the Airbus A320 family, ATA 24 "
            "(electrical power), 2024 to 2025.",
            font=sans(18),
            fill=c(MUTED),
        )
    if a2 > 0:
        c = lambda col: mix(col, APPBG, a2)  # noqa: E731
        y = y0 + 400 + (1 - a2) * 14
        d.line((x0, y - 24, x1, y - 24), fill=c(GRID), width=1)
        tracked(d, (x0, y), "SIMULATED  ·  PROCESS DATA", mono_m(16), c(BRONZE), 0.18)
        cfg = f.truth["config"]
        d.text((x0, y + 30), "Terminal crimp height, seeded", font=serif(30), fill=c(FOREST))
        d.text(
            (x0, y + 72),
            f"{len(f.crimp):,} parts: {len(cfg['machines'])} machines, {len(cfg['shifts'])} "
            f"shifts, {cfg['days']} days, subgroups of {cfg['subgroup_size']}. "
            f"Spec {cfg['target']:.2f} ± {cfg['usl'] - cfg['target']:.2f} mm.",
            font=sans(18),
            fill=c(MUTED),
        )
        sc = f.truth["special_causes"]
        items = [
            f"Machine B: mean +{sc[0]['mean_shift_mm']:.3f} mm after a tool change "
            f"(day {sc[0]['from_day']})",
            f"Shift {sc[1]['shift']}: spread × {sc[1]['sigma_factor']:.1f} on both machines",
        ]
        for i, it in enumerate(items):
            yy = y + 118 + i * 38
            d.rectangle((x0, yy + 6, x0 + 10, yy + 16), fill=c(BRONZE))
            d.text((x0 + 26, yy), it, font=sans(19), fill=c(TEXT))
        d.text(
            (x0, y + 200),
            "Planted causes stay in a truth file the analysis does not read.",
            font=sans(18),
            fill=c(MUTED),
        )


def xbar_chart(d, f: Facts, box, grow: float, hl: float) -> None:
    """Machine B X-bar chart, drawn from data/simulated/crimp_height.csv and the signal log."""
    x0, y0, x1, y1 = box
    d.text((x0, y0), "Machine B: X-bar chart, crimp height", font=serif(32), fill=FOREST)
    d.text(
        (x0, y0 + 46),
        "Subgroup means of 5 parts (mm). Limits from the Phase I baseline. Simulated data.",
        font=sans(19),
        fill=MUTED,
    )
    s = f.xbar_b
    lim = f.limits.loc["B"]
    lft, rgt, top, bot = x0 + 70, x1 - 10, y0 + 104, y1 - 30
    lo, hi = 1.780, 1.830
    xs = lambda k: lft + (rgt - lft) * k / 360  # noqa: E731
    ys = lambda v: bot - (bot - top) * (v - lo) / (hi - lo)  # noqa: E731
    base = sorted(s.index)[29]
    d.rectangle((xs(0), top, xs(base), bot), fill="#E9EEE8")
    for v in (1.79, 1.80, 1.81, 1.82):
        d.line((lft, ys(v), rgt, ys(v)), fill=GRID, width=1)
        d.text((lft - 10, ys(v)), f"{v:.2f}", font=mono(15), fill=MUTED, anchor="rm")
    for k in (0, 100, 200, 300):
        d.text((xs(k), bot + 6), str(k), font=mono(15), fill=MUTED, anchor="ma")
    d.line((lft, ys(lim.xbar_center), rgt, ys(lim.xbar_center)), fill=MUTED, width=2)
    for v in (lim.xbar_ucl, lim.xbar_lcl):
        dashed(d, lft, ys(v), rgt, ys(v), MUTED, 2)
    d.text((lft + 6, ys(lim.xbar_ucl) - 6), "UCL", font=mono(15), fill=MUTED, anchor="ls")
    d.text((lft + 6, ys(lim.xbar_lcl) + 6), "LCL", font=mono(15), fill=MUTED, anchor="la")
    d.text((xs(base / 2), top + 8), "Phase I", font=mono(15), fill=MUTED, anchor="ma")
    n = max(2, int(len(s) * ease(grow)))
    pts = [(xs(k), ys(v)) for k, v in list(s.items())[:n]]
    d.line(pts, fill=FOREST, width=2, joint="curve")
    sig = set(f.sig_b)
    for (k, _v), (px, py) in zip(list(s.items())[:n], pts, strict=True):
        if k in sig:
            d.rectangle((px - 4, py - 4, px + 4, py + 4), fill=BRONZE)
    first = f.truth["special_causes"][0]["first_subgroup"]
    if hl > 0 and n == len(s):
        xf = xs(first)
        col = mix(BRONZE, APPBG, hl)
        dashed(d, xf, top + 4, xf, bot, col, 2, 6, 6)
        d.text(
            (xf - 10, top + 8),
            f"tool change, subgroup {first}",
            font=sans_sb(18),
            fill=col,
            anchor="ra",
        )


def cpk_bars(d, f: Facts, box, a1: float, a2: float) -> None:
    x0, y0, x1, y1 = box
    rows = [
        ("All data, before", "All data, as it runs", a1),
        ("Machine B, before", "Machine B, as it runs", a1),
        ("All data, after removal", "Without the special causes", a2),
    ]
    d.text((x0, y0), "Cpk with 95% interval", font=serif(28), fill=mix(FOREST, APPBG, a1))
    bx0, bx1 = x0 + 300, x1 - 80
    vmax = 1.8
    xs = lambda v: bx0 + (bx1 - bx0) * v / vmax  # noqa: E731
    ty0, ty1 = y0 + 50, y1
    xt = xs(f.target)
    if a1 > 0:
        dashed(d, xt, ty0 - 4, xt, ty1, mix(TEXT, APPBG, a1), 2, 6, 6)
        d.text(
            (xt + 8, ty0 - 8),
            f"target {f.target:.2f}",
            font=mono(15),
            fill=mix(TEXT, APPBG, a1),
            anchor="ls",
        )
    for i, (ds, lab, a) in enumerate(rows):
        if a <= 0:
            continue
        yc = ty0 + 22 + i * 46
        c = lambda col, a=a: mix(col, APPBG, a)  # noqa: E731
        v, lo, hi = (f.cpk(ds, k) for k in ("cpk", "cpk_low_95", "cpk_high_95"))
        col = BRONZE if v < f.target else FOREST
        d.text((x0, yc), lab, font=sans(19), fill=c(TEXT), anchor="lm")
        d.rectangle((bx0, yc - 13, xs(v * ease(a)), yc + 13), fill=c(col))
        d.line((xs(lo), yc, xs(hi), yc), fill=c(TEXT), width=2)
        for q in (lo, hi):
            d.line((xs(q), yc - 8, xs(q), yc + 8), fill=c(TEXT), width=2)
        d.text((x1, yc), f"{v:.2f}", font=mono_m(18), fill=c(TEXT), anchor="rm")


def grr_band(d, f: Facts, box, a: float) -> None:
    x0, y0, x1, _ = box
    c = lambda col: mix(col, APPBG, a)  # noqa: E731
    d.text((x0, y0), "Gage R&R: share of study variation", font=serif(28), fill=c(FOREST))
    bx0, bx1, by = x0, x1, y0 + 74
    vmax = 40
    xs = lambda v: bx0 + (bx1 - bx0) * v / vmax  # noqa: E731
    zones = [
        (0, 10, "#DDE7DF", "accept"),
        (10, 30, "#F1E3D3", "conditional"),
        (30, 40, "#EBD3CF", "reject"),
    ]
    for lo, hi, col, lab in zones:
        d.rectangle((xs(lo), by, xs(hi), by + 34), fill=c(col))
        d.text(((xs(lo) + xs(hi)) / 2, by + 17), lab, font=mono(15), fill=c(MUTED), anchor="mm")
    for v in (0, 10, 30, 40):
        d.text((xs(v), by + 42), f"{v}%", font=mono(15), fill=c(MUTED), anchor="ma")
    xg = xs(f.grr * ease(a))
    d.polygon([(xg - 9, by - 14), (xg + 9, by - 14), (xg, by - 2)], fill=c(BRONZE))
    d.line((xg, by - 2, xg, by + 34), fill=c(BRONZE), width=3)
    d.text(
        (xg, by - 20), f"{f.grr:.1f}%  ·  ndc {f.ndc}", font=mono_m(17), fill=c(BRONZE), anchor="ms"
    )


def plan_table(d, f: Facts, box, a: float, hl1: float, hl2: float) -> None:
    x0, y0, x1, _ = box
    c = lambda col, base=APPBG: mix(col, base, a)  # noqa: E731
    d.text(
        (x0, y0), "Control plan, terminal crimping and insertion", font=serif(28), fill=c(FOREST)
    )
    cols = [
        (x0, "Characteristic", 300),
        (x0 + 318, "Special", 110),
        (x0 + 440, "Sample and frequency", 290),
        (x0 + 750, "Control method", x1 - x0 - 750),
    ]
    ty = y0 + 52
    for x, lab, _ in cols:
        d.text((x, ty), lab, font=sans_m(17), fill=c(MUTED))
    d.line((x0, ty + 28, x1, ty + 28), fill=c(GRID), width=1)
    y = ty + 40
    for i, r in enumerate(f.plan.itertuples()):
        h = [hl1, hl2, 0, 0, 0][i] if i < 5 else 0
        sample = f"{r.sample_size}, {r.frequency[0].lower()}{r.frequency[1:]}"
        special = "Yes" if str(r.special).startswith("Yes") else "No"
        cells = [r.characteristic, special, sample, r.control_method]
        wrapped = [
            wrap(str(v), sans(17), w - 12)[:3] for v, (_, _, w) in zip(cells, cols, strict=True)
        ]
        rh = max(len(w) for w in wrapped) * 23 + 14
        if h > 0:
            d.rectangle((x0 - 12, y - 6, x1 + 12, y + rh - 8), fill=mix("#F3E4D6", APPBG, h * a))
            d.rectangle((x0 - 12, y - 6, x0 - 7, y + rh - 8), fill=mix(BRONZE, APPBG, h * a))
        for (x, _, _), lines in zip(cols, wrapped, strict=True):
            for k, ln in enumerate(lines):
                fnt = sans_sb(17) if (h > 0.5 and x == x0) else sans(17)
                col = BRONZE if (x == cols[1][0] and ln == "Yes") else TEXT
                d.text((x, y + k * 23), ln, font=fnt, fill=c(col))
        y += rh
        d.line((x0, y - 6, x1, y - 6), fill=c(GRID), width=1)


# ----------------------------------------------------------------------------- scenes
TRACE = [
    (
        "FIELD",
        "Public failure reports",
        "NHTSA complaints and recalls, FAA Service Difficulty Reports",
    ),
    ("FAILURE MODE", "Wiring, connector, terminal", "Ranked by Pareto, one recall worked as an 8D"),
    ("PROCESS CAUSE", "Terminal crimp height", "Two machines, three shifts, a gauge to qualify"),
    ("CONTROL", "Stable, capable, measured", "SPC, capability, Gage R&R, PFMEA and control plan"),
]


def sc_problem(img, d, s: Scene, t, f: Facts):
    chrome(img, d)
    kicker(d, t, 0.1, "01", "THE PROBLEM")
    text_block(
        d,
        t,
        s.c(0),
        (LX, 262),
        "Electric vehicles and aircraft depend on wiring and connectors. Poor terminals show up "
        "in service as intermittent connections, overheating and loss of power.",
        sans(25),
        MUTED,
        LW,
        1.4,
    )
    y = text_block(d, t, s.c(1), (LX, 520), "Which failures dominate,", serif(54), FOREST, LW, 1.12)
    text_block(
        d,
        t,
        s.c(1) + 0.3,
        (LX, y),
        "and is the crimping process capable?",
        serif_i(54),
        BRONZE,
        LW,
        1.12,
    )
    d.rectangle((PX, PY, PX + PW, PY + PH), fill=FOREST)
    tracked(d, (PX + 56, PY + 50), "FROM FIELD FAILURE TO PROCESS CONTROL", mono_m(17), SAGE, 0.2)
    starts = [0.5, s.c(0) + 1.4, s.c(1) - 0.2, s.c(1) + 1.2]
    lx = PX + 92
    for i, (k, title, body) in enumerate(TRACE):
        a = fade(t, starts[i], 0.55)
        y = PY + 128 + i * 142
        if i < 3:
            seg = ease((t - starts[i] - 0.3) / 0.8)
            if seg > 0:
                d.line((lx, y + 26, lx, y + 26 + 142 * seg), fill=mix(SAGE, FOREST, 0.6), width=2)
        if a <= 0:
            continue
        d.ellipse(
            (lx - 13, y + 13, lx + 13, y + 39), outline=mix(BRONZE, FOREST, a), width=3, fill=FOREST
        )
        d.text((lx, y + 26), str(i + 1), font=mono_m(15), fill=mix(BRONZE, FOREST, a), anchor="mm")
        tx = lx + 48
        yy = y + (1 - a) * 12
        tracked(d, (tx, yy + 2), k, mono_m(15), mix(BRONZE, FOREST, a), 0.2)
        d.text((tx, yy + 26), title, font=serif(38), fill=mix(IVORY, FOREST, a))
        d.text((tx, yy + 76), body, font=sans(20), fill=mix(SAGE, FOREST, a))


def sc_data(img, d, s: Scene, t, f: Facts):
    chrome(img, d)
    kicker(d, t, 0.1, "02", "THE DATA")
    text_block(
        d,
        t,
        0.2,
        (LX, 262),
        "Public field data, simulated process data.",
        serif(46),
        FOREST,
        LW,
        1.12,
    )
    xs = [LX, LX + 270]
    stat(
        d,
        t,
        s.c(0) + 0.4,
        xs[0],
        400,
        f"{f.n_complaints:,}",
        "NHTSA complaints, 4 EV models",
        size=64,
        width=240,
    )
    stat(
        d,
        t,
        s.c(0) + 0.6,
        xs[1],
        400,
        f"{f.n_recalls}",
        "NHTSA recall campaigns",
        size=64,
        width=240,
    )
    stat(
        d,
        t,
        s.c(0) + 1.4,
        xs[0],
        560,
        f"{f.n_sdr}",
        "FAA reports, A320 family, ATA 24",
        size=64,
        width=240,
    )
    stat(
        d,
        t,
        s.c(1),
        xs[1],
        560,
        f"{len(f.crimp):,}",
        "simulated crimp heights",
        color=BRONZE,
        size=64,
        width=240,
    )
    card(d, (PX, PY, PX + PW, PY + PH), 1)
    vehicles_panel(
        d, f, (PX + 48, PY + 44, PX + PW - 48, PY + PH - 30), fade(t, s.c(0) - 0.2), fade(t, s.c(1))
    )


def sc_field(img, d, s: Scene, t, f: Facts):
    chrome(img, d)
    kicker(d, t, 0.1, "03", "FIELD FAILURES")
    t8 = s.c(1) - 0.2
    stat(
        d,
        t,
        s.c(0) + 0.2,
        LX,
        262,
        f"{f.share(f.compl, 'Electrical system') * 100:.0f}%",
        "of complaint-group mentions name the electrical system, the largest group",
        size=76,
        t1=t8,
    )
    stat(
        d,
        t,
        s.c(0) + 0.9,
        LX,
        452,
        f"{f.share(f.recalls, 'Electrical system') * 100:.0f}%",
        "of recall campaign-group mentions, also the largest group",
        size=76,
        t1=t8,
    )
    text_block(
        d,
        t,
        s.c(0) + 1.6,
        (LX, 640),
        f"Wiring, connectors and terminals: "
        f"{f.share(f.modes, 'Wiring, connector or terminal') * 100:.0f}% of EV electrical "
        f"complaints and {f.share(f.sdr_part, 'Wiring, connector or terminal') * 100:.0f}% of "
        "A320 ATA 24 reports. Small, but steady.",
        sans(22),
        FOREST,
        LW,
        1.4,
        t1=t8,
    )
    tracked(
        d, (LX, 270), "8D  ·  RECALL 22V-317", mono_m(18), mix(BRONZE, IVORY, vis(t, t8 + 0.3)), 0.2
    )
    text_block(
        d,
        t,
        t8 + 0.4,
        (LX, 310),
        "Terminals in each other's cavities.",
        serif(46),
        FOREST,
        LW,
        1.12,
    )
    text_block(
        d,
        t,
        t8 + 0.9,
        (LX, 470),
        "Seven Tesla Model 3 and Model Y vehicles with swapped camera feeds. The 8D tags every "
        "statement as published fact or hypothesis.",
        sans(22),
        MUTED,
        LW,
        1.4,
    )
    text_block(
        d,
        t,
        t8 + 1.6,
        (LX, 640),
        "Likely root cause (hypothesis): look-alike terminals, no error-proofing, and a "
        "detection step assumed but not verified.",
        sans(22),
        FOREST,
        LW,
        1.4,
    )
    card(d, (PX, PY, PX + PW, PY + PH), 1)
    pareto_chart(
        d, f, (PX + 40, PY + 36, PX + PW - 40, PY + PH - 16), grow=t / 1.4, hl=fade(t, s.c(0) + 0.2)
    )
    b = fade(t, t8, 0.6)
    if b > 0:
        e = ease((t - t8 - 0.6) / 2.6)
        cam = cam_at(Cam(900, 540, 1760), Cam(660, 612, 1240), e)
        a = fade(t, t8 + 1.6)
        hl = [((40, 728, 312, 784), a), ((474, 612, 750, 644), a), ((396, 456, 750, 484), a)]
        region = img.crop((PX, PY, PX + PW, PY + PH))
        img.paste(Image.blend(region, panel_view("fig:8d_ishikawa", cam, hl), b), (PX, PY))
        frame_panel(img)


METHOD = [
    (
        "01  STABILITY",
        "X-bar and R charts",
        "Limits per machine from a 30-subgroup baseline, NIST factors, Western Electric "
        "rules 1 to 4.",
        "spc_xbar_r_machine_A",
        (0, 100, 1650, 1000),
    ),
    (
        "02  CAPABILITY",
        "Cp, Cpk, Pp, Ppk",
        "Within and overall sigma, a 95% interval for Cpk, and a normality check.",
        "capability_histograms",
        (0, 100, 1350, 800),
    ),
    (
        "03  MEASUREMENT",
        "Crossed Gage R&R",
        "ANOVA on 10 parts, 3 operators and 3 trials: %GRR and distinct categories.",
        "msa_study_var",
        (0, 120, 1260, 500),
    ),
]
_thumb_cache: dict[int, Image.Image] = {}


def sc_method(img, d, s: Scene, t, f: Facts):
    chrome(img, d)
    kicker(d, t, 0.1, "04", "METHOD")
    text_block(
        d,
        t,
        0.2,
        (LX, 262),
        "Follow the failure mode to its process cause.",
        serif(46),
        FOREST,
        LW,
        1.12,
    )
    text_block(
        d,
        t,
        0.6,
        (LX, 430),
        "Crimp height on two machines and three shifts. Special causes are removed only on the "
        "chart evidence, then scored against the hidden truth.",
        sans(22),
        MUTED,
        LW,
        1.4,
    )
    cw, gap = (PW - 2 * 28) / 3, 28
    starts = [s.at("control") - 0.2, s.at("capability") - 0.2, s.at("Gage") - 0.2]
    for i, (k, title, body, name, box) in enumerate(METHOD):
        a = fade(t, starts[i], 0.55)
        if a <= 0:
            continue
        x = PX + i * (cw + gap)
        y = PY + (1 - a) * 22
        card(d, (x, y, x + cw, y + 590), a)
        tracked(d, (x + 26, y + 28), k, mono_m(16), mix(BRONZE, IVORY, a), 0.18)
        yy = y + 64
        for ln in wrap(title, serif(32), cw - 52):
            d.text((x + 26, yy), ln, font=serif(32), fill=mix(FOREST, IVORY, a))
            yy += 38
        yy += 10
        for ln in wrap(body, sans(19), cw - 52):
            d.text((x + 26, yy), ln, font=sans(19), fill=mix(MUTED, IVORY, a))
            yy += 27
        if i not in _thumb_cache:
            im = Image.open(FIGS / f"{name}.png").convert("RGB").crop(box)
            im = im.resize((int(cw - 24), round(im.height * (cw - 24) / im.width)), Image.LANCZOS)
            _thumb_cache[i] = im
        th = _thumb_cache[i]
        tx, ty = int(x + (cw - th.width) / 2), int(y + 380 + (190 - th.height) / 2)
        if a >= 1:
            img.paste(th, (tx, ty))
        else:
            region = img.crop((tx, ty, tx + th.width, ty + th.height))
            img.paste(Image.blend(region, th, a), (tx, ty))


def sc_demo(img, d, s: Scene, t, f: Facts):
    chrome(img, d)
    kicker(d, t, 0.1, "05", "THE APP")
    text_block(
        d,
        t,
        0.2,
        (LX, 262),
        "SPC in the browser.",
        serif(46),
        FOREST,
        LW,
        1.12,
    )
    text_block(
        d,
        t,
        0.6,
        (LX, 430),
        "Streamlit app on the same tested Python modules as the notebooks. Upload a CSV or use "
        "the simulated data, define subgroups, spec limits and the Phase I baseline.",
        sans(22),
        MUTED,
        LW,
        1.4,
    )
    text_block(
        d,
        t,
        s.c(0) + 1.2,
        (LX, 660),
        f"Shown: machine B only. Cpk {f.cpk('Machine B, before'):.2f}, below the "
        f"{f.target:.2f} target.",
        sans(22),
        FOREST,
        LW,
        1.4,
    )
    sw = s.c(0) + 2.6
    e1 = ease((t - 0.2) / 2.2)
    cam = cam_at(Cam(540, 338, 1072), Cam(666, 376, 760), e1)
    v = panel_view("tour:0", cam, [((842, 305, 1017, 446), fade(t, 1.6) * (1 - fade(t, sw)))])
    b = fade(t, sw, 0.6)
    if b > 0:
        e2 = ease((t - sw) / 2.0)
        cam2 = cam_at(Cam(666, 370, 800), Cam(700, 330, 740), e2)
        v2 = panel_view("tour:3", cam2, [((672, 222, 976, 340), fade(t, sw + 0.8))])
        v = Image.blend(v, v2, b)
    img.paste(v, (PX, PY))
    frame_panel(img)


def sc_findings(img, d, s: Scene, t, f: Facts):
    chrome(img, d)
    kicker(d, t, 0.1, "06", "FINDINGS")
    first = f.truth["special_causes"][0]["first_subgroup"]
    stat(
        d,
        t,
        s.c(0) + 0.2,
        LX,
        262,
        f"Subgroup {first}",
        f"machine B's tool change, flagged at the first shifted subgroup; "
        f"{len(f.sig_b)} of {len(f.sig_b)} later subgroups flagged, none before",
        size=68,
    )
    lo, hi = f.cpk("All data, before", "cpk_low_95"), f.cpk("All data, before", "cpk_high_95")
    stat(
        d,
        t,
        s.c(1) + 0.1,
        LX,
        470,
        f"Cpk {f.cpk('All data, before'):.2f}",
        f"as the process runs; target {f.target:.2f}, 95% interval {lo:.2f} to {hi:.2f}",
        color=BRONZE,
        size=68,
    )
    stat(
        d,
        t,
        s.c(2) + 0.1,
        LX,
        650,
        f"{f.cpk('All data, after removal'):.2f}",
        "after removing machine B from the tool change on and shift 3, the higher-spread shift",
        size=68,
    )
    card(d, (PX, PY, PX + PW, PY + PH), 1)
    xbar_chart(
        d,
        f,
        (PX + 40, PY + 32, PX + PW - 40, PY + 440),
        grow=(t - 0.2) / 2.0,
        hl=fade(t, s.c(0) + 1.2),
    )
    cpk_bars(
        d,
        f,
        (PX + 40, PY + 478, PX + PW - 40, PY + PH - 20),
        fade(t, s.c(1) - 0.2),
        fade(t, s.c(2)),
    )


def sc_control(img, d, s: Scene, t, f: Facts):
    chrome(img, d)
    kicker(d, t, 0.1, "07", "CONTROL PLAN")
    stat(
        d,
        t,
        s.c(0) + 0.2,
        LX,
        262,
        f"{f.grr:.1f}%",
        f"%GRR: conditional (10 to 30%), ndc {f.ndc}. Repeatability is all of it; a better "
        "gauge and a new study are required.",
        color=BRONZE,
        size=76,
    )
    text_block(
        d,
        t,
        s.c(1),
        (LX, 520),
        "Decision: do not release the process as is.",
        serif(40),
        FOREST,
        LW,
        1.15,
    )
    text_block(
        d,
        t,
        s.c(1) + 1.0,
        (LX, 660),
        "Crimp height becomes a special characteristic. The PFMEA adds error-proofed terminal "
        "insertion with a functional test.",
        sans(22),
        MUTED,
        LW,
        1.4,
    )
    card(d, (PX, PY, PX + PW, PY + PH), 1)
    grr_band(d, f, (PX + 48, PY + 36, PX + PW - 48, PY + 160), fade(t, s.c(0)))
    plan_table(
        d,
        f,
        (PX + 48, PY + 196, PX + PW - 48, PY + PH - 20),
        fade(t, s.c(0) + 0.8),
        fade(t, s.at("charts")),
        fade(t, s.at("first-off")),
    )


def sc_close(img, d, s: Scene, t, f: Facts):
    a = fade(t, 0.15, 0.6)
    if a > 0:
        lg = logo(150).copy()
        lg.putalpha(lg.getchannel("A").point(lambda v: round(v * a)))
        img.paste(lg, (W // 2 - lg.width // 2, 210), lg)
    d.text((W / 2, 400), PROJECT, font=serif(96), fill=mix(FOREST, IVORY, a), anchor="ma")
    rw = 160 * ease((t - 0.4) / 0.6)
    if rw > 0:
        d.rectangle((W / 2 - rw / 2, 548, W / 2 + rw / 2, 552), fill=BRONZE)
    b = fade(t, s.c(0) + 0.6)
    tracked(
        d, (W / 2, 578), "SIGNAL & STRUCTURE", mono_m(28), mix(FOREST, IVORY, b), 0.3, anchor="m"
    )
    d.text(
        (W / 2, 640),
        "Field failure analysis, SPC, process capability and control plan for terminal crimping",
        font=sans(24),
        fill=mix(MUTED, IVORY, b),
        anchor="ma",
    )
    c = fade(t, s.c(1))
    d.text(
        (W / 2, 724),
        "github.com/stephanyalves-eng/p2-field-failure-spc   ·   field-failure-spc.streamlit.app",
        font=mono(22),
        fill=mix(MUTED, IVORY, c),
        anchor="ma",
    )
    d.text(
        (W / 2, 770),
        "Field data: public NHTSA and FAA records. Crimp and gauge data: simulated, "
        "not plant measurements.",
        font=sans_m(22),
        fill=mix(BRONZE, IVORY, c),
        anchor="ma",
    )


SCENES = {
    "problem": sc_problem,
    "data": sc_data,
    "field": sc_field,
    "method": sc_method,
    "demo": sc_demo,
    "findings": sc_findings,
    "control": sc_control,
    "close": sc_close,
}


def scene_frame(s: Scene, T: float, f: Facts) -> Image.Image:
    img = Image.new("RGB", (W, H), IVORY)
    d = ImageDraw.Draw(img)
    SCENES[s.id](img, d, s, T - s.start, f)
    return img


def frame(scenes: list[Scene], T: float, f: Facts, captions: bool) -> Image.Image:
    i = next((k for k, s in enumerate(scenes) if s.end > T), len(scenes) - 1)
    s = scenes[i]
    img = scene_frame(s, T, f)
    if i > 0 and T - s.start < XFADE:
        prev = scene_frame(scenes[i - 1], T, f)
        img = Image.blend(prev, img, ease((T - s.start) / XFADE))
    if captions:
        caption(ImageDraw.Draw(img), scenes, T)
    return img


# ----------------------------------------------------------------------------- outputs
def thumbnail(f: Facts) -> None:
    img = Image.new("RGB", (W, H), IVORY)
    d = ImageDraw.Draw(img)
    chrome(img, d)
    tracked(d, (LX, 222), "QUALITY ENGINEERING  ·  SPC", mono_m(20), BRONZE, 0.2)
    y = 272
    for ln, fnt, col in (
        ("Is the crimping", serif(80), FOREST),
        ("process", serif(80), FOREST),
        ("capable?", serif_i(80), BRONZE),
    ):
        d.text((LX, y), ln, font=fnt, fill=col)
        y += 90
    for i, ln in enumerate(
        (
            "Public NHTSA and FAA field data.",
            f"Cpk {f.cpk('All data, before'):.2f}, {f.cpk('All data, after removal'):.2f} "
            "without the special causes.",
            f"Gage R&R {f.grr:.1f}%: conditional.",
        )
    ):
        d.text((LX, y + 40 + i * 42), ln, font=sans(27), fill=MUTED)
    card(d, (PX, PY, PX + PW, PY + PH + 120), 1)
    xbar_chart(d, f, (PX + 40, PY + 32, PX + PW - 40, PY + 500), grow=9, hl=1)
    cpk_bars(d, f, (PX + 40, PY + 548, PX + PW - 40, PY + PH + 100), 1, 1)
    img.save(OUT / f"{NAME}-thumbnail.png", optimize=True)


def render(scenes, total, f, captions, out: Path, audio: Path) -> None:
    n = int(round(total * FPS))
    tmp = out.with_suffix(".partial.mp4")
    cmd = [
        FF,
        "-y",
        "-hide_banner",
        "-loglevel",
        "error",
        "-f",
        "rawvideo",
        "-pix_fmt",
        "rgb24",
        "-s",
        f"{W}x{H}",
        "-r",
        str(FPS),
        "-i",
        "-",
        "-i",
        str(audio),
        "-map",
        "0:v",
        "-map",
        "1:a",
        "-c:v",
        "libx264",
        "-preset",
        "slow",
        "-crf",
        "18",
        "-profile:v",
        "high",
        "-level",
        "4.1",
        "-x264-params",
        "colorprim=bt709:transfer=bt709:colormatrix=bt709",
        "-pix_fmt",
        "yuv420p",
        "-g",
        str(FPS * 2),
        "-bf",
        "2",
        "-color_primaries",
        "bt709",
        "-color_trc",
        "bt709",
        "-colorspace",
        "bt709",
        "-c:a",
        "aac",
        "-b:a",
        "192k",
        "-ar",
        "48000",
        "-t",
        f"{n / FPS:.3f}",
        "-movflags",
        "+faststart",
        str(tmp),
    ]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    assert p.stdin
    for k in range(n):
        p.stdin.write(frame(scenes, k / FPS, f, captions).tobytes())
        if k % (FPS * 5) == 0:
            print(f"  {k / FPS:5.1f}s / {total:.1f}s", flush=True)
    p.stdin.close()
    if p.wait():
        sys.exit("ffmpeg failed")
    try:
        os.replace(tmp, out)
    except PermissionError:
        sys.exit(
            f"{out.name} is open in another program; close it and rename {tmp.name} to {out.name}."
        )


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--draft-voice", default="Microsoft Zira Desktop")
    ap.add_argument("--draft-rate", type=int, default=0)
    ap.add_argument(
        "--elevenlabs-voice", help="generate missing clips with this ElevenLabs voice name"
    )
    ap.add_argument("--elevenlabs-model", default="eleven_multilingual_v2")
    ap.add_argument("--stability", type=float, default=0.55)
    ap.add_argument("--similarity", type=float, default=0.7)
    ap.add_argument(
        "--speed", type=float, default=1.12, help="ElevenLabs speaking speed (0.7 to 1.2)"
    )
    ap.add_argument("--stills", action="store_true", help="write key frames to .cache/stills only")
    ap.add_argument(
        "--no-captions",
        action="store_true",
        help="also render a version without burned-in captions",
    )
    a = ap.parse_args()
    f = load_facts()
    check_narration(f)
    if a.elevenlabs_voice:
        elevenlabs_takes(a.elevenlabs_voice, a.elevenlabs_model, a.stability, a.similarity, a.speed)
    scenes, total, source = build_timeline(a.draft_voice, a.draft_rate)
    print(f"narration: {source}; duration {total:.2f} s")
    if a.stills:
        st = CACHE / "stills"
        st.mkdir(parents=True, exist_ok=True)
        for s in scenes:
            for k, T in enumerate((s.start + 0.2, (s.start + s.end) / 2, s.end - 0.1)):
                frame(scenes, T, f, True).save(st / f"{s.id}_{k}.png")
        thumbnail(f)
        return
    audio = write_narration(scenes, total)
    write_subtitles(scenes)
    thumbnail(f)
    render(scenes, total, f, True, OUT / f"{NAME}.mp4", audio)
    if a.no_captions:
        render(scenes, total, f, False, OUT / f"{NAME}-nocaptions.mp4", audio)
    (OUT / f"{NAME}.render.json").write_text(
        json.dumps(
            {
                "duration_s": round(total, 3),
                "fps": FPS,
                "size": [W, H],
                "narration": source,
                "cues": [
                    {"id": c.id, "start": round(c.start, 3), "end": round(c.end, 3)}
                    for s in scenes
                    for c in s.cues
                ],
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    print("done")


if __name__ == "__main__":
    main()
