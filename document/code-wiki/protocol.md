# 协议与加密

本节聚焦“线路级”的封包/解包、加密/压缩策略，以及接收侧如何分发不同类型 payload。

## 线路 framing（最外层）

发送侧由 [add_header](file:///workspace/hexin.py#L263-L299) 统一构造最外层帧，其结构可概括为：

```
FD FD FD FD               # 固定标志
LLLLLLLL                  # 4 字节大端长度，hex 后以 ASCII 编码写入（实现见 add_header）
00                        # 分隔/占位
MiniDataHead(24 bytes)    # 小端字段序列化（注意与 header.py 的读取顺序并不完全一致）
payload                   # textLength + dataLength 等决定意义
```

关键常量：
- `DATA_MARK = b"\xfd\xfd\xfd\xfd\x30\x30\x30\x30"`：[constants.py](file:///workspace/constants.py#L10-L12)
  - 接收侧用 `recv_data.find(DATA_MARK)` 定位帧起点（见 [recv_factory](file:///workspace/hexin.py#L236-L252)）

接收侧 [recv_factory](file:///workspace/hexin.py#L221-L252) 的策略：
- 读取 socket buffer（默认 16KB）
- 扫描 `DATA_MARK`，读取 4 字节长度（hex->int）
- 切出完整帧后交给 [handle_data](file:///workspace/hexin.py#L31-L218)

## MiniDataHead（内层头）

解析类：[MiniDataHead](file:///workspace/header.py#L4-L24)，字段（按类属性命名）：
- `headLength`
- `id`：请求/响应匹配依据（[sendAndRecv](file:///workspace/hexin.py#L650-L657) 等待同 id 回包）
- `type`：高位决定加密/压缩类型，低 4bit(`type & 15`) 作为 `mark` 分发
- `pageId`
- `dataLength`
- `frameId`
- `textLength`
- `sessionType`（类里有字段，但当前构造时会写入；解析侧 header.py 未读取到该字段）

发送侧写入头字段顺序见 [add_header](file:///workspace/hexin.py#L286-L295)（全部以 little-endian 序列化）。

## 加密与压缩位

接收侧在 [handle_data](file:///workspace/hexin.py#L44-L67) 根据 `data_header.type` 判定：

- `enc_type = type & 0xF0000000`
  - `0x10000000`：3DES 解密（调用 `Des.des(..., decrypt=False)`；见 [hexin.py](file:///workspace/hexin.py#L47-L51)）
  - `0x20000000`：标记为 RSA_短密钥（当前未实现，仅在 debug 模式 assert；见 [hexin.py](file:///workspace/hexin.py#L52-L56)）
  - `0x70000000`：标记为 AES（当前未实现，仅在 debug 模式 assert；见 [hexin.py](file:///workspace/hexin.py#L57-L60)）

- `type & 0xF000 == 0x1000`：Snappy 压缩
  - 解压方式：读取 `pageId` 字节做 `snappy.uncompress`，再拼上剩余字节（见 [hexin.py](file:///workspace/hexin.py#L62-L67)）

## mark 分发（payload 语义）

接收侧：`mark = type & 15`，并用字典模拟 switch（见 [hexin.py](file:///workspace/hexin.py#L204-L217)）。

常见分支：
- `mark=0`：结构化数据（tb/cv）：[dataHelper.handle_case_0](file:///workspace/dataHelper.py#L58-L85)
- `mark=4`：券商登录结果：证券登录成功/失败（见 [hexin.py](file:///workspace/hexin.py#L106-L116)）
- `mark=6`：同花顺连接认证与登录返回，包含：
  - `qs_login_header`（2 字节）：[hexin.py](file:///workspace/hexin.py#L120-L123)
  - `passport.dat` 落盘（保持登录）：[hexin.py](file:///workspace/hexin.py#L124-L131)
- `mark=13`：交互确认消息：[stuffInteractData](file:///workspace/stuffInteractData.py)
- `mark=15`：系统文本消息：[stuffTextData](file:///workspace/stuffTextData.py)

## 券商登录的“混合加密”封包

券商登录包由 [get_qs_login_data](file:///workspace/hexin.py#L302-L381) 构造，核心步骤：

1. 生成明文 `data`（一组 TLV 风格字段）
2. 在明文前拼出交易子头：`pack_id(2 bytes) + qs_login_header(2 bytes) + 70024(2 bytes)`（见 [hexin.py](file:///workspace/hexin.py#L349-L353)）
3. 明文 padding 到 8 字节倍数后，用会话 key 做 3DES 加密：`enc_data = Des.des(data, server_key, True)`（见 [hexin.py](file:///workspace/hexin.py#L354-L361)）
4. 构造 `enc_key = RSA_KEY_HEADER + qs_login_header + server_key`，并使用“非标准 RSA”做幂模加密：[rsa_encrypt_key](file:///workspace/rsa_utils.py#L15-L21)
5. payload = `enc_key + enc_data`，再走外层 [add_header](file:///workspace/hexin.py#L263-L299)（注意这里 `is_encrypt=False`，因为内层已处理）

## 业务请求的“加密 payload”封包

行情/预下单/提交等请求，最终都会调用 [add_header](file:///workspace/hexin.py#L263-L299) 且 `is_encrypt=True`：
- 在 payload 前拼 `id(2 bytes) + qs_login_header(2 bytes) + 00 00`（见 [hexin.py](file:///workspace/hexin.py#L265-L268)）
- padding 到 8 字节倍数
- 用 `server_key` 做 3DES 加密（见 [hexin.py](file:///workspace/hexin.py#L269-L272)）

