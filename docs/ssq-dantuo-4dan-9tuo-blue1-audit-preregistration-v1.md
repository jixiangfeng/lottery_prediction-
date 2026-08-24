# 双色球 4 胆 9 拖 1 蓝严格前序同成本覆盖审计预注册 v1

## 审计状态与证据边界

- 本审计仅用于研究，固定输出 `researchOnly=true`、`predictionClaim=false`、`formalRecommendationStatus=uniform_abstain`。
- 本地没有完整、可核验的双色球逐期官方奖级证据，因此本审计只报告规则无关的逐票覆盖事件。
- 禁止从本审计产生或推导历史奖金、回款、收益率、盈利或任何财务表现结论。
- 本审计不是正式预测，不得加入 Forecast，不得修改或进入任何正式预测白名单。
- 无论 development、validation 或 overall 的覆盖结果如何，正式建议状态永远保持 `uniform_abstain`。

## 冻结候选方法

- 输入历史先按数字期号、开奖日期升序排列；重复期号立即失败关闭。
- 至少需要 121 期记录。前 120 期仅作为首个目标期的前序历史，从索引 `i=120` 的目标期开始评估。
- 对每个目标期 `i`，只能把 `draws[:i]` 传给既有 `generate_candidate`；目标期及其未来记录不得进入候选生成输入。
- 候选必须恰好包含 4 个唯一胆码、9 个唯一且不与胆码重叠的拖码、1 个蓝球，并声明 36 注、72 元；任一结构不符立即失败关闭。
- 每期固定展开 `C(9, 2)=36` 张唯一合法票；每张票均包含全部 4 个胆码、2 个拖码和同一个蓝球。
- 本审计不修改既有候选生成器，不创建 prospective state，不冻结候选文件，也不产生隐式文件副作用。

## 冻结同成本基线

- 固定盐为 `lottery_prediction:ssq:dantuo-4dan-9tuo-blue1:audit-v1:baseline`。
- 每个目标期使用 `UTF-8(fixedSalt + "|" + targetIssue)` 的 SHA-256 摘要派生 `random.Random(MT19937)` 种子。
- 每期仅执行一次：从 1 至 33 均匀无放回选择 13 个红球，排序后前 4 个记为胆、其余 9 个记为拖；随后从 1 至 16 均匀选择 1 个蓝球。
- 基线同样展开 36 张票、每张 2 元、每期固定成本 72 元。
- 严禁读取目标期开奖结果后重试、换种子、筛选或优化基线。
- JSON 报告必须输出固定盐、摘要、伪随机协议、红蓝选择协议和逐期基线方案，以便复核。

## 冻结指标定义

候选与基线逐期分别报告：

- `ticketsPerIssue=36`、`costYuan=72`、`uniqueTickets=36`；
- `maxTicketRedHits`：36 张票中单张票红球命中数的最大值；
- `anyTicketRedAtLeast3/4/5/6`：是否至少一张单票达到相应红球命中阈值；
- `blueHit`：该方案所有票共用的固定蓝球是否命中；
- `redPoolHits`：4 胆与 9 拖组成的 13 红球池覆盖数。

`redPoolHits` 只描述号码池覆盖，绝不得描述为同一张票的中奖或命中事件。例如红球池覆盖 6 个开奖号时，若覆盖结构是 3 胆加 3 拖，则任一单票最多只能命中 5 个红球。

## 冻结切分与报告

- 全部目标期保持期号、开奖日期升序。
- `development` 固定取前 `floor(N * 0.70)` 期，`validation` 固定取剩余期，`overall` 使用全部目标期。
- development 与 validation 的结果均不得用于反向修改候选算法、基线、种子、指标或切分。
- 每个分段与 overall 分别汇总候选和基线的事件次数、比率、命中数分布及均值。
- 报告显式声明未执行财务评估，且不得包含奖金或收益相关字段。

## 显式运行

模块 `src/analysis/ssq_dantuo_4dan_9tuo_blue1_audit_v1.py` 为纯计算模块，不写文件。只有显式运行以下 CLI 才会向调用者指定的唯一输出路径写入 JSON：

```bash
python -m scripts.ssq_dantuo_4dan_9tuo_blue1_audit_v1 \
  --csv data/ssq/official_history.csv \
  --output reports/research/ssq_dantuo_4dan_9tuo_blue1_audit_v1.json
```

CLI 不提供默认输出路径，不创建 prospective state，也不修改 Forecast、白名单或候选冻结工件。
