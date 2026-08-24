# Python 预测桥接服务

Python 侧承担双色球全历史频率 Top8 红球与严格在线模型 Top2 蓝球候选、福彩3D/排列三/排列五位置频率候选及冻结候选复盘；Forecast Java 侧只承担官方开奖同步、项目持久化和前端展示，不保留选号算法。

## 启动

在本项目根目录执行：

```bash
uv run --python 3.11 --with-requirements requirements-dev.txt \
  uvicorn src.api.prediction_service:app --host 127.0.0.1 --port 8090
```

默认读取：

```text
data/ssq/official_history.csv
```

可用 `PREDICTION_HISTORY_PATH` 指向另一个只读官方历史CSV。

## API

### 健康检查

```text
GET /health
```

### 下一期双色球候选

```text
GET /v1/ssq/next?basisIssue=2026096
```

返回字段：

```text
basisIssue
historyHash          规范化官方双色球历史的 SHA-256 小写十六进制
red                 8个红球：此前全部官方历史等权频率 Top8
blue                1—2个蓝球：严格在线模型 Top2
generatorType       PYTHON_SSQ_FULL_HISTORY_FREQUENCY_TOP8
generatorVersion    full-history-frequency-top8-v1
methodology
disclaimer
```

响应中的 `basisIssue` 为 Python 本地官方历史最新期。若请求 `basisIssue` 与该期号不一致，接口返回 `409`；这表示两侧数据不同步，Forecast 不会生成或持久化候选。

`historyHash` 仅出现在该接口的 HTTP 200 成功响应中，用于 Forecast 在预开奖阶段冻结并审计 Python 实际使用的官方历史。计算规则固定如下：

1. 将全部官方双色球历史按 `issue` 的数值升序排列，使 CSV 输入行顺序不影响结果；
2. 每期生成一行 `issue,RR,RR,RR,RR,RR,RR,BB\n`，红球和蓝球均为两位十进制，字段仅包含期号、6 个红球和蓝球；
3. 按上述顺序直接拼接全部行，以 UTF-8 编码后计算 SHA-256；
4. 输出 64 位小写十六进制字符串。日期、来源 URL、原始证据哈希及 CSV 文件格式不参与计算。

例如两期历史的规范化内容为：

```text
2026001,01,02,03,04,05,06,07
2026002,08,09,10,11,12,13,14
```

末行同样包含 LF（`\n`）。因此相同历史即使 CSV 行顺序不同也得到同一哈希，而任一期号或开奖数字变化都会改变哈希。

双色球方法固定为：红球使用当前预测期之前的全部官方历史，按等权出现频率排序并取 Top8；蓝球使用严格在线模型排序并取 Top2。接口正常返回 8 个红球和 1—2 个蓝球候选，不使用固定集成 D8 生成器。

### 数字型位置频率候选

```text
POST /v1/digits/next
```

Java提交已同步、已校验的最近最多100期官方数字结果：

```json
{
  "gameCode": "FC3D",
  "basisIssue": "2026003",
  "draws": ["1 2 3", "1 2 4", "1 5 3"],
  "lineCount": 10
}
```

支持：

```text
FC3D：3位、10注
PL3：3位、10注
PL5：5位、10注
```

Python按每个位置的0—9历史频率取Top3，枚举位置组合后按总频次排序。响应包含 `lines`、
`PYTHON_DIGIT_POSITION_FREQUENCY`、版本、方法学与免责声明。

### 开奖后复盘

```text
POST /v1/ssq/review
```

请求：

```json
{
  "candidateRed": ["01", "02", "03", "04", "05", "06", "07", "08"],
  "candidateBlue": ["01", "02"],
  "actualRed": ["01", "02", "09", "10", "11", "12"],
  "actualBlue": "01"
}
```

响应仅含：

```text
redHits
blueHits
narrative
```

不计算奖金、ROI或盈利结论。

## Forecast 配置

Forecast 后端默认关闭 Python 预测桥，不调用 Python，也不会生成任何 Python 候选项目。仅在运行环境中显式设置 `PYTHON_PREDICTION_ENABLED=true` 时启用：

```bash
export PYTHON_PREDICTION_ENABLED=true
export PYTHON_PREDICTION_BASE_URL=http://127.0.0.1:8090
export PYTHON_PREDICTION_TIMEOUT_SECONDS=3
```

Forecast 仅在 Python 响应满足以下条件时持久化项目：

1. 已通过环境变量显式设置 `PYTHON_PREDICTION_ENABLED=true`，且 Python 返回 HTTP 200；
2. 双色球返回 `basisIssue` 等于 Forecast 本地最新官方期号，并携带可供预开奖审计冻结的 `historyHash`；不一致时 Python 接口返回 `409`，Forecast 不持久化候选；
3. 双色球类型为 `PYTHON_SSQ_FULL_HISTORY_FREQUENCY_TOP8`、版本为 `full-history-frequency-top8-v1`，且该条目在 Forecast 算法注册表中状态为 `PRODUCTION_REFERENCE`；数字型条目目前均为 `SHADOW_RESEARCH`，即使桥接响应合法也不向公开项目持久化；
4. 双色球包含 8 个红球和 1—2 个蓝球，且所有号码的数量、格式、范围、去重与玩法注数均通过 Forecast 校验。

未设置该开关、设置为非 `true` 值或出现其他任何异常时，Forecast 均不调用或不接受 Python 候选；Forecast 不保留本地或随机选号回退。
