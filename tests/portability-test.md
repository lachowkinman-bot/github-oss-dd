# 可移植性与脚本化回归测试（v1.0，2026-11-29）

## 阶段 A 测试：probe.py + 降级矩阵

| # | 场景 | 方法 | 期望 | 实际 | 结论 |
|---|---|---|---|---|---|
| A-1 | 可选二进制缺失（browser-use/7z 无） | 正常环境 `probe.py --force` | degraded_paths 非空、不崩溃、exit 0 | missing_optional=[bin:browser-use,bin:7z,env:GH_TOKEN,env:GITHUB_TOKEN,env:HTTPS_PROXY]，降级说明 2 条 | ✅ |
| A-2 | 必需项全缺失（gh/curl 剥离） | `env -i PATH=<系统目录>` | blocking 非空 + 补装指引 + exit 1 | blocking=[anyBins:gh\|curl]，补装指引"winget install GitHub.cli 或设 GH_TOKEN" | ✅ |
| A-3 | 凭证不可用 | 同 A-2（gh keyring 不可达） | 采集脚本拒绝对应步骤、给可操作提示 | collect_meta WARN"匿名 60/h"→ 降级完成或 DEGRADED 退出码 3（v0.1.3 已修裸崩） | ✅ |
| A-4 | 缓存污染 | 剥离环境探测后立即正常环境探测 | 缓存按环境隔离，不互相污染 | 首版真 bug（缓存键未含 PATH 摘要）→ 已修：键=sha256(技能目录+PATH) | ✅（修复留痕） |

probe.py 修复留痕：v1.0 过程中修复 3 处（语法残留/hashlib 缺 import/gh auth status GBK 解码）——均由测试暴露。

## 阶段 B/C 测试：脚本化重构回归（pika-monitor/pika，internal_only）

| 步骤 | 脚本 | 结果 |
|---|---|---|
| 阶段 0-1 采集 | collect_meta.py | 5/5 端点，head=7a3e6d6e（与缓存快照一致） |
| 阶段 2-5 机械 | static_scan.py | commits_180d_nonbot=71、top1_share=0.972、license_cross=consistent、build hits=not_detected |
| 阶段 2 依赖 | scan_deps.py --no-net | **378 依赖（23 直接/355 间接）**；--no-net 下许可全 UNKNOWN（fail-closed，诚实）；deps.dev 在线富化为可选（串行慢，大 lockfile 建议后续并行化——已知局限） |
| 阶段 3 交叉 | crosscheck.py | 5 行全 consistent（star×commit/fork×commit/维护者×响应/release×commit/README×代码） |
| 摘要 | present.py | 12 行紧凑输出（≈600 tokens vs 三份 JSON ≈30k tokens） |
| 自检 | eval_dd.py | 修订版报告 8/8 PASS |

### 判断结论一致性

- 与 v0.1.3 手工走查结论一致：Apache-2.0（绿）、黄旗 MR-3 单点维护（top1 97.2%）、依赖许可 UNKNOWN 待补证——脚本化未改变结论，且机械证据更完整（378 依赖全量识别 vs 手工只看 manifests）。
- eval_dd 修订版报告 8/8 PASS（同 v0.1.2）。

### token 对照（B5，pika 案例估算）

| | 重构前（v0.1.3 手工） | 重构后（v1.0 脚本化） |
|---|---|---|
| 阶段 1-5 输入 | README 全文 ~3k chars + 手写 API 调用往返 ~6k chars ≈ **~9k tokens** | present.py 摘要 ~600 tokens + eval 报告文本 ≈ **~1.5k tokens** |
| 阶段 2-5 判定 | LLM 自写正则与交叉逻辑（易漂移） | 脚本确定性执行（eval 可复验） |
| 结论质量 | MR-3 由补采发现 | MR-3 由脚本自动发现（一致），额外获得 378 依赖全量清单 |

→ 结论：输入 token 降 ~80%+，确定性规则执行从"LLM 每次重写"变为"脚本权威"，质量无下降。

## allowed-tools 最小化检查

frontmatter 声明：`Bash(python3 scripts/*.py)` / `Bash(python scripts/*.py)` / `Bash(gh api:*)` / `Bash(gh auth status)` / `Bash(gh auth token)` / `Bash(curl -s *)`。
核对：脚本内部调用 gh auth token（collect_meta/scan_deps/static_scan）、gh api 未直接使用（采集走 urllib + gh auth token）→ `Bash(gh api:*)` 为冗余声明但保留给手工取证的兜底场景；其余声明均被引用。无未声明而被调用的外部工具（全部 stdlib + gh）。

## 遗留

- deps.dev 许可富化串行慢（大 lockfile 用 --no-net 或未来并行化）；
- browser-use 缺失时 star-history 自动标注（档2 已定义）；
- VR-17~20 报告渲染器（复用层 v4.1 范畴，随复用报告实现）。
