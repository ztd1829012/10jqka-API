# Hook 日志解析工具说明

## 目标

`parse_hook_log.py` 用来解析 `hookths.py` 导出的十六进制日志，尽量把原始 hex 收敛成更易读的结构化信息：

- 包头字段
- `frameId`
- 文本协议中的 `id`
- 文本协议中的 `reqctrl`
- 请求阶段归类
- 券商登录 TLV 字段

## 支持的日志形态

当前支持三类常见输入：

1. 外层完整传输包
   - 形如：
   - `fd fd fd fd + 8 位 ASCII 长度 + 00 + MiniDataHead + body`
2. 明文文本包
   - 可识别：
   - `[frame]`
   - `id=...`
   - `reqctrl=...`
3. Frida 解密明文
   - 尤其是：
   - `nativeDES_dplain: ...`
   - `uncompress: ...`
   - `compress: ...`

## 当前识别能力

### 1. 包头

按仓库中的 `MiniDataHead` 结构解析：

- `packet_id`
- `type`
- `page_id`
- `frame_id`
- `data_length`
- `text_length`
- `session_type`

对应实现可参考：
- [header.py](file:///workspace/header.py)
- [hexin.py](file:///workspace/hexin.py)

### 2. 阶段归类

当前内置了一些常见映射：

- `frameId=0x806`
  - 同花顺登录
- `frameId=0x107E`
  - 验证码发送
- `frameId=0xA2A`
  - 券商登录/交易通道
- `frameId=0xA7A`
  - 交易查询/预下单/提交

以及：

- `reqctrl=4304`
  - 同花顺账号登录
- `reqctrl=4491`
  - 价格查询第一步
- `reqctrl=4492`
  - 价格查询第二步
- `reqctrl=4507`
  - 预下单确认
- `reqctrl=2001`
  - 正式申购/委托提交

### 3. 连接认证

对首包宽字符明文做了自动识别：

- `ScreenWidth=...`
- `AppletVersion=...`
- `app=android`

这类数据通常来自连接认证阶段。

### 4. 券商登录 TLV

支持解析券商登录明文块中的 TLV 字段，当前会尽量输出：

- `account`
- `password`
- `tx_password`
- `qssj`
- `reqpage`
- `hd_info`

其中密码字段会自动打码显示。

## 用法

```bash
python parse_hook_log.py /path/to/log.txt --limit 50
```

示例：

```bash
python parse_hook_log.py /workspace/sample_hook.log --limit 10
```

## 输出示例

```text
tag=uncompress | bytes=151 | outer_wrapper=yes | packet_id=1 | type=0x1010000 | page_id=65280 | frame_id=0x806 | data_length=0 | frame_name=同花顺登录 | id=1001 | id_name=登录动作 | reqctrl=4304 | req_name=同花顺账号登录 | stage=同花顺账号登录
```

```text
tag=nativeDES_dplain | bytes=122 | stage=券商登录TLV | tlv=account=59016940, password=********, qssj=3917#331#1#1#
```

## 当前局限

- 还不能自动解 DES 密文；需要依赖 `hookths.py` 已经 hook 到的解密明文。
- 还不能自动解析服务器返回的复杂结构体结果。
- 券商登录 TLV 目前只做字段级切分，没有继续做业务语义校验。
- 若后续拿到真实日志样本，还可以继续扩展更多：
  - 返回包类型识别
  - `passport.dat` 交换阶段识别
  - `StuffTableStruct` / `StuffCurveStruct` 返回摘要

## 下一步建议

在当前工作区里，最有效的推进方式是：

1. 用 [hookths.py](file:///workspace/hookths.py) 抓真实运行日志
2. 用 [parse_hook_log.py](file:///workspace/parse_hook_log.py) 归纳请求阶段和字段
3. 再对照 [hexin.py](file:///workspace/hexin.py) 做缺失接口补全

如果未来把新的 APK 反编译产物重新放回工作区，再继续追 Java 层 `TradeApi*` 会更高效。
