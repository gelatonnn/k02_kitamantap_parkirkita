# Integrasi ParkirKita · Tugas 3 KitaMantap K02

Service FastAPI ini berjalan di luar STB. Klien mencari cabang konsultasi, memilih tujuan, lalu menerima detail cabang, review SpillSpot, dan parkir terdekat dari ParkirKita. ParkirKita tetap melayani API inti pada alamatnya sendiri. Kunci partner hanya dibaca oleh service integrasi.

## Menjalankan di laptop

Dari root repository, gunakan PowerShell.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r integration-service/requirements.txt
Copy-Item integration-service/.env.example integration-service/.env
notepad integration-service/.env
.\.venv\Scripts\python.exe -m uvicorn main:app --app-dir integration-service --host 127.0.0.1 --port 8010
```

Buat file `.env` sekali. Isi `PARKIRKITA_API_KEY` dengan key partner yang ditetapkan tim untuk service integrasi. Simpan file tersebut secara lokal. Bila masih kosong, detail cabang dan review demo tetap dapat ditampilkan.

Untuk demo tanpa key, set `PARKIRKITA_MODE=public` di `integration-service/.env` dan jalankan ulang service. Mode ini memakai `GET /api/parking` dengan koordinat dan radius, sehingga perubahan katalog publik muncul pada pencarian berikutnya. Set kembali `PARKIRKITA_MODE=partner` dan isi key saat menguji endpoint khusus partner.

Untuk memakai katalog demo yang di-host JalurBelajar, set `JALURBELAJAR_MODE=live` dan `JALURBELAJAR_LIST_FIELD=items`. Daftar `GET /api/branches` dan detail `GET /api/branches/1` sudah diverifikasi tanpa key. Daftar memuat Ganesha, Dago, dan Tamansari. Masing-masing berlabel `data_source: demo` dan `booking_available: false`. OpenAPI publik masih mencantumkan fitur pembelajaran.

Untuk ulasan per cabang, set `SPILLSPOT_MODE=mapped` dan gunakan JalurBelajar live. Service membaca `/api/places`, mencocokkan `branch_id`, dan mengirim `spillspot_place_id` ke SpillSpot. Cabang demo Ganesha memanggil `/api/review/1`. Hasil dari pemetaan demo tetap memakai `reviews.data.demo_data: true`. Kontrak cabang dan tempat tersedia di [Swagger konsultasi JalurBelajar](https://pawm-tst-jaya.stei.site/api/consultation/docs).

Jika suatu upstream gagal, service dapat memakai respons sukses terakhir selama `STALE_CACHE_SECONDS` (bawaan 300 detik) dan memberi penanda `stale: true`. Cache memori dibatasi 128 entri per proses. Nilai 0 menonaktifkan cache. Respons 404 yang otoritatif tidak dikembalikan dari cache.

Untuk mendemokan panggilan langsung ke SpillSpot, set `SPILLSPOT_MODE=sample` dan `SPILLSPOT_SAMPLE_PLACE_ID=test`, lalu jalankan ulang service. Pada data cabang demo dari JalurBelajar yang belum memiliki `place_id`, service memakai `GET /api/review/test` dan mengirim `reviews.source: live` serta `reviews.data.demo_data: true`. Respons ini menunjukkan koneksi ke SpillSpot. Ulasan yang terkait dengan destinasi memerlukan `place_id` yang dikonfirmasi partner. Mock lokal Ganesha juga mendukung mode sample.

## Alur klien PWAM

Buka [UI demo lokal](http://127.0.0.1:8010/demo) untuk menguji pencarian, pilihan destinasi, ulasan, dan penggantian radius parkir dari satu layar. Halaman demo memakai endpoint yang sama dengan contoh Swagger. Untuk demo parkir tanpa key publik, arahkan service integrasi ke core ParkirKita lokal dengan key uji.

| Permintaan | Tujuan |
| --- | --- |
| `GET /integration/health` | Status proses dan mode JalurBelajar |
| `GET /integration/branches?q=ganesha` | Cari dengan nama atau alamat. Hilangkan `q` untuk semua cabang |
| `GET /integration/branches/1?radius_km=1.5` | Detail tujuan, review, dan lokasi parkir terdekat pada mode live JalurBelajar |

Buka [Swagger integrasi lokal](http://127.0.0.1:8010/docs) untuk mencoba alur. Pakai ID yang dikembalikan oleh daftar cabang. Radius bawaan 3 km, dengan rentang di atas 0 sampai 20 km. Lokasi parkir mengikuti urutan jarak dari ParkirKita. Tampilkan label data demo bila `parking.data.demo_data` bernilai `true`.

Setiap bagian mengembalikan `source` dan `data`. Tampilkan label contoh untuk `source: mock`. Bagian opsional yang gagal mengembalikan `source: unavailable`, `data: null`, dan `reason` sehingga tujuan tetap bisa ditampilkan. `not_configured` berarti key ParkirKita belum tersedia, `missing_place_id` berarti cabang belum mempunyai ID tempat, `no_reviews` berarti endpoint review mengembalikan 404, dan `upstream_unavailable` berarti panggilan partner gagal atau format respons tidak sesuai. Katalog parkir kosong yang berhasil tetap berisi `items: []` dan `total: 0`. Cabang yang tidak ditemukan menghasilkan 404. Daftar atau detail cabang yang gagal diambil menghasilkan 502.

## Kontrak partner

- **JalurBelajar.** Daftar live menggunakan pembungkus `items` dan detail berupa objek langsung. Mode bawaan `mock` menggunakan cabang contoh lokal dengan ID `mock-ganesha` dan `mock-dago`. Adapter juga mendukung array langsung dan pembungkus objek detail yang dapat dikonfigurasi. Setiap objek cabang memerlukan `id`, `name` atau `nama`, dan koordinat `latitude`/`lat` serta `longitude`/`lon`/`lng`. Alamat dan `place_id` opsional. Tiga detail cabang demo yang diperiksa belum memuat `place_id`.
- **SpillSpot.** `GET /api/review/test` mengembalikan `rating`, `jumlah`, dan `konten` dengan `nama`, `judul`, `deskripsi`, serta `rating`. Untuk cabang terverifikasi, adapter memakai `place_id` yang dikembalikan JalurBelajar. Pembagi bawaan 10 mengubah 48 menjadi 4,8 dari 5. Set `SPILLSPOT_RATING_DIVISOR` sesuai konfirmasi partner. Untuk cabang mock, mode bawaan `auto` memakai ulasan mock lokal dan mode `sample` memakai respons contoh SpillSpot.
- **ParkirKita.** Dalam mode `partner`, adapter mengirim `lat`, `lon`, `radius_km`, dan `X-API-Key` ke `/public/parking/nearby` pada base URL yang dikonfigurasi. Mode `public` memakai parameter yang sama di `/parking` tanpa header key. Pengujian juga bisa diarahkan ke core ParkirKita lokal melalui `PARKIRKITA_BASE_URL=http://127.0.0.1:8000/api`.

## Pengujian

```powershell
.\.venv\Scripts\python.exe -m pip install -r core-service/requirements.txt pytest
$env:PYTHONPATH = 'core-service'
.\.venv\Scripts\python.exe -m pytest -q
```

Tes memakai database SQLite sementara dan mengirim permintaan parkir ke aplikasi core dengan key khusus pengujian. Tes adapter juga mencakup format konfigurasi upstream, validasi input, timeout review, respons parkir yang tidak valid, dan detail parsial.
