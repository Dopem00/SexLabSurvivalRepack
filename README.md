# SexLab Survival Repack — source

## 1.7.104 port

An **unofficial** build of **SL Survival framework DLL (SLSurvivalFramework.dll)** by **RustyOldSword** for Skyrim **1.7.99 / 1.7.104** ([Dwemer Mods 5022](https://dwemermods.com/mods/5022), source [rustyoldsword/SexLabSurvivalRepack](https://github.com/rustyoldsword/SexLabSurvivalRepack)).
All credit for the mod goes to its author; this fork only changes what is needed to build and load it on 1.7.x.

- **Unofficial.** Not made or supported by the original author. Please report problems with this build to the fork's
  issues, not to the original author.
- **Requires the original mod.** Install the original first, then put this DLL over it. Nothing else of the original
  is changed or shipped here.
- Tested on Skyrim 1.7.104 only (SKSE 2.3.1 and Address Library format 5).

Why: the original DLL is built on a CommonLibSSE-NG that cannot read Address Library format 5 (`versionlib-1-7-*.bin`,
1.7.99+), and it lacks the `AddressLibraryV5` flag that SKSE 2.3.x checks, so SKSE does not load it on 1.7.x.

Branch `port-1.7.104` = upstream `5e92931` (Beta 1.1, framework 0.9.6) plus these commits:

- New `framework/CMakeLists.txt` + `framework/vcpkg.json`: a CMake build of `SLSurvivalFramework.dll` on CommonLibVR
  12.1 next to the unchanged xmake build. SE + AE, static CRT, PDB.
- `framework/src/main.cpp`: `SKSE::Init(a_skse, { .log = false })`, the 12.1 form of the same call.
- No other code change. Only the framework DLL is ported; plugins, scripts and assets stay the original's.

Release tag `v0.9.6-1.7.104`. The DLL from this branch is distributed under GPL-3.0-or-later because it links CommonLibVR
(GPL-3.0-or-later); the original licence and credits stay as they are (see `NOTICE.txt` in the release).

### Building the 1.7.104 port

Visual Studio 2022 (MSVC 19.44), CMake 3.24+, Ninja, vcpkg in manifest mode, and a checkout of alandtse/CommonLibVR `ng` 12.1.0 (commit `8ffc2b74af015f837de53cc02b0cb470a15678e4`).
Put [SKSE-Menu-Framework-3-API](https://github.com/QTR-Modding/SKSE-Menu-Framework-3-API) (`1dcb701`) in
`framework/lib/SKSE-Menu-Framework-3-API`, as for the xmake build.

```
cmake -S framework -B build -G Ninja -DCMAKE_BUILD_TYPE=Release ^
  -DCMAKE_TOOLCHAIN_FILE=<vcpkg>/scripts/buildsystems/vcpkg.cmake -DVCPKG_TARGET_TRIPLET=x64-windows-static ^
  -DCOMMONLIB_PATH=<CommonLibVR checkout>
cmake --build build --target SLSurvivalFramework
```

Dependencies come from vcpkg builtin-baseline `3af1d1e60af2b2abf55760538cd607829029b07a`.

---

Source code of the **SexLab Survival Repack** (SL Survival 0.716 based, adult 18+ mod for Skyrim Special Edition /
Anniversary Edition). The playable repack — plugins, compiled scripts, the SKSE DLL, textures and voice files — is
distributed as a release archive; this repository holds only the source and the tools used to build it.

SexLab Survival was created by **Monoman1**; the 0.716 base this repack builds on is maintained by **crajjjj**
(<https://github.com/crajjjj/SLSurvival>). The repack's changes are released here with the permission of the
original authors.

Current version: **Beta 1.0** (after 3.2 alpha; the alphas are over and the numbering starts again at 1.0). From 3.0
the repack has its own version numbers; earlier releases (0.716.1, 0.800) were numbered after crajjjj's updates.

## What is in the repack

- **Integration and fix patch** for SL Survival 0.716: SexLab P+ (2.18 and 2.19 interaction API), Creation Club
  Survival Mode / Survival Mode Improved, WetFunction NG, SLSF Reloaded, SlaveTats NG, a script audit with fixes,
  a cleaned plugin, faster licence issuing, a male-player gate, calmer Steep Fall drops and more.
- **SexLab Survival Framework** — an SKSE plugin (CommonLibSSE-NG) that takes the heaviest Papyrus work off the
  script engine: town gates, the equip hub, nudity checks, guard searches, follower counting, Inequality, the magic
  curse, the HUD export and a message feed. Version 0.9.4. It also runs the settings menu in SKSE Menu Framework
  (`framework/src/SlsMenu.cpp`), which remembers your choices for the next new game.
- **Hopeless Escorts** — six spawned, mostly useless escorts that the guards hand out, or that the toll collector
  lets you pick from a list, with situational idle chatter, combat lines and their own dialogue.

## Layout

| Folder | Contents |
|---|---|
| `papyrus/patches` | The integration patch: edited SL Survival scripts and new adapters (`_SLS_Int*`) |
| `papyrus/slpp-2.19` | `_SLS_IntSlpp` for the SexLab P+ 2.19 interaction API |
| `papyrus/framework` | Scripts the framework overrides to route work into the DLL (`SLSFW` is its native API) |
| `papyrus/escorts` | Dialogue fragments of the Hopeless Escorts |
| `papyrus/stubs` | Compile-time stubs for third-party scripts that the Papyrus compiler cannot parse; never shipped |
| `framework` | The SKSE plugin: `src`, `xmake.lua`, FOMOD and packaging/verification scripts |
| `tools` | Generators and helpers: plugin/condition patchers (houseCARL manifests), the escort dialogue generator, the repack builder, `.pex` comparison/disassembly tools |
| `docs` | READMEs of the individual parts as they ship in the mod |

## Building

**Papyrus.** The Creation Kit's `PapyrusCompiler.exe` with `TESV_Papyrus_Flags.flg`. The import path is, in order:
the folder being compiled, `papyrus/patches`, `papyrus/stubs`, the SL Survival 0.716 sources (`scripts/source` of the
upstream repository and the dependency folders listed in its `skyrimse.ppj`), then SKSE and vanilla script sources.
`tools/integration/build.ps1` and `framework/tools/build_papyrus.ps1` do exactly this; set the paths at their top
to your installation (they default to `C:\Modding\MO2`).

**Framework DLL.** xmake 3 and MSVC (C++23). Clone CommonLibSSE-NG (alandtse, branch `ng`, release 4.39.2,
commit `e60c1238`) into `framework/lib/CommonLibSSE-NG`, then in `framework`:

```
xmake f -m releasedbg --skyrim_vr=n
xmake build SLSurvivalFramework
```

`framework/tools/package.ps1` assembles the mod folder with a SHA-256 manifest; `framework/tools/verify.ps1` checks an
installed copy against it.

**Tools.** Python 3. Paths are constants at the top of each script. The repack builders scan their output for
private strings listed in the `LEAK_PATTERNS` environment variable (a regular expression).

## License

The framework (`framework/`), the escort scripts and generators, and the tools are MIT-licensed (see `LICENSE`).
The SL Survival scripts in `papyrus/patches`, `papyrus/slpp-2.19` and `papyrus/framework` are modified versions of
the original mod's scripts and remain the work of their authors; they are published here as part of the repack
with their permission.
