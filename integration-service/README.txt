PARKIRKITA - LAYANAN INTEGRASI TUGAS 3 TST x PWAM
Kelompok KitaMantap K02

TUJUAN DAN ARSITEKTUR
Pengguna mencari dan memilih cabang JalurBelajar. Backend integrasi memakai
koordinatnya untuk mencari parkir terdekat melalui ParkirKita. Backend juga
mengambil ulasan contoh dari SpillSpot untuk ditampilkan pada detail tujuan.
Layanan integrasi berjalan di laptop atau host selain STB. Core ParkirKita
berjalan di STB melalui Docker dan Cloudflare Tunnel.

Repository core:
https://github.com/gelatonnn/k02_kitamantap_parkirkita
Swagger core:
https://kitamantap.stei.site/api/docs

MENJALANKAN PROGRAM LOKAL (POWERSHELL, DARI ROOT REPOSITORY)
1. Buat virtual environment dan pasang dependensi.
   python -m venv .venv
   .\.venv\Scripts\python.exe -m pip install -r integration-service/requirements.txt
2. Buat integration-service/.env jika belum ada.
   Copy-Item integration-service/.env.example integration-service/.env
3. Set nilai berikut pada .env untuk skenario demo:
   JALURBELAJAR_MODE=live
   JALURBELAJAR_LIST_FIELD=items
   SPILLSPOT_MODE=mapped
   SPILLSPOT_SAMPLE_PLACE_ID=test
   PARKIRKITA_MODE=public
4. Jalankan:
   .\.venv\Scripts\python.exe -m uvicorn main:app --app-dir integration-service --host 127.0.0.1 --port 8010
5. Buka http://127.0.0.1:8010/demo atau http://127.0.0.1:8010/docs.
   Alamat 127.0.0.1 berlaku pada perangkat yang menjalankan server.
   Untuk APK release, service integrasi perlu URL HTTPS yang dapat dijangkau
   perangkat Android, atau panggilan partner dilakukan langsung dari aplikasi
   untuk endpoint terbuka sesuai arsitektur yang disepakati.

ENDPOINT LAYANAN INTEGRASI
GET /integration/health                       Status proses dan mode cabang
GET /integration/branches?q=ganesha           Daftar tujuan, filter opsional
GET /integration/branches/1?radius_km=1.5     Detail, ulasan, dan parkir

KONTRAK PARTNER YANG DIPAKAI
JalurBelajar - https://pawm-tst-jaya.stei.site/api
  GET /branches dan GET /branches/{branch_id}, publik tanpa key.
  Daftar membungkus isi dalam items. Detail memberi ID, nama, alamat,
  latitude, longitude, data_source, dan booking_available.
  Cabang Ganesha, Dago, dan Tamansari adalah titik simulasi.
  Dokumentasi: https://pawm-tst-jaya.stei.site/api/consultation/docs

SpillSpot - https://spillspot.alsy.online/api
  GET /review/{spillspot_place_id}, publik tanpa key untuk skenario ini.
  Respons berisi rating, jumlah, dan konten. Skala contoh 48 menjadi 4,8/5.
  UI menandai respons sebagai contoh live. Mode mapped membaca katalog tempat:
  jalurbelajar-branch-1 -> spillspot_place_id "1" -> GET /review/1.
  Lookup: https://pawm-tst-jaya.stei.site/api/places/jalurbelajar-branch-1
  Mode sample tersedia untuk uji endpoint contoh tetap /review/test.

ParkirKita - https://kitamantap.stei.site/api
  GET /parking dengan lat, lon, radius_km, publik tanpa key.
  GET /parking/{location_id}/occupancy, publik tanpa key.
  GET /public/parking/nearby adalah rute khusus partner dengan X-API-Key.
  Untuk mode partner, set PARKIRKITA_MODE=partner dan simpan key yang
  dialokasikan tim pada PARKIRKITA_API_KEY. Jangan simpan key di GitHub.

BATAS PEMANGGILAN DAN PENANGANAN GANGGUAN
Gateway ParkirKita dikonfigurasi 5 permintaan/detik per IP dan burst 15.
Service integrasi memakai timeout 5 detik secara bawaan. Jika ulasan atau
parkir gagal, detail cabang tetap dapat dikembalikan bersama status parsial.
Kegagalan daftar atau detail cabang ditampilkan sebagai pesan kesalahan.
Saat upstream gagal, respons sukses terakhir bisa dipakai selama lima menit
dengan penanda stale. Batas pemanggilan dan kontak resmi JalurBelajar serta
SpillSpot masih perlu dikonfirmasi dan dicatat di README masing-masing.

SKENARIO DEMO DAN BUKTI
1. Cari Ganesha. Perlihatkan label cabang demo dari JalurBelajar.
2. Pilih radius 1,5 km, lalu 500 m. Hasil terakhir adalah 3 dan 1 lokasi.
3. Tunjukkan dua ulasan contoh SpillSpot dengan rating 4,8/5.
4. Di Swagger atau Postman, tunjukkan source: live dan penanda data demo.
5. Untuk okupansi, pisahkan hasil publik dari laporan uji di SQLite lokal.

Rincian setup, mode, dan cara menjalankan pytest ada di README.md dalam
direktori ini. Bukti API mendukung demonstrasi akhir lewat aplikasi mobile.
