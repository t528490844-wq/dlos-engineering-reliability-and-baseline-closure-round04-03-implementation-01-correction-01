# 17 · Owner 授权使用记录

## 一、授权来源

- Owner 正式批准的本轮任务书：**DLOS 工程可靠性与基线闭环 ROUND04-03 第一批有限整改实施**
- 授权范围：**仅 AUTH-07、AUTH-01、AUTH-02**
- 执行顺序：**AUTH-07 → AUTH-01 → AUTH-02 → 综合回归 → 交付审查**
- 授权性质：仅在独立整改工作区内实施上述三项整改；不授权合并主分支、生产部署、启用未授权能力。

## 二、逐项授权使用台账

| 授权项 | 批准内容 | 实际使用（文件/动作） | 是否超出范围 | 状态 |
|---|---|---|---|---|
| AUTH-07 | 测试环境数据与运行目录隔离（最高优先级，顺序第一） | 新增 `jarvis/isolation.py`；修改 `jarvis/config.py`、`jarvis/entry.py`、`app.py`、`launch.pyw`（日志隔离/透传）、`.uishot/gate_on_verify.py`（临时/数据目录）；新增 `02-tests/test_auth07_isolation.py`；17 项测试；正式目录前后快照与历史审计保护记录 | 否 | PASS |
| AUTH-01 | 启动器单实例检测修复（顺序第二） | 修改 `launch.pyw`（`_probe` 三态探测、`_fail` headless、`main` 分流）；新增 `02-tests/test_auth01_single_instance.py`；10 项测试（三轮重复启动、关闭重启、强杀恢复、外来服务拒绝、标题无关） | 否（未改页面标题、端口、WS 契约） | PASS |
| AUTH-02 | 正式门禁工程身份头修复（顺序第三） | 修改 `.uishot/gate_on_verify.py`（`capture_engineering_identity`/`print_identity`/`finalize_identity`/`code_snapshot` 等）；新增 `02-tests/test_auth02_gate_identity.py`；10 项测试；真实门禁 14/14（两次运行） | 否（14 个 `@case` 断言与 `FINAL_TAG` 未改） | PASS |
| 综合回归 | 三项通过后执行一次有限综合回归（仅 5 项范围） | 新增 `02-tests/test_integrated_regression.py`；8 项检查；含真实门禁 14/14 | 否（未扩大为完整产品回归，未执行长稳） | PASS |
| 回滚 | 每个授权项提供独立回滚方案并验证 | `02-tests/test_rollback.py`；逆序回滚 + 前向恢复；`evidence/rollback-verification.json` `all_ok=true` | 否 | PASS |

## 三、未授权事项（未触碰）

| 授权项/能力 | 本轮状态 | 核验 |
|---|---|---|
| AUTH-03 长时稳定性测试 | 未执行 | 未运行 8 小时或 3×8 小时周期；综合回归范围声明排除 |
| AUTH-04A/B/C L4 `purge()` 授权/修改/接入 | 未实施 | `jarvis/` 改动仅涉及 config/entry/isolation；未改权限模型/`purge()` |
| AUTH-05 ComfyUI 安全修复 | 未实施 | 未改 `comfy.py`；`comfyui_enabled=false` 保持 |
| AUTH-06 正式认证配置切换 | 未实施 | `config.toml` SHA 未变，`require_auth = false` 保留；门禁仅用隔离临时配置 |
| AUTH-08 历史审计链修复 | 未实施 | `E:\Jarvis\data\audit.jsonl` SHA `8f196894…a970` 未变；未重写/重签/删除 |
| 修改生产身份规则 / 权限模型 / 模型网关 / WebSocket 契约 | 未实施 | `jarvis/entry.py` diff 不涉 WS/端口；`jarvis/server/app.py` 未改 |
| 接入 ComfyUI / 启用自学习 / 启用 L4 | 未实施 | 相关开关未改 |
| 将整改包合并到主分支 | 未实施 | 源仓库 `git diff` 0 B、`git diff --cached` 0 B；副本 `git diff --cached` 为空 |
| 生产部署 | 未实施 | 未上传、未发布、未部署任何站点或服务 |

## 四、边界遵守声明

- 所有修改仅发生在独立整改工作区 `01-remediation/`（及其测试/证据目录）；源仓库 `Jarvis` 与正式目录 `E:\Jarvis` 全程只读，收尾复核零变化。
- 原始冻结包 `ROUND04-03` 与历史交付未被修改。
- 未修改与三项授权无关的生产代码；未改变任何安全开关默认值。
- 遇到需要扩大授权的事项（如门禁脚本被 `.gitignore` 忽略、单授权回滚的文件级耦合）均登记在 `14-RISKS-AND-OPEN-ISSUES.md`，未自行扩大修改范围。
- 本轮交付即停，等待 GPT 独立复审与 Owner 后续裁定。
