import os
import shutil
import subprocess
import tempfile
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter
import imageio_ffmpeg

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.abspath(os.path.join(SCRIPT_DIR, "..", ".."))
ROOT = os.path.join(REPO_ROOT, "render projek")
ASSET_DIR = os.path.join(ROOT, "audio_assets")
OVERLAYS_DIR = os.path.join(SCRIPT_DIR, "overlays")
FONT_DIR = os.path.join(SCRIPT_DIR, "fonts")

os.makedirs(OVERLAYS_DIR, exist_ok=True)
os.makedirs(FONT_DIR, exist_ok=True)

FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()
W, H = 1920, 1080


def load_font(candidates, size):
    """Cross-platform font loader (Windows, WSL, Linux, macOS) with bundled Amiri fallback."""
    search_dirs = [
        r"C:\Windows\Fonts",
        "/mnt/c/Windows/Fonts",
        "/usr/share/fonts/truetype/dejavu",
        "/usr/share/fonts/truetype/liberation",
        "/usr/share/fonts/truetype/noto",
        "/usr/share/fonts/TTF",
        "/System/Library/Fonts/Supplemental",
        "/Library/Fonts",
        FONT_DIR,
    ]
    for name in candidates:
        if os.path.isabs(name) and os.path.exists(name):
            return ImageFont.truetype(name, size)
        for d in search_dirs:
            p = os.path.join(d, name)
            if os.path.exists(p):
                return ImageFont.truetype(p, size)
    fallback = os.path.join(FONT_DIR, "Amiri-Regular.ttf")
    if os.path.exists(fallback):
        return ImageFont.truetype(fallback, size)
    return ImageFont.load_default()


def add_soft_shadow(rgba_img, offset=(0, 3), blur_rad=7.0, shadow_alpha=0.72):
    alpha = rgba_img.split()[3]
    sh_alpha = alpha.filter(ImageFilter.GaussianBlur(radius=blur_rad))
    sh_arr = (np.array(sh_alpha, dtype=np.float32) * shadow_alpha).clip(0, 255).astype(np.uint8)
    shadow = Image.new("RGBA", (W, H), (8, 16, 14, 0))
    shadow.putalpha(Image.fromarray(sh_arr))
    canvas = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    canvas.paste(shadow, offset)
    return Image.alpha_composite(canvas, rgba_img)


def draw_centered(draw, y, text, font, fill):
    bbox = draw.textbbox((0, 0), text, font=font)
    tw = bbox[2] - bbox[0]
    draw.text(((W - tw) / 2, y), text, font=font, fill=fill)


def escape_filter_path(p):
    return p.replace("\\", "/").replace(":", "\\:")


with tempfile.TemporaryDirectory() as tmp_dir:
    # 1. Render HarfBuzz-shaped Arabic verse onto black 1920x1080 via FFmpeg libass + bundled Amiri font
    black_png = os.path.join(tmp_dir, "_black.png")
    arabic_mask_png = os.path.join(tmp_dir, "_arabic_mask.png")
    Image.new("RGB", (W, H), (0, 0, 0)).save(black_png)

    ayah_ar = "وَقَالَ الرَّسُولُ يَا رَبِّ إِنَّ قَوْمِي اتَّخَذُوا هَٰذَا الْقُرْآنَ مَهْجُورًا"
    ass_path = os.path.join(tmp_dir, "ayah_top.ass")
    ass_content = f"""[Script Info]
ScriptType: v4.00+
PlayResX: 1920
PlayResY: 1080
WrapStyle: 2

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Ayah,Amiri,112,&H00FFFFFF,&H00FFFFFF,&H00000000,&H00000000,0,0,0,0,100,100,0,0,1,0,0,5,60,60,0,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
Dialogue: 0,0:00:00.00,0:00:05.00,Ayah,,0,0,0,,{{\\pos(960,275)}}{ayah_ar}
"""
    with open(ass_path, "w", encoding="utf-8-sig") as f:
        f.write(ass_content)

    ass_esc = escape_filter_path(ass_path)
    fdir_esc = escape_filter_path(FONT_DIR)
    subprocess.run(
        [
            FFMPEG, "-y", "-i", black_png,
            "-vf", f"subtitles='{ass_esc}':fontsdir='{fdir_esc}'",
            "-frames:v", "1", "-update", "1", arabic_mask_png,
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        check=True,
    )

    mask_arr = np.array(Image.open(arabic_mask_png).convert("L"), dtype=np.float32) / 255.0
    alpha_ar = np.clip(mask_arr * 1.15, 0.0, 1.0)

# 2. Build Layer A (Top: 1. Ayat Al-Qur'an, 2. Artinya, 3. QS. Al-Furqan [25]: 30 + Gold Divider)
layer_a_fg = Image.new("RGBA", (W, H), (0, 0, 0, 0))
ar_rgba = np.zeros((H, W, 4), dtype=np.uint8)
ar_rgba[..., 0] = 244
ar_rgba[..., 1] = 208
ar_rgba[..., 2] = 120
ar_rgba[..., 3] = (alpha_ar * 255).astype(np.uint8)
layer_a_fg = Image.alpha_composite(layer_a_fg, Image.fromarray(ar_rgba, mode="RGBA"))

draw_a = ImageDraw.Draw(layer_a_fg)
f_trans = load_font(["georgiai.ttf", "Georgia Italic.ttf", "LiberationSerif-Italic.ttf", "DejaVuSerif-Italic.ttf"], 30)
f_ref = load_font(["segoeuib.ttf", "Segoe UI Bold.ttf", "LiberationSans-Bold.ttf", "DejaVuSans-Bold.ttf"], 21)

draw_centered(draw_a, 382, "“Berkatalah Rasul, ‘Ya Tuhanku, sesungguhnya kaumku menjadikan", f_trans, (250, 248, 242, 248))
draw_centered(draw_a, 426, "Al-Qur’an ini sesuatu yang tidak diacuhkan.’”", f_trans, (250, 248, 242, 248))
draw_centered(draw_a, 496, "QS. AL-FURQAN [25]: 30", f_ref, (242, 206, 118, 248))

div_y = 568
draw_a.line([(W // 2 - 150, div_y), (W // 2 - 16, div_y)], fill=(240, 204, 116, 200), width=2)
draw_a.line([(W // 2 + 16, div_y), (W // 2 + 150, div_y)], fill=(240, 204, 116, 200), width=2)
draw_a.polygon([(W // 2, div_y - 6), (W // 2 + 6, div_y), (W // 2, div_y + 6), (W // 2 - 6, div_y)], fill=(242, 206, 118, 240))

layer_a_final = add_soft_shadow(layer_a_fg, offset=(0, 3), blur_rad=8.0, shadow_alpha=0.80)

# 3. Build Layer B (Bottom: 4. Kata-kata Penutup)
layer_b_fg = Image.new("RGBA", (W, H), (0, 0, 0, 0))
draw_b = ImageDraw.Draw(layer_b_fg)
f_quote = load_font(["georgia.ttf", "Georgia.ttf", "LiberationSerif-Regular.ttf", "DejaVuSerif.ttf"], 46)

draw_centered(draw_b, 626, "“Yang paling dihormati bukan yang paling tinggi letaknya,", f_quote, (255, 253, 248, 255))
draw_centered(draw_b, 692, "tetapi yang paling sering dibuka.”", f_quote, (255, 253, 248, 255))

layer_b_final = add_soft_shadow(layer_b_fg, offset=(0, 3), blur_rad=8.5, shadow_alpha=0.82)
combined_overlay = Image.alpha_composite(layer_a_final, layer_b_final)

# Save versioned reference overlays inside post_production/overlays/ AND sync to local render projek/audio_assets/ if present
outputs = {
    "overlay_p12_tier123_ayah.png": layer_a_final,
    "overlay_p12_tier4_quote.png": layer_b_final,
    "overlay_p12_combined_transparent.png": combined_overlay,
}
for fname, img in outputs.items():
    repo_out = os.path.join(OVERLAYS_DIR, fname)
    img.save(repo_out)
    if os.path.isdir(ROOT):
        os.makedirs(ASSET_DIR, exist_ok=True)
        shutil.copy2(repo_out, os.path.join(ASSET_DIR, fname))

print("Generated transparent cinematic overlays in:", OVERLAYS_DIR)

# Optional preview composite if raw 3D video exists locally
vid_src = os.path.join(ROOT, "debu_di_atas_mushaf.mp4")
if os.path.exists(vid_src):
    scratch_dir = os.path.join(ROOT, "_tmp_scratch")
    os.makedirs(scratch_dir, exist_ok=True)
    p12_frame_png = os.path.join(scratch_dir, "p12_frame.png")
    subprocess.run(
        [FFMPEG, "-y", "-ss", "78.00", "-i", vid_src, "-frames:v", "1", "-update", "1", p12_frame_png],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        check=True,
    )
    p12_bg = Image.open(p12_frame_png).convert("RGB")
    z = 1.14
    cw, ch = W / z, H / z
    cx, cy = W * 0.50, H * 0.47
    zoomed = p12_bg.transform((W, H), Image.EXTENT, (cx - cw / 2, cy - ch / 2, cx + cw / 2, cy + ch / 2), resample=Image.BICUBIC)
    arr = np.array(zoomed.filter(ImageFilter.GaussianBlur(radius=9.5)), dtype=np.float32)
    arr[..., 0] *= 1.05
    arr[..., 1] *= 1.01
    arr[..., 2] *= 0.92
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    vr = np.sqrt(((xx - W * 0.5) / (W * 0.62)) ** 2 + ((yy - H * 0.5) / (H * 0.62)) ** 2)
    scrim = np.clip(0.58 - 0.16 * (vr ** 1.4), 0.30, 0.62)[..., None]
    arr = np.clip(arr * scrim, 0, 255).astype(np.uint8)
    preview = Image.alpha_composite(Image.fromarray(arr).convert("RGBA"), combined_overlay).convert("RGB")
    preview_out = os.path.join(scratch_dir, "preview_p12_cinematic_overlay.png")
    preview.save(preview_out, quality=96)
    print("Saved optional preview:", preview_out)
