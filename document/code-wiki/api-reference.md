# 关键类与函数（API Reference）

本节以“入口函数/核心调用点”为主，给出定位链接与职责说明，便于二次开发与调试。

## hexin.py（主流程/会话/封包/分发）

**收发与会话**
- [sendAndRecv(data_func, *args)](file:///workspace/hexin.py#L650-L657)
  - 调用 `data_func(*args)` 生成 `(data, id)`，发送后等待同 `id` 回包并返回解析结果字符串
- [recv_factory(id, *datas)](file:///workspace/hexin.py#L221-L252)
  - 接收 socket 数据并做简化粘包处理：扫描 `DATA_MARK` → 读取长度 → 切帧 → 调 `handle_data`
- [get_pack_id()](file:///workspace/hexin.py#L255-L261)
  - 全局自增包 id；源码注释表明 id 不可复用，否则会掉线

**封包**
- [add_header(data, data_header, is_encrypt)](file:///workspace/hexin.py#L263-L299)
  - 最外层 framing + MiniDataHead 序列化
  - `is_encrypt=True` 时对 payload 做 3DES，并同步更新 `data_header.dataLength/type`

**解包与分发**
- [handle_data(data)](file:///workspace/hexin.py#L31-L218)
  - 输入：单帧二进制内容（不含最外层 `FD FD FD FD + length + 00`）
  - 输出：`(ret_data: str, ret_id: int)`，其中 `ret_id` 用于请求匹配
  - 职责：解析头 →（可能）3DES 解密 →（可能）Snappy 解压 → 按 `mark` 分发解析

**业务请求构造**
- [get_hexin_connect_data(passport_dat)](file:///workspace/hexin.py#L383-L443)
  - 同花顺连接认证；passport_dat 非空时走“复用登录态”分支
- [get_hexin_login_sms_data(account)](file:///workspace/hexin.py#L445-L468)
  - 发送短信验证码请求（account 字段会做 RSA→base64→urlencode）
- [get_hexin_login_data(account, password, isSMS)](file:///workspace/hexin.py#L471-L509)
  - 同花顺登录（密码登录 or 验证码登录）
- [get_qs_login_data(account, password, txmm, qsid, wtid, dtkltype)](file:///workspace/hexin.py#L302-L381)
  - 券商交易登录（混合加密封包，见协议章节）
- [get_price_data_4491(code)](file:///workspace/hexin.py#L544-L573)
  - 行情请求（reqctrl=4491）
- [get_prepurchase_data(code, price, quantity)](file:///workspace/hexin.py#L512-L540)
  - 预下单确认（reqctrl=4507）
- [get_purchase_data(code, price, quantity)](file:///workspace/hexin.py#L605-L635)
  - 提交申购（reqctrl=2001）
- [get_cate_info()](file:///workspace/hexin.py#L638-L647)
  - HTTP 拉取新债列表并筛选当日申购标的（按 `sgDate == today`）

## constants.py（配置与协议常量）

- 同花顺 TCP 网关：[CONNECT_HOST/CONNECT_PORT](file:///workspace/constants.py#L3-L6)
- 新债列表接口：[CATE_URL](file:///workspace/constants.py#L7-L9)
- 外层帧标记：[DATA_MARK](file:///workspace/constants.py#L10-L12)
- 券商登录密钥块 RSA 参数：[RSA_E/RSA_N/RSA_KEY_HEADER](file:///workspace/constants.py#L16-L21)
- 同花顺登录公钥：[RSA_KEY](file:///workspace/constants.py#L22-L28)
- 设备信息（需配置）：[TYPE/UDID/IMEI/IMSI/MAC/HD_INFO](file:///workspace/constants.py#L47-L57)
- 调试/日志开关：[debug/log](file:///workspace/constants.py#L59-L65)

## rsa_utils.py（RSA 加密）

- [rsa_encrypt(data: bytes) -> bytes](file:///workspace/rsa_utils.py#L8-L13)
  - 使用 [constants.RSA_KEY](file:///workspace/constants.py#L22-L28) 做 PKCS#1 v1.5 RSA 加密（用于同花顺登录字段）
- [rsa_encrypt_key(data: bytes) -> bytes](file:///workspace/rsa_utils.py#L15-L21)
  - 将 bytes 转大整数后做幂模 `pow(data, RSA_E, RSA_N)`，返回固定 64 字节块（用于券商登录 `enc_key`）
  - 该函数当前会 `print(constants.RSA_N)`（见 [rsa_utils.py](file:///workspace/rsa_utils.py#L19-L21)）

## header.py / OutputStream.py（解析基础设施）

- [MiniDataHead](file:///workspace/header.py#L4-L24)
  - 读取 24 字节头，作为解密/解压判断与分发依据
- [OutputStream](file:///workspace/OutputStream.py#L1-L72)
  - 二进制读取器：`readInt/readUnsignedShort/readUTF/readBytes/...`

## dataHelper.py / StuffStructStream.py / ftj.py（结构化数据解码）

- [dataHelper.handle_case_0(data_header, decode_Data)](file:///workspace/dataHelper.py#L58-L85)
  - `mark=0` 的主入口：识别 `tb/cv`，对 `tb` 解析出 JSON 字符串
- [StuffStructStream.d(decode_Data)](file:///workspace/StuffStructStream.py#L125-L131)
  - 读取结构流头并在条件满足时触发 `b_out`（对流进行“还原/重排”）
- [ftj.ftj_b(...)](file:///workspace/ftj.py#L14-L371)
  - 底层重排/解码算法（来自反编译翻译）

## stuffTextData.py / stuffInteractData.py（文本与交互）

- [stuffTextData](file:///workspace/stuffTextData.py#L4-L40)
  - 解析标题/正文，附带 type/id/reCode 等字段（供业务侧打印）
- [stuffInteractData](file:///workspace/stuffInteractData.py)
  - 解析交互确认弹窗类消息（例如“您是否确认以上委托?”）

