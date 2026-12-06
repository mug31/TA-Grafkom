import os, json, subprocess, math
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.abspath(os.path.join(SCRIPT_DIR, '..', '..'))
import numpy as np
import soundfile as sf
from scipy.signal import butter, sosfiltfilt, resample_poly
import noisereduce as nr
import imageio_ffmpeg
from faster_whisper import WhisperModel

FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()
ROOT = os.path.join(REPO_ROOT, "render projek")
RAW_DIR = os.path.join(ROOT, "rekaman abu")
CLEAN_DIR = os.path.join(ROOT, "audio_clean")
os.makedirs(CLEAN_DIR, exist_ok=True)
SR = 48000

# Metadata target per naskah_rekaman.md & animasi_tokoh.py (24 fps)
LINES = [
    {"id": 1,  "char": "Abu",  "file": "#1 abu.wav",     "start": 12.70, "max_dur": 4.25, "target_db": -18.5},
    {"id": 2,  "char": "Rami", "file": "#2_Rami.wav",    "start": 17.30, "max_dur": 5.05, "target_db": -18.5},
    {"id": 3,  "char": "Piko", "file": "#3 Piko.wav",    "start": 22.50, "max_dur": 5.35, "target_db": -19.5},
    {"id": 4,  "char": "Bayu", "file": "#4 bayu.ogg",    "start": 29.20, "max_dur": 4.75, "target_db": -18.0},
    {"id": 5,  "char": "Abu",  "file": "#5 abu.wav",     "start": 34.30, "max_dur": 5.65, "target_db": -18.5},
    {"id": 6,  "char": "Bayu", "file": "#6 bayu.ogg",    "start": 41.50, "max_dur": 3.25, "target_db": -18.0},
    {"id": 7,  "char": "Abu",  "file": "#7 abu.wav",     "start": 44.90, "max_dur": 4.05, "target_db": -18.5},
    {"id": 8,  "char": "Bayu", "file": "#8 bayu.ogg",    "start": 49.90, "max_dur": 3.60, "target_db": -18.5},
    {"id": 9,  "char": "Piko", "file": "#9 Piko.wav",    "start": 56.20, "max_dur": 3.40, "target_db": -20.0},
    {"id": 10, "char": "Rami", "file": "#10_Rami.wav",   "start": 59.70, "max_dur": 2.50, "target_db": -19.0},
    {"id": 11, "char": "Abu",  "file": "#11 abu.wav",    "start": 62.30, "max_dur": 4.90, "target_db": -19.0},
    {"id": 12, "char": "Abu",  "file": "#12 abu.wav",    "start": 74.70, "max_dur": 2.25, "target_db": -21.5},
]

def load_mono_48k(path):
    y, sr = sf.read(path, dtype="float32", always_2d=True)
    y = np.mean(y, axis=1)
    if sr != SR:
        from math import gcd
        g = gcd(int(sr), int(SR))
        y = resample_poly(y, SR // g, sr // g).astype(np.float32)
    return y

def bandpass(y, low=95.0, high=11500.0):
    sos = butter(4, [low / (SR / 2), high / (SR / 2)], btype="bandpass", output="sos")
    return sosfiltfilt(sos, y).astype(np.float32)

print("Loading Whisper small model...")
model = WhisperModel("small", device="cpu", compute_type="int8")

# Load Piko hiss reference from #9 Piko.wav (0.5s .. 6.0s is pure room/mic hiss)
piko_ref_full = load_mono_48k(os.path.join(RAW_DIR, "#9 Piko.wav"))
piko_noise_clip = bandpass(piko_ref_full[int(0.5*SR):int(6.0*SR)], low=85.0)

report = []

for item in LINES:
    in_path = os.path.join(RAW_DIR, item["file"])
    y = load_mono_48k(in_path)
    orig_dur = len(y) / SR

    # 1. Bandpass + Spectral Denoise tailored per character
    if item["char"] == "Abu":
        y_bp = bandpass(y, low=115.0, high=10500.0) # cut wind rumble <115Hz
        # First 2.2s in all Abu files is pure fan/wind noise!
        noise_clip = y_bp[int(0.15*SR):int(2.20*SR)]
        y_dn = nr.reduce_noise(y=y_bp, sr=SR, y_noise=noise_clip, prop_decrease=0.93, stationary=True, n_fft=2048)
        y_dn = nr.reduce_noise(y=y_dn, sr=SR, prop_decrease=0.65, stationary=False, n_fft=2048)
    elif item["char"] == "Piko":
        y_bp = bandpass(y, low=100.0, high=11000.0)
        y_dn = nr.reduce_noise(y=y_bp, sr=SR, y_noise=piko_noise_clip, prop_decrease=0.92, stationary=True, n_fft=2048)
    else:
        y_bp = bandpass(y, low=90.0, high=12000.0)
        y_dn = nr.reduce_noise(y=y_bp, sr=SR, prop_decrease=0.60, stationary=True, n_fft=2048)

    # 2. Transcribe with word-level timestamps (pass 16kHz float32 numpy array directly)
    y_16k = resample_poly(y_dn, 1, 3).astype(np.float32)
    segments, _ = model.transcribe(y_16k, language="id", word_timestamps=True, vad_filter=False)
    words = []
    for seg in segments:
        if seg.words:
            for w in seg.words:
                if w.word.strip():
                    words.append({"word": w.word.strip(), "start": round(w.start, 3), "end": round(w.end, 3), "prob": round(w.probability, 2)})

    # Refine start/end using both Whisper words and clean RMS envelope
    win = int(0.02 * SR)
    rms = np.array([np.sqrt(np.mean(y_dn[i:i+win]**2)) for i in range(0, len(y_dn)-win, win)])
    peak_r = float(np.max(rms)) if len(rms) else 0.01
    active_idx = np.where(rms > max(0.002, peak_r * 0.045))[0]

    if words:
        w_start = words[0]["start"]
        w_end = words[-1]["end"]
    else:
        w_start = active_idx[0] * 0.02 if len(active_idx) else 0.0
        w_end = active_idx[-1] * 0.02 if len(active_idx) else orig_dur

    # Expand slightly around Whisper word boundaries using RMS tail so consonants/breaths aren't clipped
    if len(active_idx):
        rms_near = active_idx[(active_idx * 0.02 >= w_start - 0.35) & (active_idx * 0.02 <= w_end + 0.40)]
        if len(rms_near):
            t0 = max(0.0, min(w_start, rms_near[0] * 0.02) - 0.06)
            t1 = min(orig_dur, max(w_end, (rms_near[-1] + 1) * 0.02) + 0.12)
        else:
            t0, t1 = max(0.0, w_start - 0.08), min(orig_dur, w_end + 0.14)
    else:
        t0, t1 = max(0.0, w_start - 0.08), min(orig_dur, w_end + 0.14)

    clip = y_dn[int(t0*SR):int(t1*SR)].copy()

    # 3. Tighten excessive internal silent gaps (>0.26s -> 0.18s) if clip exceeds max_dur
    if len(clip) / SR > item["max_dur"]:
        frame_len = int(0.02 * SR)
        n_frames = len(clip) // frame_len
        c_rms = np.array([np.sqrt(np.mean(clip[k*frame_len:(k+1)*frame_len]**2)) for k in range(n_frames)])
        sil_thresh = max(0.0015, np.max(c_rms) * 0.04)
        is_sil = c_rms < sil_thresh
        # Find contiguous runs
        pieces = []
        idx = 0
        max_sil_frames = 8 # 0.16s max internal pause when tightening
        while idx < n_frames:
            j = idx
            while j < n_frames and is_sil[j] == is_sil[idx]:
                j += 1
            seg_audio = clip[idx*frame_len : j*frame_len]
            if is_sil[idx] and (j - idx) > max_sil_frames:
                # Keep gentle crossfaded 0.16s pause
                half = (max_sil_frames * frame_len) // 2
                kept = np.concatenate([seg_audio[:half], seg_audio[-half:]])
                pieces.append(kept)
            else:
                pieces.append(seg_audio)
            idx = j
        clip = np.concatenate(pieces)

    # 4. If STILL slightly above max_dur, apply transparent pitch-preserving FFmpeg atempo (capped <= 1.25x)
    cur_dur = len(clip) / SR
    atempo_used = 1.0
    if cur_dur > item["max_dur"]:
        ratio = min(1.28, (cur_dur / item["max_dur"]) * 1.02)
        atempo_used = round(ratio, 3)
        tmp_in = os.path.join(CLEAN_DIR, "_atempo_in.wav")
        tmp_out = os.path.join(CLEAN_DIR, "_atempo_out.wav")
        sf.write(tmp_in, clip, SR)
        subprocess.run([FFMPEG, "-y", "-i", tmp_in, "-af", f"atempo={ratio:.4f}", "-ar", str(SR), tmp_out],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
        clip, _ = sf.read(tmp_out, dtype="float32")

    # 5. Cosine fade-in (40ms) and fade-out (70ms)
    fi = min(int(0.04 * SR), len(clip) // 4)
    fo = min(int(0.07 * SR), len(clip) // 4)
    if fi > 0:
        clip[:fi] *= 0.5 * (1 - np.cos(np.linspace(0, np.pi, fi, dtype=np.float32)))
    if fo > 0:
        clip[-fo:] *= 0.5 * (1 + np.cos(np.linspace(0, np.pi, fo, dtype=np.float32)))

    # 6. Active-speech loudness normalization + soft peak limiter (-1.5 dBFS)
    c_win = int(0.04 * SR)
    if len(clip) > c_win:
        w_rms = np.array([np.sqrt(np.mean(clip[i:i+c_win]**2)) for i in range(0, len(clip)-c_win, c_win)])
        active_w = w_rms[w_rms > np.max(w_rms) * 0.12]
        act_rms = float(np.sqrt(np.mean(active_w**2))) if len(active_w) else float(np.sqrt(np.mean(clip**2)))
    else:
        act_rms = float(np.sqrt(np.mean(clip**2)))

    target_lin = 10 ** (item["target_db"] / 20.0)
    gain = target_lin / max(act_rms, 1e-5)
    clip = clip * gain
    # Soft knee limiter above 0.75, ceiling 0.84 (-1.5 dBFS)
    peak = float(np.max(np.abs(clip)))
    if peak > 0.84:
        clip = 0.84 * np.tanh(clip / 0.84)

    out_name = f"line_{item['id']:02d}_{item['char'].lower()}.wav"
    out_path = os.path.join(CLEAN_DIR, out_name)
    sf.write(out_path, clip, SR, subtype="PCM_24")

    final_dur = round(len(clip) / SR, 3)
    text_str = " ".join(w["word"] for w in words)
    info = {
        "id": item["id"], "char": item["char"], "out_file": out_name,
        "video_start": item["start"], "video_end": round(item["start"] + final_dur, 3),
        "orig_dur": round(orig_dur, 2), "trim_range": [round(t0, 2), round(t1, 2)],
        "final_dur": final_dur, "max_dur": item["max_dur"], "atempo": atempo_used,
        "transcript": text_str
    }
    report.append(info)
    print(f"[#{item['id']:02d} {item['char']:4}] {orig_dur:5.2f}s -> trim[{t0:5.2f}..{t1:5.2f}] -> final={final_dur:5.2f}s (max={item['max_dur']:4.2f}s, atempo={atempo_used}) | '{text_str}'")

# Cleanup temp files
for fn in os.listdir(CLEAN_DIR):
    if fn.startswith("_"):
        os.remove(os.path.join(CLEAN_DIR, fn))

for out_json in (os.path.join(CLEAN_DIR, "alignment_report.json"), os.path.join(SCRIPT_DIR, "alignment_report.json")):
    with open(out_json, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2, ensure_ascii=False)
print("DONE! Saved alignment_report.json")

