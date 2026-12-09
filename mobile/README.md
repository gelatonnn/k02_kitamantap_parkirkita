# ParkirKita Mobile

Aplikasi React Native Expo untuk Tugas 3 KitaMantap K02. Aplikasi memanggil tiga
API HTTPS publik secara langsung. APK dapat memakai alur utama tanpa alamat
localhost atau key partner di perangkat.

## Menjalankan aplikasi

Dari direktori `mobile/`, dengan Node.js 22.13+ dari seri 22.

```powershell
npm ci
npm test
npm start
```

Buka di perangkat Android dengan Expo Go yang kompatibel atau ketik `a` saat
emulator Android tersedia. Gunakan tab **Akun** untuk login atau daftar akun uji.
Pengelola K02 membagikan kredensial akun demo secara privat. Aplikasi menyimpan
token selama sesi aktif dan mengirimnya hanya ke endpoint akun ParkirKita.

## Alur demo

1. Buka **Tujuan**, cari Ganesha, lalu pilih cabangnya.
2. Coba radius 1,5 km dan 500 m. Pada katalog terakhir yang diverifikasi,
   hasilnya tiga dan satu lokasi. Pilih lokasi untuk melihat okupansi.
3. Lihat ulasan SpillSpot dengan ID yang dipetakan ke cabang. Pada Ganesha
   (cabang 1), katalog tempat JalurBelajar memberi ID SpillSpot `1`.
4. Buka tab **Parkir** untuk seluruh katalog atau tab **Akun** untuk login.

Cabang, parkir, dan ulasan contoh ditandai sebagai demo. Jika permintaan gagal,
aplikasi menampilkan data sukses terakhir yang berusia maksimal lima menit
dengan penanda cache. Kegagalan pada review atau parkir ditampilkan per bagian.

| Sumber | Penggunaan |
| --- | --- |
| JalurBelajar | `GET /api/branches`, `GET /api/branches/{id}`, dan `GET /api/places` untuk tujuan dan pemetaan ID ulasan |
| ParkirKita | `GET /api/parking`, detail lokasi dan okupansi, serta endpoint autentikasi |
| SpillSpot | `GET /api/review/{spillspot_place_id}` untuk mengambil ulasan tujuan |

## Build APK penilaian

```powershell
npm run check:android
npx eas-cli login
npx eas-cli init
npx eas-cli build --platform android --profile release
```

Project EAS saat ini terhubung ke `@galton/parkirkita-k02`. Profil release
menggunakan `credentials.json` lokal yang disimpan di luar Git. Untuk build
ulang gunakan signing key tim yang sudah dibuat untuk application ID
`site.stei.kitamantap.parkirkita`. Simpan salinan key dan konfigurasinya di
lokasi privat tim agar APK versi berikutnya dapat dipasang sebagai pembaruan.
Profil `release` menghasilkan APK instalabel. Unduh hasil build dengan nama
`Aplikasi_Release.apk`, lalu instal dan uji pada perangkat Android.
Bundle Metro dari `check:android` adalah pemeriksaan source sebelum build.
Saat preview browser, sebagian API publik tidak menyediakan CORS. Gunakan
perangkat Android untuk menguji akses HTTPS langsung pada APK release.

Rujukan [EAS Build untuk APK](https://docs.expo.dev/build-reference/apk/).
