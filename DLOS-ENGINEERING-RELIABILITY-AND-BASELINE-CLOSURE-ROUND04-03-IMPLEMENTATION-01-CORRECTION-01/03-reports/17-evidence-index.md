# 17 · 证据索引

机器可读索引：`05-evidence/INDEX.json`（schema `dlos.corr01.evidence-index.v1`，生成于 2027-01-01T04:03:48Z）。
统计：证据 34 项、日志 17 项、测试脚本 7 个。

## 1. 证据与日志

| 路径 | 类型 | 字节 | SHA-256 | 说明 |
|---|---|---|---|---|
| `05-evidence/archive-verification.json` | evidence | 773 | `745c1b37c91cf49a87e436dff9e901a7de9759ea82a1b481bc347a77152a3d44` | 归档 ZIP 独立解压逐件复验（归档后产物） |
| `05-evidence/desktop-shortcut-entry.json` | evidence | 787 | `70e90626fd41deeb3eb60959b07a7893c95bb88116771ec97950d412b5ece08d` | 桌面快捷方式实际入口解析与部署状态 |
| `05-evidence/formal-root-after.json` | evidence | 301097 | `c1478b8fb128c178dfb665663041b3655dda0c8917b79bb218da5b74cfb7d9f8` | 正式目录 E:\Jarvis 收口全量文件指纹 |
| `05-evidence/formal-root-before.json` | evidence | 301097 | `02476da0af5fc7111864784bcde1869cc89086f0739e02287c71246c987873d4` | 正式目录 E:\Jarvis 全量文件指纹基线（1,511 文件） |
| `05-evidence/gate-smoke-identity.json` | evidence | 1874 | `0a667e038f29783a2525daf243a62fc4b450f055c958cf254356551f31f8e547` | 门禁冒烟身份头 |
| `05-evidence/independent-reproduction.json` | evidence | 2610 | `76ebc9713f3e1dae3967e4c92caf19e3fe7a81b72912cb16cc32dc38d47bb9a8` | 独立目录独立进程复现（同机等级） |
| `05-evidence/prior-git-state.json` | evidence | 777120 | `733c86b4ea7be4e7a1e760a4dca86c3818a7fdfbf3f1182e99767bb1e811ea13` | 整改前 Git 状态（前置交付/冻结副本） |
| `05-evidence/remediation-git-state-final.json` | evidence | 961 | `14151d7ed52a59993cc5c6a85d2cd053603654cf2192a5810d228a9c59aa51e4` | 整改仓库 Git 终态（HEAD/分支/diff/untracked） |
| `05-evidence/rollback-acl-reapplied.json` | evidence | 7924 | `a3c4fd1c2ac4f9e530cc4b1d64a31ab4f9962735d9bebf7f4593fa9925ae5a00` | ACL 重施加后 22 目标 SDDL 记录 |
| `05-evidence/rollback-acl-restored.json` | evidence | 8409 | `b39eb4c44c2bf8d37b974e15bc652c234210079b74730a44faed85975e6071ea` | ACL 回滚后 22 目标 SDDL 恢复记录 |
| `05-evidence/rollback-drill.json` | evidence | 3431 | `9e99cf69f68d5538c442f3f7770a6d8fb260a59dbc67a6052d08c043cf905ef4` | 回滚演练（代码/版本不匹配/ACL 回滚→重施加） |
| `05-evidence/wp01-entry-inventory.json` | evidence | 2751 | `c1d67e36eb6a9448302887f9ed3cea526cc8060015bffbbe6b310e57e6bf0261` | WP01 全启动入口清单与预检/首次写入行号 |
| `05-evidence/wp01-gate-preflight-reject.json` | evidence | 1088 | `f5607cbaf0a96aa38244a2d52f39dfafa04b75bf4bbcfeec6541be07f82b573e` | WP01 门禁非法/缺失测试根拒绝 |
| `05-evidence/wp01-launch-invalid-roots.json` | evidence | 2404 | `e40ae4fce399641d12becadd99d310e89e7963c3e4314dda308e09dca67f8e0d` | WP01 launch.pyw 非法测试根 8 例 |
| `05-evidence/wp01-other-entries-reject.json` | evidence | 1720 | `739cd7b455efd23a73fe7bf6d3ba3916983e5a2abacdb0a7adeea77d7670463e` | WP01 其他入口非法测试根拒绝 |
| `05-evidence/wp01-path-matrix.json` | evidence | 5862 | `a571acb9e628b069d719c4f455e161b1f145420583cc9617723e9a8147d62a34` | WP01 路径矩阵 20 例（含 junction/symlink 拒绝） |
| `05-evidence/wp01-test-results.json` | evidence | 14817 | `3d94eb46e2a54a4ed9059667b80442a3c8306db1386efa7d5541c2a73bd526ff` | WP01 验证套件结果（58/58） |
| `05-evidence/wp02-acl-applied.json` | evidence | 7135 | `0c06a6ac09206131326373898d971bb38a62f377714b40ac38a3397727ca8a67` | WP02 正式共享对象 22 目标 ACL Deny 施加记录 |
| `05-evidence/wp02-formal-access-probe.json` | evidence | 2618 | `028b2d27a9e7f8f0c82decbe55a9136a91420206dd4cd6d35e6b020da95b2570` | WP02 正式对象只读访问探测（写/删被拒 winerror=5） |
| `05-evidence/wp02-formal-light-after.json` | evidence | 470 | `19b5d6364ca373f1e51a4dfaceca26f7877f1779f36756d387fbb2f4886150cb` | WP02 正式目录轻量复核 |
| `05-evidence/wp02-hardlink-cleanup.json` | evidence | 10881 | `22507175cbb42d3804d5c406c68b4ab220e2bc56d869935472b32643f5e4836e` | WP02 旧测试根硬链接清除记录 |
| `05-evidence/wp02-hardlink-inventory-before.json` | evidence | 9659 | `c6d727f290da86ec63bb5eb1bd5cdef65884859e6278e4dcdaf0085a6f295f37` | WP02 硬链接盘点（正式/旧测试根各 21） |
| `05-evidence/wp02-recycle-hardlink-cleanup.json` | evidence | 9238 | `3c7165f9e841cdc705c940ff389bc418fba0dac2ea3d0255b4e9f92bd91a6284` | WP02 回收站硬链接精确清理记录 |
| `05-evidence/wp02-route-evaluation.json` | evidence | 3429 | `5242fb08b39b32575fab2cf3175d4157830c8a368d5f7baad830bcbd8de6167a` | WP02 路线 A/B/C 评估与残余风险 |
| `05-evidence/wp02-test-root-copy.json` | evidence | 9195 | `5d2c866bee508313e1caf7abf2de46efd41f872bdb297c06c536e1c196cedd18` | WP02 独立复制测试根 21 文件 SHA 与耗时 |
| `05-evidence/wp02-test-root-verify.json` | evidence | 1219 | `b42bbcb9430d035b7b442466074b873462a3ec6cc881d431004104481a44b2d1` | WP02 新测试根复核（无硬链接/无重解析点/SHA 一致） |
| `05-evidence/wp02-write-block-tests.json` | evidence | 36541 | `6f0b382b13c9ca8fa9e36f71333e0fe2fbdf3bbacd747366c3c2223882c06422` | WP02 写入阻断测试 20/20（专用对象 + 正式探测） |
| `05-evidence/wp02_acl.py` | evidence | 5816 | `f407d4794086ed9f4f2c8a39cadc82904a860af1a88c6deba5166d7509794735` | Win32 安全描述符 DACL 读写工具（WP02 使用） |
| `05-evidence/wp02_cleanup_recycle_links.py` | evidence | 3917 | `a9c9ed14d08bc3535e3dee9cfd7b47ceec19177b067692b9cc20c11c34ee8fbc` | WP02 回收站硬链接精确清理脚本 |
| `05-evidence/wp02_setup.py` | evidence | 12777 | `9e4c001b2f7bc285ad4b2521668741af99e19a17e40f1190649d5ebaa3394b29` | WP02 主流程：硬链接盘点/独立复制/ACL 施加/访问探测 |
| `05-evidence/wp03-negative-tests.json` | evidence | 53564 | `26fd2fc6cf2ef5b7d5dc9977d011d9e3bd0cc2cb234f24b3ae860f68232c75e1` | WP03 负面测试与故障注入 31/31 及正式目录前后保护 |
| `05-evidence/wp04-auth01-regression.json` | evidence | 35544 | `666aa575165c5a8eecbac81a2025cba98f8d0984e24e9b9cff188943c025579f` | WP04 AUTH-01 保持性 9/9 + 限定综合回归 6/6 |
| `05-evidence/wp04-gate-identity.json` | evidence | 2326 | `bbfa522d6541b3b635f9083d8ff2f7d684ec58da5842b41ef3c3083aa58b7558` | WP04 完整门禁工程身份头（AUTH-02） |
| `05-evidence/wp05-formal-protection-final.json` | evidence | 1161 | `a096b8b292e31997e1e897dfe92c1db45f7386e6a51572063111aa2435958904` | 收口：正式目录全量比对/审计/ACL 终验 |
| `06-logs/build-archive.out` | log | 0 | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` | log: build-archive.out |
| `06-logs/formal-final-verify.out` | log | 457 | `6fc2538d56cdab36cc250e23e45ff94b99006e6da6874fe595696917c5517c0f` | 正式目录全量终验输出 |
| `06-logs/gate-smoke.log` | log | 5978 | `02987242d4517b05c601ffdcb7d6c44d3142d9af514906e5bc08f78a38c8a0df` | 门禁冒烟日志 |
| `06-logs/repro-run.out` | log | 79 | `310db9fde34837d2eb38911c96c9f54f9f409bc5c751c436806c231c17147bac` | 独立复现运行输出 |
| `06-logs/rollback-acl-restore.log` | log | 1287 | `780d16bd41e77205cb2b6ff945db5070cb34945b99c7859c31d07e2620e64e03` | ACL 回滚日志 |
| `06-logs/rollback-code-drill.log` | log | 5987 | `0a6419d083ac3776b25864a5783845472466974df46c714abdf5335ac89c0270` | 代码回滚演练日志（含回滚后 SHA 复核） |
| `06-logs/rollback-code-mismatch-drill.log` | log | 636 | `64e1025d754e89cae510aed7415e9f66be924a7ca641836a68b9a6d976cc8f22` | 版本不匹配负向回滚演练日志 |
| `06-logs/wp01-gate-nomodel.log` | log | 2540 | `1f95274b386a7908c58a87b5f7b4313a478e27e62c23f033e4778227694d6ec3` | WP01 门禁空测试根（无模型）失败清理日志 |
| `06-logs/wp01-launch-valid.log` | log | 1270 | `8f130703d4eeee77879038cc1ce6a54d8cd95a70a64f84dd945ff8f5384c47ac` | WP01 launch.pyw 合法测试根启动日志 |
| `06-logs/wp01-test.out` | log | 8859 | `1fb2944e3b37a62950069f3a25c51c73f0ee4ecc588276c677217cf3ba5e0857` | WP01 验证套件原始输出（58/58） |
| `06-logs/wp02-write-block-run.out` | log | 5178 | `96e2ee341a673adc587856ba7e20d0fe90c7e9ccfa8d681e60876777c3cf948a` | WP02 写入阻断测试完整输出 |
| `06-logs/wp02-write-block.out` | log | 5178 | `96e2ee341a673adc587856ba7e20d0fe90c7e9ccfa8d681e60876777c3cf948a` | WP02 写入阻断测试摘要输出 |
| `06-logs/wp03-negative.out` | log | 7475 | `9ba8cdbf4f04bf6f3efbca5533f5e5ecf6de3c0333c96a5d0afa2d75bc8c947f` | WP03 负面测试与故障注入输出 |
| `06-logs/wp03-run.out` | log | 7521 | `e42e36bd5b0c296dd7ab5238a22108914382d2197908a50d76320811f0e03416` | WP03 运行完整输出 |
| `06-logs/wp04-auth01-regression.out` | log | 3199 | `997b9bea43864499b9d7dad0e70cb0257f0cbb060bdf5e8ada0c8d4f1fe454a7` | WP04 AUTH-01 保持性与综合回归输出 |
| `06-logs/wp04-auth01-run.out` | log | 3199 | `997b9bea43864499b9d7dad0e70cb0257f0cbb060bdf5e8ada0c8d4f1fe454a7` | WP04 运行完整输出 |
| `06-logs/wp04-gate-full.log` | log | 5151 | `bee68000fd87a7dc33bfca55da0a5624953aafd1220feb162a36a1e01be3139b` | WP04 完整门禁原始输出（14/14） |

## 2. 测试脚本

| 路径 | 字节 | SHA-256 |
|---|---|---|
| `02-tests/run_independent_reproduction.py` | 6255 | `08fd7eeadb45ed130fc45a1161d168ec67418845ec0c2329f14fb9aebb756b6b` |
| `02-tests/test_wp01_preflight_order.py` | 23853 | `1fce220adeeec3fca7e7ac80bb390159fda9b7ae55a8dd74425c2a4a4f57e253` |
| `02-tests/test_wp02_write_block.py` | 19429 | `7cf9254f89ae63a3cccb0073fd5756a127e67bd0006fbdded5513e29e4d90577` |
| `02-tests/test_wp03_negative.py` | 26875 | `dbfedae31cb4edf8018e2d8846ac0ec3c2d3508ee06a29905f1b2af2c0967eb0` |
| `02-tests/test_wp04_auth01_regression.py` | 18684 | `6d505d768fd6e2f58c6aa435b65c20a670aa38ccb23ee13ae0ca3e93e1ed18ad` |
| `02-tests/verify_formal_final.py` | 4618 | `0b3fe580d10cb10a8cfa0ddf03653d074f97897f1a82f391eeb6534dd19ffee8` |
| `02-tests/wp02_route_eval.py` | 11911 | `87b128491aca18978a694ad32212d7fab11053738b7e36cfeb64c8f9c9ca0b75` |

## 3. 报告

`03-reports/01-README.md` 至 `21-acceptance-matrix-and-verdict.md` 共 21 份；哈希见 `07-archive/MANIFEST.json` 与 `07-archive/SHA256SUMS.txt`。
