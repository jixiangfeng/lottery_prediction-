# SSQ 4胆9拖1蓝三路未来盲观察协议 v1

## 1. 研究边界

本协议仅用于本地离线 `SHADOW_RESEARCH` 覆盖观察，三臂始终保持
`uniform_abstain`。每臂固定为 4 胆、9 拖、1 蓝，共 36 注、72 元：

- `full_history`：调用既有 `generate_candidate(history)`。
- `recent120`：调用既有 `generate_recent120_candidate(history)`。
- `random`：调用既有 `build_equal_cost_baseline(target)`。

本协议不声明预测优势，不执行奖金、奖级或 ROI 计算，也不生成或注册下一期。

**不能自动启动真实链。** 创建真实目标前，操作者必须独立核对官方历史边界、
目标期尚未开奖以及本地来源文件。测试、导入模块、运行 `verify/status` 均不得隐式
创建注册、快照或观察工件。

## 2. Freshness 声明

`register` 与 `snapshot` 必须显式传入以下完整字符串：

```text
operator_verified_current_official_boundary_and_pre_draw_cutoff
```

该字符串只是操作者对已完成人工核验的记录。**纯离线声明不替代官方核验**，程序
不会联网确认当前官方期号、销售截止时间或开奖状态。

## 3. 注册绑定

每个数字 `targetIssue` 使用 `state-dir/<targetIssue>/` 独立目录，目录存在即失败，
不得覆盖、复用或追赶。`targetIssue` 必须严格大于数字 `basisIssue`。注册工件绑定：

- 规范官方历史 SHA-256；
- 数字 `basisIssue` 与 `targetIssue`；
- 非空 `sourceFingerprint`；
- 固定协议 SHA-256；
- `createdAt` 与严格 freshness 声明。

规范历史哈希复用既有 `official_history_sha256`，不把完整历史写入状态目录。

## 4. 密钥与认证

HMAC 密钥必须由调用者通过 `--key` 传入：

- 必须是绝对路径、非符号链接普通文件；
- 必须位于 `state-dir` 外；
- 权限必须为 `0600` 或更严格，内容至少 32 字节；
- 密钥内容不会写入任何状态工件。

`registration.json`、`snapshot.json`、`observation.json` 均使用 UTF-8、键排序、
紧凑分隔符且禁止 NaN 的 canonical JSON。每个工件保存 payload SHA-256、
HMAC-SHA256 和完整工件 SHA-256；后续工件通过 `previousArtifactSha256` 绑定前序。
`verify` 对摘要、HMAC、协议、目标、三臂方案哈希及前向链任一不匹配均失败关闭。

## 5. 快照与观察

`snapshot` 必须验证注册、历史最后一期等于 `basisIssue`、规范历史哈希一致且目标
完全一致，然后一次性保存三臂完整方案及各自 SHA-256。快照不包含目标期开奖结果。

`settle` 仅接受已注册的精确目标、6 个范围为 1..33 的唯一红球及 1 个范围为
1..16 的蓝球。它先验证注册和快照，再对每臂调用既有
`audit_plan_against_draw`，只保存逐票覆盖事实。重复观察失败，不自动生成下一期。

## 6. CLI

五个命令均要求显式提供 `--state-dir`、`--key`、`--history`、`--target`：

```bash
PYTHONPATH=. python scripts/ssq_dantuo_future_blind_observation_v1.py register \
  --state-dir /本地/state --key /外部/secret.key \
  --history data/ssq/official_history.csv --basis 2026120 --target 2026121 \
  --source-fingerprint 'official-csv:sha256:<digest>' \
  --freshness operator_verified_current_official_boundary_and_pre_draw_cutoff

PYTHONPATH=. python scripts/ssq_dantuo_future_blind_observation_v1.py snapshot \
  --state-dir /本地/state --key /外部/secret.key \
  --history data/ssq/official_history.csv --target 2026121 \
  --freshness operator_verified_current_official_boundary_and_pre_draw_cutoff

PYTHONPATH=. python scripts/ssq_dantuo_future_blind_observation_v1.py settle \
  --state-dir /本地/state --key /外部/secret.key \
  --history data/ssq/official_history.csv --target 2026121 \
  --red 1 2 3 4 5 6 --blue 7

PYTHONPATH=. python scripts/ssq_dantuo_future_blind_observation_v1.py verify \
  --state-dir /本地/state --key /外部/secret.key \
  --history data/ssq/official_history.csv --target 2026121

PYTHONPATH=. python scripts/ssq_dantuo_future_blind_observation_v1.py status \
  --state-dir /本地/state --key /外部/secret.key \
  --history data/ssq/official_history.csv --target 2026121
```

上述命令只读取调用者指定的本地历史和外部密钥；没有联网、定时任务、自动注册或
真实投注入口。
