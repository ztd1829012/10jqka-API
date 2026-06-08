from __future__ import annotations

import argparse
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable


HEX_LINE_RE = re.compile(r"^(?P<tag>[^:]+):(?P<body>(?:[0-9A-Fa-f]{2}\s+)+[0-9A-Fa-f]{2}|\s*)$")
TEXT_FIELD_RE = re.compile(r"(?m)^(?P<key>[A-Za-z_][A-Za-z0-9_]*)=(?P<value>.*)$")
OUTER_PREFIX = b"\xfd\xfd\xfd\xfd"

FRAME_ID_MAP = {
    0x806: "同花顺登录",
    0xA2A: "券商登录/交易通道",
    0xA7A: "交易查询/预下单/提交",
    0x107E: "验证码发送",
}

REQCTRL_MAP = {
    "2001": "正式申购/委托提交",
    "4304": "同花顺账号登录",
    "4491": "价格查询第一步",
    "4492": "价格查询第二步",
    "4507": "预下单确认",
}

ID_MAP = {
    "1001": "登录动作",
    "1101": "HTTP/验证码动作",
    "1804": "交易查询/预下单动作",
    "1820": "正式委托动作",
    "2054": "登录框架",
    "2682": "交易框架",
    "4222": "验证码框架",
}

BROKER_TLV_TAGS = {
    2: "account",
    3: "password",
    4: "tx_password",
    5: "reserved_5",
    6: "qssj",
    7: "reqpage",
    8: "flag_8",
    9: "hd_info",
    10: "reserved_10",
    11: "reserved_11",
    12: "reserved_12",
    13: "flag_13",
    14: "reserved_14",
    15: "reserved_15",
    16: "reserved_16",
    17: "reserved_17",
    18: "reserved_18",
}


@dataclass(slots=True)
class MiniDataHead:
    head_length: int
    packet_id: int
    packet_type: int
    page_id: int
    data_length: int
    frame_id: int
    text_length: int
    session_type: int


@dataclass(slots=True)
class BrokerTlvField:
    tag: int
    name: str
    length: int
    value: str


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="解析 hookths.py 导出的十六进制日志")
    parser.add_argument("log_file", help="hook 日志文件路径")
    parser.add_argument("--limit", type=int, default=50, help="最多输出多少条解析结果")
    return parser.parse_args()


def decode_hex_line(line: str) -> tuple[str, bytes] | None:
    match = HEX_LINE_RE.match(line.strip())
    if not match:
        return None
    tag = match.group("tag").strip()
    body = match.group("body").strip()
    if not body:
        return tag, b""
    raw = bytes(int(part, 16) for part in body.split())
    return tag, raw


def parse_header(raw: bytes) -> MiniDataHead | None:
    if len(raw) < 28:
        return None
    head_length = int.from_bytes(raw[0:2], "little")
    if head_length not in (24, 28):
        return None
    return MiniDataHead(
        head_length=head_length,
        packet_id=int.from_bytes(raw[2:6], "little"),
        packet_type=int.from_bytes(raw[6:10], "little"),
        page_id=int.from_bytes(raw[10:12], "little"),
        data_length=int.from_bytes(raw[12:16], "little"),
        frame_id=int.from_bytes(raw[16:20], "little"),
        text_length=int.from_bytes(raw[20:24], "little"),
        session_type=int.from_bytes(raw[24:28], "little"),
    )


def strip_outer_wrapper(raw: bytes) -> bytes:
    if len(raw) < 13 or not raw.startswith(OUTER_PREFIX):
        return raw
    return raw[13:]


def decode_text(raw: bytes) -> str:
    for encoding in ("utf-8", "gbk"):
        try:
            text = raw.decode(encoding)
            if _printable_ratio(text) > 0.7:
                return text
        except UnicodeDecodeError:
            pass

    if len(raw) >= 2:
        try:
            wide_len = int.from_bytes(raw[0:2], "little")
            wide_bytes = raw[2 : 2 + wide_len * 2]
            text = wide_bytes.decode("utf-16le")
            if _printable_ratio(text) > 0.7:
                return text
        except UnicodeDecodeError:
            pass

    return ""


def _printable_ratio(text: str) -> float:
    if not text:
        return 0.0
    printable = sum(1 for ch in text if ch.isprintable() or ch in "\r\n\t")
    return printable / len(text)


def extract_fields(text: str) -> dict[str, str]:
    fields: dict[str, str] = {}
    for match in TEXT_FIELD_RE.finditer(text):
        fields[match.group("key")] = match.group("value").strip()
    return fields


def classify_stage(header: MiniDataHead | None, fields: dict[str, str]) -> str:
    if "ScreenWidth" in fields or "AppletVersion" in fields:
        return "连接认证"
    reqctrl = fields.get("reqctrl")
    if reqctrl and reqctrl in REQCTRL_MAP:
        return REQCTRL_MAP[reqctrl]
    req_id = fields.get("id")
    if req_id and req_id in ID_MAP:
        return ID_MAP[req_id]
    if header is not None and header.frame_id in FRAME_ID_MAP:
        return FRAME_ID_MAP[header.frame_id]
    return "未知阶段"


def looks_like_broker_tlv(raw: bytes) -> bool:
    if len(raw) < 10:
        return False
    if raw.startswith(b"\x13\x02"):
        return True
    if len(raw) >= 10 and raw[6:8] == b"\x13\x02":
        return True
    return False


def parse_broker_tlv(raw: bytes) -> list[BrokerTlvField]:
    payload = raw
    if len(payload) >= 10 and payload[6:8] == b"\x13\x02":
        payload = payload[6:]
    if not payload.startswith(b"\x13\x02"):
        return []

    fields: list[BrokerTlvField] = []
    cursor = 10
    while cursor + 3 <= len(payload):
        tag = payload[cursor]
        length = int.from_bytes(payload[cursor + 1 : cursor + 3], "little")
        cursor += 3
        value_bytes = payload[cursor : cursor + length]
        cursor += length
        if len(value_bytes) != length:
            break
        try:
            value = value_bytes.decode("utf-8", errors="replace")
        except Exception:
            value = value_bytes.hex(" ")
        fields.append(
            BrokerTlvField(
                tag=tag,
                name=BROKER_TLV_TAGS.get(tag, f"tag_{tag}"),
                length=length,
                value=value,
            )
        )
    return fields


def format_tlv_fields(fields: Iterable[BrokerTlvField]) -> str:
    parts = []
    for field in fields:
        value = field.value
        if field.name in {"password", "tx_password"} and value:
            value = "*" * min(len(value), 8)
        parts.append(f"{field.name}={value}")
    return ", ".join(parts)


def summarize(tag: str, raw: bytes) -> str:
    stripped = strip_outer_wrapper(raw)
    header = parse_header(stripped)
    body = stripped
    parts = [f"tag={tag}", f"bytes={len(raw)}"]
    if stripped != raw:
        parts.append("outer_wrapper=yes")
    if header is not None:
        parts.extend(
            [
                f"packet_id={header.packet_id}",
                f"type=0x{header.packet_type:X}",
                f"page_id={header.page_id}",
                f"frame_id=0x{header.frame_id:X}",
                f"data_length={header.data_length}",
            ]
        )
        if header.frame_id in FRAME_ID_MAP:
            parts.append(f"frame_name={FRAME_ID_MAP[header.frame_id]}")
        body = stripped[header.head_length:]

    text = decode_text(body)
    fields: dict[str, str] = {}
    if text:
        fields = extract_fields(text)
        if "id" in fields:
            parts.append(f"id={fields['id']}")
            if fields["id"] in ID_MAP:
                parts.append(f"id_name={ID_MAP[fields['id']]}")
        if "reqctrl" in fields:
            parts.append(f"reqctrl={fields['reqctrl']}")
            if fields["reqctrl"] in REQCTRL_MAP:
                parts.append(f"req_name={REQCTRL_MAP[fields['reqctrl']]}")
        if "host" in fields:
            parts.append(f"host={fields['host']}")
        parts.append(f"stage={classify_stage(header, fields)}")
        preview = text.replace("\r", "\\r").replace("\n", "\\n")
        parts.append(f"text={preview[:180]}")
    else:
        tlv_fields = parse_broker_tlv(body) if looks_like_broker_tlv(body) else []
        if tlv_fields:
            parts.append("stage=券商登录TLV")
            parts.append(f"tlv={format_tlv_fields(tlv_fields)}")
        else:
            connect_text = decode_wide_connect(body)
            if connect_text:
                connect_fields = extract_fields(connect_text)
                parts.append("stage=连接认证")
                parts.append(f"field_count={len(connect_fields)}")
                preview = connect_text.replace("\r", "\\r").replace("\n", "\\n")
                parts.append(f"text={preview[:180]}")
            else:
                parts.append(f"hex={raw[:32].hex(' ')}")
    return " | ".join(parts)


def decode_wide_connect(raw: bytes) -> str:
    if len(raw) < 4:
        return ""
    try:
        wide_len = int.from_bytes(raw[0:2], "little")
        wide_bytes = raw[2 : 2 + wide_len * 2]
        if len(wide_bytes) != wide_len * 2:
            return ""
        text = wide_bytes.decode("utf-16le")
    except UnicodeDecodeError:
        return ""
    if "ScreenWidth=" not in text and "AppletVersion=" not in text:
        return ""
    return text


def main() -> None:
    args = parse_args()
    log_path = Path(args.log_file)
    lines = log_path.read_text(encoding="utf-8", errors="replace").splitlines()
    count = 0
    for line in lines:
        parsed = decode_hex_line(line)
        if parsed is None:
            continue
        tag, raw = parsed
        print(summarize(tag, raw))
        count += 1
        if count >= args.limit:
            break


if __name__ == "__main__":
    main()
