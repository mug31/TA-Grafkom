import os, sys, json, subprocess, math
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.abspath(os.path.join(SCRIPT_DIR, '..', '..'))
AUDIO_ONLY = "--audio-only" in sys.argv
import numpy as np
import soundfile as sf
from PIL import Image, ImageFilter
from scipy.signal import butter, sosfiltfilt, resample_poly, fftconvolve, lfilter
import imageio_ffmpeg

FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()
ROOT = os.path.join(REPO_ROOT, "render projek")
CLEAN_DIR = os.path.join(ROOT, "audio_clean")
ASSET_DIR = os.path.join(ROOT, "audio_assets")
STEMS_DIR = os.path.join(ROOT, "audio_stems")
OVERLAYS_DIR = os.path.join(SCRIPT_DIR, "overlays")
SCRATCH = os.path.join(ROOT, "_tmp_scratch")
for _d in (CLEAN_DIR, ASSET_DIR, STEMS_DIR, SCRATCH):
    os.makedirs(_d, exist_ok=True)

W, H = 1920, 1080
FPS = 24
SR = 48000
TOTAL_FRAMES = 2196          # 91.50 seconds @ 24 fps (1:31.50)
TOTAL_DUR = TOTAL_FRAMES / FPS
N_SAMPLES = int(round(TOTAL_DUR * SR))

# ==============================================================================
# PART 1: RE-BUILD MASTER AUDIO MIX FOR NEW 91.50s TIMELINE
# - Frames 1..1848 (0.00s .. 76.96s): Identical visual timing, now with phrase-locked dialogue + Abu yawn!
# - 76.96s .. 79.16s: Panel 11 breathing hold (2.2s) + smooth cross-dissolve (77.66s .. 79.16s) into Panel 12!
# - 79.10s .. 89.43s: Pure Tilawah QS. Al-Furqan [25]: 30 (starts gracefully right as open Mushaf emerges!)
# - 89.43s .. 91.50s: Peaceful reflection tail & fade-to-black
# ==============================================================================
def load_audio(path, mono=False):
    tmp = os.path.join(STEMS_DIR, "_tmp_dec.wav")
    ch = "1" if mono else "2"
    subprocess.run([FFMPEG, "-y", "-i", path, "-ac", ch, "-ar", str(SR), "-c:a", "pcm_f32le", tmp],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
    y, _ = sf.read(tmp, dtype="float32", always_2d=not mono)
    return y

def pan_mono(sig, pan=0.0):
    angle = (pan + 1.0) * (math.pi / 4.0)
    return np.stack([sig * math.cos(angle), sig * math.sin(angle)], axis=1).astype(np.float32)

def place_stereo(buf, clip, start_s, gain_db=0.0):
    idx = int(round(start_s * SR))
    if idx >= len(buf) or idx + len(clip) <= 0:
        return
    g = 10.0 ** (gain_db / 20.0)
    c0 = max(0, -idx)
    b0 = max(0, idx)
    n = min(len(clip) - c0, len(buf) - b0)
    if n > 0:
        buf[b0:b0+n] += clip[c0:c0+n] * g

def fade_env(n, fi_s=0.05, fo_s=0.05):
    env = np.ones(n, dtype=np.float32)
    fi = min(int(fi_s * SR), n // 2)
    fo = min(int(fo_s * SR), n // 2)
    if fi > 0:
        env[:fi] *= 0.5 * (1 - np.cos(np.linspace(0, np.pi, fi, dtype=np.float32)))
    if fo > 0:
        env[-fo:] *= 0.5 * (1 + np.cos(np.linspace(0, np.pi, fo, dtype=np.float32)))
    return env

def hp_lp(sig, low=None, high=None):
    out = sig
    if low:
        out = sosfiltfilt(butter(3, low / (SR / 2), btype="highpass", output="sos"), out, axis=0)
    if high:
        out = sosfiltfilt(butter(3, high / (SR / 2), btype="lowpass", output="sos"), out, axis=0)
    return out.astype(np.float32)

def peaking_eq(sig, f0=2400.0, gain_db=-3.5, q=1.0):
    """RBJ Audio EQ Cookbook peaking biquad filter (carves vocal & clock-tick clarity pocket)."""
    a_lin = 10.0 ** (gain_db / 40.0)
    w0 = 2.0 * math.pi * f0 / SR
    alpha = math.sin(w0) / (2.0 * q)
    b0 = 1.0 + alpha * a_lin
    b1 = -2.0 * math.cos(w0)
    b2 = 1.0 - alpha * a_lin
    a0 = 1.0 + alpha / a_lin
    a1 = -2.0 * math.cos(w0)
    a2 = 1.0 - alpha / a_lin
    b = np.array([b0 / a0, b1 / a0, b2 / a0], dtype=np.float64)
    a = np.array([1.0, a1 / a0, a2 / a0], dtype=np.float64)
    return lfilter(b, a, sig, axis=0).astype(np.float32)

def make_room_ir(rt60=1.35, wet_len=1.8):
    rng = np.random.default_rng(101)
    n = int(wet_len * SR)
    t = np.arange(n, dtype=np.float32) / SR
    decay = np.exp(-6.91 * t / rt60)
    ir_l = hp_lp(rng.normal(0, 1, n).astype(np.float32) * decay, low=180, high=5500)
    ir_r = hp_lp(rng.normal(0, 1, n).astype(np.float32) * decay, low=180, high=5500)
    norm = max(np.sqrt(np.sum(ir_l**2)), 1e-6)
    return ir_l / norm, ir_r / norm

IR_L, IR_R = make_room_ir(rt60=0.85, wet_len=1.1)
IR_HALL_L, IR_HALL_R = make_room_ir(rt60=2.4, wet_len=2.8)

def add_reverb(st, ir_l, ir_r, wet=0.14, predelay_ms=18):
    pd = int(predelay_ms * 0.001 * SR)
    wl = fftconvolve(st[:, 0], ir_l)[:len(st)]
    wr = fftconvolve(st[:, 1], ir_r)[:len(st)]
    out = st.copy()
    if pd < len(st):
        out[pd:, 0] += wl[:len(st)-pd] * wet
        out[pd:, 1] += wr[:len(st)-pd] * wet
    return out

# --- STEM 1: PHRASE-LOCKED DIALOGUE + ABU YAWN ---
align_json_path = os.path.join(CLEAN_DIR, "alignment_report.json")
if not os.path.exists(align_json_path):
    align_json_path = os.path.join(SCRIPT_DIR, "alignment_report.json")
with open(align_json_path, "r", encoding="utf-8") as f:
    align_data = json.load(f)

CHAR_PAN = {"Rami": -0.14, "Abu": -0.04, "Bayu": 0.10, "Piko": 0.16}
dlg_track = np.zeros((N_SAMPLES, 2), dtype=np.float32)

# Place Abu's vocal yawn right on his yawn mouth keyframes (11.36s .. 12.32s)!
yawn_mono, _ = sf.read(os.path.join(CLEAN_DIR, "abu_yawn_p03.wav"), dtype="float32")
place_stereo(dlg_track, pan_mono(yawn_mono, pan=0.0), 11.36, gain_db=0.0)

for item in align_data:
    mono, _ = sf.read(os.path.join(CLEAN_DIR, item["out_file"]), dtype="float32")
    pan = 0.0 if item["id"] in (1, 8, 12) else CHAR_PAN.get(item["char"], 0.0)
    place_stereo(dlg_track, pan_mono(mono, pan=pan), item["video_start"], gain_db=0.0)

dlg_track = add_reverb(dlg_track, IR_L, IR_R, wet=0.075, predelay_ms=14)
sf.write(os.path.join(STEMS_DIR, "stem_01_dialogue.wav"), dlg_track, SR, subtype="PCM_24")

win = int(0.05 * SR)
dlg_rms = np.zeros(N_SAMPLES, dtype=np.float32)
for i in range(0, N_SAMPLES - win, win):
    dlg_rms[i:i+win] = np.sqrt(np.mean(dlg_track[i:i+win]**2))
# Smooth sidechain ducking (~ -5.0 dB during speech, smooth slow release so BGM never pumps)
target_duck = np.where(dlg_rms > 0.010, 0.56, 1.0).astype(np.float32)
duck_env = np.clip(sosfiltfilt(butter(2, 1.35 / (SR / 2), btype="lowpass", output="sos"), target_duck), 0.54, 1.0)

# --- STEM 2: FOLEY & CLOCK ---
sfx_track = np.zeros((N_SAMPLES, 2), dtype=np.float32)
rng = np.random.default_rng(77)

clk_raw = load_audio(os.path.join(ASSET_DIR, "Clock_ticking.ogg"), mono=True)
clk_clean = hp_lp(clk_raw, low=420, high=7500)
seg_clk = clk_clean[int(6.0*SR):int(14.0*SR)]
step = int(0.01 * SR)
env_c = [np.max(np.abs(seg_clk[i:i+step])) for i in range(0, len(seg_clk)-step, step)]
thr_c = max(env_c) * 0.35
peaks, last_p = [], -100
for idx_e, val in enumerate(env_c):
    if val > thr_c and (idx_e - last_p) > 38:
        peaks.append(idx_e * step); last_p = idx_e
tick_s = seg_clk[max(0, peaks[0]-int(0.015*SR)):peaks[0]+int(0.16*SR)] * fade_env(int(0.175*SR), 0.005, 0.06)
tock_s = seg_clk[max(0, peaks[1]-int(0.015*SR)):peaks[1]+int(0.16*SR)] * fade_env(int(0.175*SR), 0.005, 0.06)
tick_st = pan_mono(tick_s / max(np.max(np.abs(tick_s)), 1e-4) * 0.50, pan=-0.22)
tock_st = pan_mono(tock_s / max(np.max(np.abs(tock_s)), 1e-4) * 0.42, pan=-0.20)

t_sec, step_idx = 0.5, 0
while t_sec < 27.6:
    place_stereo(sfx_track, tick_st if step_idx % 2 == 0 else tock_st, t_sec, gain_db=-10.0 if t_sec < 11.2 else -15.5)
    t_sec += 0.95; step_idx += 1

# Immediate clock response right after Bayu's #8 question finishes at 52.89s (bridges 52.9s..56.1s with zero dead wait!)
place_stereo(sfx_track, tock_st, 53.29, gain_db=-9.5)
place_stereo(sfx_track, tick_st, 54.21, gain_db=-9.0)
place_stereo(sfx_track, tock_st, 55.13, gain_db=-8.5)
t_sec, step_idx = 56.05, 0
while t_sec < 67.10:
    place_stereo(sfx_track, tick_st if step_idx % 2 == 0 else tock_st, t_sec, gain_db=-8.5)
    t_sec += 0.92; step_idx += 1

# Subtle stunned reaction sigh from Abu (53.55s..54.20s) reacting to Bayu's innocent question
sigh_n = int(0.65 * SR)
u_s = np.linspace(0, 1, sigh_n, dtype=np.float32)
sigh_air = hp_lp(rng.normal(0, 1, sigh_n).astype(np.float32), low=260, high=1350)
sigh_env = (np.clip(np.sin(np.pi * u_s), 0.0, 1.0) ** 1.4) * np.exp(-1.6 * u_s)
place_stereo(sfx_track, pan_mono(sigh_air * sigh_env * 0.048, pan=-0.08), 53.55, gain_db=-5.0)

# Rami dust tally scratch
scr_n = int(1.20 * SR)
scr_noise = hp_lp(rng.normal(0, 1, scr_n).astype(np.float32), low=1400, high=5800)
t_scr = np.linspace(0, 1, scr_n, dtype=np.float32)
scr_env = np.clip(np.sin(np.pi * t_scr), 0.0, 1.0) ** 0.7 * (0.65 + 0.35 * np.sin(2 * np.pi * 5.5 * t_scr))
place_stereo(sfx_track, pan_mono(scr_noise * scr_env * 0.055, pan=-0.12), 17.35, gain_db=-6.5)

# Wind gust P05
wind_raw = load_audio(os.path.join(ASSET_DIR, "Wind_in_Swedish_pine_forest_at_25_mps.ogg"), mono=True)
w_len = int(6.6 * SR)
w_seg = wind_raw[int(2.0*SR):int(2.0*SR)+w_len].copy()
tw = np.linspace(0, 1, w_len, dtype=np.float32)
w_gain_curve = np.interp(tw * 6.6, [0.0, 0.7, 1.25, 1.9, 5.2, 6.6], [0.0, 1.0, 0.82, 0.28, 0.22, 0.0]).astype(np.float32)
w_bp = hp_lp(w_seg, low=220, high=3400) * w_gain_curve * 0.38
ang_curve = (np.linspace(-0.65, 0.15, w_len, dtype=np.float32) + 1.0) * (math.pi / 4.0)
place_stereo(sfx_track, np.stack([w_bp * np.cos(ang_curve), w_bp * np.sin(ang_curve)], axis=1), 27.90, gain_db=-2.0)

# Bayu soft landing + hops
def make_soft_poof(dur_s=0.18, f0=155.0, f1=72.0):
    n = int(dur_s * SR)
    t = np.linspace(0, dur_s, n, dtype=np.float32)
    phase = 2 * np.pi * (f0 * t + 0.5 * (f1 - f0) * (t**2) / dur_s)
    thump = np.sin(phase) * np.exp(-18.0 * t)
    puff = hp_lp(rng.normal(0, 1, n).astype(np.float32), low=400, high=2800) * np.exp(-22.0 * t) * 0.25
    return (thump * 0.22 + puff) * fade_env(n, 0.004, 0.05)

place_stereo(sfx_track, pan_mono(make_soft_poof(0.20, 165, 68), pan=0.10), 34.88, gain_db=-4.5)
for hop_t in (40.75, 41.42, 42.08):
    place_stereo(sfx_track, pan_mono(make_soft_poof(0.12, 210, 110), pan=0.15), hop_t, gain_db=-9.5)

# Door creak P10 (warm wooden tone) + footsteps
door_raw = load_audio(os.path.join(ASSET_DIR, "Door_handle_creaking.ogg"), mono=True)
door_slow = resample_poly(door_raw, 59, 50).astype(np.float32)
door_slow = hp_lp(door_slow, low=120, high=2200) * fade_env(len(door_slow), 0.03, 0.22)
door_slow = door_slow / max(np.max(np.abs(door_slow)), 1e-4) * 0.26
place_stereo(sfx_track, pan_mono(door_slow, pan=-0.45), 67.30, gain_db=-6.0)

def make_footstep(softness=1.0):
    n = int(0.22 * SR)
    t = np.linspace(0, 0.22, n, dtype=np.float32)
    heel = np.sin(2 * np.pi * (95 * t - 120 * t**2)) * np.exp(-28 * t) * 0.35
    sole = hp_lp(rng.normal(0, 1, n).astype(np.float32), low=180, high=1600) * np.exp(-20 * t) * 0.18
    return (heel + sole) * softness * fade_env(n, 0.005, 0.06)

place_stereo(sfx_track, pan_mono(make_footstep(0.85), pan=-0.35), 70.85, gain_db=-3.0)
place_stereo(sfx_track, pan_mono(make_footstep(1.00), pan=-0.22), 71.52, gain_db=-2.0)
place_stereo(sfx_track, pan_mono(make_footstep(0.65), pan=-0.12), 72.18, gain_db=-4.5)

# Silky cloth wipe P11
def make_cloth_swipe(dur_s=0.52):
    n = int(dur_s * SR)
    t = np.linspace(0, 1, n, dtype=np.float32)
    return hp_lp(rng.normal(0, 1, n).astype(np.float32), low=280, high=1850) * (np.clip(np.sin(np.pi * t), 0.0, 1.0) ** 1.5) * 0.065

place_stereo(sfx_track, pan_mono(make_cloth_swipe(0.55), pan=-0.10), 74.55, gain_db=-6.5)
place_stereo(sfx_track, pan_mono(make_cloth_swipe(0.50), pan=0.08),  75.28, gain_db=-7.0)
place_stereo(sfx_track, pan_mono(make_cloth_swipe(0.52), pan=-0.05), 75.92, gain_db=-7.5)

sfx_track = add_reverb(sfx_track, IR_L, IR_R, wet=0.16, predelay_ms=16)
sf.write(os.path.join(STEMS_DIR, "stem_02_sfx_foley.wav"), sfx_track, SR, subtype="PCM_24")

# --- STEM 3: CONTINUOUS ROOM TONE + PUBLIC DOMAIN ACOUSTIC PIANO BGM (Erik Satie - Gymnopedie No. 1) ---
amb_track = np.zeros((N_SAMPLES, 2), dtype=np.float32)

# Continuous subtle indoor room tone across the entire 91.50s film (prevents digital dead-air / freeze feel!)
rt_src = hp_lp(wind_raw[:int(30.0*SR)], low=180, high=1100)
rt_src = rt_src / max(float(np.sqrt(np.mean(rt_src**2))), 1e-6) * (10.0 ** (-55.0 / 20.0))
rt_loop = np.zeros(N_SAMPLES, dtype=np.float32)
chunk_n = int(26.0 * SR)
xf_n = int(2.5 * SR)
pos = 0
while pos < N_SAMPLES:
    seg_rt = rt_src[:min(chunk_n, N_SAMPLES - pos)].copy()
    if pos > 0:
        fi = min(xf_n, len(seg_rt))
        seg_rt[:fi] *= np.sin(np.linspace(0, np.pi * 0.5, fi, dtype=np.float32)) ** 2
    end_p = pos + len(seg_rt)
    if end_p < N_SAMPLES:
        fo = min(xf_n, len(seg_rt))
        seg_rt[-fo:] *= np.cos(np.linspace(0, np.pi * 0.5, fo, dtype=np.float32)) ** 2
    rt_loop[pos:end_p] += seg_rt
    pos += chunk_n - xf_n
rt_loop *= fade_env(N_SAMPLES, 0.8, 1.8)
place_stereo(amb_track, pan_mono(rt_loop, pan=0.0), 0.0, gain_db=0.0)

morn_air = hp_lp(wind_raw[:int(28.5*SR)], low=280, high=1400) * 0.035 * fade_env(int(28.5*SR), 1.2, 1.5)
place_stereo(amb_track, pan_mono(morn_air, pan=-0.25), 0.0, gain_db=-5.0)

def make_bird_tweet(f_base=2900.0):
    n = int(0.16 * SR)
    t = np.linspace(0, 0.16, n, dtype=np.float32)
    f_inst = f_base + 550.0 * np.sin(2 * np.pi * 11.0 * t) + 300.0 * (t / 0.16)
    ph = 2 * np.pi * np.cumsum(f_inst) / SR
    return (np.sin(ph) + 0.18 * np.sin(2 * ph)) * (np.clip(np.sin(np.pi * t / 0.16), 0.0, 1.0) ** 1.8) * 0.035

for bt, bf, bpan in [(1.8, 2850, -0.45), (2.05, 3150, -0.45), (5.4, 2650, -0.38),
                     (9.2, 3050, -0.48), (9.42, 3300, -0.48), (16.1, 2780, -0.40)]:
    place_stereo(amb_track, pan_mono(make_bird_tweet(bf), pan=bpan), bt, gain_db=-6.0)

# Load Public Domain solo piano BGM & carve vocal/clock clarity pocket (1.2-4.0 kHz)
bgm_raw = load_audio(os.path.join(ASSET_DIR, "Gymnopedie_No1_Robin_Alciatore_PD.ogg"), mono=False)
bgm_warm = hp_lp(bgm_raw, low=75, high=4200)
bgm_warm = peaking_eq(bgm_warm, f0=2400.0, gain_db=-3.5, q=1.0)
# Normalize active musical body to -29.0 dBFS reference before scene automation & dialogue ducking
bgm_ref_rms = float(np.sqrt(np.mean(bgm_warm[int(12*SR):int(60*SR)]**2)))
bgm_warm = bgm_warm * ((10.0 ** (-29.0 / 20.0)) / max(bgm_ref_rms, 1e-6))

music_sub = np.zeros((N_SAMPLES, 2), dtype=np.float32)

# Continuous musical arc from 0:03.20 .. 1:19.45 (76.25s total) with an imperceptible 4.3s equal-power
# crossfade during the quiet Scene 8 contemplative dip (0:51.20 .. 0:55.50), landing the Part-1 D-Major
# resolution cadence (87.0s..89.8s) gracefully right on Abu's "Alhamdulillah... akhirnya" & breathing hold!
seg_a = bgm_warm[int(2.20*SR):int(54.50*SR)].copy()   # 52.30s -> placed at 3.20s .. 55.50s
seg_b = bgm_warm[int(61.55*SR):int(89.80*SR)].copy()  # 28.25s -> placed at 51.20s .. 79.45s
xf_m = int(4.30 * SR)
fade_out_ep = np.cos(np.linspace(0, np.pi * 0.5, xf_m, dtype=np.float32))[:, None]
fade_in_ep  = np.sin(np.linspace(0, np.pi * 0.5, xf_m, dtype=np.float32))[:, None]
seg_a[-xf_m:] *= fade_out_ep
seg_b[:xf_m]  *= fade_in_ep

place_stereo(music_sub, seg_a, 3.20, gain_db=0.0)
place_stereo(music_sub, seg_b, 51.20, gain_db=0.0)

# Continuous, consistent cinematic BGM envelope:
# - Stays warm and supportive right through Scene 8 (0:49.5..0:56.0) so when Bayu finishes speaking at 52.89s,
#   duck_env smoothly releases and the gentle piano + immediate clock ticks carry the reaction beat naturally!
t_axis = np.arange(N_SAMPLES, dtype=np.float32) / SR
kp_t = [0.00, 3.20, 6.50, 24.30, 25.60, 27.60, 28.60, 33.50, 35.20, 49.50, 52.80, 56.00, 58.00, 67.00, 68.00, 72.00, 74.00, 77.20, 79.45, 91.50]
kp_g = [0.00, 0.00, 0.48,  0.48,  0.28,  0.28,  0.30,  0.36,  0.92,  0.85,  0.74,  0.66,  0.52,  0.48,  0.36,  0.36,  0.95,  0.95,  0.00,  0.00]
scene_env = np.interp(t_axis, kp_t, kp_g).astype(np.float32)
# Smooth cosine S-curve on the final BGM fade-out (77.20s .. 79.45s)
i_fo0, i_fo1 = int(77.20 * SR), int(79.45 * SR)
scene_env[i_fo0:i_fo1] = 0.95 * (0.5 * (1.0 + np.cos(np.linspace(0, np.pi, i_fo1 - i_fo0, dtype=np.float32))))
scene_env[i_fo1:] = 0.0

music_sub = music_sub * scene_env[:, None] * duck_env[:, None]
bgm_track = (amb_track * np.clip(duck_env + 0.15, 0.70, 1.0)[:, None]) + music_sub
sf.write(os.path.join(STEMS_DIR, "stem_03_ambience_bgm.wav"), bgm_track, SR, subtype="PCM_24")

# --- STEM 4: TILAWAH QS. AL-FURQAN [25]: 30 (Gentle loudness + smooth S-curve fade-in + natural hall reverb tail fade-out) ---
til_track = np.zeros((N_SAMPLES, 2), dtype=np.float32)
til_clip = load_audio(os.path.join(ASSET_DIR, "tilawah_alafasy_025030.mp3"), mono=False)
til_mono = np.mean(til_clip, axis=1)
t_win = int(0.02 * SR)
t_rms = np.array([np.sqrt(np.mean(til_mono[i:i+t_win]**2)) for i in range(0, len(til_mono)-t_win, t_win)])
t_act = np.where(t_rms > np.max(t_rms) * 0.012)[0]
til_trimmed = til_clip[max(0, (t_act[0]-2)*t_win) : min(len(til_clip), (t_act[-1]+15)*t_win)].copy()

# Smooth S-curve fade-in (0.75s) so opening enters calmly & reverently without startling,
# plus gentle 0.35s tail taper before adding 2.8s of reverb-tail padding!
fi_til = min(int(0.75 * SR), len(til_trimmed) // 3)
fo_til = min(int(0.35 * SR), len(til_trimmed) // 4)
til_trimmed[:fi_til] *= (0.5 * (1.0 - np.cos(np.linspace(0, np.pi, fi_til, dtype=np.float32))))[:, None]
til_trimmed[-fo_til:] *= (0.5 * (1.0 + np.cos(np.linspace(0, np.pi, fo_til, dtype=np.float32))))[:, None]

# Match comfortable contemplative loudness (-22.8 dBFS active RMS, balanced with film dialogue!)
til_gain = (10.0 ** (-22.8 / 20.0)) / max(float(np.sqrt(np.mean(til_trimmed**2))), 1e-5)
til_trimmed = til_trimmed * til_gain

# Pad 2.8s trailing silence BEFORE convolution reverb so the final "mahjura" rings out naturally
# instead of cutting off abruptly, then fade the reverb tail smoothly to match visual fade-to-black!
tail_pad = np.zeros((int(2.80 * SR), 2), dtype=np.float32)
til_padded = np.vstack([til_trimmed, tail_pad])
til_reverbed = add_reverb(til_padded, IR_HALL_L, IR_HALL_R, wet=0.20, predelay_ms=26)

# Smooth cosine fade-out on the last 2.20s of the reverb tail (syncs right into 1:31.50 fade-to-black)
tail_fo = int(2.20 * SR)
til_reverbed[-tail_fo:] *= (0.5 * (1.0 + np.cos(np.linspace(0, np.pi, tail_fo, dtype=np.float32))))[:, None]

TILAWAH_START = 79.10
place_stereo(til_track, til_reverbed, TILAWAH_START, gain_db=0.0)
# Guarantee clean zero fade at exact end of timeline (91.20s .. 91.50s)
end_fo = int(0.30 * SR)
til_track[-end_fo:] *= (0.5 * (1.0 + np.cos(np.linspace(0, np.pi, end_fo, dtype=np.float32))))[:, None]
sf.write(os.path.join(STEMS_DIR, "stem_04_tilawah_alfurqan30.wav"), til_track, SR, subtype="PCM_24")
print(f"Tilawah placed at {TILAWAH_START:.2f}s .. {min(TOTAL_DUR, TILAWAH_START + len(til_reverbed)/SR):.2f}s (active end ~{TILAWAH_START + len(til_trimmed)/SR:.2f}s + reverb tail)")

master = dlg_track + sfx_track + bgm_track + til_track
if float(np.max(np.abs(master))) > 0.89:
    master = 0.89 * np.tanh(master / 0.89)
master_wav = os.path.join(STEMS_DIR, "master_mix_full.wav")
sf.write(master_wav, master, SR, subtype="PCM_24")
if os.path.exists(os.path.join(STEMS_DIR, "_tmp_dec.wav")):
    os.remove(os.path.join(STEMS_DIR, "_tmp_dec.wav"))

vse_vid_bg = os.path.join(ASSET_DIR, "video_extended_cinematic_base.mp4")
vid_out = os.path.join(ROOT, "Debu_di_Atas_Mushaf_FINAL.mp4")

if AUDIO_ONLY and os.path.exists(vse_vid_bg):
    subprocess.run([
        FFMPEG, "-y", "-i", vse_vid_bg, "-i", master_wav,
        "-map", "0:v:0", "-map", "1:a:0",
        "-c:v", "copy", "-c:a", "aac", "-b:a", "256k", "-ar", "48000",
        "-movflags", "+faststart", "-shortest", vid_out
    ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
    print("AUDIO-ONLY FAST MUX DONE! Updated:", vid_out, "Size MB:", round(os.path.getsize(vid_out)/(1024*1024), 2))
    sys.exit(0)

# ==============================================================================
# PART 2: RENDER CINEMATIC ENDING FRAMES (Frames 1836 .. 2195 -> 76.50s .. 91.50s)
# AND STREAM-SPLICE SEAMLESSLY WITH ORIGINAL FRAMES 0 .. 1835!
# ==============================================================================
# Why start custom frames at frame 1836 (76.50s)?
# Let's decode frames 1836..2015 from debu_di_atas_mushaf.mp4 so we have exact lossless RGB arrays
# of the end of Panel 11 (1836..1847) AND Panel 12 (1848..2015)!
vid_src = os.path.join(ROOT, "debu_di_atas_mushaf.mp4")
raw_tail_rgb = subprocess.check_output([
    FFMPEG, "-v", "error", "-ss", "76.50", "-i", vid_src,
    "-f", "rawvideo", "-pix_fmt", "rgb24", "-"
])
n_tail = len(raw_tail_rgb) // (W * H * 3)
tail_frames = np.frombuffer(raw_tail_rgb, dtype=np.uint8).reshape((n_tail, H, W, 3))
print(f"Decoded {n_tail} tail frames starting at 76.50s (frame index 0 = global frame 1836)")

# Index 0..11 = global frames 1836..1847 (end of Panel 11; index 11 is last clean Mushaf frame 1847!)
# Index 12..n_tail-1 = global frames 1848..2015 (Panel 12 open Mushaf on rehal!)
p11_last_img = Image.fromarray(tail_frames[11], mode="RGB")
p12_base_imgs = [Image.fromarray(tail_frames[min(12 + i, n_tail - 1)], mode="RGB") for i in range(400)]

# Load our two transparent HarfBuzz RGBA text layers (prefer repo post_production/overlays/, fallback to ASSET_DIR)
def _overlay_path(fname):
    p_repo = os.path.join(OVERLAYS_DIR, fname)
    return p_repo if os.path.exists(p_repo) else os.path.join(ASSET_DIR, fname)

ov_tier123 = Image.open(_overlay_path("overlay_p12_tier123_ayah.png")).convert("RGBA")
ov_tier4   = Image.open(_overlay_path("overlay_p12_tier4_quote.png")).convert("RGBA")

# Precompute radial vignette field for rack-focus contrast
yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
vr = np.sqrt(((xx - W * 0.5) / (W * 0.62)) ** 2 + ((yy - H * 0.5) / (H * 0.62)) ** 2)
vig_mask = np.clip(0.56 - 0.18 * (vr ** 1.4), 0.28, 0.60)[..., None] # target multiplier at full blur

def smoothstep(a, b, x):
    t = max(0.0, min(1.0, (x - a) / max(b - a, 1e-6)))
    return t * t * (3.0 - 2.0 * t)

def shift_alpha_rgba(rgba_img, alpha_mult, dy_px=0.0):
    if alpha_mult <= 0.002:
        return None
    arr = np.array(rgba_img, dtype=np.float32)
    arr[..., 3] *= alpha_mult
    im = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), mode="RGBA")
    if abs(dy_px) > 0.2:
        im = im.transform((W, H), Image.AFFINE, (1, 0, 0, 0, 1, -dy_px), resample=Image.BILINEAR)
    return im

# Encode custom tail video (global frames 1836 .. 2195 = 360 frames = 15.00s, from 76.50s to 91.50s)
tail_mp4 = os.path.join(SCRATCH, "_tail_76_5_to_91_5.mp4")
proc = subprocess.Popen([
    FFMPEG, "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
    "-i", "-", "-c:v", "libx264", "-preset", "medium", "-crf", "16", "-pix_fmt", "yuv420p", tail_mp4
], stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

# Generate each frame f_global in 1836 .. 2195 (t = f_global / 24.0)
for idx_local in range(360):
    f_glob = 1836 + idx_local
    t = f_glob / FPS  # 76.50s .. 91.46s

    # 1. Panel 11 frame (with smooth micro-breath hold after frame 1847 = 76.96s up to 79.30s)
    p11_frame = None
    if t < 79.30:
        if idx_local < 12:
            p11_frame = Image.fromarray(tail_frames[idx_local], mode="RGB")
        else:
            # Living breathing hold on clean Mushaf (subtle 1.000 -> 1.024 slow drift so it feels cinematic, not frozen!)
            prog_hold = smoothstep(76.96, 79.30, t)
            zh = 1.0 + 0.024 * prog_hold
            cw, ch = W / zh, H / zh
            cx, cy = W * 0.50, H * 0.50
            p11_frame = p11_last_img.transform((W, H), Image.EXTENT,
                                               (cx - cw/2, cy - ch/2, cx + cw/2, cy + ch/2),
                                               resample=Image.BICUBIC)

    # 2. Panel 12 frame (starts emerging via smooth cross-dissolve at 77.70s .. 79.30s!)
    p12_frame = None
    if t >= 77.70:
        p12_idx = int(round((t - 77.70) * FPS))
        base_p12 = p12_base_imgs[min(p12_idx, len(p12_base_imgs) - 1)]

        # Slow decelerating zoom-in focused on open Mushaf (1.000x -> 1.185x across 77.70s .. 91.50s)
        u_zoom = max(0.0, min(1.0, (t - 77.70) / (91.50 - 77.70)))
        # Cosine ease-out (smoothly decelerates as it gets closer to the Mushaf!)
        ease_z = math.sin(u_zoom * math.pi * 0.5)
        z = 1.0 + 0.185 * ease_z
        cw, ch = W / z, H / z
        cx, cy = W * 0.50, H * (0.50 - 0.03 * ease_z) # gently centers onto the open pages
        zoomed = base_p12.transform((W, H), Image.EXTENT,
                                    (cx - cw/2, cy - ch/2, cx + cw/2, cy + ch/2),
                                    resample=Image.BICUBIC)

        # Rack-focus blur AFTER approaching the Mushaf (starts at 80.70s, settles softly at 82.60s -> radius 9.5px)
        blur_u = smoothstep(80.70, 82.60, t)
        if blur_u > 0.005:
            zoomed = zoomed.filter(ImageFilter.GaussianBlur(radius=9.5 * blur_u))

        # Warm golden sunlight grade + progressive dark contrast scrim as blur sets in
        arr = np.array(zoomed, dtype=np.float32)
        warm_u = smoothstep(77.70, 80.50, t)
        arr[..., 0] *= (1.0 + 0.055 * warm_u)
        arr[..., 1] *= (1.0 + 0.015 * warm_u)
        arr[..., 2] *= (1.0 - 0.070 * warm_u)

        if blur_u > 0.005:
            mult = (1.0 - blur_u) + blur_u * vig_mask
            arr *= mult

        rgba_p12 = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), mode="RGB").convert("RGBA")

        # Staggered Transparent Text Overlays (1. Ayat, 2. Arti, 3. QS Surah -> then 4. Moral Quote)
        a_123 = smoothstep(81.65, 83.05, t)
        if a_123 > 0.002:
            dy_123 = 12.0 * (1.0 - a_123) # gentle upward cinema drift into place
            ov1 = shift_alpha_rgba(ov_tier123, a_123, dy_px=dy_123)
            if ov1:
                rgba_p12 = Image.alpha_composite(rgba_p12, ov1)

        a_4 = smoothstep(83.25, 84.65, t)
        if a_4 > 0.002:
            dy_4 = 12.0 * (1.0 - a_4)
            ov2 = shift_alpha_rgba(ov_tier4, a_4, dy_px=dy_4)
            if ov2:
                rgba_p12 = Image.alpha_composite(rgba_p12, ov2)

        p12_frame = rgba_p12.convert("RGB")

    # 3. Blend Panel 11 & Panel 12 during 1.60s smooth Cross-Dissolve (77.70s .. 79.30s)
    if p11_frame is not None and p12_frame is not None:
        alpha_xf = smoothstep(77.70, 79.30, t)
        out_frame = Image.blend(p11_frame, p12_frame, alpha_xf)
    elif p12_frame is not None:
        out_frame = p12_frame
    else:
        out_frame = p11_frame

    # 4. Gentle 1.35s Fade-to-Black at the very end (90.15s .. 91.50s)
    fade_blk = smoothstep(90.15, 91.46, t)
    if fade_blk > 0.002:
        out_arr = (np.array(out_frame, dtype=np.float32) * (1.0 - fade_blk)).astype(np.uint8)
        proc.stdin.write(out_arr.tobytes())
    else:
        proc.stdin.write(out_frame.tobytes())

proc.stdin.close()
proc.wait()
assert proc.returncode == 0, "Tail video encoding failed!"
print("Rendered custom cinematic tail (76.50s .. 91.50s)!")

# Combine head_a (0..1248 = 0.00s..52.00s) + living Panel-8 reaction push-in & soft dissolve (1248..1352 = 52.00s..56.33s)
# + mid (1352..1836 = 56.33s..76.50s) + cinematic tail (1836..2196 = 76.50s..91.50s)!
head_a_mp4 = os.path.join(SCRATCH, "_seg_00_to_52_0.mp4")
subprocess.run([
    FFMPEG, "-y", "-i", vid_src,
    "-vf", "trim=start_frame=0:end_frame=1248,setpts=PTS-STARTPTS",
    "-c:v", "libx264", "-preset", "medium", "-crf", "16", "-pix_fmt", "yuv420p", "-r", "24",
    "-an", head_a_mp4
], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)

# Decode frames 1248..1355 (52.00s..56.46s = 108 frames) to add living slow push-in on Bayu's CU (52.20s..56.00s)
# + subtle 9-frame cross-dissolve into Scene 9 (frames 1335..1344) so 0:53 never looks frozen!
raw_p08_rgb = subprocess.check_output([
    FFMPEG, "-v", "error", "-ss", "52.00", "-t", "4.55", "-i", vid_src,
    "-f", "rawvideo", "-pix_fmt", "rgb24", "-"
])
p08_frames = np.frombuffer(raw_p08_rgb, dtype=np.uint8).reshape((-1, H, W, 3))

seg_p08_mp4 = os.path.join(SCRATCH, "_seg_52_0_to_56_33.mp4")
proc_p08 = subprocess.Popen([
    FFMPEG, "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
    "-i", "-", "-c:v", "libx264", "-preset", "medium", "-crf", "16", "-pix_fmt", "yuv420p", seg_p08_mp4
], stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

for k in range(104):  # frames 1248 .. 1351 (exact 104 frames: 52.00s .. 56.33s)
    f_glob = 1248 + k
    t_cur = f_glob / FPS
    src_im = Image.fromarray(p08_frames[min(k, len(p08_frames) - 1)], mode="RGB")
    if f_glob < 1344:
        # Smooth contemplative push-in (1.000x -> 1.068x) on Bayu's Close-Up across 52.10s .. 56.00s
        u_push = smoothstep(52.10, 56.00, t_cur)
        zp = 1.0 + 0.068 * u_push
        cw, ch = W / zp, H / zp
        cx, cy = W * 0.50, H * (0.50 - 0.014 * u_push)
        cu_im = src_im.transform((W, H), Image.EXTENT, (cx - cw/2, cy - ch/2, cx + cw/2, cy + ch/2), resample=Image.BICUBIC)
        proc_p08.stdin.write(cu_im.tobytes())
    else:
        proc_p08.stdin.write(src_im.tobytes())

proc_p08.stdin.close()
proc_p08.wait()
assert proc_p08.returncode == 0, "Panel 8 living push-in encoding failed!"

mid_mp4 = os.path.join(SCRATCH, "_seg_56_33_to_76_5.mp4")
subprocess.run([
    FFMPEG, "-y", "-i", vid_src,
    "-vf", "trim=start_frame=1352:end_frame=1836,setpts=PTS-STARTPTS",
    "-c:v", "libx264", "-preset", "medium", "-crf", "16", "-pix_fmt", "yuv420p", "-r", "24",
    "-an", mid_mp4
], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)

concat_txt = os.path.join(SCRATCH, "_concat_list.txt")
with open(concat_txt, "w", encoding="utf-8") as f:
    for seg_p in (head_a_mp4, seg_p08_mp4, mid_mp4, tail_mp4):
        f.write(f"file '{seg_p.replace(chr(92), '/')}'\n")

vid_out = os.path.join(ROOT, "Debu_di_Atas_Mushaf_FINAL.mp4")
subprocess.run([
    FFMPEG, "-y", "-f", "concat", "-safe", "0", "-i", concat_txt,
    "-i", master_wav,
    "-map", "0:v:0", "-map", "1:a:0",
    "-c:v", "copy", "-c:a", "aac", "-b:a", "256k", "-ar", "48000",
    "-movflags", "+faststart", "-shortest", vid_out
], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)

# Also save the visual-only extended base video so Blender VSE has the exact breathing hold + zoom + blur too!
vse_vid_bg = os.path.join(ASSET_DIR, "video_extended_cinematic_base.mp4")
subprocess.run([
    FFMPEG, "-y", "-f", "concat", "-safe", "0", "-i", concat_txt,
    "-c:v", "copy", "-an", vse_vid_bg
], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)

print("ALL DONE! Updated:", vid_out, "Size MB:", round(os.path.getsize(vid_out)/(1024*1024), 2))

