# 成功案例（脱敏）：通过间接依赖与构建脚本发现供应链风险

> 脱敏处理：仓库名以 `app-builder-Y` 代替；数值调整；判定模式保留。

## 背景

任务：评估 `app-builder-Y`（46k★，脚手架工具，Apache-2.0）能否进入公司内部工具链（use_context=internal_only）。新人乙按本技能 SKILL.md 八阶段执行。

## 执行过程（八阶段走查）

1. **快照冻结**：HEAD `abc1234`，as_of 2026-11-20，internal_only。
2. **元数据**：46k★/5.1k fork、非归档、非 fork、Apache-2.0、pushed 当天 [repos API]。
3. **依赖与供应链**：解析 `pnpm-lock.yaml` 得直接依赖 43 个、间接 612 个；扫描 package.json scripts 发现：
   - `prepare` 脚本执行 `node scripts/patch-deps.js` —— 该脚本对**间接依赖 `semver-clone`**（名字与官方 `semver` 高度相似但来自第三方 registry 路径）做版本重写 [package.json] [scripts/patch-deps.js]。
   - 交叉验证：npm registry 上 `semver-clone` 发布者账号创建 14 天、无其他包 [registry 元数据]；官方 `semver` 维护者与该包无关联。
4. **维护者与活跃度**：180 天非 bot 提交 214 次、top1 占比 34%、6 位活跃维护者 [commits 聚合]；issue 中位响应 3 天 [issues API] → 单源健康。
5. **许可合规**：本仓 Apache-2.0；直接依赖全 permissive；间接依赖中 2 个 GPL-2.0 仅在可选插件目录（`plugins/legacy/`），internal_only 场景=黄（交付二进制给客户时按 commercial_closed 处理）——按最严者原则列条件。
6. **代码与构建安全**：CI workflow 存在且 release 带 checksums；但 `patch-deps.js` 无校验和、目标 registry 非官方 → 构建链红旗候选。
7. **红旗分级**：
   - 红旗 MR-1（V1 供应链）：疑似同名包替换 + prepare 钩子重写依赖版本 —— 证据 [scripts/patch-deps.js L12-L30] [npm registry 发布者] [lockfile diff]。
   - 黄旗 MR-2（V4 许可）：可选插件目录 GPL-2.0 —— 证据 [plugins/legacy/LICENSE] [lockfile]；不触发主链路时不阻塞。
8. **输出结论**：不可直接引入。三条待补证：①与上游 issue 区确认 `semver-clone` 重写意图（issue#2211 已有相同报告）；②在私有 registry 固定官方 `semver` 版本后重跑阶段 2；③确认 `plugins/legacy/` 不随内部分发。

## 为什么这是"成功"

- 8.6k★/46k★ 量级的仓，只看 README 与 star 会判绿（失败案例 vendor-X 的翻车路径）。
- 两个红旗全部来自**间接依赖与构建脚本**，正是不看就会漏的地方；且每条旗都有 ≥2 来源证据、无一条来自"模型印象"。
- 最终结论带条件而非一刀切：上游修复 `semver-clone` 问题后可升级为黄旗（可引入）——分级随证据动态变化。

## 教训入规则

本案例验证了验证对象 V1/V5 与交叉验证矩阵行 5、7 的实战价值（v0.1 起即按此执行，v0.1.1 将其中"registry 发布者画像"补进证据源清单）。
