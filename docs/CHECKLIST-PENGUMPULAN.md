# Checklist pengumpulan ParkirKita K02

Panduan Tugas Besar TST × PWAM, halaman 14, 16–17, dan 19–26.
Pengumpulan akhir di Edunex pada **13 Desember 2026 pukul 23.59 WIB**.

| Kebutuhan | Bukti atau lokasi | Status |
| --- | --- | --- |
| DDD dan cover anggota | Makalah DDD ParkirKita. Tim perlu memastikan status pengumpulan Tugas 1. | Berkas disiapkan |
| Core HTTPS, Docker, dan dokumentasi | [Swagger](https://kitamantap.stei.site/api/docs), [OpenAPI](https://kitamantap.stei.site/api/openapi.json), `README.pdf` | Core publik terverifikasi, PDF lokal |
| Program integrasi di luar STB + README.txt | `integration-service/README.txt`, UI laptop di `http://127.0.0.1:8010/demo` | Teruji lokal |
| Integrasi dua partner dalam aplikasi | `mobile/src/ApiService.js`, destinasi dan detail pada aplikasi Expo | Kontrak API dan source teruji |
| Akses partner dan akun uji | `GET /api/public/parking/nearby` melalui HTTPS. Akun demo dan key dibagikan privat. | Key JalurBelajar dan SpillSpot aktif dan masing-masing lulus HTTP 200. Tanpa key menghasilkan HTTP 401. |
| Registry dan kesepakatan dua pihak | KitaMantap tercatat pada Mapping baris 62 dan Tracker baris 53. URL berstatus ok. | Set Q masih 2/3 dan Tracker Not Complete; SpillSpot belum tercatat di set |
| Source mobile, Jest, dan laporan testing | `mobile/`, `mobile/README.md`, laporan testing PDF | 6 tes Jest dan 15 tes pytest lulus. Navigasi dan alur utama diuji di preview Expo. |
| APK release dan uji perangkat | [Build profil EAS `release`](https://expo.dev/accounts/galton/projects/parkirkita-k02/builds/558dde92-d8ed-42a5-9617-d8b5dcc87484) | Uji instalasi dan interaksi pada perangkat Android sebelum submit. |
| Video | `docs/VIDEO-TUGAS-3.md` | Naskah tersedia, kedua anggota perlu merekam dan menerbitkan |
| Publikasi source dan pengumpulan | [Branch `tugas-3-pwam`](https://github.com/gelatonnn/k02_kitamantap_parkirkita/tree/tugas-3-pwam) dan tautan final di Edunex | Edunex diisi setelah video dan hasil pengujian perangkat siap. |

## Kontrak yang perlu dicatat kedua pihak

| Partner | Endpoint dan format | Akses dan batas pemanggilan |
| --- | --- | --- |
| JalurBelajar | `GET /api/branches`, `/api/branches/{id}`, `/api/places`. Daftar dalam `items`, koordinat pada detail, dan pemetaan `branch_id` ke `spillspot_place_id`. | Terbuka. Minta batas pemanggilan dan kontak pemelihara. [Dokumentasi](https://pawm-tst-jaya.stei.site/api/consultation/docs) |
| SpillSpot | `GET /api/review/{id}`, contoh Ganesha ID `1`. JSON `rating`, `jumlah`, dan `konten`. | Terbuka untuk ID demo yang diuji. Minta batas pemanggilan dan kontak pemelihara. [Respons uji](https://spillspot.alsy.online/api/review/1) |
| ParkirKita | `GET /api/parking`, `/api/parking/{id}/occupancy`, dan `/api/public/parking/nearby`. | Katalog dan okupansi publik. Rute partner ber-key. Gateway disetel 5 request/detik per IP dan burst 15. [Swagger](https://kitamantap.stei.site/api/docs) |

Biarkan daftar di atas mencerminkan bukti yang sudah ada. Pemilik repo partner
perlu menyetujui batas dan kontak serta mencatat kontrak pada README mereka.

## Jadwal dan status Set Q

Spreadsheet penjadwalan mencatat **Kamis pukul 14.00–14.30** untuk Set Q. Set Q
berisi KitaMantap dan PAWM TST Jaya (JalurBelajar) pada saat dicek. SpillSpot
teruji di aplikasi dan dikonfirmasi pengguna bisa menjadi partner ketiga.
Pencatatan SpillSpot di Registry masih perlu dilakukan melalui penanggung
jawab spreadsheet, lalu diverifikasi di Tracking Set Q.

[Spreadsheet kelas](https://docs.google.com/spreadsheets/d/1O6xdSk15O6R437Bfq7ONW9dKoBPihrN-unLfprxowmY/edit?gid=2100047701#gid=2100047701)
