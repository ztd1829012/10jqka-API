# Code Wiki（10jqka-API）

本仓库是一个以脚本形式实现的“同花顺安卓端交易协议”逆向工程示例，当前重点覆盖“可转债打新”链路：拉取当日可申购列表 → 连接同花顺主站 →（必要时）手机号验证码登录 → 券商交易登录 → 循环对每个标的进行行情/预下单/提交申购。

**目录**
- [整体架构](./architecture.md)
- [模块说明](./modules.md)
- [协议与加密](./protocol.md)
- [关键类与函数（API Reference）](./api-reference.md)
- [运行与配置（Runbook）](./runbook.md)

**仓库结构速览**
- 入口脚本：[hexin.py](file:///workspace/hexin.py)
- 全局常量/设备信息/协议常量：[constants.py](file:///workspace/constants.py)
- RSA 加密（同花顺登录、公钥；券商会话密钥块加密）：[rsa_utils.py](file:///workspace/rsa_utils.py)
- 3DES（代码中命名为 DES）：[Des.py](file:///workspace/Des.py)
- 协议头解析：[`MiniDataHead`](file:///workspace/header.py)
- 字节流读取工具：[`OutputStream`](file:///workspace/OutputStream.py)
- 结构化数据（tb/cv）解码：[`handle_case_0`](file:///workspace/dataHelper.py)
- 结构流还原/重排（来自反编译翻译）：[`StuffStructStream`](file:///workspace/StuffStructStream.py)、[`ftj_b`](file:///workspace/ftj.py)
- 文本/交互消息：[`stuffTextData`](file:///workspace/stuffTextData.py)、[`stuffInteractData`](file:///workspace/stuffInteractData.py)
- 券商参数数据源：[券商参数.txt](file:///workspace/%E5%88%B8%E5%95%86%E5%8F%82%E6%95%B0.txt)
- 逆向分析笔记（原作者）：[document/挂机赚钱之可转债打新-同花顺逆向分析笔记.md](file:///workspace/document/%E6%8C%82%E6%9C%BA%E8%B5%9A%E9%92%B1%E4%B9%8B%E5%8F%AF%E8%BD%AC%E5%80%BA%E6%89%93%E6%96%B0-%E5%90%8C%E8%8A%B1%E9%A1%BA%E9%80%86%E5%90%91%E5%88%86%E6%9E%90%E7%AC%94%E8%AE%B0.md)

**架构一图流**

```mermaid
flowchart LR
  subgraph Local[本地脚本]
    HEXIN[hexin.py<br/>业务流程/收发/解析分发]
    CONST[constants.py<br/>设备/协议常量]
    CRYPTO[rsa_utils.py + Des.py<br/>RSA + 3DES]
    PARSE[OutputStream + MiniDataHead<br/>二进制解析基础设施]
    TB[dataHelper + StuffStructStream + ftj<br/>tb/cv 结构流解码]
    MSG[stuffTextData / stuffInteractData<br/>文本/交互消息解析]
  end

  subgraph Remote[远端服务]
    CATE[CATE_URL<br/>新债列表HTTP接口]
    THS[mobi2.hexin.cn:9528<br/>同花顺主站TCP]
  end

  HEXIN --> CONST
  HEXIN --> CRYPTO
  HEXIN --> PARSE
  HEXIN --> TB
  HEXIN --> MSG

  HEXIN -- HTTP GET --> CATE
  HEXIN -- TCP --> THS
```

**主流程（高层）**
- 获取当日申购列表：[`get_cate_info`](file:///workspace/hexin.py#L638-L647) → HTTP GET [constants.CATE_URL](file:///workspace/constants.py#L7-L9)
- 连接与认证：[`get_hexin_connect_data`](file:///workspace/hexin.py#L383-L443) → [`sendAndRecv`](file:///workspace/hexin.py#L650-L657) → [`recv_factory`](file:///workspace/hexin.py#L221-L252)
-（必要时）手机号验证码登录：[`get_hexin_login_sms_data`](file:///workspace/hexin.py#L445-L468) / [`get_hexin_login_data`](file:///workspace/hexin.py#L471-L509)
- 券商交易登录：[`get_qs_login_data`](file:///workspace/hexin.py#L302-L381)（混合加密：RSA 加密会话密钥块 + 3DES 加密数据体）
- 循环对每个 code：行情 4491 → 预下单 4507 → 提交 2001：[`get_price_data_4491`](file:///workspace/hexin.py#L544-L573)、[`get_prepurchase_data`](file:///workspace/hexin.py#L512-L541)、[`get_purchase_data`](file:///workspace/hexin.py#L605-L635)

