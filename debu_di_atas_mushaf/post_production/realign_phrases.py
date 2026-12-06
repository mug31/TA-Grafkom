import os, json, subprocess, math
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.abspath(os.path.join(SCRIPT_DIR, '..', '..'))
import numpy as np
import soundfile as sf
from scipy.signal import butter, sosfiltfilt, resample_poly
import imageio_ffmpeg
from faster_whisper import WhisperModel

FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()
ROOT = os.path.join(REPO_ROOT, "render projek")
CLEAN_DIR = os.path.join(ROOT, "audio_clean")
RAW_DIR = os.path.join(ROOT, "rekaman abu")
os.makedirs(CLEAN_DIR, exist_ok=True)
SR = 48000

def fade_io(sig, fi_s=0.025, fo_s=0.045):
    y = sig.copy()
    fi = min(int(fi_s * SR), len(y) // 3)
    fo = min(int(fo_s * SR), len(y) // 3)
    if fi > 0:
        y[:fi] *= 0.5 * (1 - np.cos(np.linspace(0, np.pi, fi, dtype=np.float32)))
    if fo > 0:
        y[-fo:] *= 0.5 * (1 + np.cos(np.linspace(0, np.pi, fo, dtype=np.float32)))
    return y

def trim_true_onset(y, thresh_ratio=0.045, pad_pre=0.025, pad_post=0.075):
    win = int(0.01 * SR)
    if len(y) < win * 3:
        return y
    rms = np.array([np.sqrt(np.mean(y[i:i+win]**2)) for i in range(0, len(y)-win, win)])
    pk = float(np.max(rms))
    idx = np.where(rms > max(0.0018, pk * thresh_ratio))[0]
    if not len(idx):
        return y
    s0 = max(0, int((idx[0] * 0.01 - pad_pre) * SR))
    s1 = min(len(y), int(((idx[-1] + 1) * 0.01 + pad_post) * SR))
    return fade_io(y[s0:s1])

def stretch_to_dur(y, target_dur):
    cur_dur = len(y) / SR
    if abs(cur_dur - target_dur) < 0.04:
        return y
    ratio = cur_dur / target_dur  # atempo >1 speeds up, <1 slows down
    ratio = max(0.72, min(1.28, ratio))
    t_in = os.path.join(CLEAN_DIR, "_st_in.wav")
    t_out = os.path.join(CLEAN_DIR, "_st_out.wav")
    sf.write(t_in, y, SR)
    subprocess.run([FFMPEG, "-y", "-i", t_in, "-af", f"atempo={ratio:.4f}", "-ar", str(SR), t_out],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
    out, _ = sf.read(t_out, dtype="float32")
    return fade_io(out)

def find_valley_near(y, approx_sec, radius_sec=0.22):
    """Find quietest 15ms window near approx_sec to split cleanly without clicks."""
    c = int(approx_sec * SR)
    r = int(radius_sec * SR)
    a, b = max(0, c - r), min(len(y), c + r)
    win = int(0.015 * SR)
    if b - a <= win:
        return c
    best_i, best_e = c, 1e9
    for i in range(a, b - win, int(0.005 * SR)):
        e = float(np.mean(y[i:i+win]**2))
        if e < best_e:
            best_e, best_i = e, i + win // 2
    return best_i

model = WhisperModel("small", device="cpu", compute_type="int8")

def get_words(y):
    y16 = resample_poly(y, 1, 3).astype(np.float32)
    segs, _ = model.transcribe(y16, language="id", word_timestamps=True)
    return [(w.word.strip(), float(w.start), float(w.end)) for s in segs if s.words for w in s.words]

def assemble_subphrases(full_span_start, full_span_end, pieces_spec):
    """pieces_spec: list of (audio_array, rel_start_sec, target_dur_sec)."""
    total_n = int(round((full_span_end - full_span_start) * SR)) + int(0.15 * SR)
    buf = np.zeros(total_n, dtype=np.float32)
    for seg_y, abs_start, tdur in pieces_spec:
        seg_clean = trim_true_onset(seg_y, thresh_ratio=0.04, pad_pre=0.02, pad_post=0.05)
        if tdur is not None:
            seg_clean = stretch_to_dur(seg_clean, tdur)
        off = max(0, int(round((abs_start - full_span_start) * SR)))
        n = min(len(seg_clean), len(buf) - off)
        if n > 0:
            buf[off:off+n] += seg_clean[:n]
    # Trim trailing zeros nicely
    nz = np.where(np.abs(buf) > 1e-4)[0]
    if len(nz):
        buf = buf[:min(len(buf), nz[-1] + int(0.05 * SR))]
    return buf

# ==============================================================================
# 0. CRAFT NATURAL SLEEPY VOCAL YAWN ("Hooaaammm...") FOR ABU AT 11.36s .. 12.32s
# ==============================================================================
# Synthesize natural airy sleepy yawn ("Hhhhaaaahhh...") without robotic sine buzz:
# formant-swept breathy whisper-yawn + gentle warm chest resonance sampled from Abu's voice timbre
yawn_dur = 0.96
ny = int(yawn_dur * SR)
ty = np.arange(ny, dtype=np.float32) / SR
u = ty / yawn_dur
rng = np.random.default_rng(12)
white = rng.normal(0, 1, ny).astype(np.float32)
# Sweep open-mouth yawn resonances: F1 (~650Hz -> 420Hz), F2 (~1150Hz -> 820Hz)
b1 = sosfiltfilt(butter(2, [380/(SR/2), 720/(SR/2)], btype="bandpass", output="sos"), white)
b2 = sosfiltfilt(butter(2, [820/(SR/2), 1350/(SR/2)], btype="bandpass", output="sos"), white)
# Soft low vocal sigh warmth (very gentle, heavily filtered <380Hz with natural pitch vibrato/jitter)
f0 = np.interp(u, [0.0, 0.25, 0.65, 1.0], [118.0, 134.0, 108.0, 86.0]) + rng.normal(0, 1.2, ny)
ph = 2 * np.pi * np.cumsum(f0) / SR
soft_chest = sosfiltfilt(butter(2, [95/(SR/2), 420/(SR/2)], btype="bandpass", output="sos"),
                         (np.sin(ph) + 0.45 * np.sin(2 * ph)).astype(np.float32))
# Natural two-stage yawn envelope (inhale/open -> warm exhale sigh)
env_open = np.clip(np.sin(np.pi * u), 0.0, 1.0) ** 1.2
env_voice = np.exp(-((u - 0.52) / 0.26) ** 2).astype(np.float32) * env_open
yawn_sig = (b1 * 0.075 * env_open + b2 * 0.045 * (1 - 0.4 * u) * env_open + soft_chest * 0.042 * env_voice).astype(np.float32)
yawn_sig = fade_io(yawn_sig, 0.08, 0.16)
sf.write(os.path.join(CLEAN_DIR, "abu_yawn_p03.wav"), yawn_sig, SR, subtype="PCM_24")

# ==============================================================================
# 1. RE-PROCESS #1 ABU (Re-extract from #1 abu.wav without over-tightening pauses!)
# Blender mouth keyframes:
#   Sub-phrase A ("Udah pagi lagi, ya."): 12.65s .. 14.24s (dur 1.59s)
#   Sub-phrase B ("Alhamdulillah,"):      14.44s .. 15.47s (dur 1.03s)
#   Sub-phrase C ("tenang kayak biasa."): 15.55s .. 16.94s (dur 1.39s)
# ==============================================================================
import noisereduce as nr
y1_raw, sr1 = sf.read(os.path.join(RAW_DIR, "#1 abu.wav"), dtype="float32", always_2d=True)
y1_m = np.mean(y1_raw, axis=1)
sos_ab = butter(4, [115/(SR/2), 10500/(SR/2)], btype="bandpass", output="sos")
y1_bp = sosfiltfilt(sos_ab, y1_m).astype(np.float32)
y1_dn = nr.reduce_noise(y=y1_bp, sr=SR, y_noise=y1_bp[int(0.15*SR):int(2.2*SR)], prop_decrease=0.93, stationary=True, n_fft=2048)
y1_dn = nr.reduce_noise(y=y1_dn, sr=SR, prop_decrease=0.65, stationary=False, n_fft=2048)
y1_sp = trim_true_onset(y1_dn[int(4.1*SR):int(9.0*SR)], thresh_ratio=0.04)
w1 = get_words(y1_sp)
print("W1:", w1)
# Find split before 'Alhamdulillah' and before 'tenang'
t_alh = next((w[1] for w in w1 if "alham" in w[0].lower()), 1.45)
t_ten = next((w[1] for w in w1 if "tenang" in w[0].lower()), 2.55)
s_alh = find_valley_near(y1_sp, t_alh, 0.20)
s_ten = find_valley_near(y1_sp, t_ten, 0.18)

Abu1_synced = assemble_subphrases(12.64, 16.96, [
    (y1_sp[:s_alh],       12.64, 1.52),
    (y1_sp[s_alh:s_ten],  14.44, 0.98),
    (y1_sp[s_ten:],       15.55, 1.35),
])
# Match loudness (-18.5 dBFS active)
act1 = np.sqrt(np.mean(Abu1_synced[np.abs(Abu1_synced) > 0.01]**2))
Abu1_synced = np.clip(Abu1_synced * ((10**(-18.5/20)) / max(act1, 1e-4)), -0.84, 0.84)
sf.write(os.path.join(CLEAN_DIR, "line_01_abu.wav"), Abu1_synced, SR, subtype="PCM_24")

# ==============================================================================
# 2. RE-SYNC #4 BAYU (29.15s .. 33.79s)
# Load raw #4 bayu.ogg directly, apply gentle spectral denoise, and split on silent valleys
# between the three clauses so each clause locks onto Blender's mouth-open keyframe groups:
# Blender Bayu_mulut DialogGroup 1:
#   Sub-phrase A ("Assalamu'alaikum..."):          29.16s .. 30.42s (dur 1.26s)
#   Sub-phrase B ("boleh numpang, nggak?"):        30.75s .. 31.83s (dur 1.08s)
#   Sub-phrase C ("Di luar anginnya kencang banget"): 32.04s .. 33.78s (dur 1.74s)
# ==============================================================================
y4_raw, sr4 = sf.read(os.path.join(RAW_DIR, "#4 bayu.ogg"), dtype="float32", always_2d=True)
y4_m = np.mean(y4_raw, axis=1)
if sr4 != SR:
    from math import gcd
    g = gcd(int(sr4), SR)
    y4_m = resample_poly(y4_m, SR // g, int(sr4) // g).astype(np.float32)
y4_bp = sosfiltfilt(butter(4, [90/(SR/2), 12000/(SR/2)], btype="bandpass", output="sos"), y4_m).astype(np.float32)
y4_dn = nr.reduce_noise(y=y4_bp, sr=SR, prop_decrease=0.55, stationary=True, n_fft=2048)
y4_sp = trim_true_onset(y4_dn, thresh_ratio=0.04)
w4 = get_words(y4_sp)
print("W4:", w4)
# Find actual acoustic silent valleys in y4_sp (around ~0.85s after Assalamu'alaikum and ~1.95s after boleh numpang nggak)
s_bol = find_valley_near(y4_sp, len(y4_sp)/SR * 0.27, 0.22)
s_dil = find_valley_near(y4_sp, len(y4_sp)/SR * 0.58, 0.25)

Bayu4_synced = assemble_subphrases(29.15, 33.80, [
    (y4_sp[:s_bol],      29.15, 1.22),
    (y4_sp[s_bol:s_dil], 30.75, 1.06),
    (y4_sp[s_dil:],      32.04, 1.72),
])
act4 = np.sqrt(np.mean(Bayu4_synced[np.abs(Bayu4_synced) > 0.01]**2))
Bayu4_synced = np.clip(Bayu4_synced * ((10**(-18.0/20)) / max(act4, 1e-4)), -0.84, 0.84)
sf.write(os.path.join(CLEAN_DIR, "line_04_bayu.wav"), Bayu4_synced, SR, subtype="PCM_24")

# ==============================================================================
# 3. RE-SYNC #6 BAYU (41.48s .. 44.54s)
# Blender Bayu_mulut DialogGroup 2:
#   Sub-phrase A ("Eh, ini buku apa?"):         41.48s .. 42.90s (dur 1.42s)
#   Sub-phrase B ("Kok ditaruh tinggi banget?"): 43.12s .. 44.52s (dur 1.40s)
# ==============================================================================
y6_sp, _ = sf.read(os.path.join(CLEAN_DIR, "line_06_bayu.wav"), dtype="float32")
y6_sp = trim_true_onset(y6_sp, thresh_ratio=0.05) # strips the 0.55s leading silence!
w6 = get_words(y6_sp)
print("W6:", w6)
t_kok = next((w[1] for w in w6 if "kok" in w[0].lower()), 1.10)
s_kok = find_valley_near(y6_sp, t_kok, 0.18)

Bayu6_synced = assemble_subphrases(41.48, 44.54, [
    (y6_sp[:s_kok], 41.48, 1.36),
    (y6_sp[s_kok:], 43.12, 1.36),
])
act6 = np.sqrt(np.mean(Bayu6_synced[np.abs(Bayu6_synced) > 0.01]**2))
Bayu6_synced = np.clip(Bayu6_synced * ((10**(-18.0/20)) / max(act6, 1e-4)), -0.84, 0.84)
sf.write(os.path.join(CLEAN_DIR, "line_06_bayu.wav"), Bayu6_synced, SR, subtype="PCM_24")

# ==============================================================================
# 4. RE-SYNC #8 BAYU AT 0:49 (49.82s .. 52.93s) - PUNCHLINE!
# Blender Bayu_mulut DialogGroup 3:
#   Sub-phrase A ("Dihormati..."):                  49.82s .. 50.72s (dur 0.90s)
#   [Mouth closed 50.72s .. 51.05s]
#   Sub-phrase B ("tapi kok nggak pernah dibuka?"): 51.05s .. 52.90s (dur 1.85s)
# ==============================================================================
y8_sp, _ = sf.read(os.path.join(CLEAN_DIR, "line_08_bayu.wav"), dtype="float32")
y8_sp = trim_true_onset(y8_sp, thresh_ratio=0.05) # strips the 0.64s leading silence!
w8 = get_words(y8_sp)
print("W8:", w8)
t_tap = next((w[1] for w in w8 if "tapi" in w[0].lower()), 0.95)
s_tap = find_valley_near(y8_sp, t_tap, 0.22)

Bayu8_synced = assemble_subphrases(49.82, 52.93, [
    (y8_sp[:s_tap], 49.82, 0.88),
    (y8_sp[s_tap:], 51.05, 1.82),
])
act8 = np.sqrt(np.mean(Bayu8_synced[np.abs(Bayu8_synced) > 0.01]**2))
Bayu8_synced = np.clip(Bayu8_synced * ((10**(-18.5/20)) / max(act8, 1e-4)), -0.84, 0.84)
sf.write(os.path.join(CLEAN_DIR, "line_08_bayu.wav"), Bayu8_synced, SR, subtype="PCM_24")

# ==============================================================================
# 5. RE-SYNC #12 ABU AT 1:14.6 (74.66s .. 76.94s) + TIGHTEN PRE-ROLL ON REMAINING LINES
# Blender Abu_mulut DialogGroup 5:
#   Sub-phrase A ("Alhamdulillah..."): 74.66s .. 75.86s (dur 1.20s)
#   [Mouth closed 75.86s .. 76.19s]
#   Sub-phrase B ("akhirnya."):        76.19s .. 76.92s (dur 0.73s)
# ==============================================================================
y12_sp, _ = sf.read(os.path.join(CLEAN_DIR, "line_12_abu.wav"), dtype="float32")
y12_sp = trim_true_onset(y12_sp, thresh_ratio=0.05)
w12 = get_words(y12_sp)
print("W12:", w12)
t_akh = next((w[1] for w in w12 if "akhir" in w[0].lower()), 1.05)
s_akh = find_valley_near(y12_sp, t_akh, 0.18)

Abu12_synced = assemble_subphrases(74.66, 76.94, [
    (y12_sp[:s_akh], 74.66, 1.16),
    (y12_sp[s_akh:], 76.19, 0.72),
])
act12 = np.sqrt(np.mean(Abu12_synced[np.abs(Abu12_synced) > 0.01]**2))
Abu12_synced = np.clip(Abu12_synced * ((10**(-21.0/20)) / max(act12, 1e-4)), -0.84, 0.84)
sf.write(os.path.join(CLEAN_DIR, "line_12_abu.wav"), Abu12_synced, SR, subtype="PCM_24")

# Also strip any residual 0.10-0.18s silent pre-roll on #2, #3, #5, #7, #9, #10, #11 and lock exact start times
EXACT_STARTS = {
    1: 12.64,
    2: 17.24,
    3: 22.48,
    4: 29.15,
    5: 34.40,
    6: 41.48,
    7: 44.82,
    8: 49.82,
    9: 56.16,
    10: 59.66,
    11: 62.20,
    12: 74.66,
}

rep_src = os.path.join(CLEAN_DIR, "alignment_report.json")
if not os.path.exists(rep_src):
    rep_src = os.path.join(SCRIPT_DIR, "alignment_report.json")
with open(rep_src, "r", encoding="utf-8") as f:
    rep = json.load(f)

for item in rep:
    lid = item["id"]
    p = os.path.join(CLEAN_DIR, item["out_file"])
    yy, _ = sf.read(p, dtype="float32")
    if lid not in (1, 4, 6, 8, 12):
        yy = trim_true_onset(yy, thresh_ratio=0.045, pad_pre=0.015, pad_post=0.06)
        sf.write(p, yy, SR, subtype="PCM_24")
    item["video_start"] = EXACT_STARTS[lid]
    item["final_dur"] = round(len(yy) / SR, 3)
    item["video_end"] = round(item["video_start"] + item["final_dur"], 3)
    print(f"FINAL SYNC #{lid:02d} {item['char']:4}: {item['video_start']:6.2f}s .. {item['video_end']:6.2f}s (dur={item['final_dur']:4.2f}s)")

for out_json in (os.path.join(CLEAN_DIR, "alignment_report.json"), os.path.join(SCRIPT_DIR, "alignment_report.json")):
    with open(out_json, "w", encoding="utf-8") as f:
        json.dump(rep, f, indent=2, ensure_ascii=False)

for fn in os.listdir(CLEAN_DIR):
    if fn.startswith("_"):
        os.remove(os.path.join(CLEAN_DIR, fn))
print("ALL PHRASES REALIGNED!")

