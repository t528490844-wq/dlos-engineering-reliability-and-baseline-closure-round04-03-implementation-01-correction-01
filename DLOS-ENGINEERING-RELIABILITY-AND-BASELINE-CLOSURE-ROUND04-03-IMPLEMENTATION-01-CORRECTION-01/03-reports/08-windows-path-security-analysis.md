# 08 · Windows 路径安全分析与绕过防护

## 1. 边界判据（非字符串前缀）

`jarvis/isolation.py`：
- `normalize(value)` = `Path(expandvars(expanduser(str(value)))).resolve(strict=False)`；
- `is_within(child, parent)`：规范化后 `c == p or c.is_relative_to(p)`，绝不做字符串前缀比较（避免 `E:\Jarvis2` 被误判在 `E:\Jarvis` 内）；
- 测试根与正式根 `E:\Jarvis` 关系拒绝：相等、测试根在正式根内、正式根在测试根内（父目录/盘根 `E:\`）、任何 planned/extra 路径与正式根相交。

## 2. 路径语法拒绝（`_path_syntax_violations`）

| 类别 | 示例 | 结果 |
|---|---|---|
| NUL 字节 | 含 `\x00` | REJECTED |
| UNC/网络路径 | `\\127.0.0.1\c$\Jarvis` | REJECTED（`UNC/network path rejected`） |
| 驱动器相对路径 | `E:DLOS-...` | REJECTED |
| 组件尾随空格/点 | `...NO `、`...DOT.` | REJECTED（保留原始值，不 strip） |
| 保留设备名 | `E:\DLOS-...\CON` | REJECTED（`reserved device name rejected: 'CON'`） |
| 空路径 | `""` | 生产模式（未激活）或拒绝 |
| 相对路径穿越 | `..\Jarvis`（cwd=`E:\DLOS-CORR01-WP03-CWD`） | 规范化后 = `E:\Jarvis` → REJECTED |
| 正式根交叉 | `E:\Jarvis\..\Jarvis\sub` | REJECTED |
| 跨卷 data_dir | test_root=`E:\...`，data_dir=`C:\...` | REJECTED（`outside test_root`） |

## 3. 重解析点策略：一律拒绝

`find_reparse_components(value)` 对词法路径与规范化路径逐段 `os.lstat`，命中 `S_ISLNK` 或 `st_file_attributes & FILE_ATTRIBUTE_REPARSE_POINT (0x400)` 即拒绝；覆盖测试根路径链、所有 planned 路径（除 audit 文件本身，其父目录参与）与 extra 路径。
实测（`wp01-path-matrix.json`、`wp03-negative-tests.json`）：
- `_winapi.CreateJunction(E:\Jarvis, E:\DLOS-CORR01-WP01-LINK\j_formal)` → REJECTED（同时因解析目标为正式根）；正式目录零写入。
- `os.symlink(E:\Jarvis, ...\s_formal)` → REJECTED；正式目录零写入。
- 未处理的 reparse 类型（如挂载点/云文件占位）同样被 `FILE_ATTRIBUTE_REPARSE_POINT` 位覆盖；策略是拒绝而非解析后放行。

## 4. 预检后路径替换竞态（TOCTOU）

- `DirectoryGuard`：对测试根及全部可写目录用 `CreateFileW(FILE_LIST_DIRECTORY|FILE_READ_ATTRIBUTES, share=READ|WRITE, FILE_FLAG_BACKUP_SEMANTICS)` 打开目录句柄，**故意不带 `FILE_SHARE_DELETE`**，从而阻止目录被重命名/删除/替换；同时记录 `(st_dev, st_ino)` 身份，`verify()` 可检出身份变化。
- 实测：持有句柄时外部 `os.rename` 失败 `PermissionError [WinError 32]`；关闭句柄后替换目录，`verify()` 返回 `identity changed ... ino -> ...`（WP01 W-09、WP03 B-16/C-08）。
- `entry.py` 在 `load_config` 后调用 `active_guard().verify()`，失败即抛 `IsolationError`；`initialize_test_paths` 创建目录后再次 `pure_preflight` 复核重解析点与边界。
- **残余风险**：句柄只在进程生命周期内有效（进程退出即释放）；关闭句柄到复核之间存在理论窗口；`DirectoryGuard` 不阻止对已存在文件的写入（由测试根独立副本 + 正式对象 ACL 保护覆盖）。未宣称完全消除 TOCTOU。

## 5. 权限验证（纯只读）

`can_write_directory(path)` 用 `CreateFileW(FILE_ADD_FILE|FILE_ADD_SUBDIRECTORY, OPEN_EXISTING, FILE_FLAG_BACKUP_SEMANTICS)` 打开目录并立即关闭（不创建任何文件/目录）；对不存在目标取最近存在祖先；文件型目标（audit/tmp config）以父目录为锚点。无权限测试根（ACL deny add file）在创建前被拒绝（winerror=5，child 未创建）。
