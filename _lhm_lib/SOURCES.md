# Sumber komponen `_lhm_lib`

Dikumpulkan 12 Okt 2026 dari NuGet (api.nuget.org). Hanya DLL terkelola .NET Framework 4.7.2; tidak ada driver kernel.

| Berkas | Paket | Versi | Lisensi | SHA-256 |
|---|---|---|---|---|
| BlackSharp.Core.dll | BlackSharp.Core | 1.0.7 | MPL-2.0 | `cafb93afcc8d8a367e21f619673d05c06887d8964867fed1371f02ded1cd3e23` |
| HidSharp.dll | HidSharp | 2.6.4 | Apache-2.0 | `79f2bc8ddff102e6dbede84b2c211a3aea2ed675bf762fa0f02ecb65f61ee812` |
| LibreHardwareMonitorLib.dll | LibreHardwareMonitorLib | 0.9.6 | MPL-2.0 | `6ebc194316536ba61af5be24508ad9fcbb2ecc685e716c12e787c79530f66bf0` |
| System.Buffers.dll | System.Buffers | 4.6.1 | MIT | `2d78d770c9cb997199154ae8c018b9f1d1efbc86729f7264dde6dbad2a12cac3` |
| System.Memory.dll | System.Memory | 4.6.3 | MIT | `d5e8e4866f9cfa66f7765660f84b210198893e55335487afe5ebda342c0e913d` |
| System.Numerics.Vectors.dll | System.Numerics.Vectors | 4.6.1 | MIT | `20c2fa81b8c70d651099d762954f285fd4f942e63b2d7217c145dab8d4b2f4c9` |
| System.Runtime.CompilerServices.Unsafe.dll | System.Runtime.CompilerServices.Unsafe | 6.1.2 | MIT | `08cbd7278b66f1e68425a82d4b97181a4130d93e3dd91831407aba7212ccdacf` |
| System.Security.AccessControl.dll | System.Security.AccessControl | 6.0.0 | MIT | `ff14c5f628b9a6798d173aefbba0a43d61e66f715108e2576ac0d3dfab9071d0` |
| System.Security.Principal.Windows.dll | System.Security.Principal.Windows | 5.0.0 | MIT | `b4d8e15adc235d0e858e39b5133e5d00a4baa8c94f4f39e3b5e791b0f9c0c806` |
| System.Threading.AccessControl.dll | System.Threading.AccessControl | 10.0.3 | MIT | `5e3a3902f04f840c0fc1f9c2f249f804f6cfdf7901b2e06778bc2a4603ae4694` |

Tidak dibundel: `RAMSPDToolkit-NDD.dll` dan `DiskInfoToolkit.dll` (hanya dipakai modul memori dan storage LibreHardwareMonitor,
yang dimatikan di aplikasi ini; `RAMSPDToolkit-NDD` juga merujuk driver WinRing0 sebagai teks). Lihat `docs/sensor-driver.md`.
