# Debu di Atas Mushaf 🕌✨

> **Proyek Tugas Akhir / UAS Praktikum Grafika Komputer**  
> **Program Studi Teknik Informatika — Fakultas Sains dan Teknologi**  
> **Universitas Islam Negeri Maulana Malik Ibrahim Malang**  
> **Dosen Pengampu:** Amila Fadhila Rahmaniati, M.Kom

---

## 📖 Sinopsis & Landasan Pesan Moral

**"Debu di Atas Mushaf"** adalah film pendek animasi 3D berdurasi **1 menit 31 detik** (`1080p @ 24 fps`) yang mengambil sudut pandang unik dari **empat partikel debu** (**Abu, Rami, Piko,** dan **Bayu**) yang hidup nyaman di atas sampul mushaf Al-Qur'an di rak paling tinggi sebuah kamar.

Selama **211 hari** sejak malam 27 Ramadan terakhir, mushaf tersebut tidak pernah disentuh sementara buku-buku harian di rak bawah selalu bersih karena sering dibaca. Abu sang debu tertua merasa bangga karena mengira diletakkan di tempat tertinggi adalah bukti bahwa mushaf tersebut paling dihormati — hingga Bayu, sebutir debu baru yang terbawa angin dari jendela, melontarkan satu pertanyaan polos:

> *"Dihormati... tapi kok nggak pernah dibuka?"*

Pertanyaan sederhana itu menyadarkan mereka bahwa kenyamanan para debu justru lahir karena Al-Qur'an tersebut ditinggalkan (*mahjūrā*). Tak lama kemudian, pintu kamar terbuka; seorang pembaca mengambil dan mengusap bersih sampul mushaf dengan penuh adab, mengantarkan para debu terbang lega ke arah cahaya pagi, dan mushaf kembali dibuka di atas rehal.

### Landasan Ayat (QS. Al-Furqan [25]: 30)
> **﴿ وَقَالَ الرَّسُولُ يَا رَبِّ إِنَّ قَوْمِي اتَّخَذُوا هَٰذَا الْقُرْآنَ مَهْجُورًا ﴾**  
> *“Berkatalah Rasul, ‘Ya Tuhanku, sesungguhnya kaumku menjadikan Al-Qur’an ini sesuatu yang tidak diacuhkan.’”*

**Pesan Utama:** *“Yang paling dihormati bukan yang paling tinggi letaknya, tetapi yang paling sering dibuka.”*

---

## 👥 Tim Pengembang & Kontribusi

| Nama Anggota | NIM / GitHub | Peran Teknis & Produksi | Pengisi Suara |
| :--- | :--- | :--- | :---: |
| **Muktibaskara Kusbianto** | `240605110182` ([@mug31](https://github.com/mug31)) | *Lead Technical Artist*: Pemodelan *environment* kamar & karakter **Abu**, integrasi *master scene*, kamera 12 panel, serta 6 skrip prosedural `bpy` (*rigging* IK lengan, proyeksi *ray-cast* mulut, Geometry Nodes debu tersapu, & orkestrasi keyframe). | **Abu** |
| **Muhammad Nailul Ghufron Majid** | `240605110160` ([@nailulgh](https://github.com/nailulgh)) | Desain konsep & *turnaround sheet* **Rami**, pipeline AI Image-to-3D (**TRELLIS** → `rami.blend`), serta *Audio-Visual Post-Production & Mastering* (*spectral denoise*, *sub-phrase lip-sync*, tata suara 4-stem, murottal, & sekuens sinematik penutup Panel 12). | **Rami** |
| **Muhammad Hassan** | [@hastur-as](https://github.com/hastur-as) | Pemodelan 3D karakter **Piko** (`piko.blend`) dengan sistem modular 4 koleksi ekspresi wajah (`Normal`, `Senang`, `Kaget`, `Sedih`) dan animasi *idle* badan/jambul. | **Piko** |
| **M. Farras Mufadhdhal** | `240605110154` ([@240605110154-cloud](https://github.com/240605110154-cloud)) | Pemodelan 3D karakter **Bayu** (`Karakter_Bayu.blend`) berbentuk bintang kuning lengkap dengan geometri mulut, lidah, dan kilau partikel. | **Bayu** |

---

## 🗂️ Struktur Repositori

```text
TA-Grafkom/
├── Karakter_Bayu.blend                         # Aset mandiri karakter Bayu
├── debu_di_atas_mushaf/
│   ├── debu_di_atas_mushaf_Environment.blend   # Aset environment kamar awal
│   ├── piko.blend                              # Aset mandiri karakter Piko (4 ekspresi)
│   ├── rami.blend                              # Aset mandiri karakter Rami
│   ├── karakter_debu.blend                     # Showcase gabungan karakter di atas sampul
│   ├── debu_di_atas_mushaf_lengkap.blend       # ★ Master Scene 3D Utama (Blender 5.2, EEVEE)
│   ├── gabung_karakter.py                      # Utilitas penggabung showcase karakter
│   ├── gabung_ke_utama.py                      # Integrasi model tim & normalisasi skala ke scene utama
│   ├── lengan_kanan.py                         # Generator mesh BMesh & rig IK lengan kanan Pembaca
│   ├── mulut_bicara.py                         # Generator shape-key & rongga mulut berbasis ray-cast
│   ├── siluet_pembaca.py                       # Importer & NLA path-walker siluet Pembaca (Panel 10)
│   ├── animasi_tokoh.py                        # Mesin utama animasi 12 panel, lip-sync suku kata, & Geometry Nodes
│   ├── post_production/                        # ★ Pipeline otomatis Audio Mastering & Sekuens Sinematik Akhir
│   │   ├── process_voiceovers.py               # Pembersihan derau spektral (noisereduce) & deteksi kata Whisper
│   │   ├── realign_phrases.py                  # Penguncian lip-sync sub-klausa (<0.04s) & sintesis menguap Abu
│   │   ├── make_transparent_overlays.py        # Generator tipografi Arab HarfBuzz (Amiri) transparan Panel 12
│   │   ├── render_cinematic_v2.py              # Mixer 4-stem audio + push-in P08, hold P11, dissolve & blur P12
│   │   ├── build_blender_vse.py                # Pembangun otomatis timeline multi-track Blender VSE (.blend)
│   │   ├── alignment_report.json               # Output referensi timestamp presisi ke-12 dialog (dibaca/ditulis skrip)
│   │   ├── fonts/                              # Bundel font Amiri-Regular.ttf + lisensi SIL OFL 1.1 (lintas OS)
│   │   └── overlays/                           # Output referensi PNG transparan Panel 12 (dibaca render_cinematic_v2.py)
│   └── docs/
│       ├── Storyboard_Debu_di_Atas_Mushaf_UTS_Cerita.pdf
│       ├── Storyboard_Debu_di_Atas_Mushaf_UTS_presentasi.pdf
│       ├── design_karakter_rami.md             # Spesifikasi pemodelan & shader karakter Rami
│       ├── naskah_rekaman.md                   # Panduan dubbing 12 baris dengan target timecode
│       ├── dokumentasi_pascaproduksi_audio_visual.md # ★ Dokumentasi teknis mastering audio & transisi akhir
│       └── assets/                             # Turnaround sheet, input TRELLIS, & output GLB Rami
└── .gitignore
```

---

## ⚙️ Arsitektur Teknis Unggulan

### 1. *Code-Driven 3D Rigging & Procedural Animation* (`Blender 5.2 + bpy`)
Seluruh skrip di `debu_di_atas_mushaf/*.py` dirancang bersifat **idempoten** (aman dieksekusi ulang dari command line):
* **Proyeksi *Ray-Cast* Mulut Lintas Topologi (`mulut_bicara.py`):** Menembakkan *ray-cast* ke permukaan melengkung wajah masing-masing tokoh untuk membangun *mesh* rongga mulut + *driver* bibir/lidah yang seragam pada slider `shape_key["buka"]`.
* **Mesin *Lip-Sync* Fonetik Bahasa Indonesia (`animasi_tokoh.py`):** Mengurai teks dialog menjadi suku kata, memetakan lebar vokal (`a, o, e, u, i`), mengatupkan bibir pada konsonan bilabial (`m, b, p, w`), serta menyisipkan jeda tanda baca secara otomatis.
* **Penyapuan Debu Bertahap berbasis *Geometry Nodes* (`Hapus_Terlap`):** Melakukan pra-simulasi lintasan kain lap per *frame* pada ruang lokal tangan dan menyimpannya ke atribut titik `waktu_lap` sehingga gumpalan debu serta goresan hitungan ke-211 Rami terhapus bertahap tepat saat tersapu kain di Panel 11.

### 2. *Audio Mastering, Sub-Phrase Sync, & Cinematic Finishing* (`post_production/`)
Detail lengkap proses pasca-produksi terdokumentasi pada [`docs/dokumentasi_pascaproduksi_audio_visual.md`](debu_di_atas_mushaf/docs/dokumentasi_pascaproduksi_audio_visual.md):
* **Pembersihan Derau & *Sub-Phrase Lip-Sync*:** Menghilangkan derau angin kipas dan *hiss* mikrofon menggunakan *spectral gating* (`noisereduce`), membuang *pre-roll* hening, serta mengunci setiap klausa kalimat tepat ke grup *keyframe* bukaan mulut Blender dengan akurasi `< 0,04 detik`.
* **Tata Suara 4-Stem & Adab Murottal:** Menggabungkan dialog, *foley* ruang (detak jam dinding, hembusan angin jendela, derit pintu kayu, langkah kaki, sapuan kain), *continuous room tone* tanpa *dead air*, serta musik latar piano solo akustik **Erik Satie — *Gymnopédie No. 1*** (*Public Domain*, Musopen/Wikimedia Commons) yang mengalir utuh dengan *EQ frequency carving* + *auto-ducking* halus (*breathe-down* lembut di Panel 8 dan *S-curve fade-out* mulus sebelum ayat suci), ditutup lantunan **QS. Al-Furqan [25]: 30** (Syaikh Mishary Rashid Alafasy) dengan *fade-in* lembut & ekor *reverb fade-out* menyatu ke *fade-to-black*.
* **Transisi Penutup Panel 11 → 12:** Memberikan ruang napas tenang (`~2,2 detik`) pasca dialog terakhir Abu, disambung *cross-dissolve* mulus ke mushaf terbuka, *slow zoom-in* perlahan, *rack-focus depth-of-field blur*, dan kemunculan bertahap *cinematic text overlay* transparan di atas latar mushaf terbuka.

---

## 🚀 Cara Menjalankan Ulang Pipeline

### A. Pipeline Scene 3D Blender (`debu_di_atas_mushaf/`)
```bash
blender -b debu_di_atas_mushaf_lengkap.blend --python lengan_kanan.py -- debu_di_atas_mushaf_lengkap.blend
blender -b debu_di_atas_mushaf_lengkap.blend --python mulut_bicara.py -- debu_di_atas_mushaf_lengkap.blend
blender -b debu_di_atas_mushaf_lengkap.blend --python animasi_tokoh.py -- debu_di_atas_mushaf_lengkap.blend
```
*(Catatan: Jangan menjalankan `siluet_pembaca.py` kecuali berkas eksternal `../mod8_mixamo.blend` tersedia di direktori induk, karena objek siluet sudah tersimpan matang di dalam `debu_di_atas_mushaf_lengkap.blend`).*

### B. Pipeline Pasca-Produksi Audio-Visual (`debu_di_atas_mushaf/post_production/`)

> **Catatan Prasyarat Aset Lokal:** Direktori kerja `render projek/` (berisi render video mentah `debu_di_atas_mushaf.mp4`, 12 rekaman dubbing mentah `rekaman abu/`, serta berkas audio sumber `audio_assets/`) sengaja dikecualikan melalui `.gitignore` agar ukuran repositori tetap ringan.
> - Skrip **`make_transparent_overlays.py`** bersifat *standalone* lintas platform (Windows/Linux/WSL/macOS) dan **dapat dijalankan langsung pasca `git clone`** menggunakan bundel `post_production/fonts/Amiri-Regular.ttf` untuk memperbarui PNG di `post_production/overlays/`.
> - Skrip pemrosesan suara & *mastering* video lainnya membutuhkan struktur aset lokal `render projek/` di *root* repositori, serta secara otomatis menyinkronkan berkas referensi `post_production/alignment_report.json` dan membaca overlay dari `post_production/overlays/`.

```bash
pip install numpy scipy soundfile noisereduce pillow imageio-ffmpeg faster-whisper

# 1. Regenerasi overlay tipografi transparan Panel 12 (dapat dijalankan mandiri tanpa render projek/)
python debu_di_atas_mushaf/post_production/make_transparent_overlays.py

# 2. Pipeline penuh audio mastering & render video final (membutuhkan aset lokal di render projek/)
python debu_di_atas_mushaf/post_production/process_voiceovers.py
python debu_di_atas_mushaf/post_production/realign_phrases.py
python debu_di_atas_mushaf/post_production/render_cinematic_v2.py
blender -b --factory-startup --python debu_di_atas_mushaf/post_production/build_blender_vse.py
```
