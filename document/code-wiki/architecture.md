# 整体架构

项目以单脚本 [hexin.py](file:///workspace/hexin.py) 为“胶水层”，把网络收发、协议封包/解包、加密/压缩、以及业务流程（登录/券商登录/申购）串成同步调用链。

## 运行时组件
- **业务入口（脚本主流程）**：[hexin.py](file:///workspace/hexin.py#L660-L769)
- **HTTP 数据源（拉取当日可申购标的）**：`GET` [constants.CATE_URL](file:///workspace/constants.py#L7-L9)，实现见 [get_cate_info](file:///workspace/hexin.py#L638-L647)
- **TCP 交易通道（同花顺主站）**：`mobi2.hexin.cn:9528`（见 [constants.py](file:///workspace/constants.py#L3-L6)），连接创建见 [hexin.py](file:///workspace/hexin.py#L660-L668)

## 数据流（从启动到申购）

```mermaid
sequenceDiagram
  autonumber
  participant U as User
  participant H as hexin.py
  participant C as CATE_URL(HTTP)
  participant S as THS(mobi2.hexin.cn:9528)

  H->>C: GET /ipo/bond/cate/info/
  C-->>H: JSON(包含 sgCode/sgDate/today)
  H->>S: connect()
  H->>S: 连接认证(get_hexin_connect_data)
  S-->>H: 回包(case_6: qs_login_header + passport_dat/登录状态)

  alt 需要手机号登录
    H->>U: 输入同花顺手机号/验证码
    H->>S: 发送短信(get_hexin_login_sms_data)
    S-->>H: ret code=0/失败
    H->>S: 验证码登录(get_hexin_login_data)
    S-->>H: 登录成功/失败
  end

  H->>S: 券商登录(get_qs_login_data)
  S-->>H: 证券登录成功/失败(case_4)

  loop 对每个 sgCode
    H->>S: 行情(get_price_data_4491)
    S-->>H: tb/cv 或 文本消息
    H->>S: 预下单确认(get_prepurchase_data)
    S-->>H: 交互确认(您是否确认以上委托?)
    H->>S: 提交申购(get_purchase_data)
    S-->>H: 委托已提交/失败原因
  end
```

## 分层视角

```mermaid
flowchart TB
  A[业务流程层<br/>hexin.py 顶层 main] --> B[会话层<br/>sendAndRecv/recv_factory]
  B --> C[协议层<br/>add_header + MiniDataHead]
  C --> D[加密/压缩层<br/>Des + rsa_utils + snappy]
  C --> E[解析分发层<br/>handle_data(mark switch)]
  E --> F[结构化数据层<br/>dataHelper/StuffStructStream/ftj]
  E --> G[文本/交互层<br/>stuffTextData/stuffInteractData]
```

## 关键状态与缓存
- **passport.dat**：同花顺连接认证返回的“保持登录”数据，下次启动会优先读取并复用（读写点见 [hexin.py](file:///workspace/hexin.py#L704-L709) 与 [hexin.py](file:///workspace/hexin.py#L124-L131)）
- **qs_login_header**：从同花顺连接认证回包中取 2 字节，后续加密包构造时会拼到明文头部（提取见 [hexin.py](file:///workspace/hexin.py#L120-L123)，使用见 [add_header](file:///workspace/hexin.py#L263-L279)）
- **server_key**：会话 16 字节密钥，作为 3DES 加/解密 key（生成见 [hexin.py](file:///workspace/hexin.py#L676-L680)）

