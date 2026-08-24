# ASSUMPTIONS

- 项目支持范围固定为双色球 D8 与 D8+7。
- 官方历史证据优先于第三方来源；数据冲突时失败关闭。
- 彩票近似随机，历史回测只能用于淘汰模型，不能证明稳定盈利。
- 固定成本、严格前序、同成本随机基线、完整时间块和未来 HMAC 链是准入前提。
- 已删除玩法不保留兼容入口、数据、状态、报告或文档。
- D8+7仅为固定D8基础上的已失败补充研究，不得作为收益或预测提升主张。
- 双色球4胆9拖1蓝仅作为独立 `SHADOW_RESEARCH` 例外存在，不属于公共支持或 Forecast 发布范围。
- `basisIssue` 表示生成候选时官方历史的最新截止期，排序与哈希包含该期且不包含未来期。
- 当前 shell 无 `conda` 命令，自动测试使用锁定依赖的 `uv run --python 3.11 --with-requirements requirements-dev.txt` 等效环境。
- recent120 单一挑战者审计沿用仓库既有冻结审计口径：在显式输入快照中取最新1740期，再固定切分为240期warmup及各500期development、validation、freeze；原始全历史基线仍使用每个目标期之前的全部输入历史，冻结后不得因未来追加数据重跑历史块择优。
- `coverage_research_only` 仅表示六项预注册覆盖门禁同时通过，不代表正式候选被选择；`selectedCandidateId` 仍为 `null`，Forecast 与白名单保持不变。
