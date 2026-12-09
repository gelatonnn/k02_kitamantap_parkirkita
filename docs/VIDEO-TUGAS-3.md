# Naskah demo Tugas 3 ParkirKita

KitaMantap K02 · Tiffany Virya Chu dan Francis Galton

## 0:00–0:30 · Kedua anggota

Perkenalkan kelompok, tema Smart City & Mobility, dan masalah pengguna yang mau
memilih parkir di sekitar tujuan. Sebutkan bahwa cabang, katalog parkir, dan
ulasan untuk skenario ini memakai data demonstrasi.

## 0:30–1:40 · Anggota yang menjelaskan backend

Buka Swagger publik ParkirKita. Jelaskan core FastAPI dan SQLite di STB,
Nginx, Cloudflare Tunnel, serta service integrasi yang berjalan di luar STB.
Tunjukkan katalog publik dan endpoint okupansi. Jelaskan perbedaan penggunaan
Bearer JWT pada akun dan `X-API-Key` pada endpoint khusus partner.

Berikan tanggapan atas rancangan API kedua partner. JalurBelajar menyediakan
koordinat dan katalog tempat, sehingga aplikasi bisa mencari parkir tanpa
tebakan pencocokan nama. SpillSpot memberi data ulasan yang ringkas; skala
rating dan status data contoh perlu tercatat agar angka dan asalnya terbaca.

## 1:40–3:10 · Anggota yang mendemokan mobile

Buka APK ParkirKita pada Android. Login menggunakan akun demo, lalu buka tab
Tujuan, cari Ganesha, dan pilih cabang. Perlihatkan tiga data yang muncul.

1. Cabang Ganesha dari JalurBelajar dengan label cabang demo.
2. Daftar ParkirKita pada radius 1,5 km, lalu ubah ke 500 m.
3. Ulasan SpillSpot dengan ID demonstrasi 1 dan rating 4,8/5.

Pilih satu parkir untuk menampilkan okupansi. Jika statusnya
**Belum ada laporan terkini**, jelaskan bahwa belum ada laporan valid di API
publik. Bila ingin menunjukkan transisi status, gunakan bukti uji lokal
berlabel untuk perubahan `unknown` menjadi `available`.

## 3:10–4:00 · Kedua anggota

Tunjukkan bukti panggilan aktif: cabang dan katalog tempat JalurBelajar,
SpillSpot `/api/review/1`, dan katalog ParkirKita dengan radius. Tunjukkan
Jest dan matriks pengujian, termasuk error atau cache bila sempat diuji di
perangkat. Ringkas manfaat bagi pengguna dan batasan data demo.

Rekam suara dan layar dengan terbaca. Kedua anggota perlu tampil sebagai
presenter. Samarkan email akun uji, token, dan API key. Simpan tautan YouTube
bersama tautan repo, APK, laporan testing, URL microservice, dan layanan
integrasi atau cara menjalankan program lokal.
