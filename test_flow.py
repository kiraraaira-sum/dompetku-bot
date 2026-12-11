"""Tes alur tanpa jaringan: AI dan WhatsApp diganti tiruan.
Jalankan:  python -m tests.test_flow"""
import hashlib
import hmac
import json
import os
import tempfile
from datetime import timedelta

tmp = tempfile.mkdtemp()
os.environ.update(DB_PATH=os.path.join(tmp, "t.db"), WA_APP_SECRET="rahasia", WA_VERIFY_TOKEN="vt", ALLOWED_NUMBERS="6281")

from fastapi.testclient import TestClient  # noqa: E402

from app import ai, db, finance as f, handlers as h, jobs, main, wa  # noqa: E402
from app.util import today  # noqa: E402

db.init()
U = "6281"
KIRIM = []  # pesan keluar yang ditangkap


def teks_semua(out):
    return "\n".join(m if isinstance(m, str) else m["body"] for m in out)


def jalan(maksud, isi="x"):
    ai.parse_message = lambda t, c: maksud if isinstance(maksud, list) else [maksud]
    out = h.teks(U, isi)
    return teks_semua(out)


def cek(cond, pesan):
    assert cond, pesan
    print("ok  ", pesan)


hari = today()
besok_bulan = (hari.replace(day=1) + timedelta(days=40)).replace(day=1)

# 1. catat + uang saku + budget
r = jalan({"intent": "buat_uang_saku", "nama": "Makan", "kategori": "Makanan", "nominal": 200000, "periode": "mingguan"})
cek("Rp200.000 per minggu" in r, "buat uang saku mingguan")
r = jalan({"intent": "atur_budget", "kategori": "Makanan", "nominal": 100000})
r = jalan({"intent": "catat_pengeluaran", "nominal": 65000, "kategori": "Makanan", "catatan": "makan"})
cek("Rp135.000" in r, "uang saku terpotong -> sisa Rp135.000: " + r.replace("\n", " | "))
cek("⚠️" not in r, "belum ada peringatan di 65%")
r = jalan({"intent": "catat_pengeluaran", "nominal": 20000, "kategori": "Makanan"})
cek("⚠️" in r and "85%" in r, "peringatan budget 80%")
r = jalan([{"intent": "catat_pengeluaran", "nominal": 20000, "kategori": "Transport"}, {"intent": "catat_pemasukan", "nominal": 3000000}])
cek("Transport" in r and "Pemasukan tercatat" in r, "dua maksud dalam satu pesan")

# 2. target + barang + setor + progress
r = jalan({"intent": "buat_target", "nama": "Dana 10 Tahun", "nominal": 500_000_000, "tenggat": (hari.replace(year=hari.year + 10)).isoformat()})
cek("Rp4.1" in r, "target 10 tahun ~Rp4,1jt/bulan: " + r.split("\n")[1])
r = jalan({"intent": "buat_barang", "nama": "Laptop", "nominal": 12_000_000, "tenggat": (hari + timedelta(days=400)).isoformat(), "prioritas": "tinggi"})
r = jalan({"intent": "setor", "nama": "laptop", "nominal": 500000})
cek("4%" in r and "Laptop" in r, "setor ke laptop 4%")
r = jalan({"intent": "lihat_progress"})
cek("Dana 10 Tahun" in r and "Laptop" in r, "progress menampilkan keduanya")
r = jalan({"intent": "setor", "nama": "laptop", "nominal": 11_500_000})
cek("Tercapai" in r, "laptop tercapai")

# 3. tagihan berubah-ubah
r = jalan({"intent": "buat_tagihan", "nama": "Listrik", "jenis": "berubah", "nominal": 180000, "hari": 20})
r = jalan({"intent": "buat_tagihan", "nama": "Kos", "jenis": "tetap", "nominal": 1200000, "hari": 1})
tg = db.q1("SELECT id FROM tagihan WHERE nama='Listrik'")
prev = (hari.replace(day=1) - timedelta(days=1)).strftime("%Y-%m")
db.ex("INSERT INTO tagihan_bayar(tagihan_id,bulan,nominal,tanggal) VALUES(?,?,?,?)", (tg["id"], prev, 180000, hari.isoformat()))
r = jalan({"intent": "bayar_tagihan", "nama": "listrik", "nominal": 195000})
cek("Naik 8%" in r, "listrik naik 8% dari rata-rata: " + r.replace("\n", " | "))
r = jalan({"intent": "lihat_tagihan"})
cek("✅ Listrik" in r and "Kos" in r, "daftar tagihan")

# 4. utang + bayar + teks tagih
r = jalan({"intent": "catat_utang", "teman": "dimas", "arah": "teman_ke_aku", "nominal": 250000, "catatan": "tiket kereta", "tenggat": (hari - timedelta(days=3)).isoformat()})
r = jalan({"intent": "bayar_utang", "teman": "Dimas", "nominal": 100000})
cek("Rp150.000" in r, "sisa utang Dimas 150rb")
r = jalan({"intent": "lihat_utang"})
cek("telat 3 hari" in r, "utang telat terdeteksi")
r = jalan({"intent": "teks_tagih", "teman": "dimas"})
cek("Rp150.000" in r and "tiket kereta" in r, "teks tagih berisi nominal dan catatan")

# 5. patungan per item (contoh dari desain)
r = jalan({"intent": "buat_patungan", "nama": "Makan malam", "mode": "item", "pajak_persen": 10, "pembayar": "aku",
           "peserta": ["aku", "Dimas", "Rina", "Sinta"],
           "items": [{"nama": "Nasi goreng", "harga": 40000, "orang": ["Dimas"]}, {"nama": "Ayam bakar", "harga": 55000, "orang": ["Rina"]},
                     {"nama": "Sate", "harga": 60000, "orang": ["Sinta"]}, {"nama": "Steak", "harga": 95000, "orang": ["aku"]}]})
for kata in ("Dimas: Rp44.000", "Rina: Rp60.500", "Sinta: Rp66.000", "Kamu: Rp104.500"):
    cek(kata in r, "patungan item: " + kata)
r = jalan({"intent": "buat_patungan", "nama": "Kopi", "total": 100000, "pembayar": "aku", "peserta": ["aku", "Dimas", "Rina"]})
cek("Rp33.334" in r or "Rp33.333" in r, "patungan rata + sisa pembulatan ke pembayar")
a = f.bagian = h.hitung_bagian(100000, ["aku", "Dimas", "Rina"], "rata", None, 0, "aku")[0]
cek(sum(a.values()) == 100000, "jumlah bagian selalu = total")
r = jalan({"intent": "bayar_utang", "teman": "rina", "nominal": 60500})
r = jalan({"intent": "lihat_patungan"})
cek("Makan malam" in r and "Sinta" in r, "status patungan menampilkan yang belum bayar")
# teman membayar patungan
r = jalan({"intent": "buat_patungan", "nama": "Bioskop", "total": 90000, "pembayar": "Sinta", "peserta": ["aku", "Sinta", "Dimas"]})
cek(db.q1("SELECT COUNT(*) n FROM utang WHERE arah='aku_ke_teman'")["n"] == 1, "patungan dibayar teman -> utang aku_ke_teman")

# 6. laporan
for p in ("minggu", "bulan", "tahun"):
    r = jalan({"intent": "lihat_laporan", "periode": p})
    cek("Pemasukan" in r and "Streak" in r, f"laporan {p}")
print(r)

# 7. struk -> simpan, dan struk -> bagi
ai.baca_struk = lambda b, m: {"toko": "Warung Sederhana", "tanggal": hari.isoformat(), "pajak": 3700, "total": 40700, "kategori": "Makanan",
                              "items": [{"nama": "Nasi ayam", "harga": 28000}, {"nama": "Es teh", "harga": 6000}, {"nama": "Kerupuk", "harga": 3000}]}
wa.download_media = lambda i: (b"x", "image/jpeg")
out = h.gambar(U, "mid")
cek(out[0]["type"] == "buttons" and "cocok dengan total" in out[0]["body"], "struk terbaca dan cocok")
n0 = db.q1("SELECT COUNT(*) n FROM transaksi")["n"]
out = h.aksi(U, "struk_simpan")
cek(db.q1("SELECT COUNT(*) n FROM transaksi")["n"] == n0 + 1, "struk disimpan sebagai pengeluaran")
h.gambar(U, "mid")
h.aksi(U, "struk_bagi")
r = jalan({"intent": "bagi_struk", "peserta": ["Dimas"]})
cek("Rp20.350" in r, "struk dibagi rata dengan Dimas: " + r.split("\n")[1:3].__str__())
r = jalan({"intent": "bagi_struk", "peserta": ["Dimas"]})
cek("Kirim foto" in r, "tanpa struk menunggu -> minta foto")

# 8. menu & aksi
out = h.teks(U, "/menu")
cek(out[0]["type"] == "list" and len(out[0]["rows"]) == 10, "menu daftar 10 baris")
for rid, *_ in h.MENU_ROWS:
    h.aksi(U, rid)
cek(True, "semua baris menu terbalas tanpa error")

# 9. pengingat
db.ex("INSERT OR IGNORE INTO users(wa_id,dibuat) VALUES(?,?)", (U, "x"))
dikirim = []
wa.send_text = lambda to, t: dikirim.append((to, t)) or True
jobs.wapi = wa
db.ex("UPDATE tagihan SET tgl=? WHERE nama='Kos'", (hari.day,))  # jatuh tempo hari ini
db.ex("UPDATE utang SET tempo=? WHERE tempo IS NOT NULL", ((hari - timedelta(days=1)).isoformat(),))  # telat 1 hari
jobs.pengingat_harian()
cek(any("jatuh tempo hari ini" in t for _, t in dikirim), "pengingat tagihan hari-H terkirim")
cek(any("telat 1 hari" in t for _, t in dikirim), "pengingat utang telat terkirim: " + str([t[:50] for _, t in dikirim]))
n = len(dikirim)
jobs.pengingat_harian()
cek(len(dikirim) == n, "pengingat tidak terkirim dua kali")

# 10. webhook: tanda tangan, verifikasi, duplikat
client = TestClient(main.app)
cek(client.get("/webhook", params={"hub.mode": "subscribe", "hub.verify_token": "vt", "hub.challenge": "123"}).text == "123", "verifikasi webhook")
cek(client.get("/webhook", params={"hub.mode": "subscribe", "hub.verify_token": "salah", "hub.challenge": "1"}).status_code == 403, "verify token salah ditolak")
payload = {"entry": [{"changes": [{"value": {"messages": [{"from": U, "id": "wamid.1", "type": "text", "text": {"body": "/progress"}}]}}]}]}
mentah = json.dumps(payload).encode()
sig = "sha256=" + hmac.new(b"rahasia", mentah, hashlib.sha256).hexdigest()
cek(client.post("/webhook", content=mentah, headers={"X-Hub-Signature-256": "sha256=salah"}).status_code == 403, "tanda tangan salah ditolak")
keluar = []
wa.send = lambda to, m: keluar.append(m) or True
main.wapi = wa
cek(client.post("/webhook", content=mentah, headers={"X-Hub-Signature-256": sig}).status_code == 200, "webhook sah diterima")
cek(len(keluar) == 1, "pesan diproses dan dibalas")
client.post("/webhook", content=mentah, headers={"X-Hub-Signature-256": sig})
cek(len(keluar) == 1, "pesan duplikat diabaikan")
payload["entry"][0]["changes"][0]["value"]["messages"][0].update(id="wamid.2", **{"from": "6299"})
m2 = json.dumps(payload).encode()
client.post("/webhook", content=m2, headers={"X-Hub-Signature-256": "sha256=" + hmac.new(b"rahasia", m2, hashlib.sha256).hexdigest()})
cek(len(keluar) == 1, "nomor di luar ALLOWED_NUMBERS diabaikan")
print("\nSEMUA TES LULUS")
