# 13 · 限定综合回归报告

范围严格限定为任务书要求的 5 项交互（另加 1 项静态契约检查），不扩大为完整产品回归，不运行 8 小时或更长稳定性测试，不启用 L4/ComfyUI/自学习。

| 项 | 通过 | 摘要 |
|---|---|---|
| R1_AUTH07_startup_preflight | True | {"formal_root_rc": 4, "formal_reject_tail": ["  - audit: E:\\Jarvis\\data\\audit.jsonl intersects prod_root E:\\Jarvis", "  - models: no write permission on existing ancestor E:\\Jarvis\\models (winerror=5)"], "valid_root_up": true, "ready_s": 5.24} |
| R2_AUTH07_write_protection | True | {"formal_model_write_open_winerror": 5, "privilege_drop": {"dropped": ["SeBackupPrivilege", "SeRestorePrivilege", "SeTakeOwnershipPrivilege"], "not_present": [], "errors": [], "available": true}, "test_root_write_ok": true} |
| R3_AUTH01_single_instance | True | {"second_launch_rc": 0, "elapsed_s": 0.23, "first_still_running": true} |
| R4_AUTH02_identity_header | True | {"gate_identity_ok": true, "end_snapshot_match": true, "start_time_utc": "2027-01-01T03:51:26Z", "end_time_utc": "2027-01-01T03:52:46Z", "test_code_snapshot": {"file_count": 145, "digest_sha256": "43addf9fa7f5d634c7366bba5413b06926e47b3a2f40262deb0f4bd19d7913b |
| R5_interaction_four_way | True | {"launch_formal_reject_rc": 4, "gate_formal_reject_rc": 2, "formal_write_open_winerror": 5, "second_launch_rc": 0, "server_still_running_before_shutdown": true, "formal_unchanged": true} |
| R6_contract_unchanged_static | True | {"git_diff_name_only": ["app.py", "core_main.py", "inference_main.py", "jarvis/cli.py", "jarvis/config.py", "jarvis/entry.py", "jarvis/supervisor.py", "launch.pyw"], "forbidden_touched": [], "port_8765": true, "no_html_title_detection": true} |

## 说明

- **R1 AUTH-07 启动前隔离**：`launch.pyw` 对正式根 rc=4 拒绝；合法测试根正常启动。
- **R2 AUTH-07 文件系统写保护**：服务运行中，剥离特权后对正式模型 `GENERIC_WRITE` 打开 winerror=5；测试根内写入成功。
- **R3 AUTH-01 单实例**：运行中二次启动 rc=0（约 0.23 s），首实例保持运行。
- **R4 AUTH-02 身份头**：门禁身份头完整（`end_snapshot_match=True`、代码快照 145 文件、配置 require_auth=true），运行中 `/api/auth/status` 身份键完整。
- **R5 四者交互**：运行中同时满足：launch 拒绝正式根 rc=4、gate 拒绝正式根 rc=2、正式模型写打开 winerror=5、二次启动 rc=0、首实例仍在运行；关闭后正式目录前后一致。
- **R6 静态契约**：`git diff --name-only` 仅 8 个 tracked 文件，均不涉及 `jarvis/server/`、`jarvis/security/`、`jarvis/ui/`、`jarvis/net.py`、`jarvis/contracts.py`；`PORT = 8765` 未变；无 HTML 标题检测。
