# 模块说明

本仓库没有按“包/模块”组织，而是以多个 Python 文件承担不同职责。下面按“职责”维度整理。

## 业务与会话
- **主业务流程与会话管理**：[hexin.py](file:///workspace/hexin.py)
  - TCP 连接创建与全局 socket：[hexin.py](file:///workspace/hexin.py#L660-L668)
  - 同步式 RPC：发包→等待指定 id 回包：[sendAndRecv](file:///workspace/hexin.py#L650-L657)、[recv_factory](file:///workspace/hexin.py#L221-L252)
  - 业务流程：连接认证/登录/券商登录/申购循环：[hexin.py](file:///workspace/hexin.py#L699-L767)

## 配置与常量
- **协议/设备/应用信息常量**：[constants.py](file:///workspace/constants.py)
  - 同花顺 TCP 网关与新债 HTTP URL：[constants.py](file:///workspace/constants.py#L3-L9)
  - 包 framing 标志 `DATA_MARK`：[constants.py](file:///workspace/constants.py#L10-L12)
  - RSA 参数（券商密钥块）与同花顺登录公钥：[constants.py](file:///workspace/constants.py#L16-L28)
  - 设备信息（需按用户真实设备填写/生成）：[constants.py](file:///workspace/constants.py#L47-L57)
  - 调试/日志开关：`debug` / `log`：[constants.py](file:///workspace/constants.py#L59-L65)

## 协议封包/解包（基础设施）
- **包头结构**：[MiniDataHead](file:///workspace/header.py#L4-L24)
  - 头字段被用于：解密/解压判断、分发 `mark`、以及匹配请求 id
- **字节流读取器**：[OutputStream](file:///workspace/OutputStream.py#L1-L72)
  - 提供 `readUnsignedShort/readInt/readUTF/readBytes` 等 API 供所有解析器复用

## 加密与压缩
- **3DES（代码中命名为 DES）**：[Des.py](file:///workspace/Des.py)
  - 用途：对“券商会话数据体”、以及 `add_header(..., is_encrypt=True)` 的 payload 做加/解密（调用点见 [hexin.py](file:///workspace/hexin.py#L47-L51) 与 [hexin.py](file:///workspace/hexin.py#L265-L272)）
- **RSA 加密工具**：[rsa_utils.py](file:///workspace/rsa_utils.py)
  - `rsa_encrypt`：同花顺登录字段 RSA（PKCS#1 v1.5）加密（调用点见 [get_hexin_login_data](file:///workspace/hexin.py#L471-L509)）
  - `rsa_encrypt_key`：券商登录“会话密钥块”幂模加密（调用点见 [get_qs_login_data](file:///workspace/hexin.py#L359-L380)）
- **Snappy**：通过 `snappy.uncompress` 处理压缩包（接收侧见 [hexin.py](file:///workspace/hexin.py#L62-L67)）

## 解析分发（接收侧）
- **收包统一入口（解密/解压/分发）**：[handle_data](file:///workspace/hexin.py#L31-L218)
  - 解密/解压：按 `data_header.type` 解析 `enc_type` 与压缩位
  - 分发：`mark = data_header.type & 15`，用字典模拟 switch，典型 case：
    - `case_0`：结构化 tb/cv（见 [dataHelper.handle_case_0](file:///workspace/dataHelper.py#L58-L85)）
    - `case_6`：同花顺连接认证/登录结果（含 `passport.dat` 写入与 `qs_login_header` 提取）
    - `case_4`：券商登录结果（证券登录成功/失败）
    - `case_13/15`：交互确认/系统文本消息

## 结构化数据（tb/cv）解码
- **case_0 主处理**：[handle_case_0](file:///workspace/dataHelper.py#L58-L85)
  - 识别 `tb`/`cv`，对 `tb` 解析为 `{"TableHeader": ..., "TableData": ...}` JSON 字符串
- **结构流解析器**：[StuffStructStream](file:///workspace/StuffStructStream.py#L19-L131)
  - 来自反编译翻译，负责读取结构头并在需要时调用 `b_out` 做“重排/还原”
- **重排/解码核心算法**：[ftj.py](file:///workspace/ftj.py)
  - 被 [StuffStructStream.b_out](file:///workspace/StuffStructStream.py#L50-L88) 调用，属于底层算法实现
- **表格容器**：[StuffTableStruct](file:///workspace/StuffTableStruct.py)

## 文本与交互消息
- **系统文本消息**：[stuffTextData](file:///workspace/stuffTextData.py)
- **交互确认消息**：[stuffInteractData](file:///workspace/stuffInteractData.py)

## 逆向辅助（非主链路）
- **Frida Hook**：[hookths.py](file:///workspace/hookths.py)
  - 用于抓取安卓端 Snappy 与 3DES/RSA 的明文/密钥，辅助校验协议实现

## 数据文件
- **券商参数清单**：[券商参数.txt](file:///workspace/%E5%88%B8%E5%95%86%E5%8F%82%E6%95%B0.txt)
  - 格式：`券商名称|qsid|wtid|dtkltype`（被 [hexin.py](file:///workspace/hexin.py#L681-L688) 手工填写使用）

