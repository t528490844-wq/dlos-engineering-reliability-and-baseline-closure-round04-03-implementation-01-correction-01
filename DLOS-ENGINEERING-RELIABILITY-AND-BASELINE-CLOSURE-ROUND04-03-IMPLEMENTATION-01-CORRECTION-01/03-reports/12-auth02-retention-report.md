# 12 · AUTH-02 门禁工程身份头保持性报告

运行：在独立复制测试根 `E:\DLOS-IMPL01-CORR01-GATE-TEST` 执行完整门禁（`JARVIS_TEST_ROOT` + `JARVIS_GATE_IDENTITY_OUT=05-evidence/wp04-gate-identity.json`）。
结果：**rc=0，14/14 通过**，`通过 14 / 14`，`身份收口：结束时间 2027-01-01T03:52:46Z，代码快照一致=True`，临时目录已清理（存在=False）。
日志：`06-logs/wp04-gate-full.log`；身份头：`05-evidence/wp04-gate-identity.json`。

## 1. 身份头字段

| 字段 | 值 |
|---|---|
| schema | `dlos.gate.engineering-identity.v1` |
| git_head | `e0171d8d45b189ed1034cab2a69570ecee786b44` |
| branch | `master` |
| version_string | `0.35.8` |
| nearest_tag | `v0.35.8`（commit `6be35dc0552ed5daf01a59b7eec2023b00fc3d7f`，tag_equals_head=False，ahead=5） |
| workspace_clean | False |
| tracked_diff_status | dirty(8 lines)（sha256 `8f2c30545943cc3f34bc3473851ec97eaff1f98561a5c55e96a0092cf50b94d9`） |
| staged_diff_status | clean |
| untracked_file_count | 1（`['jarvis/isolation.py']`） |
| untracked_ignored_count | 59 |
| start_time_utc | 2027-01-01T03:51:26Z |
| end_time_utc | 2027-01-01T03:52:46Z |
| end_snapshot_match | **True** |
| test_code_snapshot | files=145, digest=`43addf9fa7f5d634c7366bba5413b06926e47b3a2f40262deb0f4bd19d7913b2` |
| test_config_identity | isolated=`b11067acc6456f2f95620e3d765529e5588847150a30ff85fd3608b9bcc4c8c4`, template=`b1cddce6ee07cc8285b3d6910ad95b65800025b437cc3dc560022f94c9761a2f`, require_auth=True |
| unavailable_fields | [] |

## 2. 测试代码快照

门禁采集的 `test_code_snapshot` 覆盖 145 个测试相关文件，digest `43addf9fa7f5d634c7366bba5413b06926e47b3a2f40262deb0f4bd19d7913b2`；与本次整改代码（01-remediation）对应，起止快照一致（`end_snapshot_match=True`）。

## 3. 保持性结论

- HEAD/分支/版本字符串/最近 tag 未变（HEAD 锁 `e0171d8`，未提交、未打 tag）。
- 工作区差异如实记录（tracked dirty(8 lines)、untracked 1 = `jarvis/isolation.py`、ignored 59），未掩盖。
- 隔离配置 `require_auth=true` 生效，门禁 14 项（启动未解锁拦截/建档/解锁/WS 101/链路/记忆/确认路径/锁定/重解锁等）全部通过。
- 未通过改 HTML 标题、改端口或削弱后端权限模型来通过门禁。
