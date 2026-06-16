# 2026-06 研究交接总结

## 目的

这份文档用于把本轮围绕“同花顺自动打新 / 条件单管理 / TradeApi 调用链”的有效上下文固定到仓库里，方便后续在新的环境中继续研究。

当前仓库磁盘上保留的是旧版 Python 协议实现与部分文档；本轮会话中还做过新版 APK 下载、`jadx` 反编译与调用链追踪，但对应产物未保留在当前工作区，因此这里把关键结论、可复现步骤、下一步建议全部写清楚。

## 当前仓库里已经存在的关键文件

- [readme.md](file:///workspace/readme.md)
  - 旧仓库使用说明，主入口是 `hexin.py`
- [hexin.py](file:///workspace/hexin.py)
  - 旧版 TCP/文本协议实现
- [constants.py](file:///workspace/constants.py)
  - 主机、端口、设备参数、密钥等
- [hookths.py](file:///workspace/hookths.py)
  - Frida Hook 脚本
- [parse_hook_log.py](file:///workspace/parse_hook_log.py)
  - 本轮新增的 hook 日志离线解析工具
- [hook-log-parser.md](file:///workspace/document/hook-log-parser.md)
  - `parse_hook_log.py` 的使用说明
- [挂机赚钱之可转债打新-同花顺逆向分析笔记.md](file:///workspace/document/%E6%8C%82%E6%9C%BA%E8%B5%9A%E9%92%B1%E4%B9%8B%E5%8F%AF%E8%BD%AC%E5%80%BA%E6%89%93%E6%96%B0-%E5%90%8C%E8%8A%B1%E9%A1%BA%E9%80%86%E5%90%91%E5%88%86%E6%9E%90%E7%AC%94%E8%AE%B0.md)
  - 早期旧协议逆向记录

## 已明确的旧仓库结论

### 1. 旧协议基线已经过时

实测过程中，旧仓库主线已经无法按原样工作：

- 旧新债 HTTP 接口返回 `403`
- 旧 TCP 主机 `mobi2.hexin.cn:9528` 超时
- 将主机切到新版 APK 地址表里的 `mobi2.123ths.com` 后，当前沙箱环境下仍超时

因此，继续硬修旧版 `hexin.py` 的边际收益很低。

### 2. 旧仓库仍然有参考价值

虽然旧协议本身过时，但以下内容仍然有价值：

- 包头结构：`MiniDataHead`
- 统一发包链：
  - 组包函数
  - `add_header()`
  - `sendAndRecv()`
  - `recv_factory()`
  - `handle_data()`
- 文本协议里的 `id` / `reqctrl`
- 券商登录 TLV 结构
- Hook 思路与动态分析工具链

## 本轮新增的可复用工具链

### 1. `parse_hook_log.py`

本轮新增的 [parse_hook_log.py](file:///workspace/parse_hook_log.py) 可以直接解析 `hookths.py` 导出的十六进制日志，自动提取：

- 包头字段
- `frame_id`
- 文本协议中的 `id`
- 文本协议中的 `reqctrl`
- 连接认证宽字符内容
- 券商登录 TLV 内容

它已经是当前仓库里最实用的动态分析辅助脚本之一。

### 2. 当前已知的旧协议 `reqctrl` 语义

通过旧仓库代码与工具链整理，当前已知：

- `4304`
  - 同花顺账号登录
- `4491`
  - 价格查询第一步
- `4492`
  - 价格查询第二步
- `4507`
  - 预下单确认
- `2001`
  - 正式申购 / 委托提交

这些值已经内置进 `parse_hook_log.py` 的阶段识别映射中。

## 本轮新版 APK 研究结论

### 1. 使用的 APK 信息

本轮下载并分析过最新版同花顺主包，关键信息如下：

- 包名：
  - `com.hexin.plat.android`
- 版本：
  - `11.54.04`
- 下载直链：
  - `https://s.thsi.cn/staticS3/mobileweb-upload-static-server.file/mobileweb/openbeta/f83d4bcd-44ae-4301-afd2-da274b0d6484.apk`

这条直链是本轮后期由用户提供并成功使用的，后续在新环境中可直接复用。

### 2. 新版 APK 中仍然存在的关键类/能力

通过字符串检索与定向 `jadx` 反编译，已经确认最新版主包里仍然出现并可继续追踪的关键类/符号：

- `TradeApiBuilder`
- `TradeApiReqParam`
- `TradeApiRsp`
- `TradeApiCall`
- `ApiTrade`
- `TradeApiManager`
- `NestConditionOrderReq`
- `nest_condition_order_query`
- `JumpToOrderNewStockJSInterface`
- `OrderNewStockStateJSInterface`
- `HasApplyStockInfoJSInterface`
- `XGSGCalendarProtocol`
- `ConditionCommonRequestInterface`
- `ConditionOrderJumpSupportCtrl`
- `AutoOrderManager`

这说明新版 App 里：

- 打新入口仍然存在
- 已申购查询仍然存在
- 打新状态查询仍然存在
- 条件单查询与条件单管理仍然存在

## 已确认的新版 App 高层结构

### 1. H5 / JSBridge 层

这层负责：

- 打新入口
- 已申购代码查询
- 打新状态查询
- 条件单按钮样式与页面跳转

已确认的典型类：

- `JumpToOrderNewStockJSInterface`
- `HasApplyStockInfoJSInterface`
- `OrderNewStockStateJSInterface`
- `XGSGCalendarProtocol`

### 2. TradeApi / RPC 层

这层负责：

- 请求对象构造
- `serviceMethod` 绑定
- 发送中心注入
- 响应回调

已确认的核心类：

- `TradeApiReqParam`
- `TradeApiBuilder`
- `TradeApiCall`
- `TradeApiRsp`
- `ApiTrade`
- `TradeApiManager`

### 3. 条件单结果管理层

这层负责：

- 查询条件单
- 解析返回的 `JsonArray`
- 抽出 `order_sys_id` / `pre_order_no` / `nest_condition_info`
- 存入条件单上下文管理器

已确认的核心混淆类：

- `let`
- `xwy`
- `ywy`

## 已经钉实的调用链结论

### 1. 发送闭环

这条链已经能确认到源码级结构：

```text
ApiTrade / 其它 API 工厂
-> TradeApiBuilder
-> TradeApiCall
-> TradeApiRsp
-> CallServerReqInterceptor
-> dgt / SendMsgCenter.sendMsg(...)
```

其中：

- `TradeApiBuilder.u(...)`
  - 注入 `sendMsgCenter`
- `TradeApiRsp.CallServerReqInterceptor`
  - 最终调用 `dgt.a(tradeApiRsp, tradeApiReqParam, continuation)`
- `dgt`
  - 就是 `SendMsgCenter` 接口

### 2. 登录发送中心

登录不是裸走同一条默认 transport，而是：

```text
ApiTrade.login(...)
-> builder.u(ApiTrade$sendLoginMsgCenter$1)
-> CallServerReqInterceptor
-> ApiTrade$sendLoginMsgCenter$1.sendMsg(...)
-> SendAnyMsgCenter.sendMsg(...)
```

且 `ApiTrade$sendLoginMsgCenter$1` 的职责已经明确：

- 检查 `UserLoginReq` 当前是否已有目标信息
- 没有的话先补齐 `TradeCollectInfo`
- 再交给共享发送中心

### 3. 条件单查询闭环

条件单查询已经可以确认是一条真实 RPC 链，而不是只停留在 H5 页面跳转层：

```text
TradeApiManager.queryNestConditionOrder
-> let.f28638a.f(baseAccount)
-> TradeApiBuilder<JsonArray, NestConditionOrderReq>
-> NestConditionOrderReq
-> serviceMethod = nest_condition_order_query
-> CallServerReqInterceptor
-> SendMsgCenter.sendMsg(...)
-> success(JsonArray)
-> xwy.f40488a.b(jsonArray, accountIdentify)
-> ywy 条件单上下文缓存
```

### 4. `NestConditionOrderReq`

这里最关键的一点已经不是推测，而是源码确认：

- `NestConditionOrderReq`
- `serviceMethod = nest_condition_order_query`

这意味着“条件单查询”的真实请求名已经钉死。

## H5 层与 TradeApi 层的关系

目前最稳的结论是：

- H5 / JSBridge 层
  - 负责页面入口
  - 负责状态展示
  - 负责路由与按钮逻辑
- TradeApi 层
  - 负责真实请求对象构造
  - 负责 serviceMethod
  - 负责发送中心与回调

所以两层关系不是互斥，而是并行协作。

## 已经确认过的重要页面 / 业务号语义

这部分是在会话中已经确认过、但当前工作区没有保留 APK 反编译输出的关键结论：

- 业务号 `25`
  - 对应打新 / IPO 条件单入口
- 页面 `3046`
  - IPO 条件单设置页
- 页面 `3047`
  - IPO 条件单查询页

H5 日历页逻辑大致是：

- 如果已有条件单
  - 跳 `3047`
- 否则
  - 跳 `3046`

## 当前仍缺的最后一小段

尽管核心链已经建立，仍有几块值得继续深挖：

- 共享 `SendAnyMsgCenter` 的具体底层 transport 实现类
- `ywy` 的完整缓存结构与消费点
- `JumpToOrderNewStockJSInterface / OrderNewStockStateJSInterface / XGSGCalendarProtocol`
  - 与 `TradeApiManager` 的最终联动边界
- `ConditionOrderJumpSupportCtrl` / `AutoOrderManager`
  - 如何消费 `ywy`/条件单状态

但从“确认真实调用边界”的目标看，核心部分已经完成。

## 在新环境中建议优先恢复的产物

建议后续进入新环境后，按下面顺序快速恢复工作状态：

### 1. 下载 APK

直接使用这条可用链接：

```text
https://s.thsi.cn/staticS3/mobileweb-upload-static-server.file/mobileweb/openbeta/f83d4bcd-44ae-4301-afd2-da274b0d6484.apk
```

### 2. 安装 `jadx`

本轮实际使用的版本是：

- `jadx 1.5.5`

GitHub release:

```text
https://github.com/skylot/jadx/releases/download/v1.5.5/jadx-1.5.5.zip
```

### 3. 优先定向反编译这些类

- `com.hexin.futures.trade.api.rpc.TradeApiReqParam`
- `com.hexin.futures.trade.api.rpc.TradeApiRsp`
- `com.hexin.futures.trade.api.rpc.TradeApiBuilder`
- `com.hexin.futures.trade.api.rpc.TradeApiCall`
- `com.hexin.futures.trade.api.rpc.ApiTrade`
- `com.myhexin.b2c.android.futures.weituo.wtmodule.newwt.TradeApiManager`
- `com.hexin.futures.trade.bean.apifield.assistance.NestConditionOrderReq`
- `com.hexin.futures.trade.api.rpc.ApiTrade$sendLoginMsgCenter$1`
- `defpackage.let`
- `defpackage.xwy`
- `defpackage.ywy`
- `defpackage.dgt`

### 4. `jadx` 建议参数

如果某些方法体被跳过，优先尝试：

```bash
jadx --show-bad-code --decompilation-mode simple ...
```

这在本轮中成功抠出了 `ApiTrade$sendLoginMsgCenter$1.sendMsg(...)` 的主体逻辑。

### 5. 与当前仓库协同的动态分析路径

如果后续要结合运行时日志继续推进，直接复用：

- [hookths.py](file:///workspace/hookths.py)
- [parse_hook_log.py](file:///workspace/parse_hook_log.py)

工作流：

```text
Frida 抓日志
-> parse_hook_log.py 解析 id / reqctrl / frameId / TLV
-> 对照旧仓库与新版 APK 继续补链
```

## 总结

后续换环境继续研究时，最重要的不是再从旧版 `hexin.py` 开始修协议，而是沿着下面这条主线继续：

```text
H5 入口 / 状态层
-> TradeApiBuilder / TradeApiRsp / SendMsgCenter
-> TradeApiManager.queryNestConditionOrder
-> NestConditionOrderReq(serviceMethod = nest_condition_order_query)
-> xwy / ywy 条件单上下文管理
```

如果要实现“自动打新 + 条件单管理”的新版方案，这条链是当前最可靠的切入点。
