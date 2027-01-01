# 07 · 修改文件清单

## 一、改动范围总表（6 个文件）

| # | 文件（相对 `01-remediation/`） | 变更类型 | 授权项 | 行数 前→后 | 字节 前→后 | SHA-256 前 | SHA-256 后 |
|---|---|---|---|---|---|---|---|
| 1 | `app.py` | 修改（tracked） | AUTH-07 | 46 → 48 | 2,108 → 2,301 | `ce53a8b0cd09c7c5ab17fa9c655467094ec5019e3462371363a1ed97a8fa4b6b` | `d20de40135479d62fa20738d4b044d56acab7fe6da97c8615a84b1ed05f4fff5` |
| 2 | `jarvis/config.py` | 修改（tracked） | AUTH-07 | 194 → 261 | 7,166 → 10,203 | `6da0e27d65b7abe2c991ce4a9954ad8cb311051b6039fb804e612f4d1e5404f9` | `3f9ba558d2c816a047e8b10b11e6c9f7ff885ca14b9aa8f0b11b1c0be2816c96` |
| 3 | `jarvis/entry.py` | 修改（tracked） | AUTH-07 | 260 → 261 | 11,191 → 11,617 | `4d237e5256312b6337f94557128a838cbb845fa052807f8ce89e014d67d64bfb` | `aa268788dd45078c3c2beaa4c8cad4df30cfe3312da0c140e1fdec1d9f6121f5` |
| 4 | `launch.pyw` | 修改（tracked） | AUTH-01 + AUTH-07 | 102 → 161 | 3,017 → 5,952 | `135bc0da226a78f2545872f429dd1f3d218867617fe582abeb34a573c4674602` | `35ac6c65144b484902a6414d09d4c531dba7a73e4433af259dcade1dae31687f` |
| 5 | `jarvis/isolation.py` | **新增**（untracked） | AUTH-07 | — → 88 | — → 3,592 | — | `da94d3d688dd2a42b80ca406c977311d3030374425e5de5275c3d2933311be09` |
| 6 | `.uishot/gate_on_verify.py` | 修改（ignored-untracked） | AUTH-02 + AUTH-07 | 328 → 484 | 13,423 → 21,085 | `6330fcec66ab02c7c0b598de1d6fbfd017d5a5e1e08e8c592d5df5f08434f56a` | `cb50e59b2120fb3138fd37bdc4dbd2e60b893ce8a72495c1e5fc06734a5742fc` |

- `git diff --numstat`：`app.py 3/1`、`jarvis/config.py 80/13`、`jarvis/entry.py 8/7`、`launch.pyw 68/9`（新增行/删除行）。
- `git diff --cached --numstat`：空（无暂存改动）。
- 基线原件保存在 `00-baseline/originals/`；整改后最终文件保存在 `00-baseline/remediated-final/`。
- 完整统一差异：`03-reports/08-MODIFIED-FILES-DIFF.patch`（29,105 B / 672 行）。

## 二、未改动但被核验的关键文件

| 文件 | SHA-256 | 说明 |
|---|---|---|
| `config.toml`（副本与源一致） | `b1cddce6ee07cc8285b3d6910ad95b65800025b437cc3dc560022f94c9761a2f` | `require_auth = false` 开发配置保留；未新增 `[isolation]` 段 |
| `jarvis/ui/index.html` | 未在修改集 | 页面标题 `<title>回声 · Digital Life OS</title>` 未改 |
| `jarvis/server/app.py` | 未在修改集 | 服务端路由/WS 契约未改 |
| `jarvis/__init__.py` | `e015cdf7…3333` | 版本字符串 `0.35.8` 未改 |

## 三、按授权项归因

| 授权项 | 文件 | 说明 |
|---|---|---|
| AUTH-07 | `jarvis/isolation.py`、`jarvis/config.py`、`jarvis/entry.py`、`app.py`、`launch.pyw`（日志隔离与 `--test-root` 透传）、`.uishot/gate_on_verify.py`（临时目录/数据目录） | 路径统一派生、规范化硬检查、越界拒绝、Profile/日志/审计隔离 |
| AUTH-01 | `launch.pyw`（`_probe` 三态探测、`_fail` headless、`main` 分流） | 单实例检测不依赖标题；`foreign` 拒绝；`PORT=8765` 不变 |
| AUTH-02 | `.uishot/gate_on_verify.py`（身份采集/打印/收口） | 工程身份头与测试执行绑定 |

## 四、打包文件位置

- 最终副本：`00-baseline/remediated-final/{app.py, jarvis/config.py, jarvis/entry.py, jarvis/isolation.py, launch.pyw, .uishot/gate_on_verify.py}`。
- 基线原件：`00-baseline/originals/{app.py, jarvis/config.py, jarvis/entry.py, launch.pyw, .uishot/gate_on_verify.py}`。
- 未将 990 MB 完整副本（含 `deliver/` 507 MB 与 `.git` 463 MB）打入交付包。
