# 15 · 风险与未决事项

## 1. 必须披露的残余风险

| ID | 风险 | 实证 | 缓解/状态 |
|---|---|---|---|
| R-01 | **未部署**：桌面快捷方式实际指向 `C:\Users\SHAONVDEMENG\Desktop\Jarvis\launch.pyw`（活跃源仓库，未修改）；`E:\Jarvis` 现场仍运行旧代码 | `desktop-shortcut-entry.json` | 按禁令未合并/未部署；须 Owner 批准后由 Trae/发布流程部署；**部署前不能宣称现场 AUTH-07 已关闭** |
| R-02 | 历史归档脚本 `deliver/v035/s151/evidence/data/8h/scripts/gate_on_verify.py` 直接调用 `load_config`（旧版） | grep 扫描 | 属历史证据归档，非当前启动入口；不得执行；如需清理/加保护须 Owner 授权 |
| R-03 | ACL 对所有者/管理员可改 DACL 绕过 | 专用对象 `owner_remove_acl_then_write` 成功 | 固有限局；管理员本身可信边界；已在 06 号报告披露 |
| R-04 | 带 SeBackup/SeRestore 且使用 `FILE_FLAG_BACKUP_SEMANTICS` 的进程可绕过 ACL | 专用对象未剥离成功、剥离后 winerror=5 | 启动/门禁/测试子进程须先 `disable_elevated_file_privileges()`；已内建于 `pure_preflight()` 测试模式 |
| R-05 | ACL 仅覆盖 22 个已登记正式共享对象 | `wp02-acl-applied.json` | 新增共享对象须同步登记；不能外推为“整个正式目录只读” |
| R-06 | 预检后路径替换 TOCTOU：句柄仅覆盖进程生命周期，关闭句柄后仍有理论窗口 | W-09/B-16/C-08 | 目录固定 + 身份复核 + 测试根独立副本 + ACL 纵深；未宣称完全消除 |
| R-07 | 独立复现等级为同机独立目录/独立进程 | `independent-reproduction.json` | 非跨机器/跨环境复现；跨环境复现未执行（NOT_EXECUTED） |
| R-08 | 旧测试根 `E:\DLOS-IMPL01-GATE-TEST` 目录本身仍保留（硬链接已清除，nlink=1） | `wp02-recycle-hardlink-cleanup.json` | 旧根非本轮交付物；其内无硬链接指向正式对象；未做宽泛删除 |
| R-09 | 独立只读运行环境（路线 C）未实施 | `wp02-route-evaluation.json` | 列为后续加固备选（NOT_EXECUTED） |
| R-10 | 正式 `models`/`runtime` 的 DACL 被修改（文件字节未变） | `wp02-acl-applied.json`、`wp05-formal-protection-final.json` | 已备份 SDDL 并完成回滚→重施加演练；若 Owner 要求恢复原状可执行 `rollback_acl.py` |

## 2. 未决事项（待 GPT 独立复审 / Owner 裁定）

1. 是否批准将本包部署到现场入口（桌面快捷方式 / 源仓库合并 / `E:\Jarvis` 运行时替换）；本包不自行合并主分支、不部署、不提交 commit/tag。
2. 是否保留正式目录 ACL Deny 作为长期纵深防御，或回滚 ACL 仅保留独立复制路线。
3. 是否清理旧测试根 `E:\DLOS-IMPL01-GATE-TEST` 及历史归档脚本（需 Owner 明确授权，本轮未动）。
4. 是否需要跨机器/跨环境复现（本轮仅同机独立目录）。
5. 历史归档脚本是否纳入后续入口治理范围。

## 3. 明确未执行（禁止事项核对）

- 未修改生产主分支；未在 `E:\Jarvis` 直接整改；未修改用户正式数据文件字节；未删改历史审计记录。
- 未启动 8 小时稳定性测试；未修改权限模型/模型网关/WebSocket 契约；未启用 ComfyUI/自学习/L4；未扩展为完整产品重构；未触碰 GLM 研究目录；未覆盖历史交付包；未清理无关文件；未启动 AUTH-03～08 其他未授权任务。
