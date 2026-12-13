# 铁路货运多跳中转寻径接口字段

`POST /login` 接收 role 和 password，取返回的 token 写入 `Authorization: Bearer <token>`。默认会话一小时。`GET /catalog` 列出请求字段。输入不接受多余字段。`list` 是非空字符串的数组，可为空数组。`dict` 是 JSON 对象。时间值由上游提供，示例按同一业务时间基准重放。

`POST /actions/<命令>` 支持可选的 `Idempotency-Key` 与十进制版本头 `If-Match`。同一角色的请求号不可更换内容，重试返回首次提交的回执。读取最新值请查 `GET /records/<表名>?id=<主键>`。省略 id 返回分页结果，支持 limit、after 偏移和 URL 编码的 where 等值过滤 JSON。`GET /history/<表名>?id=<主键>&after=0` 返回版本序列。`GET /changes?after=0` 返回字段差异，后续传入 cursor。viewer 可查当前记录、历史和变更。

### 站场换装

`POST /actions/operate`

请求字段为 yard (str)，dwell (int)，accepting (bool)。首字段 `yard` 是记录标识。响应保留经业务处理的字段，返回版本号 `rev`，结果关注原始字段。

常见拒绝代码包括 `invalid_dwell`、`occupied_yard`。

```json
{
  "yard": "A",
  "dwell": 20,
  "accepting": true
}
```

### 区段运能

`POST /actions/timetable`

请求字段为 train (str)，departure (str)，arrival (str)，start_min (int)，end_min (int)，tonnes (int)。首字段 `train` 是记录标识。响应保留经业务处理的字段，返回版本号 `rev`，结果关注held。

常见拒绝代码包括 `invalid_segment`、`invalid_schedule`、`capacity_conflict`、`end_min`、`held_segment`。

```json
{
  "train": "G1",
  "departure": "A",
  "arrival": "B",
  "start_min": 30,
  "end_min": 90,
  "tonnes": 5
}
```

### 货运时窗

`POST /actions/tender`

请求字段为 shipment (str)，origin (str)，destination (str)，ready (int)，deadline (int)，load (int)。首字段 `shipment` 是记录标识。响应保留经业务处理的字段，返回版本号 `rev`，结果关注原始字段。

常见拒绝代码包括 `bad_endpoints`、`bad_freight`、`freight_locked`。

```json
{
  "shipment": "S",
  "origin": "A",
  "destination": "C",
  "ready": 15,
  "deadline": 200,
  "load": 5
}
```

### 时刻图寻径

`POST /actions/route`

请求字段为 journey (str)，shipment (str)。首字段 `journey` 是记录标识。响应保留经业务处理的字段，返回版本号 `rev`，结果关注legs、via、eta、timetable_revs、yard_revs、issue。

常见拒绝代码包括 `unknown_shipment`、`already_routed`、`journey_reused`。

```json
{
  "journey": "J",
  "shipment": "S"
}
```

### 联程留舱与释放

`POST /actions/hold`

请求字段为 ticket (str)，journey (str)，active (bool)。首字段 `ticket` 是记录标识。响应保留经业务处理的字段，返回版本号 `rev`，结果关注shipment、segments、via、tonnes。

常见拒绝代码包括 `ticket_exists`、`duplicate_booking`、`yard_changed`、`not_active`、`timetable_changed`。

```json
{
  "ticket": "H",
  "journey": "J",
  "active": true
}
```

## 关联写入

`GET /effects/<表名>?id=<主键>&rev=<版本>` 查询同一命令写入的全部行。`before` 为 0 时代表新记录，`superseded` 表示查询时该版本已被后续业务覆盖。
