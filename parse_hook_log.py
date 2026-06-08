from __future__ import annotations

import argparse
import re
from dataclasses import dataclass
from pathlib import Path


HEX_LINE_RE = re.compile(r"^(?P<tag>[^:]+):(?P<body>(?:[0-9A-Fa-f]{2}\s+)+[0-9A-Fa-f]{2}|\s*)$")
TEXT_FIELD_RE = re.compile(r"(?m)^(?P<key>[A-Za-z_][A-Za-z0-9_]*)=(?P<value>.*)$")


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


def summarize(tag: str, raw: bytes) -> str:
    header = parse_header(raw)
    body = raw
    parts = [f"tag={tag}", f"bytes={len(raw)}"]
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
        body = raw[header.head_length:]

    text = decode_text(body)
    if text:
        fields = extract_fields(text)
        if "id" in fields:
            parts.append(f"id={fields['id']}")
        if "reqctrl" in fields:
            parts.append(f"reqctrl={fields['reqctrl']}")
        if "host" in fields:
            parts.append(f"host={fields['host']}")
        preview = text.replace("\r", "\\r").replace("\n", "\\n")
        parts.append(f"text={preview[:180]}")
    else:
        parts.append(f"hex={raw[:32].hex(' ')}")
    return " | ".join(parts)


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
