# 工刻 · 同城短班履约样本归因接口字段

`POST /login` 接收 role 和 password，取返回的 token 写入 `Authorization: Bearer <token>`。默认会话一小时。`GET /catalog` 列出请求字段。输入不接受多余字段。`list` 是非空字符串的数组，可为空数组。`dict` 是 JSON 对象。时间值由上游提供，示例按同一业务时间基准重放。

`POST /actions/<命令>` 支持可选的 `Idempotency-Key` 与十进制版本头 `If-Match`。同一角色的请求号不可更换内容，重试返回首次提交的回执。读取最新值请查 `GET /records/<表名>?id=<主键>`。省略 id 返回分页结果，支持 limit、after 偏移和 URL 编码的 where 等值过滤 JSON。`GET /history/<表名>?id=<主键>&after=0` 返回版本序列。`GET /changes?after=0` 返回字段差异，后续传入 cursor。viewer 可查当前记录、历史和变更。

### 招募时段

`POST /actions/post`

请求字段为 shift (str)，trade (str)，city (str)，begins (int)，ends (int)，grace (int)。首字段 `shift` 是记录标识。响应保留经业务处理的字段，返回版本号 `rev`，结果关注原始字段。

常见拒绝代码包括 `bad_shift`、`not_short_shift`、`already_exposed`。

```json
{
  "shift": "AM",
  "trade": "布展",
  "city": "湖城",
  "begins": 60,
  "ends": 160,
  "grace": 20
}
```

### 岗位曝光预估

`POST /actions/display`

请求字段为 touch (str)，worker (str)，shift (str)，minute (int)。首字段 `touch` 是记录标识。响应保留经业务处理的字段，返回版本号 `rev`，结果关注cvr、support、model_stamp。

常见拒绝代码包括 `closed_shift`、`duplicate_touch`、`touch_order`、`already_applied`。

```json
{
  "touch": "x",
  "worker": "林",
  "shift": "AM",
  "minute": 10
}
```

### 末触点绑定

`POST /actions/apply`

请求字段为 application (str)，worker (str)，shift (str)，applied_at (int)。首字段 `application` 是记录标识。响应保留经业务处理的字段，返回版本号 `rev`，结果关注credited。

常见拒绝代码包括 `too_late`、`application_exists`、`touch_clock`、`cohort_sealed`。

```json
{
  "application": "a",
  "worker": "林",
  "shift": "AM",
  "applied_at": 20
}
```

### 班次签退追补

`POST /actions/clock`

请求字段为 application (str)，clock_in (int)，clock_out (int)，received (int)。首字段 `application` 是记录标识。响应保留经业务处理的字段，返回版本号 `rev`，结果关注minutes、qualified。

常见拒绝代码包括 `no_application`、`clock_order`、`stale_clock`。

```json
{
  "application": "a",
  "clock_in": 65,
  "clock_out": 155,
  "received": 200
}
```

### 成熟样本封账

`POST /actions/mature`

请求字段为 touch (str)，watermark (int)。首字段 `touch` 是记录标识。响应保留经业务处理的字段，返回版本号 `rev`，结果关注shift、label。

常见拒绝代码包括 `no_exposure`、`watermark_regression`。

```json
{
  "touch": "x",
  "watermark": 180
}
```

## 关联写入

`GET /effects/<表名>?id=<主键>&rev=<版本>` 查询同一命令写入的全部行。`before` 为 0 时代表新记录，`superseded` 表示查询时该版本已被后续业务覆盖。
