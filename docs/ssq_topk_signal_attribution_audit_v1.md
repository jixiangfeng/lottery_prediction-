# 双色球全历史频率红球排名 TopK 信号归因审计 v1 预注册

## 1. 研究性质与一次性约束

本审计是一次性的历史信号归因诊断，不是新预测候选，不生成未来期结果，
不接入 Forecast、Python 公开桥接端点、现有候选算法或白名单。

协议执行后不得根据结果修改 K、历史窗口、频率权重，也不得添加特征、
替换基线或重复执行以挑选更有利的配置。唯一允许诊断的 K 固定为
`(4, 8, 13, 20)`；不得扫描其他 K 或模型。

## 2. 输入与时间顺序

- 输入必须是本地冻结的官方双色球历史 CSV。
- 目标样本固定取完整输入中最新 1740 期。
- 固定分段为：warmup 240、development 500、validation 500、freeze 500。
- 每个目标期的频率排名只使用完整输入中严格早于该目标期的全部历史；
  目标块之前的历史不得被截断。
- 输入不足 1740 期、期号重复、期号非法、红球或附加号码非法时失败关闭。

## 3. 唯一排名与随机对照

每个目标期对 1～33 的红球累计严格前序频数，按“频数降序、球号升序”
形成唯一排名。分别取固定 Top4、Top8、Top13、Top20，并计算与该期实际
6 个红球的交集数。

每个 K 的均匀随机对照池大小必须同为 K。随机源固定为：

```text
固定盐 + targetIssue + K -> SHA-256 -> MT19937 -> 单次无放回样本
```

不得观察结果后重试、换盐或换种子。

## 4. 精确理论与统计报告

令 `X` 为均匀 K 子集与固定 6 红集合的交集数：

```text
P(X=x) = C(K,x) * C(33-K,6-x) / C(33,6)
E[X]   = 6K / 33
```

每段、每个 K 分别报告模型与随机对照的平均交集数、交集数至少为
4、5、6 的次数与期率，并报告理论均值、`P(X>=4)`、`P(X>=5)`、
`P(X=6)`。概率先用整数和有理数精确计算，再附小数表示，越界组合按零处理。

对模型减随机对照的逐期交集差执行固定 20 期循环块 bootstrap：固定
2000 次重复与固定 seed，报告 observed mean difference 和 95% CI。

审计 JSON 不包含财务、投注、结果结算、附加号码或未来号码池字段。

## 5. 冻结门禁

门禁只读取 validation 与 freeze。每个 K 必须在两段同时满足：

1. 平均交集差的 bootstrap 95% CI 下界严格大于 0；
2. 模型交集数至少为 4 的覆盖次数不低于同 K 随机对照。

任一条件失败，该 K 标记为 `uniform_abstain`。任意一个固定 K 失败，整体
必须输出 `stop_historical_tuning_and_future_blind_observation`，同时保持：

```json
{
  "selectedCandidateId": null,
  "researchOnly": true,
  "predictionClaim": false
}
```

即使四个 K 全部通过，整体最多只能输出 `signal_research_only`，绝不进入
production，也不得据此创建新预测候选。

## 6. 全局停止后的处置

若全局停止门禁触发，立即冻结全历史模型、Recent120 模型和固定随机基线，
停止历史调参与回看选择，进入未来盲观察。未来观察不得反向改变本预注册的
K、窗口、权重、特征、盐、seed、分段或门禁。

## 7. 唯一执行入口

CLI 必须同时显式给出输入和输出；程序只写 `--output` 指定的 JSON 文件：

```bash
uv run --python 3.11 --with-requirements requirements-dev.txt \
  python -m scripts.ssq_topk_signal_attribution_audit_v1 \
  --csv data/ssq/official_history.csv \
  --output reports/research/ssq_topk_signal_attribution_audit_v1.json
```
