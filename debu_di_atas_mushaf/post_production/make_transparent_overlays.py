import os
REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
import os, subprocess
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter
import imageio_ffmpeg

FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()
W, H = 1920, 1080
SCRATCH = os.path.join(REPO_ROOT, "render projek", "_tmp_scratch")
FONT_DIR = os.path.join(SCRATCH, "fonts")
ASSET_DIR = r"C:\Users\nailul\Documents\Projects_Universal\TA-Grafkom\render projek\audio_assets"

# 1. Render pure white HarfBuzz-shaped Arabic verse onto pure black 1920x1080 via FFmpeg libass
black_png = os.path.join(SCRATCH, "_black.png")
arabic_mask_png = os.path.join(SCRATCH, "_arabic_mask.png")
Image.new("RGB", (W, H), (0, 0, 0)).save(black_png)

ass_path = os.path.join(SCRATCH, "ayah_top.ass")
ass_content = """[Script Info]
ScriptType: v4.00+
PlayResX: 1920
PlayResY: 1080
WrapStyle: 2

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Ayah,Amiri,112,&H00FFFFFF,&H00FFFFFF,&H00000000,&H00000000,0,0,0,0,100,100,0,0,1,0,0,5,60,60,0,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
Dialogue: 0,0:00:00.00,0:00:05.00,Ayah,,0,0,0,,{\\pos(960,275)}ÙˆÙŽÙ‚ÙŽØ§Ù„ÙŽ Ø§Ù„Ø±Ù‘ÙŽØ³ÙÙˆÙ„Ù ÙŠÙŽØ§ Ø±ÙŽØ¨Ù‘Ù Ø¥ÙÙ†Ù‘ÙŽ Ù‚ÙŽÙˆÙ’Ù…ÙÙŠ Ø§ØªÙ‘ÙŽØ®ÙŽØ°ÙÙˆØ§ Ù‡ÙŽÙ°Ø°ÙŽØ§ Ø§Ù„Ù’Ù‚ÙØ±Ù’Ø¢Ù†ÙŽ Ù…ÙŽÙ‡Ù’Ø¬ÙÙˆØ±Ù‹Ø§
"""
with open(ass_path, "w", encoding="utf-8-sig") as f:
    f.write(ass_content)

ass_esc = ass_path.replace("\\", "/").replace(":", "\\:")
fdir_esc = FONT_DIR.replace("\\", "/").replace(":", "\\:")
subprocess.run([
    FFMPEG, "-y", "-i", black_png,
    "-vf", f"subtitles='{ass_esc}':fontsdir='{fdir_esc}'",
    "-frames:v", "1", "-update", "1", arabic_mask_png
], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)

# Convert luminance mask to RGBA gold calligraphy + soft shadow
mask_arr = np.array(Image.open(arabic_mask_png).convert("L"), dtype=np.float32) / 255.0
alpha_ar = np.clip(mask_arr * 1.15, 0.0, 1.0)

def add_soft_shadow(rgba_img, offset=(0, 3), blur_rad=7.0, shadow_alpha=0.72):
    alpha = rgba_img.split()[3]
    sh_alpha = alpha.filter(ImageFilter.GaussianBlur(radius=blur_rad))
    sh_arr = (np.array(sh_alpha, dtype=np.float32) * shadow_alpha).clip(0, 255).astype(np.uint8)
    shadow = Image.new("RGBA", (W, H), (8, 16, 14, 0))
    shadow.putalpha(Image.fromarray(sh_arr))
    canvas = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    canvas.paste(shadow, offset)
    return Image.alpha_composite(canvas, rgba_img)

# Build Layer A (Top: 1. Ayat Al-Qur'an, 2. Artinya, 3. QS. Al-Furqan [25]: 30 + Gold Divider)
layer_a_fg = Image.new("RGBA", (W, H), (0, 0, 0, 0))
ar_rgba = np.zeros((H, W, 4), dtype=np.uint8)
ar_rgba[..., 0] = 244  # Rich warm gold R
ar_rgba[..., 1] = 208  # G
ar_rgba[..., 2] = 120  # B
ar_rgba[..., 3] = (alpha_ar * 255).astype(np.uint8)
layer_a_fg = Image.alpha_composite(layer_a_fg, Image.fromarray(ar_rgba, mode="RGBA"))

draw_a = ImageDraw.Draw(layer_a_fg)
f_trans = ImageFont.truetype(r"C:\Windows\Fonts\georgiai.ttf", 30)
f_ref = ImageFont.truetype(r"C:\Windows\Fonts\segoeuib.ttf", 21)

def draw_centered(draw, y, text, font, fill):
    bbox = draw.textbbox((0, 0), text, font=font)
    tw = bbox[2] - bbox[0]
    draw.text(((W - tw) / 2, y), text, font=font, fill=fill)

# 2. Artinya
draw_centered(draw_a, 382, "â€œBerkatalah Rasul, â€˜Ya Tuhanku, sesungguhnya kaumku menjadikan", f_trans, (250, 248, 242, 248))
draw_centered(draw_a, 426, "Al-Qurâ€™an ini sesuatu yang tidak diacuhkan.â€™â€", f_trans, (250, 248, 242, 248))

# 3. QS. Surah
draw_centered(draw_a, 496, "QS. AL-FURQAN [25]: 30", f_ref, (242, 206, 118, 248))

# Delicate gold diamond divider separating Ayah section and Moral Quote section
div_y = 568
draw_a.line([(W//2 - 150, div_y), (W//2 - 16, div_y)], fill=(240, 204, 116, 200), width=2)
draw_a.line([(W//2 + 16, div_y), (W//2 + 150, div_y)], fill=(240, 204, 116, 200), width=2)
draw_a.polygon([(W//2, div_y - 6), (W//2 + 6, div_y), (W//2, div_y + 6), (W//2 - 6, div_y)], fill=(242, 206, 118, 240))

layer_a_final = add_soft_shadow(layer_a_fg, offset=(0, 3), blur_rad=8.0, shadow_alpha=0.80)
layer_a_path = os.path.join(ASSET_DIR, "overlay_p12_tier123_ayah.png")
layer_a_final.save(layer_a_path)

# Build Layer B (Bottom: 4. Kata-kata Penutup "Yang paling dihormati...")
layer_b_fg = Image.new("RGBA", (W, H), (0, 0, 0, 0))
draw_b = ImageDraw.Draw(layer_b_fg)
f_quote = ImageFont.truetype(r"C:\Windows\Fonts\georgia.ttf", 46)

draw_centered(draw_b, 626, "â€œYang paling dihormati bukan yang paling tinggi letaknya,", f_quote, (255, 253, 248, 255))
draw_centered(draw_b, 692, "tetapi yang paling sering dibuka.â€", f_quote, (255, 253, 248, 255))

layer_b_final = add_soft_shadow(layer_b_fg, offset=(0, 3), blur_rad=8.5, shadow_alpha=0.82)
layer_b_path = os.path.join(ASSET_DIR, "overlay_p12_tier4_quote.png")
layer_b_final.save(layer_b_path)

# Also save a combined transparent PNG for Blender VSE strip convenience!
combined_overlay = Image.alpha_composite(layer_a_final, layer_b_final)
combined_overlay.save(os.path.join(ASSET_DIR, "overlay_p12_combined_transparent.png"))

# Create a preview composite over the zoomed & slightly blurred Mushaf frame so we can inspect visually!
p12_bg = Image.open(os.path.join(SCRATCH, "p12_frame.png")).convert("RGB")
# Zoom 1.14x centered at (W*0.5, H*0.47)
z = 1.14
cw, ch = W / z, H / z
cx, cy = W * 0.50, H * 0.47
zoomed = p12_bg.transform((W, H), Image.EXTENT, (cx - cw/2, cy - ch/2, cx + cw/2, cy + ch/2), resample=Image.BICUBIC)
# Warm golden grading + soft DOF blur (radius=9.5 -> Mushaf clearly recognizable!) + subtle cinematic dark scrim
arr = np.array(zoomed.filter(ImageFilter.GaussianBlur(radius=9.5)), dtype=np.float32)
arr[..., 0] *= 1.05
arr[..., 1] *= 1.01
arr[..., 2] *= 0.92
# Radial vignette + gentle 38% darkening so white/gold typography pops effortlessly while Mushaf shines behind
yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
vr = np.sqrt(((xx - W*0.5)/(W*0.62))**2 + ((yy - H*0.5)/(H*0.62))**2)
scrim = np.clip(0.58 - 0.16 * (vr ** 1.4), 0.30, 0.62)[..., None]
arr = np.clip(arr * scrim, 0, 255).astype(np.uint8)
preview = Image.alpha_composite(Image.fromarray(arr).convert("RGBA"), combined_overlay).convert("RGB")
preview.save(os.path.join(SCRATCH, "preview_p12_cinematic_overlay.png"), quality=96)
print("Generated transparent cinematic overlays and preview_p12_cinematic_overlay.png!")

