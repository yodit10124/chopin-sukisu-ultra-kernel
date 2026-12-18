#!/usr/bin/env python3
# BakaSU SUSFS-inline-hook kernel-side hooks for stock chopin 4.14.186.
#
# Ported from seriaTvT/kernel_mt6893 (main bad4c12), where the same hook set
# is proven with BakaSU main 963810b + SUSFS v2.4.0. BakaSU's
# kernel/tools/inline_hook_check.mk requires these symbols in these files:
#   kernel/sys.c          ksu_handle_setresuid
#   fs/exec.c             ksu_handle_execveat (+ post_execveat, SUSFS preinit)
#   fs/open.c             ksu_handle_faccessat (struct filename ABI)
#   fs/read_write.c       ksu_handle_sys_read
#   fs/stat.c             ksu_handle_stat, ksu_handle_vfs_fstat
#   kernel/reboot.c       ksu_handle_sys_reboot
#   drivers/input/input.c ksu_handle_input_handle_event
# Run from the kernel tree root, AFTER the SUSFS v2.4.0 patch is applied
# (fs/open.c and fs/stat.c include <linux/susfs*.h>). Idempotent: a file
# already containing the marker is skipped. Every anchor must match exactly
# once or the script fails loudly.
import os
import sys

ROOT = os.getcwd()


def patch(rel, edits):
    path = os.path.join(ROOT, rel)
    with open(path) as f:
        text = f.read()
    orig = text
    for marker, old, new in edits:
        if marker in text:
            print(f"{rel}: already has {marker}, skipping")
            continue
        if text.count(old) != 1:
            sys.exit(f"{rel}: anchor not found exactly once: {old[:80]!r}")
        text = text.replace(old, new)
        print(f"{rel}: applied {marker}")
    if text != orig:
        with open(path, "w") as f:
            f.write(text)


patch("drivers/input/input.c", [
    ("ksu_handle_input_handle_event(&type",
     "static void input_handle_event(struct input_dev *dev,\n",
     "#ifdef CONFIG_KSU_SUSFS\n"
     "extern struct static_key_true ksu_is_input_hook_enabled;\n"
     "extern __attribute__((cold)) int ksu_handle_input_handle_event(\n"
     "\t\t\tunsigned int *type, unsigned int *code, int *value);\n"
     "#endif\n"
     "\n"
     "static void input_handle_event(struct input_dev *dev,\n"),
    ("ksu_is_input_hook_enabled))",
     "\tint disposition = input_get_disposition(dev, type, code, &value);\n",
     "\tint disposition = input_get_disposition(dev, type, code, &value);\n"
     "\n"
     "#ifdef CONFIG_KSU_SUSFS\n"
     "\tif (static_branch_unlikely(&ksu_is_input_hook_enabled))\n"
     "\t\tksu_handle_input_handle_event(&type, &code, &value);\n"
     "#endif\n"),
])

patch("fs/read_write.c", [
    ("ksu_handle_sys_read(fd",
     "SYSCALL_DEFINE3(read, unsigned int, fd, char __user *, buf, size_t, count)\n"
     "{\n"
     "\tstruct fd f = fdget_pos(fd);\n"
     "\tssize_t ret = -EBADF;\n",
     "#ifdef CONFIG_KSU_SUSFS\n"
     "extern struct static_key_true ksu_is_init_rc_hook_enabled;\n"
     "extern int ksu_handle_sys_read(unsigned int fd, char __user **buf,\n"
     "\t\t\t       size_t *count);\n"
     "#endif\n"
     "\n"
     "SYSCALL_DEFINE3(read, unsigned int, fd, char __user *, buf, size_t, count)\n"
     "{\n"
     "\tstruct fd f = fdget_pos(fd);\n"
     "\tssize_t ret = -EBADF;\n"
     "\n"
     "#ifdef CONFIG_KSU_SUSFS\n"
     "\tif (static_branch_unlikely(&ksu_is_init_rc_hook_enabled))\n"
     "\t\tksu_handle_sys_read(fd, &buf, &count);\n"
     "#endif\n"),
])

patch("kernel/reboot.c", [
    ("ksu_handle_sys_reboot(magic1",
     "SYSCALL_DEFINE4(reboot, int, magic1, int, magic2, unsigned int, cmd,\n",
     "#ifdef CONFIG_KSU_SUSFS\n"
     "extern int ksu_handle_sys_reboot(int magic1, int magic2, unsigned int cmd, void __user **arg);\n"
     "#endif\n"
     "\n"
     "SYSCALL_DEFINE4(reboot, int, magic1, int, magic2, unsigned int, cmd,\n"),
    ("!ksu_handle_sys_reboot(magic1",
     "\t/* We only trust the superuser with rebooting the system. */\n",
     "#ifdef CONFIG_KSU_SUSFS\n"
     "\tif (!ksu_handle_sys_reboot(magic1, magic2, cmd, &arg))\n"
     "\t\treturn 0;\n"
     "#endif\n"
     "\t/* We only trust the superuser with rebooting the system. */\n"),
])

patch("kernel/sys.c", [
    ("ksu_handle_setresuid(from_kuid",
     "SYSCALL_DEFINE3(setresuid, uid_t, ruid, uid_t, euid, uid_t, suid)\n",
     "#ifdef CONFIG_KSU_SUSFS\n"
     "extern int ksu_handle_setresuid(uid_t ruid, uid_t euid, uid_t suid);\n"
     "#endif\n"
     "\n"
     "SYSCALL_DEFINE3(setresuid, uid_t, ruid, uid_t, euid, uid_t, suid)\n"),
    ("ksu_handle_setresuid(from_kuid(&init_user_ns, kruid), euid, suid);",
     "\tretval = security_task_fix_setuid(new, old, LSM_SETID_RES);\n"
     "\tif (retval < 0)\n"
     "\t\tgoto error;\n"
     "\n"
     "\treturn commit_creds(new);\n",
     "\tretval = security_task_fix_setuid(new, old, LSM_SETID_RES);\n"
     "\tif (retval < 0)\n"
     "\t\tgoto error;\n"
     "\n"
     "#ifdef CONFIG_KSU_SUSFS\n"
     "\tif (ruid != (uid_t)-1)\n"
     "\t\tksu_handle_setresuid(from_kuid(&init_user_ns, kruid), euid, suid);\n"
     "#endif\n"
     "\n"
     "\treturn commit_creds(new);\n"),
])

patch("fs/open.c", [
    ("ksu_handle_faccessat(&dfd",
     "SYSCALL_DEFINE3(faccessat, int, dfd, const char __user *, filename, int, mode)\n"
     "{\n",
     "#ifdef CONFIG_KSU_SUSFS\n"
     "#include <linux/susfs_def.h>\n"
     "extern bool __ksu_is_allow_uid_for_current(uid_t uid);\n"
     "extern int ksu_handle_faccessat(int *dfd, struct filename **filename,\n"
     "\t\t\t       int *mode, int *flags);\n"
     "#endif\n"
     "\n"
     "SYSCALL_DEFINE3(faccessat, int, dfd, const char __user *, filename, int, mode)\n"
     "{\n"),
    ("struct filename *name;",
     "\tint res;\n"
     "\tunsigned int lookup_flags = LOOKUP_FOLLOW;\n",
     "#ifdef CONFIG_KSU_SUSFS\n"
     "\tstruct filename *name;\n"
     "#endif\n"
     "\tint res;\n"
     "\tunsigned int lookup_flags = LOOKUP_FOLLOW;\n"),
    ("filename_lookup(dfd, name, lookup_flags, &path, NULL);",
     "retry:\n"
     "\tres = user_path_at(dfd, filename, lookup_flags, &path);\n",
     "retry:\n"
     "#ifdef CONFIG_KSU_SUSFS\n"
     "\tname = getname_flags(filename, lookup_flags, NULL);\n"
     "\tif (!IS_ERR(name) && !susfs_is_current_proc_no_su() &&\n"
     "\t    __ksu_is_allow_uid_for_current(current_uid().val))\n"
     "\t\tksu_handle_faccessat(&dfd, &name, &mode, NULL);\n"
     "\tres = filename_lookup(dfd, name, lookup_flags, &path, NULL);\n"
     "#else\n"
     "\tres = user_path_at(dfd, filename, lookup_flags, &path);\n"
     "#endif\n"),
])

patch("fs/stat.c", [
    ("ksu_handle_vfs_fstat(fd",
     "#include <linux/compat.h>\n",
     "#include <linux/compat.h>\n"
     "#ifdef CONFIG_KSU_SUSFS\n"
     "#include <linux/susfs.h>\n"
     "#include \"internal.h\"\n"
     "\n"
     "extern struct static_key_true ksu_is_init_rc_hook_enabled;\n"
     "extern bool __ksu_is_allow_uid_for_current(uid_t uid);\n"
     "extern void ksu_handle_vfs_fstat(int fd, loff_t *size);\n"
     "extern int ksu_handle_stat(int *dfd, struct filename **filename, int *flags);\n"
     "#endif\n"),
    ("ksu_handle_vfs_fstat(fd, &stat->size);",
     "\tf = fdget_raw(fd);\n"
     "\tif (f.file) {\n"
     "\t\terror = vfs_getattr(&f.file->f_path, stat,\n"
     "\t\t\t\t    request_mask, query_flags);\n"
     "\t\tfdput(f);\n"
     "\t}\n"
     "\treturn error;\n"
     "}\n"
     "EXPORT_SYMBOL(vfs_statx_fd);",
     "\tf = fdget_raw(fd);\n"
     "\tif (f.file) {\n"
     "\t\terror = vfs_getattr(&f.file->f_path, stat,\n"
     "\t\t\t\t    request_mask, query_flags);\n"
     "\t\tfdput(f);\n"
     "\t}\n"
     "#ifdef CONFIG_KSU_SUSFS\n"
     "\tif (!error && static_branch_unlikely(&ksu_is_init_rc_hook_enabled))\n"
     "\t\tksu_handle_vfs_fstat(fd, &stat->size);\n"
     "#endif\n"
     "\treturn error;\n"
     "}\n"
     "EXPORT_SYMBOL(vfs_statx_fd);"),
    ("ksu_handle_stat(&dfd",
     "\tstruct path path;\n"
     "\tint error = -EINVAL;\n"
     "\tunsigned int lookup_flags = LOOKUP_FOLLOW | LOOKUP_AUTOMOUNT;\n",
     "\tstruct path path;\n"
     "\tint error = -EINVAL;\n"
     "\tunsigned int lookup_flags = LOOKUP_FOLLOW | LOOKUP_AUTOMOUNT;\n"
     "#ifdef CONFIG_KSU_SUSFS\n"
     "\tstruct filename *name;\n"
     "#endif\n"),
    ("filename_lookup(dfd, name, lookup_flags, &path, NULL);",
     "retry:\n"
     "\terror = user_path_at(dfd, filename, lookup_flags, &path);\n",
     "retry:\n"
     "#ifdef CONFIG_KSU_SUSFS\n"
     "\tname = getname_flags(filename, lookup_flags, NULL);\n"
     "\tif (!IS_ERR(name) && !susfs_is_current_proc_no_su() &&\n"
     "\t    __ksu_is_allow_uid_for_current(current_uid().val))\n"
     "\t\tksu_handle_stat(&dfd, &name, &flags);\n"
     "\terror = filename_lookup(dfd, name, lookup_flags, &path, NULL);\n"
     "#else\n"
     "\terror = user_path_at(dfd, filename, lookup_flags, &path);\n"
     "#endif\n"),
])

# fs/exec.c: stock 4.14.186 has a single do_execveat_common(); split it into
# __do_execve_file() + wrapper carrying the hooks, mirroring seria's layout so
# the SUSFS preinit path does not recurse through the hook.
patch("fs/exec.c", [
    ("ksu_handle_post_execveat(&fd",
     "static int do_execveat_common(int fd, struct filename *filename,\n",
     "#ifdef CONFIG_KSU_SUSFS\n"
     "extern int ksu_handle_post_execveat(int *fd, struct filename **filename_ptr,\n"
     "\t\t\t\t   void *argv, void *envp, int *flags,\n"
     "\t\t\t\t   int *retval);\n"
     "#endif\n"
     "\n"
     "static int __do_execve_file(int fd, struct filename *filename,\n"),
    ("ksu_handle_post_execveat(&fd, &filename, &argv, &envp, &flags,",
     "\t/* execve succeeded */\n"
     "\tcurrent->fs->in_exec = 0;\n",
     "#ifdef CONFIG_KSU_SUSFS\n"
     "\tif (filename)\n"
     "\t\tksu_handle_post_execveat(&fd, &filename, &argv, &envp, &flags,\n"
     "\t\t\t\t       &retval);\n"
     "#endif\n"
     "\t/* execve succeeded */\n"
     "\tcurrent->fs->in_exec = 0;\n"),
    ("out_ret:\n#ifdef CONFIG_KSU_SUSFS",
     "out_files:\n"
     "\tif (displaced)\n"
     "\t\treset_files_struct(displaced);\n"
     "out_ret:\n"
     "\tputname(filename);\n"
     "\treturn retval;\n"
     "}\n",
     "out_files:\n"
     "\tif (displaced)\n"
     "\t\treset_files_struct(displaced);\n"
     "out_ret:\n"
     "#ifdef CONFIG_KSU_SUSFS\n"
     "\tif (filename)\n"
     "\t\tksu_handle_post_execveat(&fd, &filename, &argv, &envp, &flags,\n"
     "\t\t\t\t       &retval);\n"
     "#endif\n"
     "\tputname(filename);\n"
     "\treturn retval;\n"
     "}\n"
     "\n"
     "#ifdef CONFIG_KSU_SUSFS\n"
     "__attribute__((hot))\n"
     "extern int ksu_handle_execveat(int *fd, struct filename **filename_ptr,\n"
     "\t\t\t\tvoid *argv, void *envp, int *flags);\n"
     "extern int ksu_prepare_susfs_preinit(struct filename **filename,\n"
     "\t\t\t\t     struct user_arg_ptr *argv);\n"
     "extern int ksu_finish_susfs_preinit(int *fd, struct filename **filename,\n"
     "\t\t\t\t    void *argv, void *envp, int *flags,\n"
     "\t\t\t\t    int *ret, int *preinit_fd);\n"
     "#endif\n"
     "\n"
     "static int do_execveat_common(int fd, struct filename *filename,\n"
     "\t\t\t      struct user_arg_ptr argv,\n"
     "\t\t\t      struct user_arg_ptr envp,\n"
     "\t\t\t      int flags)\n"
     "{\n"
     "#ifdef CONFIG_KSU_SUSFS\n"
     "\tksu_handle_execveat(&fd, &filename, &argv, &envp, &flags);\n"
     "\tif (unlikely(current->pid == 1) && !IS_ERR_OR_NULL(filename)) {\n"
     "\t\tint preinit_fd = ksu_prepare_susfs_preinit(&filename, &argv);\n"
     "\n"
     "\t\tif (preinit_fd >= 0) {\n"
     "\t\t\tint ret;\n"
     "\n"
     "\t\t\t/* exec consumes a name reference, including on failure. */\n"
     "\t\t\tfilename->refcnt++;\n"
     "\t\t\tret = __do_execve_file(fd, filename, argv, envp, flags);\n"
     "\t\t\tif (ksu_finish_susfs_preinit(&fd, &filename, &argv, &envp,\n"
     "\t\t\t\t\t\t    &flags, &ret, &preinit_fd))\n"
     "\t\t\t\treturn __do_execve_file(fd, filename, argv, envp, flags);\n"
     "\t\t\tputname(filename);\n"
     "\t\t\treturn ret;\n"
     "\t\t}\n"
     "\t}\n"
     "#endif\n"
     "\treturn __do_execve_file(fd, filename, argv, envp, flags);\n"
     "}\n"),
])

# filename_lookup() is static in stock fs/namei.c with no declaration;
# seria exports it under CONFIG_KSU_SUSFS and declares it in fs/internal.h
# (fs/open.c and fs/stat.c both include internal.h).
patch("fs/internal.h", [
    ("int filename_lookup(int dfd",
     "struct mount;\n"
     "struct shrink_control;\n",
     "struct mount;\n"
     "struct shrink_control;\n"
     "\n"
     "#ifdef CONFIG_KSU_SUSFS\n"
     "struct filename;\n"
     "int filename_lookup(int dfd, struct filename *name, unsigned int flags,\n"
     "\t\t    struct path *path, struct path *root);\n"
     "#endif\n"),
])

patch("fs/namei.c", [
    ("#ifndef CONFIG_KSU_SUSFS\nstatic\n#endif\nint filename_lookup",
     "static int filename_lookup(int dfd, struct filename *name, unsigned flags,\n",
     "#ifndef CONFIG_KSU_SUSFS\n"
     "static\n"
     "#endif\n"
     "int filename_lookup(int dfd, struct filename *name, unsigned flags,\n"),
])

print("bakasu hooks applied")
