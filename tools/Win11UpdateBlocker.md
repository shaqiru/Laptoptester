# Win11UpdateBlocker.exe

Tool mandiri buatan FixNow.id yang diluncurkan tombol "Buka Tool Mandiri (.exe)" di tab Windows Update.
Bukan komponen pihak ketiga, jadi tidak tercatat di `licenses/THIRD_PARTY.md`.

| | |
|---|---|
| Versi berkas | 1.3.0.0 |
| Produsen | FixNow.id |
| SHA-256 | `2524AC97732050B193E46005F5660CB367AA875EB04ABB0FB1E015C2E1C1380A` |
| Tanda tangan Authenticode | Tidak ada |
| Kode sumber | Proyek terpisah "Blok Windows update" (folder `src`, skrip `build.ps1`) di mesin pengembang |
| Ikut dalam build | Hanya edisi Teknisi (`FixNowDiagnostics.spec`, folder `tools` di dalam bundle) |

Saat memperbarui berkas ini: build ulang dari sumbernya, ganti `tools/Win11UpdateBlocker.exe`,
lalu perbarui versi dan SHA-256 di atas (`Get-FileHash tools\Win11UpdateBlocker.exe`).
