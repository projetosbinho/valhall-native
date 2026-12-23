<p align="center">
  <img src="assets/valhall_native_banner.png" alt="Valhall Native — Mali Vulkan Performance" width="100%">
</p>

# Valhall Native

**Valhall Native** is a 100% free, open-source (**GPL-3.0-or-later**) native Android runner focused exclusively on **ARM Mali & Immortalis GPUs** (MediaTek Dimensity/Helio, Google Tensor, Exynos Mali).

It builds on the Mali Vulkan optimization stack, TBDR tuning, and console-oriented UX designed for handhelds and mobile devices without proprietary graphics workarounds.

> **Disclaimer:** Valhall Native does **not** include games, cryptographic keys, BIOS, or firmware. Users must provide legally obtained backups and system files from their own hardware. Not affiliated with Arm Ltd.

---

## Key Features / Características principales (v2.4.0)

* **Mali CPU, Frame Pacing & Memory Optimization Pack (`v2.4.0`):**
  * **Vertex Input & Buffer Stamp Guard (`DM_VK_MALI_VIN_STAMP_GUARD`):** avoids redundant vertex attribute/stream/buffer rebuilds and re-emits only `vkCmdSetVertexInputEXT` on `vin_stale` (measured `VIN_SKIP` `71–77% → 88–89%` on RG557).
  * **Encoder-Thread Descriptor Set Fusion (`DM_VK_MALI_ENC_DESC_SET`):** offloads non-push descriptor set allocation, update, and bind onto `vk-enc` to free replay-thread CPU time.
  * **Proactive Cold-Texture Pruning (`DM_VK_MALI_MEM_PRUNE`):** gentle `2 ms/frame` background eviction of unused images (`>=600` frames) on Mali devices lacking `VK_EXT_memory_budget` (reserving `1.5 GiB` on 8 GB / `2.3 GiB` on 12+ GB).
  * **Fast Texture Dirty Checks & 4-Way Edge Hash (`DM_VK_MALI_DIRTY_OPT`):** skips wasted `mprotect`/re-hash on already-dirty textures (`texture prepare 0.9 → 0.5 ms` in *BOTW* on RG557).
  * **Stock ARM Mali Atomic Texel-Buffer Fix (`DM_VK_MALI_TBUF_ATOMIC_SSBO`):** rewrites eligible `R32ui` `STORAGE_TEXEL_BUFFER` atomics to `StorageBuffer` on ARM proprietary drivers to avoid 16-bit coordinate wrap (fixes dark `64×64` shadow boxes in titles like *Hogwarts Legacy*).
  * Works automatically alongside **System**, **MaliSX2**, and **Valhall-PanVK** drivers (measured on RG557 *BOTW*: `GPU p50 22.3 → 20.05 ms` and `66°C / 7.7 W → 63°C / 6.6 W` with `Valhall-PanVK v4.6` Compatible; `GPU p50 20.6 → 18.6 ms` with System driver).

* **Valhall-PanVK Dual-Mode Integration (`v2.3.1` + `valhall-panvk-v4.6`):**
  * **Per-game *Valhall-PanVK mode* toggle** (*Compatible* by default / *Turbo* optional) shown under *Game settings › Performance* **only** when a `Valhall-PanVK` driver is selected.
  * **Launch notice** reminding you whether the game started in *Compatible* or *Turbo* mode and where to switch it.
  * **Smart crash advice** on the unexpected-stop dialog suggesting switching between *Turbo* and *Compatible* (or another GPU driver if it stopped in *Compatible*).
* **New *Valhall Deck* Global UI Identity (`v2.3.0`):**
  * Redesigned runic spearhead icon, cinematic Home with live background and **automatic 16:9 gameplay banner capture**, unified glassmorphic pill controls, sliding focus indicator, circular top actions, Dock/ribbon HUD, in-game side panel, global dialog/overlay contrast fix, and full Spanish translation pass.
* **Stability & Thermal Improvements (`v2.3.0`):**
  * **Fixed *Dragon Quest XI S* (`01006C300E9F0000`) `PSO CommandMemory OOM Event`:** moved `prog_snap_t` snapshots to a deduplicated host slab so `OP_BIND_PROGRAM` stays `24 B` in guest command memory (preserving the *Assassin's Creed Brotherhood* fix; thanks to **DaviD Benner**).
  * **Mali High Thermal/Power Tuning (`DM_VK_ADPF_CAP_PCT=62`):** tuned 30 FPS ADPF target from `50%` to `62%` (`~20.7 ms`), reducing sustained 90 °C CPU spikes while keeping steady 30 FPS.

* **Peanuts Native `0.2.2.1` Core Base (282 Profiles):**
  * Rebased onto **Peanuts Native 0.2.2.1**, bringing upstream fixes for MediaTek touch crashes (`#2803` in Super Mario Odyssey), SSBU local wireless discovery, *Minecraft Dungeons II* GPU hangs, and cleaner profile/importer handling.
* **Built-in ZeroFG & LSFG Frame Generation:**
  * Integrated **ZeroFG** (`Apache-2.0`, `Fixed 2x` / `Adaptive`) alongside LSFG in Graphics settings with lightweight Mali synchronization barriers (`zfg_barrier`) and proper `env_switches.tsv` registration.
* **ARM Mali / Immortalis Vulkan Optimization Stack:**
  * AHardwareBuffer dmabuf guest memory aliasing (`VK_EXT_map_memory_placed` fallback) with tuned memory budgets and 6–8 GB **Anti-OOM Guard** (`DM_MEM_FILEBACK`).
  * GPU compute `BC1–BC3 → ASTC` transcoding (`vka_bc_copy_b2t_gpu`) + multi-threaded CPU BC decode (`vka_bc_decode_linear_mt`) in `copy_bt()`.
  * TBDR render-pass optimizations (`DM_VK_MALI_LOAD_DC=1`, scoped pass barriers, `vka_ub_defer`, 4-way set-associative texture view memo, off-prime background shader compilation) + **Thermal Guard** (`DM_VK_THERMAL_BG_C=72`).
  * Hardware errata guards for Mali-G615/G715 (`DM_VK_MALI_NO_AFBC`, `DM_VK_MALI_KEEP_RTVIEW`, Arm Erratum 3786926) and clear driver guidance when `MaliSX2` detects unsupported `Immortalis-G925` / `Mali-G725` GPUs (`System` / `PanVK`).
  * Title-specific Mali fixes integrated:
    * **Metroid Prime Remastered** (`010012101468C000`): `vs-to-cs` vertex-store emulation, 3D *Z-slabs* deswizzle, CPU `BC6H` decode, and automatic `MaliSX2` profile.
    * **Crash Team Racing Nitro-Fueled** (`0100F9F00C696000`): audio thread priority boost (`nice -16`) + audio clock fix (`PN_AUDIO_FOLLOW=0`) eliminating race dropouts.
    * **Trails in the Sky 1st Chapter** (`01002C9022770000`): `upload_bands_gw()` band-overlap texture upload optimization to avoid heavy 21 MB/frame CPU stalls.
    * **Tears of the Kingdom** (`0100F2C0115B6000`), **Breath of the Wild** (`01007EF00011E000`), **Echoes of Wisdom** (`01008CF01BAAC000`), and **Super Mario Odyssey** (`0100000000010000`).
* **SoC Auto-Optimization & Bundled MaliSX2 `Valhall Fix v4`:**
  * Automatically detects the SoC/GPU tier (High-End, Mid-Range, Entry Mali) and fetches remote per-title tuning updates from `mali_profiles.json` while always letting manual settings and `env.txt` win.
  * Bundles **MaliSX2 0.7.0 (Valhall Fix v4)** with UK 1.18 `MEM_ALLOC` fallback (Dimensity 8000/8100 / Mali-G610), pre-extracted automatically on app launch / *GPU driver* on compatible Mali Valhall & 5th-Gen GPUs (`G310–G720`), and auto-enabled for **BOTW**, **TOTK**, **Super Mario Odyssey**, **Echoes of Wisdom**, and **Metroid Prime Remastered**.
* **In-App Compatibility, Hardware Pill & Movable HUD:**
  * Hardware summary pill (`SoC · GPU · Vulkan · Active Driver`), clean bottom controller key hints (`A`, `Y`, `X Settings`), and direct access to the Valhall Compatibility Portal (with **Valhall Deck** layout unified across all screens, plus **Valhall Forge** / **Valhall Frost** color palettes).
  * **In-App Compatibility Card (`CompatDb`):** 24h cached compatibility lookup on every game page showing status, FPS, recommended driver, one-tap **Apply recommended setting**, and portal link.
  * **Movable HUD Overlay:** Hold the in-game HUD for **0.5 s** to drag it freely without accidental taps, saved per preference with a Reset button in HUD settings (`Bar`, `Mini`, `Card`, `Classic`).
  * **1-Click Mali Diagnostics** report sharing + built-in **GPU Driver Manager** (`DriverFetch`).
* **Experimental Tester Channel:**
  * Opt-in `-expN` pre-release channel (`docs/EXPERIMENTAL_RELEASES.md`) for targeted community testing before general release.

---

## Shader Memory Spill — Project Progress

Progress is tracked against explicit acceptance gates for the shader-memory work in the `fix/shader-memory-spill` branch. This is a weighted engineering checklist, not a claim of measured device-RAM improvement. Update the status and percentage when evidence changes.

| Acceptance gate | Weight | Status | Credit |
|---|---:|---|---:|
| Streaming/spill implementation and integration review | 25% | Implemented; code review/validation ongoing | 20% |
| Dedicated shader spill and I/O regression tests | 15% | Passed in latest Peanuts workflow | 15% |
| Android host build and protected-file checks | 10% | Passed | 10% |
| General Peanuts test suite | 15% | Completed with failures; shader-specific tests passed, unrelated suite failures remain to triage | 5% |
| Importer tests and profile/runtime checks | 10% | Skipped after the general test stage failed | 0% |
| Real IoStore/Pak fixture coverage and parser validation | 10% | Needs broader real-format validation | 0% |
| On-device peak-RAM profiling and gameplay validation | 10% | Not yet measured | 0% |
| Final review, documented results, and PR readiness | 5% | Pending | 0% |
| **Total** | **100%** |  | **50%** |

**Current tracked progress: 50%.** This value is intentionally conservative and reflects completed gates plus limited credit for work in progress. Passing host tests does not prove lower peak RAM on a physical device; that requires before/after profiling under the same workload.

**Live checks:** [Peanuts workflow](https://github.com/projetoskleberson/valhall-native/actions/runs/51182964810) · [Android host build](https://github.com/projetoskleberson/valhall-native/actions/runs/51182964808) · [Pull request #1](https://github.com/projetoskleberson/valhall-native/pull/1)

## Support & Community / Comunidad y Apoyo

* **Repository & Releases:** https://github.com/NeeKinG-bot/valhall-native
* **Mali Compatibility Explorer:** https://neeking-bot.github.io/valhall-native/ ([COMPATIBILITY.md](COMPATIBILITY.md))
* **Telegram Community:** https://t.me/+8hu4DaOdrIw5NDJh
* **Bug Reports & Logs:** https://github.com/NeeKinG-bot/valhall-native/issues
* **Voluntary Support (100% Free Forever, Zero Paywalls):** https://ko-fi.com/neeking

---

## Credits & License

The project is licensed GPL-3.0-or-later.

* **Valhall Native (Mali Fork):** Maintained by **NeeKinG**
* **Bundled Mali GPU Driver:** **MaliSX2 0.7.0 (Valhall Fix v4)** (`Copyright (c) 2026 ARMSX2 and bmdhacks`, **MIT License**, https://github.com/bmdhacks/malisx2) built with **Mesa** (`MIT`), patched for Valhall Native (classic Mesa Valhall compiler default, cross-subqueue barrier fix, AFBC+CRC/multi-mip fixes, and UK 1.18 `MEM_ALLOC` fallback — special thanks to **DaviD Benner** for log diagnosis and fallback proposal).
* **Optional Experimental Mali Driver:** **Valhall-PanVK v4.6 (Experimental)** (Mesa `27.0.0-devel` + **Kraid** + stock Arm `kbase`, PGO+ThinLTO, **Compatible** safe mode by default with optional **Turbo** mode via `VALHALL_TURBO=1` or Valhall Native `v2.3.1+`, plus automatic safety guards on older Mali/kbase kernels) — [Download `valhall-panvk-v4.6`](https://github.com/NeeKinG-bot/valhall-native/releases/tag/valhall-panvk-v4.6).
* **Mali Performance & Workaround Adaptations:** Selected CPU, dirty-tracking, proactive pruning, and stock-ARM texel-buffer optimizations adapted from **MaliPeanutGPT** (`Elphari97`, **GPL** — https://github.com/Elphari97/MaliPeanutGPT).
* **Frame Generation:** **ZeroFG** (`Apache-2.0`) and `lsfg-vk` / **Eden** components (`GPL-3.0-or-later`).
* **Upstream Lineage:** Fork of **Peanuts Native** (`igawa6`, GPL-3.0) and **Banana Native** (`moceure`, GPL-3.0), based on **nxnative** (`seedds`, MIT).
* See [UPSTREAM_README.md](UPSTREAM_README.md), [android/NOTICE.md](android/NOTICE.md), and [dm/third_party/README.md](dm/third_party/README.md) for full upstream documentation and third-party licenses.

