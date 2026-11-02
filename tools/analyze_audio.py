"""Audio analysis table (spec 18): the stand-in for ears.

  audio-python tools/analyze_audio.py [paths or dirs ...]   (default: assets/audio)

Per file: duration, channels, peak dBFS, RMS dBFS (loudness), crest factor,
spectral centroid (brightness), low/mid/high energy split, and a loop seam jump
(how different the last and first 10 ms are; small = seamless loop). Flags:
CLIP (peak > -0.3 dBFS), QUIET (RMS < -40 dBFS), SEAM (loop seam jump large).
"""
import sys
from pathlib import Path

import numpy as np
import soundfile as sf


def analyze(path: Path) -> dict:
    x, sr = sf.read(str(path), always_2d=True)
    mono = x.mean(axis=1)
    peak = float(np.max(np.abs(x))) + 1e-12
    rms = float(np.sqrt(np.mean(mono ** 2))) + 1e-12
    spec = np.abs(np.fft.rfft(mono[: min(len(mono), sr * 20)]))
    freqs = np.fft.rfftfreq(min(len(mono), sr * 20), 1 / sr)
    tot = float(spec.sum()) + 1e-12
    centroid = float((spec * freqs).sum() / tot)
    low = float(spec[freqs < 250].sum() / tot)
    high = float(spec[freqs > 4000].sum() / tot)
    w = max(1, int(sr * 0.01))
    seam = float(np.sqrt(np.mean((mono[-w:].mean() - mono[:w].mean()) ** 2)) / (rms + 1e-9)) if len(mono) > 2 * w else 0.0
    edge = float(abs(mono[-1] - mono[0]) / peak)
    flags = []
    if 20 * np.log10(peak) > -0.3:
        flags.append("CLIP")
    if 20 * np.log10(rms) < -40:
        flags.append("QUIET")
    if edge > 0.25:
        flags.append("SEAM?")
    return {"file": path.name, "dur": len(mono) / sr, "ch": x.shape[1], "peak": 20 * np.log10(peak),
            "rms": 20 * np.log10(rms), "crest": 20 * np.log10(peak / rms), "centroid": centroid,
            "low": low, "high": high, "seam": edge, "flags": " ".join(flags)}


def main() -> None:
    args = sys.argv[1:] or ["assets/audio"]
    files = []
    for a in args:
        p = Path(a)
        files += sorted(p.rglob("*")) if p.is_dir() else [p]
    files = [f for f in files if f.suffix.lower() in (".wav", ".ogg")]
    print(f"{'file':28} {'dur':>6} {'ch':>2} {'peak':>6} {'rms':>6} {'crest':>5} {'centr':>6} {'low%':>5} {'hi%':>5} {'edge':>5}  flags")
    for f in files:
        r = analyze(f)
        print(f"{r['file'][:28]:28} {r['dur']:6.2f} {r['ch']:>2} {r['peak']:6.1f} {r['rms']:6.1f} {r['crest']:5.1f} "
              f"{r['centroid']:6.0f} {r['low']*100:5.0f} {r['high']*100:5.0f} {r['seam']:5.2f}  {r['flags']}")


if __name__ == "__main__":
    main()
