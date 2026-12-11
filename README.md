# Dompetku Bot — asisten keuangan di WhatsApp

Bot WhatsApp untuk mencatat keuangan dengan bahasa sehari-hari. FastAPI + WhatsApp Cloud API (resmi Meta) + Claude + SQLite.

**Prinsip:** Claude hanya memahami kalimat dan membaca struk. Semua hitungan (sisa uang saku, patungan, progress, laporan) dilakukan kode, jadi angkanya konsisten.

## Fitur

| Menu | Contoh pesan |
|---|---|
| Catat & Budget | `makan siang 25rb`, `gajian 3jt`, `budget makanan 1,5jt` (peringatan di 80%) |
| Target Tabungan | `target dana 10 tahun lagi 500jt`, `nabung 1jt ke dana darurat` |
| Barang Impian | `mau beli laptop 12jt target Desember 2027`, `laptop sudah dibeli` |
| Progress | `/progress` |
| Laporan (gaya Strava) | `/laporan` — pemasukan, pengeluaran, grafik, banding periode lalu, streak, rekor |
| Tagihan Rutin | `tagihan listrik tiap tanggal 20, berubah-ubah, kira-kira 180rb`, lalu `listrik 195rb` |
| Uang Saku | `uang saku makan 200rb seminggu` (sisa periode lalu dibawa ke periode berikutnya) |
| Utang & Teman | `dimas utang 250rb tiket kereta tempo 27 Des`, `dimas bayar 50rb`, `tagih dimas` |
| Patungan | `patungan makan malam 480rb sama dimas, rina, sinta`, atau per item + pajak |
| Scan Struk | kirim foto struk, lalu pilih Simpan / Bagi ke teman |
| Tanya bebas | `jajan bulan ini habis berapa?` |

Satu pesan boleh berisi beberapa catatan: `sarapan 10rb, bensin 20rb`.

## Struktur

```
app/main.py       webhook FastAPI (verifikasi, tanda tangan, anti-duplikat)
app/wa.py         kirim pesan / tombol / daftar, unduh foto
app/ai.py         Claude: baca maksud, baca struk, jawab pertanyaan
app/handlers.py   logika percakapan per fitur
app/finance.py    semua hitungan keuangan
app/jobs.py       pengingat tagihan & utang, laporan mingguan
app/db.py         skema SQLite
tests/test_flow.py  tes alur tanpa jaringan
```

## Setup

### 1. WhatsApp Cloud API
1. Buka <https://developers.facebook.com> → *Create App* → tipe **Business** → tambahkan produk **WhatsApp**.
2. Di *WhatsApp > API Setup* kamu dapat nomor uji dan **Phone number ID** (→ `WA_PHONE_ID`). Tambahkan nomor HP-mu ke daftar penerima uji.
3. Buat token permanen: *Business Settings > System Users* → buat user, beri akses ke app dan akun WhatsApp, generate token dengan izin `whatsapp_business_messaging` dan `whatsapp_business_management` (→ `WA_TOKEN`). Token 24 jam di halaman API Setup hanya untuk coba-coba.
4. *App Settings > Basic > App Secret* → `WA_APP_SECRET`.
5. Karang `WA_VERIFY_TOKEN` sendiri (kata acak apa saja).

### 2. Jalankan
```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env        # lalu isi
uvicorn app.main:app --host 0.0.0.0 --port 8000
```
**Jalankan dengan satu worker** (jangan `--workers 2`), karena penjadwal pengingat ada di dalam proses.

### 3. Daftarkan webhook
Webhook harus HTTPS publik. Untuk uji lokal: `ngrok http 8000`. Di *WhatsApp > Configuration*:
- Callback URL: `https://domainmu/webhook`
- Verify token: isi `WA_VERIFY_TOKEN`
- Klik *Verify and save*, lalu **subscribe ke field `messages`**.

Kirim `halo` ke nomor bot. Menu akan muncul.

### 4. Deploy
Cocok di VPS kecil, Fly.io, atau Railway. Syaratnya `DB_PATH` harus berada di disk/volume yang persisten, dan backup file `.db` secara berkala.

## Hal yang perlu kamu tahu

- **Pengingat di luar 24 jam.** WhatsApp hanya mengizinkan bot mengirim pesan bebas dalam 24 jam setelah kamu terakhir chat. Pengingat tagihan/utang yang jatuh di luar jendela itu butuh **template** yang disetujui Meta. Buat template kategori *Utility* berisi satu variabel, misalnya `Pengingat Dompetku: {{1}}`, lalu isi `WA_TEMPLATE_PENGINGAT`. Tanpa template, pengingat tetap terkirim bila kamu aktif chat dalam 24 jam terakhir. Catatan: pesan di luar jendela 24 jam bisa dikenai biaya per percakapan oleh Meta, cek tarif terbaru.
- **Batasi pengguna.** Isi `ALLOWED_NUMBERS` dengan nomormu (format `628...`). Kalau kosong, siapa pun yang chat ke nomor bot memakai kuota Claude-mu.
- **Privasi.** Teks pesan dan foto struk dikirim ke Claude API untuk dibaca. Data keuangan disimpan di SQLite milikmu sendiri.
- **Biaya Claude.** Membaca pesan memakai model kecil (`CLAUDE_MODEL_PARSE`), membaca struk memakai model yang lebih kuat (`CLAUDE_MODEL_VISION`). Keduanya bisa diganti lewat `.env`. Perintah seperti `/menu`, `/progress`, `/laporan` tidak memanggil Claude sama sekali.
- **Teks pengingat ke teman** tidak dikirim otomatis. Bot membuatkan teksnya, lalu kamu salin dan kirim sendiri (teman tidak chat dengan bot).
- **Belum ada:** pesan suara, mengubah/menghapus catatan lewat chat, dan banyak pengguna dengan pemisahan akun yang ketat (data sudah dipisah per nomor, tapi belum ada login).

## Tes
```bash
python -m tests.test_flow
```
Menguji semua fitur dengan AI dan WhatsApp tiruan (tanpa jaringan): hitungan patungan, uang saku, tagihan, utang, laporan, struk, tanda tangan webhook, dan anti-duplikat.
