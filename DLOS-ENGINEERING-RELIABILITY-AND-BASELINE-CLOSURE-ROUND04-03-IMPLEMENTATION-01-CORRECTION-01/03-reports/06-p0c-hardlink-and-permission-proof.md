# 06 · P0-C：硬链接与共享文件的操作系统级写保护证明

## 1. 问题与目标

IMPLEMENTATION-01 的测试根 `E:\DLOS-IMPL01-GATE-TEST` 通过硬链接与正式 `E:\Jarvis` 共享 21 个对象（模型 `Qwen3-8B-Q4_K_M.gguf` 5,027,783,488 B + 20 个 runtime 文件）。硬链接共享同一文件对象，不构成只读保护；测试进程可通过任一链接路径改写正式对象。

## 2. 已执行的整改

### 2.1 消除硬链接（路线 A：独立复制）

- 盘点：`wp02-hardlink-inventory-before.json` 记录正式 21 / 旧测试根 21 个硬链接。
- 清除旧测试根硬链接：21/21 经环境 safe-delete 进入回收站（正式对象 `nlink` 仍为 2）；随后 `wp02_cleanup_recycle_links.py` 按 `(st_dev, st_ino)` 精确匹配回收站 `$R*` 链接并 `DeleteFileW` 删除，同时删除对应 `$I*` 元数据：`removed recycle hardlinks: 21 meta: 21 still nlink>1: 0`（`wp02-recycle-hardlink-cleanup.json`）。
- 新建独立复制测试根 `E:\DLOS-IMPL01-CORR01-GATE-TEST`：21 文件 / 5,092,365,695 B，复制耗时 213.89 s（约 23.8 MB/s），逐文件 SHA-256 与正式一致，`nlink=1`，inode 不同（`wp02-test-root-copy.json`）。
- 测试根复核（`wp02-test-root-verify.json`）：21 个预期文件齐全、无缺失、硬链接 0、重解析点 0、小文件 SHA 无不一致；额外文件仅 `runtime/llama-server.log`（测试根内运行期日志，非硬链接）。

### 2.2 OS 级 ACL 写保护（路线 B，纵深防御）

- 目标 22 个：`E:\Jarvis\models`（mask `0x10046`, inherit=True，模型文件继承显式 Deny `(D;ID;DCLCDTSD;;;SID)`）、`E:\Jarvis\runtime`（`0x10040`, inherit=False）、20 个 runtime 文件（`0x10006`, inherit=False）。备份原始 SDDL 于 `04-rollback/acl-backup/formal-acl-before.json`（64 个候选目标）。
- 关键实现：`jarvis.isolation.disable_elevated_file_privileges()` 通过 `AdjustTokenPrivileges(SE_PRIVILEGE_REMOVED)` 移除 `SeBackupPrivilege`、`SeRestorePrivilege`、`SeTakeOwnershipPrivilege`；`pure_preflight()` 测试模式自动调用。未剥离时带 `FILE_FLAG_BACKUP_SEMANTICS` 的写可绕过 ACL（实测成功），剥离后 winerror=5。
- 掩码说明：SDDL 简写 `(W,D)`/`(WD,AD,D)` 含 `SYNCHRONIZE` 会连读也拒绝；改用不带 `SYNCHRONIZE` 的 `0x10046/0x10040/0x10006`，读取成功、写/删被拒。

### 2.3 实际写入阻断测试（`02-tests/test_wp02_write_block.py`，20/20 PASS）

- 仅在专用可销毁对象 `E:\DLOS-CORR01-WP02-DEDICATED` 做破坏性操作（1 MB 文件 + 硬链接别名 + 受保护目录/子文件；施加同类 ACL；每次操作在独立子进程、先剥离特权）。13 项操作全部被权限层阻止且 SHA 不变、nlink=2：
  - 覆盖（原路径/硬链接别名）、新建写句柄覆盖别名、追加、截断、重命名、替换链接目标、Win32 `DeleteFileW`（原路径/别名）、`os.remove`（环境 safe-delete 失败关闭）、目录内新建文件、删除/重命名目录子文件。
- 控制组：移除 Deny ACE 后同一子进程同一覆盖操作立即成功且 SHA 改变 → 证明阻断来自 ACL 权限层，不是代码未执行到写入。
- 残余风险演示（专用对象）：未剥离特权 + 备份语义写成功；剥离后 winerror=5。所有者改 DACL 后写入成功（ACL 固有限局）。
- 正式对象探测（只打开即关，不写任何字节）：模型 + `llama-server.exe` + `llama.dll` + `backend-manifest.json` 共 4 项，`GENERIC_WRITE` 与 `DELETE` 打开均 winerror=5，stat 与 SHA（小文件）前后一致（4/4）。

## 3. 路线评估（`wp02-route-evaluation.json`）

| 路线 | 磁盘 | 复制耗时 | 哈希一致 | 性能 | 结论 |
|---|---|---|---|---|---|
| A 独立复制 | 5.09 GB | 213.89 s | 21/21 一致 | 同盘读取无差异；一次性复制成本 | **采用（测试根）** |
| B ACL | 0 | 0 | 不改文件字节 | 可忽略 | **采用（纵深防御，非唯一只读证明）** |
| C 独立只读运行环境 | 0 | — | — | 需建账户/挂载卷 | 本轮未实施（超出授权），列为后续备选 |

最终路线：**A + B 组合**，C 记为 `NOT_EXECUTED` 备选。

## 4. 局限（必须随结论披露）

1. 对象所有者/管理员可修改 DACL 绕过（专用对象实测成功）。
2. 带 SeBackup/SeRestore 且使用备份语义的进程可绕过（专用对象实测成功）；因此启动/门禁/测试子进程必须先剥离特权。
3. ACL 仅覆盖 22 个已登记正式目标；新增共享对象需重新登记。
4. 未以“只读属性、哈希未变、日志无写入、人工保证”作为保护证明。
