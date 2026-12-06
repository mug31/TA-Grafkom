# Dokumentasi Teknis Pasca-Produksi Audio-Visual & Mastering Sinematik
## Proyek Animasi 3D *"Debu di Atas Mushaf"*

> **Penyusun & Penanggung Jawab Pasca-Produksi:** Muhammad Nailul Ghufron Majid (`240605110160` / `@nailulgh`)  
> **Lokasi Skrip & Konfigurasi:** `debu_di_atas_mushaf/post_production/`

Dokumen ini mencatat seluruh arsitektur pemrosesan sinyal suara (*Digital Signal Processing*), penyelarasan *lip-sync* tingkat klausa terhadap *keyframe* Blender, perancangan *soundscape* latar 4-stem, serta penyempurnaan transisi visual penutup (Panel 11–12) dari render mentah `1:24.00` menjadi film utuh siap tayang berdurasi **`1:31.50` (`2.196 frame @ 24 fps`)**.

---

## 1. Evaluasi Masalah Awal pada Render & Rekaman Mentah

Sebelum proses pasca-produksi, ditemukan lima kendala teknis utama antara render 3D (`debu_di_atas_mushaf.mp4`) dan 12 berkas sulih suara mentah anggota tim:

1. **Derau Latar Mikrofon Heterogen:**
   - Rekaman **Abu** (`#1, #5, #7, #11, #12`) mengandung suara hembusan angin kipas (*low-end wind rumble*) selama `3–4 detik` di awal dan akhir setiap berkas.
   - Rekaman **Piko** (`#3, #9`) mengandung desis stasioner (*white-noise mic hiss*) serta keheningan awal `12,3 detik` pada `#9` dan jeda tengah panjang pada `#3` (`10,96 detik` untuk slot `5,5 detik`).
   - Kekerasan suara (*loudness*) bervariasi hingga `~3,5×` lipat antar-aktor (`peak RMS 0.12` pada Rami vs `0.45` pada Piko).
2. **Ketidakselarasan Awal Bukaan Mulut `#1 Abu` (`0:11.33`):**
   - Pada `animasi_tokoh.py` (`menguap("Abu", P03 + 10, 22)`), mulut Abu sudah membuka sangat lebar (`1.3`) sejak `11.33s–12.33s` untuk gerakan menguap tanpa rekaman vokal, sehingga tampak bergerak tanpa suara sebelum dialog masuk di `12.70s`.
3. **Selisih Durasi Klausa `#4 Bayu` (`0:29.15–0:33.79`):**
   - Animasi mulut Bayu di Blender berlangsung `4,62 detik` karena menyertakan jeda tutup-mulut pada tanda baca `...` (`30.42s–30.75s`) dan `?` (`31.83s–32.04s`), sedangkan rekaman asli diucapkan tersambung dalam `3,6 detik` sehingga mulut Bayu masih bergerak tanpa suara di detik `0:33`.
4. **Keterlambatan *Pre-Roll* pada `#6` (`0:41`) & `#8 Bayu` (`0:49`):**
   - Pembulatan *timestamp* kata awal STT standar menyisakan ruang kosong `0,55 detik` di depan `#6` dan `0,64 detik` (16 frame) di depan `#8`, menyebabkan suara masuk terlambat dibanding bukaan mulut pertama.
5. **Perpindahan Kasar (*Hard-Cut*) Panel 11 ke Panel 12 (`1:16.96`):**
   - Dialog terakhir Abu (`#12`: *"Alhamdulillah... akhirnya"*) berakhir di `1:16.9` dan langsung berpindah kasar ke visual mushaf terbuka di `1:17.0` tanpa jeda napas emosional maupun transisi sinematik.

---

## 2. Pipeline Pembersihan Derau & *Sub-Phrase Lip-Sync Locking*

Seluruh proses diotomatisasi melalui `process_voiceovers.py` dan `realign_phrases.py`:

1. **Bandpass Filtering & Dual-Stage Spectral Denoising (`noisereduce`):**
   - **Abu:** Filter *Butterworth bandpass* (`115 Hz – 10.500 Hz`) memotong gemuruh frekuensi rendah angin kipas, diikuti *stationary spectral gating* (`prop_decrease = 0.93`) menggunakan sampel profil derau murni pada `0.15s–2.20s` dari masing-masing berkas rekaman Abu sendiri.
   - **Piko:** Pembersihan desis mikrofon (`prop_decrease = 0.92`) memakai referensi *noise floor* murni dari `0.5s–6.0s` berkas `#9 Piko.wav`, dilanjutkan pemadatan jeda hening internal dan *pitch-preserving WSOLA stretch* ringan (`1.148×`) pada `#3 Piko`.
   - **Normalisasi Loudness & Kohesi Ruang:** Seluruh klip dinormalisasi ke standar dialog `-18.0` s/d `-19.5 dBFS` (`-21.0 dBFS` khusus bisikan lirih `#12 Abu`), diberi *cosine fade-in/out* bebas klik, *stereo panning* tipis sesuai posisi berdiri tokoh di atas mushaf, serta konvolusi *impulse response* ruang kamar (`wet = 7.5%`, `RT60 = 0.85s`).
2. **Sintesis Vokal Menguap Abu (`0:11.36–0:12.32`):**
   - Dibangkitkan embusan menguap mengantuk natural (*formant-swept aspirated sigh* `F1 650→420 Hz`, `F2 1150→820 Hz` + resonansi dada lembut `118→86 Hz`) pada `abu_yawn_p03.wav` yang mengunci tepat pada *keyframe* `menguap` di Panel 3.
3. **Pemecahan & Penguncian Sub-Klausa terhadap *Keyframe* Blender (`< 0,04 detik`):**
   - Setiap rekaman dipotong pada titik energi minimum (*zero-crossing silent valley*) antar-klausa dan ditempatkan persis mengikuti daftar *keyframe* `shape_keys.key_blocks["buka"]` dari file `debu_di_atas_mushaf_lengkap.blend`:

| ID | Tokoh | Rentang Bukaan Mulut Blender | Rentang Audio Terkunci | Durasi | Catatan Sinkronisasi |
| :-: | :--- | :---: | :---: | :---: | :--- |
| **0** | Abu *(Menguap)* | `11.33s – 12.33s` | `11.36s – 12.32s` | `0.96s` | Mengisi bukaan mulut lebar `menguap` di Panel 3 |
| **1** | Abu | `12.67s – 16.96s` | `12.64s – 16.92s` | `4.28s` | Dikunci 3 sub-klausa (*Udah pagi... / Alhamdulillah / tenang...*) |
| **2** | Rami | `17.25s – 22.25s` | `17.24s – 22.05s` | `4.80s` | Presisi kecepatan asli (`atempo = 1.0`) |
| **3** | Piko | `22.50s – 28.00s` | `22.48s – 27.57s` | `5.09s` | Pemadatan jeda hening internal + `atempo 1.148` |
| **4** | Bayu | `29.17s – 33.79s` | `29.15s – 33.65s` | `4.50s` | Dikunci 3 sub-klausa mengikuti 2 jeda tutup-mulut |
| **5** | Abu | `34.43s – 39.81s` | `34.40s – 39.52s` | `5.12s` | Mempertahankan improvisasi ramah natural pengisi suara |
| **6** | Bayu | `41.50s – 44.54s` | `41.48s – 44.50s` | `3.02s` | Eliminasi *pre-roll* `0,55s` + kunci 2 sub-klausa |
| **7** | Abu | `44.83s – 48.83s` | `44.82s – 48.22s` | `3.40s` | Presisi kecepatan asli (`atempo = 1.0`) |
| **8** | Bayu | `49.83s – 52.93s` | `49.82s – 52.89s` | `3.07s` | Eliminasi *pre-roll* `0,64s` + jeda *Dihormati...* sebelum *punchline* |
| **9** | Piko | `56.17s – 59.44s` | `56.16s – 59.33s` | `3.17s` | Pemotongan `12,3s` ruang kosong awal |
| **10** | Rami | `59.67s – 61.88s` | `59.66s – 62.06s` | `2.40s` | Presisi kecepatan asli (`atempo = 1.0`) |
| **11** | Abu | `62.21s – 67.25s` | `62.20s – 66.73s` | `4.54s` | Selesai tepat sebelum derit pintu terbuka (`67.30s`) |
| **12** | Abu | `74.67s – 76.94s` | `74.66s – 76.92s` | `2.26s` | Dikunci 2 sub-klausa (*Alhamdulillah... / akhirnya.*) |

---

## 3. Arsitektur Tata Suara 4-Stem & Kepatuhan Adab Audio

Seluruh jalur suara dibagi menjadi 4 *stem* independen (`48 kHz / 24-bit Stereo`) yang juga disusun ke dalam timeline 8-channel `Debu_di_Atas_Mushaf_VSE_Mix.blend`:

1. **`stem_01_dialogue.wav`:** Ke-12 dialog bersih + vokal menguap Abu.
2. **`stem_02_sfx_foley.wav`:**
   - Detak jam dinding mekanis (`0:00.5–0:27.6` di latar Babak 1, lalu langsung menjawab pertanyaan Bayu di `0:53.29` dengan ritme tegas sepanjang Panel 8 akhir–Panel 9 `0:53.29–1:07.1`, berhenti mendadak saat pintu dibuka) disertai desah napas kaget halus Abu (`0:53.55`).
   - Bunyi goresan halus debu saat Rami menggores garis ke-211 (`0:17.35`, sinkron dengan kamera `P04_POV`).
   - Embusan angin jendela *stereo-panning* kiri ke kanan saat Bayu masuk berputar (`0:27.9–0:34.5`), disusul efek mendarat empuk (`0:34.88`) dan 3 lompatan kecil di tepi rak (`0:40.75–0:42.08`).
   - Bunyi gagang & engsel pintu kayu terbuka hangat (`1:07.30–1:09.85`), 3 langkah kaki Pembaca (`1:10.85–1:12.18`), serta 3 sapuan kain katun lembut di sampul mushaf (`1:14.55–1:16.45`).
3. **`stem_03_ambience_bgm.wav`:**
   - ***Continuous Room Tone*** (udara ruang kamar tipis `~-55 dBFS` sepanjang `0:00–1:31.5`) untuk memastikan ruang audio tetap hidup alami tanpa *digital dead air* di jeda kontemplatif mana pun, ditambah udara pagi & kicau burung samar di Babak 1 (`0:00–0:28`).
   - Latar musik piano solo akustik **Erik Satie — *Gymnopédie No. 1*** (rekaman *Public Domain* oleh Robin Alciatore via Musopen/Wikimedia Commons) yang mengalir **utuh & konsisten dari `0:03.2` hingga `1:19.45`** dengan ***EQ frequency carving*** (`HPF 75 Hz`, `LPF 4.200 Hz`, *peaking dip* `-3,5 dB` pada `2.400 Hz`) dan ***auto-ducking* halus** (`-5 dB` saat tokoh berbicara, menjaga pemisahan dialog `+9` s/d `+15 dB` di atas musik):
     - **`0:00.0–0:03.2`:** Detak jam & udara pagi pembuka tampil penuh, lalu BGM *fade-in* halus (`3,3 detik`).
     - **`0:03.2–0:49.5`:** Mengalir lembut di Babak 1 (mereda tipis saat *"cuma detak jam"* & hembusan angin Bayu) lalu menghangat pada sambutan Abu & keheranan Bayu (`0:34–0:49.5`).
     - **`0:49.5–0:56.0` (Reaksi Panel 8):** Saat Bayu selesai mengucap *"tapi kok nggak pernah dibuka?"* (`0:52.89`), *auto-ducking* melepas halus sehingga alunan piano hangat (`~-33,5 dBFS`), detak jam dinding (`0:53.29`), dan *slow push-in* kamera (`1.000× → 1.068×`) langsung mengisi ruang reaksi emosional menuju dialog Piko tanpa kesan *freeze*.
     - **`0:56.0–1:12.5` (Refleksi Panel 9–10):** BGM tetap hadir konsisten di latar (`~-36 dBFS`, `+12 dB` di bawah dialog) berdampingan dengan detak jam, derit pintu kayu, dan langkah kaki.
     - **`1:12.5–1:19.45` (Resolusi Panel 11):** Mengalun naik hangat menuju kadensa **D Mayor** yang memeluk sapuan kain, bisikan *"Alhamdulillah... akhirnya"*, dan jeda napas, lalu ***fade-out* mulus berpola *S-curve* `2,25 detik` (`1:17.2–1:19.45`)** hingga habis saat tilawah mengambil alih.
4. **`stem_04_tilawah_alfurqan30.wav`:**
   - Lantunan murni **QS. Al-Furqan [25]: 30** oleh Syaikh Mishary Rashid Alafasy (`1:19.10–1:31.50`) dengan level khidmat seimbang (`-21,9 dBFS` aktif, sejalan dengan dialog film), ***S-curve fade-in* halus `0,75 detik`** agar masuk tenang tanpa mengagetkan, serta ***natural hall reverb tail* (`2,8 detik`) dengan *cosine fade-out* mulus (`1:29.2–1:31.4`)** yang memudar alami seiring *fade-to-black* visual.

---

## 4. Penyempurnaan Visual Transisi & Sekuens Penutup (Panel 11 → Panel 12)

Melalui skrip `make_transparent_overlays.py` dan `render_cinematic_v2.py`, bagian akhir video (`1:16.50–1:31.50`) ditingkatkan dengan teknik penyuntingan sinematik empat tahap:

1. **Ruang Napas Emosional (*Living Camera Breathing Hold*, `1:16.96–1:19.16`):**
   - Menambahkan jeda tenang `~2,2 detik` dengan gerak kamera mikro (`1.000× → 1.024×` *bicubic drift*) pada sampul mushaf yang telah bersih sesudah ucapan *"Alhamdulillah... akhirnya"*, sehingga perpindahan adegan tidak terasa terburu-buru.
2. **Transisi *Cross-Dissolve* Mulus (`1:17.70–1:19.30`):**
   - Perpaduan *alpha blend* sepanjang `1,6 detik` dari mushaf tertutup yang bersih di tangan pembaca menuju mushaf terbuka di atas rehal dengan peningkatan kehangatan cahaya pagi (*golden warmth grading*).
3. **Slow Decelerating Zoom-In & Rack-Focus Depth Blur (`1:17.70–1:31.50`):**
   - Kamera melakukan *slow push-in* mulus berpresisi sub-piksel (`1.000× → 1.185×` *cosine ease-out*) terpusat ke lembaran mushaf terbuka.
   - Setelah mendekati mushaf (`1:20.70–1:22.60`), fokus kamera bergeser lembut menjadi *shallow depth-of-field bokeh* (`Gaussian radius 0 → 9.5 px`) disertai *radial vignette scrim* halus sehingga mushaf terbuka tetap tampak hidup di latar belakang sekaligus memberi kontras baca yang tajam bagi tipografi.
4. ***Cinematic Text Overlay* Transparan Bertingkat (Tanpa Latar Kartu Kaku):**
   - Dirender menggunakan mesin *shaping* OpenType **HarfBuzz + FriBidi (`libass`)** dengan font **Amiri** dan **Georgia** di atas kanvas alfa murni, muncul mengalir ke atas (*upward cinema float*) dalam empat tingkatan dari atas ke bawah:
     1. **Lafaz Ayat Al-Qur'an** *(emas hangat, posisi puncak)*
     2. **Terjemahan Bahasa Indonesia** *(putih gading miring)*
     3. **Penanda Surah (`QS. AL-FURQAN [25]: 30`) + Ornamen Garis Intan Emas**
     4. **Kalimat Pesan Moral** (*“Yang paling dihormati bukan yang paling tinggi letaknya, tetapi yang paling sering dibuka.”* — muncul `1,6 detik` sesudah ayat), ditutup *fade-to-black* lembut pada `1:30.15–1:31.50`.
5. **Pemolesan Editorial & Penataan *Backsound* Akhir (`1:28.84`):**
   - Di atas keluaran *master* otomatis skrip (`1:31.50`), dilakukan pemolesan editorial akhir secara manual (`Debu_di_Atas_Mushaf_backsound_dan_audio_FINAL_Version.mp4`, **`1:28.84`**, `1080p`) untuk merapatkan jeda transisi pasca-pertanyaan Bayu dari Panel 8 ke Panel 9 (`0:52 → 0:53`) serta menyempurnakan keseimbangan musik latar piano sepanjang film hingga *fade-to-black* akhir.

---

## 5. Daftar Lisensi & Atribusi Aset Audio/Font Eksternal

Seluruh aset pendukung yang digunakan dalam pasca-produksi berstatus bebas royalti / berizin pendidikan sesuai ketentuan storyboard:

| Aset | Sumber | Lisensi | Penggunaan di Film |
| :--- | :--- | :--- | :--- |
| `025030.mp3` (Mishary Rashid Alafasy) | [EveryAyah.com](https://everyayah.com/) | Free Educational / Non-Commercial | Lantunan penutup QS. Al-Furqan [25]: 30 (`1:19.15–1:29.48`) |
| `Erik Satie - Gymnopédie No. 1` (Robin Alciatore) | [Musopen / Wikimedia Commons](https://commons.wikimedia.org/wiki/File:Erik_Satie_-_gymnopedies_-_la_1_ere._lent_et_douloureux.ogg) | **Public Domain** | Musik latar piano akustik lembut dengan *selective spotting* & *EQ carving* (Babak 1–2 & Panel 11) |
| `Clock_ticking.ogg` | Wikimedia Commons | **Public Domain** | Detak jam dinding kamar (Babak 1 & Panel 9) |
| `Door_handle_creaking.ogg` | Wikimedia Commons | **Public Domain** | Efek bukaan pintu kamar di Panel 10 (`1:07.30`) |
| `Wind_in_Swedish_pine_forest_at_25_mps.ogg` | Wikimedia Commons | **CC BY-SA 4.0** | Dasar tekstur hembusan angin jendela & udara pagi |
| Font **Amiri** (`post_production/fonts/Amiri-Regular.ttf`) | Khaled Hosny / Google Fonts | **SIL Open Font License 1.1** | Tipografi kaligrafi naskh ayat Al-Qur'an di Panel 12 (dibundel di repo) |
