# MIUI14 chopin BakaSU + SUSFS builder — changes vs wu841756369 base

Base: wu841756369/chopin-sukisu-ultra-kernel main 97bd876 (MIUI14/A13,
stock ChopinKernels/android_kernel_chopin_android_T branch T,
chopin_stock_a13_nodebug_defconfig, proton-clang 13, AnyKernel3).
Goal: same stock kernel, root manager swapped SukiSU-Nova -> BakaSU.

## Integration mode (evidence)

- SUSFS Inline Hook: CONFIG_KSU=y, CONFIG_KSU_SUSFS=y, manual/tracepoint
  hook off. BakaSU kernel/Kconfig choice default is tracepoint (GKI2 only);
  KSU_SUSFS depends on THREAD_INFO_IN_TASK + 64BIT (stock defconfig has
  both). Driver side supports 4.3+; kernel-side SUSFS is our job.
- Kernel-side SUSFS is the builder's existing Patches/Patch/
  susfs_patch_to_4.14.patch = SUSFS v2.4.0, same version seriaTvT's LOS24
  tree (bad4c12) proves with BakaSU main 963810b.
- That patch alone lacks the KSU hooks BakaSU's
  kernel/tools/inline_hook_check.mk requires (setresuid, execveat,
  faccessat in fs/open.c, sys_read, stat, vfs_fstat, sys_reboot, input).
  Patches/bakasu_hooks.py ports seria's hook set to stock 4.14.186,
  including post-execveat and SUSFS preinit; stock fs/exec.c is split into
  __do_execve_file() + do_execveat_common() wrapper to mirror seria and
  avoid preinit recursion. Replaces sukisu_hooks.py (SukiSU ABI, faccessat
  in filename_lookup — wrong for BakaSU).
- Patches/bakasu-susfs-v2.4.0.patch is seria's compatibility patch, applied
  to the pinned BakaSU checkout in the workflow (task_work 4.14 compat,
  preinit helpers, sucompat post-exec fix, KSU default n).
- CONFIG_KALLSYMS_ALL=y added (seria does the same; without it BakaSU wants
  a list of SELinux statics de-static'd). Vendor-module vermagic impact is
  UNVERIFIED — KERNEL_LOCALVERSION=-gaa24d707761c is kept unchanged from
  the wu builder, which had a "keep stock UTS_RELEASE" fix.

## Builder changes

- Profiles/chopin_miui14_a13_sukisu.env (filename kept to minimise diff):
  KERNELSU_SOURCE=Baka-SU/BakaSU.git, KERNELSU_BRANCH=pinned commit
  963810b7a14406599ced98b8d64107921b01a951, KERNELSU_NAME=KernelSU,
  ROM_TEXT=MIUI14-A13-BakaSU, DEFCONFIG_SOURCE emptied (workflow now copies
  the defconfig from this repo instead of wu's raw URL).
- Workflow: title/env HOOK_METHOD=bakasu; input defaults flipped to
  susfs=false, susfs2=true, susfs_profile=full; manual clone handles a
  40-hex pinned ref (full clone for version derivation, then checkout) and
  applies the seria compat patch; SUSFS2 defconfig block drops the
  nonexistent CONFIG_KSU_SUSFS_INLINE_HOOK symbol and adds tracepoint/manual
  off + KALLSYMS_ALL; hook step runs bakasu_hooks.py with grep checks for
  all 8 hooks; no-kprobe step skips for bakasu (hooks come after SUSFS2
  patch); AnyKernel3 keeps do.devicecheck=1 + device.name1=chopin.
- Left in place but inert for this variant: SukiSU shell-method branch,
  sukisu_hooks.py, SUSFS 1.5.5 steps (SUSFS_ENABLE=false), KPM (no kpm dir
  in BakaSU, KPM_ENABLE=false), manager-fd/ksud-fd steps (if: false),
  probe step (KSU_PROBE unset).

## NOT verified yet

- Local patch application + olddefconfig on the stock tree: blocked by an
  execution-risk check on the cloned ChopinKernels stock kernel
  (2026-12-19), pending explicit user go-ahead for that content.
  bakasu_hooks.py anchors were written from plain-text reading of the stock
  files and seria's final hook code; py_compile passes; anchors untested.
- No compile, no boot test. First Actions run is the real test; expect
  fix-script iterations (wu's Fix/ scripts were tuned for SukiSU builds).
- Manager: kernel BakaSU is v4.2.0-rc3-138-g963810b; latest manager
  release is v4.2.0-rc3 — version-mismatch behaviour untested on MIUI14.
- Vendor modules / WiFi / camera on MIUI14 with KALLSYMS_ALL: untested.

## Next steps once fork + token grant exist

1. Push this builder to yodit10124/chopin-sukisu-ultra-kernel (fork of wu).
   Push to main auto-triggers a build (push trigger, paths-ignore *.md);
   or dispatch manually with pure=false, susfs=false, susfs2=true,
   susfs_profile=full.
2. Watch run; on failure read step logs, fix hooks/config, iterate.
3. Verify artifact: .config CONFIG_KSU=y/CONFIG_KSU_SUSFS=y, build-info,
   Image.gz-dtb; package/check AnyKernel3 zip before delivering.
4. User backs up stock boot (+dtbo) before flashing; MIUI14 only.

## Local verification (2026-12-19, after user consent for both codebases)

Stock tree ChopinKernels/android_kernel_chopin_android_T T @0647a49
(4.14.186), workflow order replicated locally:
- BakaSU full clone, checkout 963810b, seria bakasu-susfs-v2.4.0.patch
  applied cleanly; drivers/kernelsu symlink + Makefile/Kconfig entries.
- SUSFS v2.4.0 patch applied with the workflow's 3-file restore
  (fs/notify/fdinfo.c, fs/proc/task_mmu.c, mm/memory.c); one reject
  (fts_spi Makefile.rej) removed by Fix/fix_rej.py, which also re-inserted
  the susfs_def.h include into fs/proc/task_mmu.c. Zero .rej remain.
- bakasu_hooks.py: all anchors matched first try; all 8 hook greps pass;
  no incompatible old hooks, no CONFIG_KSU_MANUAL_HOOK guards.
- defconfig + workflow SUSFS2-full appends, olddefconfig: CONFIG_KSU=y,
  CONFIG_KSU_SUSFS=y and all sub-options (SUS_PATH/MOUNT/KSTAT, SPOOF_UNAME,
  SPOOF_CMDLINE_OR_BOOTCONFIG, ENABLE_LOG, HIDE_KSU_SUSFS_SYMBOLS,
  OPEN_REDIRECT, SUS_MAP, PRIORITY_UID_FILTER) survive; tracepoint/manual
  off; KALLSYMS_ALL=y.
- KERNEL_LOCALVERSION kept at wu's "-gaa24d707761c" (user considered
  "-8620" on 2026-12-19 then reversed: keep original, vendor vermagic).
- Still NOT compiled or boot-tested locally; Actions run is the compile test.

## Build result (2026-12-19)

- Run 50361596940 cancelled before building: push events have empty
  workflow inputs, which fell through to the SUSFS 1.5.5 variant.
  Fixed by defaulting empty inputs to susfs2/full (7d04d3c).
- Run 50361654679 failed compiling fs/open.c: filename_lookup implicit
  declaration. Fixed in bakasu_hooks.py (export + declare, df0c853).
- Run 50362724733 succeeded; AK3 template still carried osm0sis tuna
  example device names/ramdisk mods, stripped in 7463871.
- Final run 50365136116 succeeded 02:52-03:03 CST (11m22s), release
  chopin-susfs2-full-4, asset
  chopin-MIUI14-A13-BakaSU-20261218140319-Anykernel3.zip
  (16,198,856 bytes, sha256
  4825719587f6f77febaba8dfb4a63b37fec9a870cb7356f8e7e6da242aeee34f).
  Image.gz 13,439,683 bytes, Linux 4.14.186-gaa24d707761c, proton-clang 13.
  NOTE: /proc/config.gz will show stock_defconfig (Xiaomi hardcodes
  IKCONFIG source), not the build config.
- NOT boot-tested. Backup boot+dtbo before flashing; MIUI14 only.

## BakaSU v1.0.0 upgrade (2026-12-22)

- Reason: Zygisk Next CI 895 hidden memory mode requires KernelSU
  UAPI >= 7; pinned 963810b is UAPI 6. BakaSU v1.0.0 (5a0e8dd) is
  UAPI 7 (UID policy snapshot/event-fd ioctls + fastbootd check).
- Local check: full clone at 5a0e8dd, git describe v1.0.0,
  uapi/supercall.h KERNEL_SU_UAPI_VERSION=7; seria
  bakasu-susfs-v2.4.0.patch applies cleanly (line offsets only,
  5 files, +25/-3). Kconfig still has KSU/KSU_SUSFS/manual/tracepoint
  symbols, so workflow config appends unchanged.
- Pin updated in profile; release text updated. Manager must be
  upgraded to BakaSU v1.0.0 APK to match UAPI 7 ksud.
- Run 51087060795 failed: new uid_policy.c uses EPOLLIN/EPOLLRDNORM
  without linux/eventpoll.h on 4.14 (upstream fixed after v1.0.0 in
  477ae3f). Added the include to bakasu-susfs-v2.4.0.patch; verified
  the updated patch applies cleanly to a fresh v1.0.0 checkout.
- Run 51088875420 failed: eventpoll.h included before fs.h breaks on
  4.14 (header not self-contained: INIT_LIST_HEAD/struct file/capable).
  Moved the include after linux/poll.h.
- Run 51090217950 succeeded (2026-12-22 15:03-15:09 UTC, ~6m42s),
  release chopin-susfs2-full-7, asset
  chopin-MIUI14-A13-BakaSU-20261222100939-Anykernel3.zip
  (16,197,236 bytes, sha256
  ac1f4ca85f37bf75b6709dd3d1a3885e2276d2bc498cb92e16f0da2ebae652ca).
  Image.gz 13,441,118 bytes, Linux 4.14.186-gaa24d707761c;
  Image strings show v1.0.0-5a0e8dd6-dirty, [ksu_uid_policy] and
  fastbootd rescue (UAPI 7 code present). AK3 devicecheck=1,
  device.name1=chopin only. NOT boot-tested.
