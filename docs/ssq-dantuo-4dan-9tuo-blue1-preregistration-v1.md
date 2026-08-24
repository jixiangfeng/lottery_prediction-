# 双色球 4 胆 9 拖 1 蓝预注册说明 v1

## 状态与边界

- 状态固定为 `SHADOW_RESEARCH`，生成器为 `PYTHON_SSQ_DANTUO_4DAN_9TUO_BLUE1` / `dantuo-4dan-9tuo-blue1-v1`。
- 本候选仅用于覆盖与研究，不代表预测能力，不得宣称收益，也不保证中奖。
- 严格前向、同成本审计尚未完成，因此禁止加入 Forecast 公共发布配置或白名单。

## 固定规则与成本

- 输入是以 `basisIssue` 为截止期的完整官方双色球历史，接口要求该期号与历史最新期一致；历史为空时失败关闭。
- 红球按全历史等权频率排序：计数降序，号码升序打破平局；前 4 个为胆码，后续 9 个为互不重叠拖码。
- 红球展开固定为 `C(9, 2) = 36` 注；每注 2 元，固定成本 72 元。
- 蓝球复用既有严格在线蓝球概率并选择 Top1。红球全历史频率仅是透明覆盖规则，不是严格前瞻模型。

## 接口与冻结协议

- 只读接口：`GET /v1/ssq/dantuo-4dan-9tuo?basisIssue=...`；GET 不创建或修改任何冻结文件。
- `historyHash` 与既有 SSQ next 接口使用相同的规范历史 UTF-8 SHA-256 规则。
- 只有显式运行 `scripts/ssq_dantuo_4dan_9tuo_blue1_v1.py` 才会向指定输出目录原子写入 JSON。
- 冻结工件包含完整响应、`frozenAt` 与 `candidateHash`。
- `candidateHash` 对生成器类型/版本、`basisIssue`、`historyHash`、4 胆、9 拖、1 蓝、`betCount` 与 `costYuan` 的固定规范 JSON UTF-8 字节计算 SHA-256；冻结时间不参与哈希。

## 发布禁令

在完成预注册后的严格前向评估、72 元同成本基线比较、完整审计与独立复核前，本算法不得进入 Forecast 公共发布白名单，不得替代任何已发布算法。
