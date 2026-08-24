# 双色球4胆9拖1蓝 recent120 单一挑战者预注册 v1

## 研究边界

- 唯一挑战者 ID 固定为 `PYTHON_SSQ_DANTUO_4DAN_9TUO_BLUE1_RECENT120_V1`，不得增加第二个候选。
- 状态固定为 `SHADOW_RESEARCH`；默认正式建议为 `uniform_abstain`。
- 本研究只比较预注册覆盖事件，不承诺提高命中率，不证明预测优势，不计算奖金、ROI、盈利或回款。
- 不修改 Forecast、Python 公开桥接端点、正式预测白名单或现有全历史频率基线候选语义。
- `selectedCandidateId` 永远为 `null`；门禁全部通过时最多标记 `coverage_research_only`，不得标记 production 或进入白名单。

## 唯一冻结模型

对每个目标期只能使用该期之前的历史：

1. 若严格前序历史少于120期，立即失败关闭。
2. 红球只读取最近120期，每期、每个红球权重均为1。
3. 33个红球按频数降序排列，频数相同时按球号升序排列。
4. 排名前4个红球为胆，后续9个红球为拖，不允许其他选号或重排规则。
5. 蓝球原样复用当前全历史频率基线候选生成器在同一严格前序历史上产生的唯一蓝球。
6. 固定展开 `C(9,2)=36` 张票，每张票2元，固定72元；不得改变注数或预算。

禁止扫描或替换120期窗口，禁止尝试邻近窗口，禁止调整权重，禁止增加遗漏、冷热、分区、奇偶、和值、跨度、相关性或任何其他特征。

## 固定三路对照

- `full_history_frequency_baseline`：原始全历史红球等权频率基线及其当前严格在线蓝球Top1，语义保持不变。
- `PYTHON_SSQ_DANTUO_4DAN_9TUO_BLUE1_RECENT120_V1`：本文件唯一挑战者，蓝球与同目标期原始基线完全一致。
- `deterministic_72yuan_random_baseline`：按既有固定盐和目标期号派生的确定性4胆9拖1蓝随机方案，固定36张、72元，不得按结果重试。

三路模型在 development、validation、freeze 之前均已固定。validation 和 freeze 只能执行门禁判断，严禁引用这两段选择、替换或修改模型。

## 固定历史切分

- 输入历史按数字期号升序校验，重复期号或非法号码立即失败关闭。
- 少于1740期立即失败关闭。
- 在显式冻结输入快照上只使用最新1740期：warmup=240、development=500、validation=500、freeze=500。
- 第一个目标期是所用1740期中的第241期；每个目标期只接收其之前的切片。
- 若输入快照早于该1740期块仍有历史，原始全历史基线及其蓝球必须使用目标期之前的全部历史；不得把基线错误截断到1740期块起点。
- 冻结输入快照、代码与本预注册文档确定后，不得因追加未来开奖而重跑历史块选择模型。

## 唯一报告指标

三路对照在每个固定分段只汇总：

- 4胆命中分布 `0..4`；
- 4胆命中至少2个、至少3个、4胆全中；
- 13红球池覆盖分布与均值；
- 36张票是否至少一张红球命中至少3、4、5、6个；
- 固定蓝球是否命中。

不得添加奖金、奖级、ROI、盈利、回款、收益率或其他财务结果字段。

## 冻结门禁

validation 与 freeze 两段必须分别同时满足：

1. 挑战者4胆命中至少2个的次数不低于原始基线和随机基线；
2. 挑战者4胆命中至少3个的次数不低于原始基线和随机基线；
3. 挑战者36张票中至少一张红球命中至少4个的次数不低于原始基线。

共六项比较全部通过时，`formalRecommendationStatus=coverage_research_only`；任一项失败即为 `uniform_abstain`。无论结果如何，`productionEligible=false`、`forecastWhitelistChanged=false`、`selectedCandidateId=null`。

## 失败后的处理

- 任一算法、数据、输出结构或样本完整性校验失败：失败关闭，不生成部分报告。
- 任一门禁失败：保持 `uniform_abstain`，不得增加邻近窗口、权重、特征或新挑战者补救。
- freeze 块失败后停止优化，转入未来盲观察；未来观察数据不得回流修改本模型或本历史审计。

## 显式运行

纯计算模块不写文件。只有显式 CLI 才向调用者指定的唯一路径写入 JSON：

```bash
uv run --python 3.11 --with-requirements requirements-dev.txt python \
  scripts/ssq_dantuo_4dan_9tuo_blue1_recent120_audit_v1.py \
  --csv data/ssq/official_history.csv \
  --output reports/research/ssq_dantuo_4dan_9tuo_blue1_recent120_audit_v1.json
```

CLI 不提供默认输出，不创建候选冻结状态，不写其他文件。
