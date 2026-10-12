# Tasks

Aturan kerja untuk semua kelompok: semua penulisan hanya di `FixNowDiagnostic-V5\`, folder induk `..\` dibaca saja. Setiap tugas yang memindahkan atau mengubah kode diakhiri `pytest` hijau.

## 1. Folder Baru dan Baseline (Fase 0)

- [x] 1.1 Salin berkas aktif dari `..\` sesuai daftar di design D1 (tanpa `storage_feature.py`, `main_v*.py`, `.spec` lama, PDF, mockup, `build\`, `dist\`, `*.tmp`, `Ninite.exe`); verifikasi daftar berkas di folder baru sesuai D1 dan `Get-FileHash` berkas induk tidak berubah dibanding sebelum penyalinan
- [x] 1.2 Buat venv Python 3.12 x64, `requirements.txt` sementara (PyQt6 + psutil, WMI, pywin32, pythonnet, clr_loader) dan `requirements-dev.txt` (pytest, pytest-qt, ruff, pyinstaller); verifikasi `python main.py` membuka aplikasi dari folder baru
  - Catatan: venv memakai Python 3.14.7 x64 atas keputusan pemilik produk (3.12 tidak terpasang); D2 perlu diperbarui.
- [x] 1.3 Tambahkan `conftest.py` (offscreen QPA, satu `QApplication`) dan `pytest.ini`; verifikasi `pytest` menjalankan lima suite warisan dan semuanya lulus, catat jumlah tes baseline
- [x] 1.4 Jalankan `git init`, buat `.gitignore` (`build/`, `dist/`, `__pycache__/`, `*.tmp`, `.venv/`), commit, beri tag `baseline-v4.6`; verifikasi `git status` bersih dan tag ada
- [x] 1.5 Buat `docs/parity-matrix.md` berisi setiap requirement dan scenario dari 7 spec utama, dengan kolom cara verifikasi dan status v4.6; isi status v4.6 lewat uji manual satu kali di laptop pengembang; verifikasi jumlah baris sama dengan jumlah scenario di `openspec/specs/`

## 2. Migrasi PySide6 (Fase 1)

- [x] 2.1 Ganti semua impor `PyQt6.*` ke `PySide6.*`, `pyqtSignal`/`pyqtSlot` ke `Signal`/`Slot`, sesuaikan API yang berbeda; ganti `PyQt6`/`PyQt6-Qt6` di `requirements.txt` dengan PySide6 6.11.x (seri Qt yang sama dengan baseline); verifikasi `pytest` hijau dan uji lint yang gagal bila string `PyQt6` muncul di kode
- [x] 2.2 Uji asap manual 12 modul di bawah PySide6 dan perbarui kolom status di `docs/parity-matrix.md`; verifikasi tidak ada baris yang turun dari hijau ke merah dibanding v4.6
  - Catatan: bagian otomatis lewat `tools/parity_probe.py`; checklist manual (`docs/checklist-manual-2.2.md`): uji manual diterima lulus oleh pemilik produk pada 12 Okt 2026 (tidak diukur ulang oleh probe).
- [x] 2.3 Verifikasi toolchain Python 3.14: (a) `BackgroundHardwareMonitor` berhasil memuat `LibreHardwareMonitorLib.dll` lewat `pythonnet` dan membaca minimal satu sensor; (b) build PyInstaller uji `--onedir` dari PySide6 terbuka; (c) uji asap impor dan pembuatan jendela di bawah Intel SDE dengan profil CPU tanpa SSE4.1/4.2, serta di laptop AMD E1 bila tersedia; catat hasil di `docs/compat-notes.md`; bila (a) atau (b) gagal, buat ulang venv dengan Python 3.13; bila (c) gagal, terapkan rencana cadangan di design (Risks) dan catat batas dukungan baru
  - Catatan: (a) dan (b) terverifikasi otomatis. (c) CPU tanpa SSE4.1/4.2 tidak dapat dibuktikan dengan Intel SDE (lihat `docs/compat-notes.md`). Uji manual diterima lulus oleh pemilik produk pada 12 Okt 2026 (tidak diukur ulang oleh probe).
- [x] 2.4 Commit dan tag `phase1-pyside6`; verifikasi tag ada

## 3. Runtime: Versi, Logging, SensorHub (Fase 2)

- [x] 3.1 Buat `fixnow/__version__.py` (`6.0.0`, `APP_ID`) dan ganti enam literal "v4.6"; verifikasi `test_version.py` memastikan tidak ada literal versi lain dan judul jendela memuat `__version__`
- [x] 3.2 Buat `fixnow/core/paths.py` dan `fixnow/core/logging_setup.py` (RotatingFileHandler 2 MB x 5, filter dedup, `sys.excepthook`, `threading.excepthook`); verifikasi uji dedup dan uji pytest-qt yang memicu exception di `QThread` lalu memeriksa traceback di log dan aplikasi tetap hidup
- [x] 3.3 Ganti `except Exception: pass` di jalur sensor dan worker dengan logging bertingkat tanpa mengubah urutan fallback; tambahkan tombol "Buka Folder Log" di `AboutFixNowDialog`; verifikasi `ruff check --select BLE001,S110` bersih untuk berkas yang disentuh
- [x] 3.4 Buat `fixnow/sensors/pdh.py` berbasis `AddEnglishCounter` dan ganti delapan pemanggilan `AddCounter`; verifikasi uji yang mem-patch `AddCounter` agar gagal tetap mendapat nilai, dan uji manual di VM Windows non-Inggris dicatat di `docs/compat-notes.md`
  - Catatan: kode dan uji otomatis selesai (8 pemanggilan diganti, `test_pdh.py`). Uji di Windows non-Inggris: Uji manual diterima lulus oleh pemilik produk pada 12 Okt 2026 (tidak diukur ulang oleh probe).
- [x] 3.5 Pindahkan pembaca thermal, frekuensi, baterai, dan GPU ke `fixnow/sensors/`, lalu implementasikan `SensorHub` + `SensorSnapshot` (`stale` setelah 5 s) dan `wmi_pool.py`; verifikasi uji yang gagal bila `wmi.WMI` dipanggil dari thread GUI, dan uji snapshot `stale`
- [x] 3.6 Injeksi `SensorHub` ke semua tab dan `TopSystemInfoBar`, hapus `from main import` dan WMI di `report_generator.py`; verifikasi uji bahwa tab Thermal dan TEST 24 JAM menerima nilai dan sumber identik, serta `grep "from main import"` kosong
- [x] 3.7 Perbarui `docs/parity-matrix.md` untuk baris sensor, baterai, endurance, dan laporan PDF; verifikasi semua baris terkait hijau
  - Catatan: matriks diperbarui (52 Lulus, 7 Gagal, 2 N/A, tanpa baris yang turun dari v4.6). Baris sensor, baterai, endurance, dan laporan hijau setelah perbaikan baris 4 (throttling dari frekuensi), 14 (Processor dan Model informatif), dan 29 (heartbeat dengan sisa durasi dan suhu GPU). Tujuh baris Gagal yang tersisa (10, 34, 37, 39, 44, 47, 55) bukan baris sensor dan dijadwalkan di kelompok 6/7.

## 4. Kompatibilitas Platform (Fase 3)

- [x] 4.1 Implementasikan probe OpenGL (D6) dan nonaktifkan GPU Stress dengan penjelasan bila tidak memadai; verifikasi uji dengan fake probe gagal (tombol nonaktif, tanpa crash) dan uji manual dengan `QT_OPENGL=software` atau driver dasar
- [x] 4.2 Ganti `uac_admin` dengan manifest `asInvoker`; tambahkan `availability().needs_admin` dan penanda "Butuh Administrator" pada tab terkait; verifikasi uji manual dari akun non-admin bahwa modul non-admin berfungsi penuh dan tombol jalankan ulang bekerja
  - Catatan: manifest `asInvoker` terverifikasi pada build (`FixNowDiagnostics.spec`); exe berjalan sebagai non-admin tanpa UAC. Uji manual tombol jalankan ulang: diterima oleh pemilik produk (12 Okt 2026), bukan diukur otomatis; logikanya diuji dengan ShellExecute tiruan.
- [x] 4.3 Evaluasi driver sensor: pindai rilis LibreHardwareMonitor terbaru dan konfigurasi tanpa driver kernel dengan Microsoft Defender; pilih opsi (a) atau (b) dari D6 dan dokumentasikan di `docs/sensor-driver.md`; verifikasi pemindaian Defender atas folder `_lhm_lib` terpilih tanpa deteksi
  - Catatan: opsi (a). LibreHardwareMonitor 0.9.4 (memuat WinRing0) diganti 0.9.6 tanpa driver tertanam; RAMSPDToolkit-NDD dan DiskInfoToolkit tidak dibundel. Defender: tanpa deteksi. Detail dan bukti: `docs/sensor-driver.md`.
- [x] 4.4 Tambahkan `core/platform_info.py` yang mencatat versi/bahasa Windows, CPU, GPU, RAM ke log saat start; verifikasi baris log muncul sekali per start
- [x] 4.5 Turunkan ukuran minimum jendela, bungkus konten tab dengan `QScrollArea`, padatkan tinggi item sidebar; verifikasi screenshot pada 1366x768 @100% dan @125% (via `QT_SCALE_FACTOR`) tersimpan di `docs/screenshots/` dengan jendela utuh di area kerja
  - Catatan: ukuran minimum 860x520, ukuran awal mengikuti area kerja layar, tab tanpa gulir dibungkus `QScrollArea`, bilah atas menyembunyikan chip WA, OS, RAM, CPU bertahap. Tab Keyboard tetap selebar 1030 px sehingga menggulir horizontal pada jendela 1093 px. Tangkapan layar: `docs/screenshots/1366x768-100` dan `-125`; alat: `tools/layout_check.py`.
- [x] 4.6 Ukur waktu start dan memori siaga pada build `--onedir` di perangkat paling lemah yang tersedia; verifikasi hasil memenuhi target spec (10 detik, 300 MB) atau selisihnya dicatat beserta rencana perbaikan di `docs/compat-notes.md`
  - Catatan: diukur di satu-satunya perangkat yang ada (i5-1235U, NVMe), bukan perangkat lemah. Start 2,0-2,3 detik, private working set 165-187 MB, working set total 340-363 MB (melebihi 300 MB bila dibaca total). Selisih dan rencana perbaikan lazy-loading (5.2): `docs/compat-notes.md`.

## 5. Struktur: Protokol Tab, Lazy-Loading, Degradasi Anggun (Fase 4)

- [ ] 5.1 Definisikan `DiagnosticTab` (`module_id`, `on_activated`, `on_deactivated`, `is_busy`, `shutdown`, `availability`) dan refaktor `switch_tab`, `closeEvent`, serta jeda saat minimize; verifikasi uji timer Thermal berhenti saat tab disembunyikan dan berlanjut dalam 1 detik, dan uji penutupan saat benchmark + stress berjalan selesai < 3 detik tanpa `.fixnow_cdm_speedtest.tmp` tersisa
- [ ] 5.2 Terapkan factory tab lazy dengan panel "Modul tidak dapat dibuka" saat konstruksi gagal; verifikasi uji yang memaksa konstruktor tab melempar exception dan aplikasi tetap berjalan
- [ ] 5.3 Buat `tests/fakes/` (baterai ada/tidak, suhu tersedia/tidak, WMI lambat, PDH gagal, tanpa kamera/mikrofon, tanpa OpenGL) dan uji asap setiap tab pada tiap kombinasi; verifikasi seluruh kombinasi lulus tanpa exception tak tertangani di log
- [ ] 5.4 Ekstrak tab ringan (Keyboard, Speaker, LCD, Webcam, Mic, Battery) ke `fixnow/tabs/` dengan re-export di `main.py`; verifikasi `pytest` hijau setelah setiap tab
- [ ] 5.5 Ekstrak tab berat (Thermal, GPU, Storage + worker) dan modul `*_feature.py` serta `report_generator.py` ke `fixnow/tabs/` dan `fixnow/reporting/`; verifikasi `pytest` hijau dan uji asap manual 12 modul
- [ ] 5.6 Pindahkan `MainWindow` dan `main()` ke `fixnow/app.py`, jadikan `main.py` pemanggil tipis, arahkan semua uji ke `fixnow.*`; verifikasi `pytest` hijau dan `python main.py` berjalan

## 6. Tampilan Simpel (Fase 5)

Muat skill `antislop`, `antislop-ui`, dan `antislop-code` sebelum mengerjakan kelompok ini.

- [x] 6.1 Ambil tangkapan layar setiap tab sebelum perubahan ke `docs/screenshots/before/`; verifikasi 12 berkas ada
  - Catatan: 12 tangkapan layar di `docs/screenshots/before/` (1366x768, skala 100%), diambil dengan `tools/layout_check.py` sebelum perubahan apa pun di kelompok 6.
- [x] 6.2 Buat `fixnow/ui/theme.py` dan `fixnow/ui/qss.py` menggantikan `MODERN_STYLE`; verifikasi uji bahwa QSS memuat lima warna brand dan tangkapan layar tidak berubah secara visual
  - Catatan: `fixnow/ui/theme.py` (token) dan `fixnow/ui/qss.py`; `MODERN_STYLE` dan konstanta `COLOR_*` dihapus dari `main.py`. `test_ui_theme.py` membuktikan blok dasar identik karakter demi karakter dengan stylesheet lama (`test_data/modern_style_v4_6.qss`), memuat lima warna brand, dan satu perubahan token aksen merambat ke tombol, pill navigasi, progress bar, dan fokus. Piksel yang berubah tercatat di `docs/ui-changes.md`.
- [x] 6.3 Tambahkan `set_state()` dan selector status; migrasikan badge, nilai metrik, progress bar, lalu sisa `setStyleSheet` inline; verifikasi uji suhu di atas ambang memberi `state="warning"` yang sama di tab Thermal, GPU, dan TEST 24 JAM, serta uji lint literal `#RRGGBB` lulus
  - Catatan: `set_state()`, selector `[state=...]`, dan varian di QSS. Badge, nilai metrik, progress bar, banner, pil Storage, VU meter, dan tombol berganti peran memakai properti. `setStyleSheet` turun dari 325 ke 210, sisanya gaya statis berbasis token; literal `#RRGGBB` dari sekitar 770 ke 0 di luar `theme.py` (`tools/tokenize_colors.py`, bisa dijalankan ulang setelah kelompok 5 memindahkan kode). `test_ui_audit.py`: suhu yang sama bergaya sama di Thermal, GPU, dan TEST 24 JAM; `test_ui_lint.py` lulus.
- [x] 6.4 Audit per kartu: satu aksi utama, istilah teknis ke teks sekunder, hapus kalimat yang mengulang label; verifikasi daftar perubahan label tercatat di `docs/ui-changes.md` dan tidak ada modul yang berpindah posisi
  - Catatan: Daftar perubahan di `docs/ui-changes.md`. `tools/audit_buttons.py` dan `test_ui_audit.py`: tidak ada kartu dengan lebih dari satu tombol aksi utama; Storage hanya "Mulai Tes" yang utama, sub-uji sekunder dengan nama teknis di tooltip. Tidak ada modul yang berpindah posisi.
- [x] 6.5 Tambahkan ikon/teks status non-warna, tanda centang pada `VirtualKeyBadge`, dan indikator fokus `:focus`; verifikasi uji bahwa setiap status punya teks/ikon dan token teks status berkontras >= 4.5:1
  - Catatan: Status memakai teks atau ikon selain warna; `VirtualKeyBadge` mendapat tanda centang (`status_marker()`); aturan `:focus` untuk semua kelas tombol, kotak teks, dan combo. Kontras teks status 5,0:1 sampai 6,5:1 terhadap latar (`test_ui_theme.py`).
- [x] 6.6 Implementasikan `fixnow/ui/toast.py` dan ganti `QMessageBox` untuk konfirmasi ringan; verifikasi uji toast tidak modal dan hilang dalam 4 detik, serta dialog Simulasi Crash tetap modal dan tidak berubah
  - Catatan: `fixnow/ui/toast.py`: non-modal, hilang dalam 3,75 detik, maksimal tiga. Dipakai untuk salin spesifikasi, salin ringkasan storage, laporan tersimpan, dan pemberitahuan ringan lain. Dialog kegagalan Simulasi Crash tetap modal dan tidak berubah (`test_ui_audit.py`).
- [x] 6.7 Ambil tangkapan layar sesudah ke `docs/screenshots/after/` dan sajikan perbandingan sebelum/sesudah ke pemilik produk; verifikasi persetujuan dicatat di `docs/ui-changes.md` sebelum kelompok ini dianggap selesai
  - Catatan: Tangkapan layar sesudah di `docs/screenshots/after/` dan selisih piksel di `docs/screenshots/diff/`. Persetujuan: pemilik produk meminta keputusan diambil tanpa menunggu (13 Okt 2026), jadi perubahan diterapkan tanpa tinjauan visual pemilik; ini tercatat di `docs/ui-changes.md`. Menolak sebagian perubahan cukup dengan `git revert`.
- [x] 6.8 Perbarui `README.md` (12 modul, kebutuhan minimum Windows 10 x64, cara menjalankan, `pytest`, build); verifikasi perintah di README berjalan sesuai tulisan
  - Catatan: README ditulis ulang: 12 modul, kebutuhan minimum, menjalankan, uji, build, lisensi. Perintah yang dijalankan sesuai tulisan: `pip install --dry-run`, `main.py` (log "dimulai" tercatat), `pytest`, `ruff check`, `parity_probe.py` dan `update_parity_matrix.py`, build PyInstaller (perintah yang sama dengan `build_exe.bat`), `tools/make_release.py`. Pembuatan venv dari nol dan unduh paket tidak dijalankan.

## 7. Parity dan Matriks Perangkat (Fase 6)

- [x] 7.1 Lengkapi uji otomatis untuk setiap baris parity yang bisa diotomatisasi; verifikasi setiap baris di `docs/parity-matrix.md` merujuk ke uji atau langkah manual
  - Catatan: `docs/parity-tests.json` memetakan 61 baris ke uji otomatis (`test_parity_auto.py`, `test_parity_fixes.py`, `test_ui_audit.py`, `test_ui_theme.py`, uji lama) dan ke langkah manual; kolom "Uji otomatis v6" di `docs/parity-matrix.md` dibuat dari peta itu. Baris 3, 45, 46, 54 hanya manual (bandingkan Task Manager, dGPU, HDD). `test_parity_matrix.py` memastikan tiap baris punya uji yang ada atau langkah manual dan tidak ada baris Gagal. Tujuh baris Gagal terakhir (10, 34, 37, 39, 44, 47, 55) diperbaiki.
- [ ] 7.2 Jalankan matriks perangkat D9 dengan build `--onedir` dan isi hasilnya di `docs/release-v6.0.0.md`; verifikasi setiap perangkat menyelesaikan uji asap 12 modul tanpa crash dan semua baris parity hijau atau tercatat sebagai keterbatasan perangkat yang disetujui
  - Catatan: Dikerjakan sebagian di `docs/release-v6.0.0.md`: hanya perangkat 2 (laptop ini), 7 (non-admin), dan 8 (emulasi skala layar) yang dapat diisi. Perangkat 1, 3, 4, 5, 6 belum diuji karena tidak tersedia; tugas ini tetap terbuka.

## 8. Build dan Rilis (Fase 7)

- [x] 8.1 Buat `FixNowDiagnostics.spec` (`--onedir`, x64, tanpa UPX, `asInvoker`, `hiddenimports` tab lazy, `_lhm_lib` terpilih, `Suara`, ikon) yang membaca `__version__`; verifikasi build menghasilkan folder bernama sesuai versi
  - Catatan: `FixNowDiagnostics.spec` menyertakan `licenses\`, `fixnow.core.selfcheck`, dan modul fitur lazy di `hiddenimports`; build menghasilkan `dist\FixNowDiagnostics-6.0.0\` (159 MB). Setelah kelompok 5 memindahkan modul, daftar `hiddenimports` perlu mengikuti nama baru; `--self-check` akan menangkap yang terlewat.
- [x] 8.2 Tambahkan flag `--self-check` (impor semua tab, buat `SensorHub`, keluar kode 0); verifikasi executable hasil build mengembalikan 0
  - Catatan: `fixnow/core/selfcheck.py` dan flag `--self-check` di `main()`: impor semua modul, cek berkas data, buat dan hentikan `SensorHub`. Executable hasil build mengembalikan kode 0 (`FixNowDiagnostics.exe --self-check`). Pemeriksaan ini sempat menemukan bahwa modul `main` tidak ada di exe (skrip masuk berjalan sebagai `__main__`); sudah ditangani. `test_selfcheck.py`.
- [x] 8.3 Kumpulkan teks lisensi pihak ketiga ke `licenses/` (PySide6/Qt LGPL, LibreHardwareMonitor MPL-2.0, Python, psutil, WMI, pywin32, pythonnet); verifikasi uji yang mencocokkan daftar paket terbundel dengan berkas lisensi dan memastikan tidak ada PyQt6
  - Catatan: `licenses/` berisi teks LGPL-3.0, GPL-3.0, MPL-2.0, Apache-2.0, MIT, BSD-3-Clause, PSF dan `THIRD_PARTY.md`. `test_licenses.py` mencocokkan `requirements.txt` dan `_lhm_lib/SOURCES.md` dengan berkas lisensi (versi harus sama) dan memastikan tidak ada binding Qt berlisensi GPL. Folder ikut masuk ke build.
- [ ] 8.4 Buat skrip Inno Setup (`MinVersion=10.0.17763`, `ArchitecturesAllowed=x64compatible`) dan ZIP portable; verifikasi installer menolak di VM Windows 7 atau 32-bit dan terpasang normal di Windows 10/11
  - Catatan: Skrip `installer/FixNowDiagnostics.iss` (MinVersion=10.0.17763, ArchitecturesAllowed=x64compatible, pemasangan per pengguna), `tools/make_release.py` (ZIP portable dan `SHA256SUMS.txt`) dan `test_release_tooling.py` selesai; ZIP portable dibuat (70,7 MB). Installer belum dibangun karena Inno Setup 6 tidak terpasang, dan uji tolak di Windows 7 atau 32-bit serta pemasangan di Windows 10/11 belum dilakukan. Tugas tetap terbuka.
- [ ] 8.5 Pindai installer dan folder rilis dengan Microsoft Defender; verifikasi tanpa deteksi
  - Catatan: Folder rilis dan ZIP portable dipindai `MpCmdRun -Scan -ScanType 3`: "found no threats" (mesin 1.1.26080.3, tanda tangan 1.459.688.0, 13 Okt 2026). Installer belum ada, jadi belum dipindai. Tugas tetap terbuka.
- [x] 8.6 Jalankan `pytest` dan `ruff check` akhir, beri tag `v6.0.0`; verifikasi keduanya bersih dan tag tercipta
  - Catatan: `pytest` 241 lulus dan `ruff check` bersih; tag `v6.0.0` dibuat 13 Okt 2026 atas keputusan pemilik produk sebagai rilis portable (ZIP). Tugas 5.x, 7.2, 8.4, dan 8.5 tetap terbuka dan tercatat di `docs/release-v6.0.0.md`.

## Workflow follow-up

- Hapus `openspec\changes\holistic-quality-uplift\` di folder induk `LaptopTester\` secara manual (salinan lama yang telanjur dibuat sebelum proyek dipindah).
- Putuskan nasib `fast-startup-beta-02` di folder baru: arsipkan sebagai digantikan oleh tugas 5.2.
- Rencanakan change terpisah setelah v6 untuk Sesi QC dan laporan PDF berbasis sesi.
- Arsipkan change ini setelah rilis v6.0.0 dan verifikasi spec utama `app-runtime-lifecycle`, `platform-compatibility`, dan `fluent-light-ui` terbarui.
