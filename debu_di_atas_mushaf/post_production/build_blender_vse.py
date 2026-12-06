import bpy, os, json

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.abspath(os.path.join(SCRIPT_DIR, '..', '..'))
ROOT = os.path.join(REPO_ROOT, "render projek")
CLEAN_DIR = os.path.join(ROOT, "audio_clean")
ASSET_DIR = os.path.join(ROOT, "audio_assets")
STEMS_DIR = os.path.join(ROOT, "audio_stems")
os.makedirs(ROOT, exist_ok=True)
OUT_BLEND = os.path.join(ROOT, "Debu_di_Atas_Mushaf_VSE_Mix.blend")

sc = bpy.context.scene
sc.render.fps = 24
sc.render.fps_base = 1.0
sc.render.resolution_x = 1920
sc.render.resolution_y = 1080
sc.render.resolution_percentage = 100
sc.frame_start = 1
sc.frame_end = 2196 # 91.50s (1:31.50)

if sc.sequence_editor:
    bpy.context.scene.sequence_editor_clear()
sc.sequence_editor_create()
seqs = sc.sequence_editor.strips if hasattr(sc.sequence_editor, "strips") else sc.sequence_editor.sequences

# Channel 1: Extended 3D Video (includes P11 breathing hold + P12 cross-dissolve + slow zoom + rack-focus blur + text)
v_strip = seqs.new_movie("3D_Cinematic_Master_Visual", os.path.join(ASSET_DIR, "video_extended_cinematic_base.mp4"), 1, 1)

# Audio Stems (Channels 2, 3, 4)
seqs.new_sound("Stem_Ambience_BGM", os.path.join(STEMS_DIR, "stem_03_ambience_bgm.wav"), 2, 1)
seqs.new_sound("Stem_SFX_Foley_Jam", os.path.join(STEMS_DIR, "stem_02_sfx_foley.wav"), 3, 1)
seqs.new_sound("Stem_Tilawah_AlFurqan30", os.path.join(STEMS_DIR, "stem_04_tilawah_alfurqan30.wav"), 4, 1)

# Individual Character Voiceover Tracks (Channels 5=Abu, 6=Rami, 7=Piko, 8=Bayu)
CHAR_CH = {"Abu": 5, "Rami": 6, "Piko": 7, "Bayu": 8}
# Abu's sleepy yawn at 11.36s
seqs.new_sound("#00_Abu_Yawn", os.path.join(CLEAN_DIR, "abu_yawn_p03.wav"), 5, int(round(11.36 * 24)) + 1)

align_json = os.path.join(CLEAN_DIR, "alignment_report.json")
if not os.path.exists(align_json):
    align_json = os.path.join(SCRIPT_DIR, "alignment_report.json")
with open(align_json, "r", encoding="utf-8") as f:
    align_data = json.load(f)

for item in align_data:
    ch = CHAR_CH[item["char"]]
    f_start = int(round(item["video_start"] * 24)) + 1
    wav_p = os.path.join(CLEAN_DIR, item["out_file"])
    seqs.new_sound(f"#{item['id']:02d}_{item['char']}", wav_p, ch, f_start)

bpy.ops.wm.save_as_mainfile(filepath=OUT_BLEND)
print("Updated VSE project:", OUT_BLEND)

