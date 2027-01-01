# 16 · 可复现运行说明

## 一、环境要求

- Windows（`launch.pyw` 使用 `ctypes.windll`、桌面球为 Windows 路径；本轮只在 Windows 验证）
- Python 3.13.14（`-X utf8`）；依赖目录 `E:\0\pydeps`（cp313 ABI）
- Git（用于基线副本身份采集与差异复核）
- 源仓库：`C:\Users\SHAONVDEMENG\Desktop\Jarvis`（`master @ e0171d8d45b189ed1034cab2a69570ecee786b44`）
- 正式数据根：`E:\Jarvis`（复现测试时全程只读对照）

## 二、重建独立整改副本（不修改源仓库）

```bash
BASE="C:/Users/SHAONVDEMENG/Desktop/DLOS-ENGINEERING-RELIABILITY-AND-BASELINE-CLOSURE-ROUND04-03-IMPLEMENTATION-01"
mkdir -p "$BASE/01-remediation"
git -C "C:/Users/SHAONVDEMENG/Desktop/Jarvis" archive --format=tar HEAD | tar -xf - -C "$BASE/01-remediation"
# 复制被 .gitignore 忽略的门禁原件
mkdir -p "$BASE/01-remediation/.uishot"
cp "C:/Users/SHAONVDEMENG/Desktop/Jarvis/.uishot/gate_on_verify.py" "$BASE/01-remediation/.uishot/gate_on_verify.py"
# 方式 A：直接覆盖为整改后最终文件（本包已提供）
cp -r "$BASE/00-baseline/remediated-final/." "$BASE/01-remediation/"
# 方式 B：从原件应用统一补丁
#   patch -p1 -d "$BASE/01-remediation" < "$BASE/03-reports/08-MODIFIED-FILES-DIFF.patch"
# 复制 .git 元数据（仅用于在副本内采集身份；不要复制 .git 到包内）
cp -r "C:/Users/SHAONVDEMENG/Desktop/Jarvis/.git" "$BASE/01-remediation/.git"
git -C "$BASE/01-remediation" rev-parse HEAD   # 期望 e0171d8d45b189ed1034cab2a69570ecee786b44
```

> 注意：复制 `.git` 后 `git status --porcelain` 可能出现 158 个内容未变文件的 stat 缓存失真 ` M`；以 `git diff --name-only` / `git diff --numstat` 为准（应只列 4 个 tracked 文件）。

## 三、重建门禁测试根 `E:\DLOS-IMPL01-GATE-TEST`

门禁需要真实模型与运行时；本轮以只读硬链接共享正式文件，不复制 5 GB 模型：

```bash
mkdir -p /e/DLOS-IMPL01-GATE-TEST/models /e/DLOS-IMPL01-GATE-TEST/runtime
# 模型硬链接（同卷 NTFS 硬链接，不占额外空间；若跨卷则复制）
cmd //c mklink //H "E:\DLOS-IMPL01-GATE-TEST\models\Qwen3-8B-Q4_K_M.gguf" "E:\Jarvis\models\Qwen3-8B-Q4_K_M.gguf"
# runtime 文件硬链接，但 .log 用空文件副本，避免写入正式 runtime
for f in /e/Jarvis/runtime/*; do
  n=$(basename "$f")
  case "$n" in
    *.log) : > "/e/DLOS-IMPL01-GATE-TEST/runtime/$n" ;;
    *) cmd //c mklink //H "E:\DLOS-IMPL01-GATE-TEST\runtime\\$n" "E:\\Jarvis\\runtime\\$n" ;;
  esac
done
```

- 测试根下的 `data/`、`logs/`、`browser-profile/`、`cache/`、`outputs/`、`tmp/` 由程序自动创建；每次门禁运行使用 `tmp/jarvis-gateon-*` 并在结束时清理。
- 若没有模型硬链接，也可跳过门禁 G-08/R-05，仅运行不需要模型的 AUTH-07/AUTH-01 套件与 AUTH-02 的 G-01～G-07、G-09、G-10。

## 四、运行测试（按顺序）

```bash
cd "$BASE"
python -X utf8 02-tests/test_auth07_isolation.py       # 期望 17/17, all_ok=true
python -X utf8 02-tests/test_auth01_single_instance.py # 期望 10/10, all_ok=true（占用端口 8765，先确认空闲）
python -X utf8 02-tests/test_auth02_gate_identity.py   # 期望 10/10；内含真实门禁 14/14
python -X utf8 02-tests/test_rollback.py               # 期望 all_ok=true（会重写 evidence/rollback-verification.json）
python -X utf8 02-tests/test_integrated_regression.py  # 期望 8/8；内含真实门禁 14/14
```

- 运行前确认 8765 端口空闲（`netstat -ano | findstr :8765` 无 LISTENING）。
- 每次运行会覆盖 `evidence/*-test-results.json` 与对应日志；如需保留多次运行记录，请先按时间戳归档。
- 测试脚本使用 `sys.executable` 启动子进程；请用 Python 3.13.14 运行。

## 五、独立复核交付包

```bash
cd <解压后的包根>
sha256sum -c SHA256SUMS.txt
sha256sum <包外>/PACKAGE.zip   # 对照 04-archive/PACKAGE.zip.sha256
# 逐文件对照 00-baseline/remediated-final 与 SHA 清单
```

## 六、清理（复现后）

- 删除测试产生的 `02-tests/test-root-*`、`02-tests/integrated-test-root`、`E:\DLOS-IMPL01-GATE-TEST`（含硬链接；不会删除正式源文件，但删除硬链接前确认未误写）。
- 不得删除或修改 `E:\Jarvis\{data,browser-profile,runtime}` 与源仓库 `Jarvis`。
- 本包不包含测试根运行产物；清理不影响包完整性。

## 七、限制

- 同机、同 Python/依赖 ABI 复现；不宣称跨环境复现。
- 不执行 8 小时/3×8 小时长稳；不执行全量产品回归。
