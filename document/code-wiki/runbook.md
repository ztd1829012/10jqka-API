# 运行与配置（Runbook）

## 运行前提
- Python：建议 Python 3.x
- 网络：可直连同花顺主站 `mobi2.hexin.cn:9528`（见 [constants.py](file:///workspace/constants.py#L3-L6)）
- 账号：
  - 同花顺手机号（首次可能需要短信验证码登录）
  - 券商交易账号/密码（用于券商登录与申购）

## 安装依赖

仓库未提供 `requirements.txt/pyproject.toml`，需手动安装三方依赖：

```bash
pip install requests python-snappy pycryptodome rsa
```

## 配置

### 1）配置设备信息（必填）

编辑 [constants.py](file:///workspace/constants.py#L47-L57)：
- `TYPE`：机型
- `UDID/IMEI/IMSI/MAC`：设备标识
- `HD_INFO`：由上面字段拼接生成（源码已拼接）

### 2）配置券商账号与参数（必填）

编辑 [hexin.py](file:///workspace/hexin.py#L681-L688)：
- `wtaccount`：券商账户
- `wtpassword`：券商密码
- `qsid / wtid / dtkltype`：券商参数

券商参数来源：[券商参数.txt](file:///workspace/%E5%88%B8%E5%95%86%E5%8F%82%E6%95%B0.txt)（格式：`券商名称|qsid|wtid|dtkltype`）。

### 3）调试与日志开关（可选）

[constants.py](file:///workspace/constants.py#L59-L65)：
- `debug=0`：正常联网运行
- `debug=1`：调试模式（源码逻辑为“不进行网络连接”）
- `log=1`：输出收发包 hex 与 `data_mark`
- `log=0`：仅输出关键节点

## 运行

```bash
python hexin.py
```

首次运行若提示“需要手机号登录”，按提示输入：
- `输入同花顺手机号:`
- `输入验证码:`

交互位置见 [hexin.py](file:///workspace/hexin.py#L713-L730)。

## 运行结果与产物
- 标准输出：连接成功、登录结果、券商登录结果，以及每个标的申购结果
- 本地文件：`passport.dat`
  - 用途：保持同花顺登录态，下次运行会优先读取并复用（读取见 [hexin.py](file:///workspace/hexin.py#L704-L709)，写入见 [hexin.py](file:///workspace/hexin.py#L124-L131)）

## 常见问题排查
- **HTTP 拉取新债失败**
  - 代码使用 `verify=False`（见 [get_cate_info](file:///workspace/hexin.py#L640-L642)），但接口本身可能不稳定（见 [constants.py](file:///workspace/constants.py#L7-L9) 注释）
  - 建议先单独运行 `get_cate_info()` 或抓包确认返回 JSON
- **券商登录失败（“证券登录失败”）**
  - 核查 `wtaccount/wtpassword/qsid/wtid/dtkltype` 是否与券商匹配
  - 检查设备信息是否为空/非法（`TYPE/UDID/IMEI/IMSI/MAC`）
- **收发包解析异常**
  - 打开 `constants.log=1`，观察 `recv:` 与 `data_mark=` 分支（见 [hexin.py](file:///workspace/hexin.py#L230-L232)、[hexin.py](file:///workspace/hexin.py#L74-L78)）
  - 若遇到 `RSA!!!` 或 `AES!!!` 分支（debug 模式会 assert），说明出现了尚未覆盖的包型（见 [hexin.py](file:///workspace/hexin.py#L52-L61)）

