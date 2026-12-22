from __future__ import annotations

import csv
import io
import json
import re
import zipfile

from app.ingestion.text_adapter import extract_text_metadata, extract_urls, normalize_text_for_nlp
from app.schemas import ChatMessageItem, InputFormat, NormalizedInput

# Android examples:
# 12/05/2025, 9:42 pm - Rahul: Hello
# 12/05/25, 21:42 - Rahul: Hello
# Handles narrow no-break space \u202f used by newer Android WhatsApp exports
ANDROID_MSG_RE = re.compile(
    r"^(\d{1,2}/\d{1,2}/\d{2,4},\s*\d{1,2}:\d{2}(?::\d{2})?(?:[\s\u202f\u00a0]*(?:am|pm|AM|PM))?)\s*[-–]\s*([^:]+?):\s*(.*)$"
)
# Android system message (no sender colon)
ANDROID_SYS_RE = re.compile(
    r"^(\d{1,2}/\d{1,2}/\d{2,4},\s*\d{1,2}:\d{2}(?::\d{2})?(?:[\s\u202f\u00a0]*(?:am|pm|AM|PM))?)\s*[-–]\s*(.+)$"
)
# iOS examples:
# [12/05/25, 9:42:10 PM] Rahul: Hello
# [12/05/2025, 21:42:10] Rahul: Hello
IOS_MSG_RE = re.compile(
    r"^\[(\d{1,2}/\d{1,2}/\d{2,4},\s*\d{1,2}:\d{2}(?::\d{2})?(?:[\s\u202f\u00a0]*(?:am|pm|AM|PM))?)\]\s*([^:]+?):\s*(.*)$"
)
IOS_SYS_RE = re.compile(
    r"^\[(\d{1,2}/\d{1,2}/\d{2,4},\s*\d{1,2}:\d{2}(?::\d{2})?(?:[\s\u202f\u00a0]*(?:am|pm|AM|PM))?)\]\s*(.+)$"
)

OMITTED_MARKERS = (
    "<media omitted>",
    "image omitted",
    "video omitted",
    "audio omitted",
    "sticker omitted",
    "document omitted",
    "gif omitted",
    "this message was deleted",
    "you deleted this message",
    "null",
    "waiting for this message",
)
SYSTEM_PHRASES = (
    "messages and calls are end-to-end encrypted",
    "created group",
    "added you",
    "changed the subject",
    "changed this group's icon",
    "joined using this group's invite link",
    "left",
    "removed",
    "security code changed",
    "turned on disappearing messages",
)
FORWARD_HINT_RE = re.compile(
    r"\b(?:forwarded\s+many\s+times|forward(?:ed)?\s+as\s+received|share\s+in\s+\d+|sabko\s+bhejo|forward\s+to\s+all)\b",
    re.IGNORECASE,
)


def _decode_bytes(data: bytes) -> str:
    for enc in ("utf-8-sig", "utf-8", "utf-16", "latin-1"):
        try:
            return data.decode(enc)
        except UnicodeDecodeError:
            continue
    return data.decode("utf-8", errors="replace")


def extract_chat_text_from_upload(filename: str, file_bytes: bytes) -> tuple[str, str]:
    """Return (chat_text, resolved_filename) from either .txt or WhatsApp .zip export."""
    lower = filename.lower()
    if lower.endswith(".zip"):
        with zipfile.ZipFile(io.BytesIO(file_bytes)) as zf:
            txt_members = [m for m in zf.namelist() if m.lower().endswith(".txt") and not m.startswith("__MACOSX")]
            if not txt_members:
                raise ValueError("ZIP archive does not contain a WhatsApp .txt chat export.")
            # Prefer _chat.txt or WhatsApp Chat*.txt
            txt_members.sort(key=lambda n: (0 if "_chat" in n.lower() or "whatsapp" in n.lower() else 1, -zf.getinfo(n).file_size))
            chosen = txt_members[0]
            return _decode_bytes(zf.read(chosen)), chosen
    return _decode_bytes(file_bytes), filename


def _is_skippable_message(text: str) -> bool:
    stripped = text.strip().lower().strip("\u200e\u200f")
    if not stripped:
        return True
    if any(stripped == m or stripped.endswith(m) for m in OMITTED_MARKERS):
        return True
    if len(stripped) < 4:
        return True
    return False


def parse_whatsapp_chat(raw_chat: str, anonymize_senders: bool = True) -> tuple[list[ChatMessageItem], list[str]]:
    """Parse Android and iOS WhatsApp exported chat text into structured multi-line messages."""
    warnings: list[str] = []
    messages: list[ChatMessageItem] = []
    sender_map: dict[str, str] = {}

    current_ts = ""
    current_sender = ""
    current_lines: list[str] = []

    def _map_sender(name: str) -> str:
        clean = name.strip().strip("\u200e\u200f")
        if not anonymize_senders:
            return clean
        if clean not in sender_map:
            sender_map[clean] = f"User_{len(sender_map) + 1}"
        return sender_map[clean]

    def _flush() -> None:
        nonlocal current_ts, current_sender, current_lines
        if not current_sender:
            current_lines = []
            return
        full_text = "\n".join(current_lines).strip().strip("\u200e\u200f")
        # Strip trailing WhatsApp "<This message was edited>" tag
        full_text = re.sub(r"\s*<This message was edited>\s*$", "", full_text, flags=re.IGNORECASE).strip()
        if not _is_skippable_message(full_text):
            low = full_text.lower()
            if not any(p in low and len(full_text) < 120 for p in SYSTEM_PHRASES[:3]):
                messages.append(
                    ChatMessageItem(
                        index=len(messages),
                        timestamp=current_ts,
                        sender=_map_sender(current_sender),
                        text=full_text,
                        is_forwarded_hint=bool(FORWARD_HINT_RE.search(full_text)),
                    )
                )
        current_ts = ""
        current_sender = ""
        current_lines = []

    for raw_line in raw_chat.splitlines():
        line = raw_line.replace("\u200e", "").replace("\u200f", "").rstrip("\r")
        m_android = ANDROID_MSG_RE.match(line)
        m_ios = IOS_MSG_RE.match(line) if not m_android else None

        if m_android:
            _flush()
            current_ts = m_android.group(1).replace("\u202f", " ").strip()
            current_sender = m_android.group(2).strip()
            current_lines = [m_android.group(3)]
        elif m_ios:
            _flush()
            current_ts = m_ios.group(1).replace("\u202f", " ").strip()
            current_sender = m_ios.group(2).strip()
            current_lines = [m_ios.group(3)]
        elif ANDROID_SYS_RE.match(line) or IOS_SYS_RE.match(line):
            # System line (e.g. encryption banner or user joined) — flush current, ignore system line
            _flush()
        else:
            if current_sender:
                current_lines.append(line)

    _flush()

    if not messages:
        warnings.append("No structured Android/iOS chat timestamps matched; treated input as plain text.")
    return messages, warnings


def _make_sender_mapper(anonymize_senders: bool):
    sender_map: dict[str, str] = {}

    def _map(name: str) -> str:
        clean = str(name or "").strip().strip("\u200e\u200f") or "Unknown"
        if not anonymize_senders:
            return clean
        if clean not in sender_map:
            sender_map[clean] = f"User_{len(sender_map) + 1}"
        return sender_map[clean]

    return _map


def _pick_dict_value(row: dict, keys: tuple[str, ...]) -> str:
    lower_map = {str(k).strip().lower(): v for k, v in row.items() if k is not None}
    for k in keys:
        if k in lower_map and lower_map[k] is not None:
            return str(lower_map[k]).strip()
    return ""


def _parse_json_chat(raw_text: str, anonymize_senders: bool = True) -> list[ChatMessageItem]:
    """Parse JSON-exported WhatsApp or generic chat logs into structured messages."""
    try:
        data = json.loads(raw_text)
    except Exception:
        return []

    records: list = []
    if isinstance(data, list):
        records = data
    elif isinstance(data, dict):
        for key in ("messages", "chat", "data", "items"):
            val = data.get(key)
            if isinstance(val, list):
                records = val
                break

    map_sender = _make_sender_mapper(anonymize_senders)
    messages: list[ChatMessageItem] = []
    for item in records:
        if not isinstance(item, dict):
            continue
        text = _pick_dict_value(item, ("text", "message", "body", "content", "msg")).strip()
        if _is_skippable_message(text):
            continue
        sender = _pick_dict_value(item, ("sender", "from", "author", "user", "name", "participant")) or "Unknown"
        ts = _pick_dict_value(item, ("timestamp", "date", "time", "created_at", "datetime"))
        messages.append(
            ChatMessageItem(
                index=len(messages),
                timestamp=ts,
                sender=map_sender(sender),
                text=text,
                is_forwarded_hint=bool(FORWARD_HINT_RE.search(text)),
            )
        )
    return messages


def _parse_csv_chat(raw_text: str, anonymize_senders: bool = True) -> list[ChatMessageItem]:
    """Parse CSV-exported WhatsApp or spreadsheet chat logs (header or headerless 2-3 cols)."""
    map_sender = _make_sender_mapper(anonymize_senders)
    messages: list[ChatMessageItem] = []
    try:
        reader = csv.DictReader(io.StringIO(raw_text))
        fieldnames = [str(f).strip().lower() for f in (reader.fieldnames or [])]
        has_text_col = any(k in fieldnames for k in ("text", "message", "body", "content", "msg"))
        if has_text_col:
            for row in reader:
                text = _pick_dict_value(row, ("text", "message", "body", "content", "msg")).strip()
                if _is_skippable_message(text):
                    continue
                sender = _pick_dict_value(row, ("sender", "from", "author", "user", "name", "participant")) or "Unknown"
                ts = _pick_dict_value(row, ("timestamp", "date", "time", "created_at", "datetime"))
                messages.append(
                    ChatMessageItem(
                        index=len(messages),
                        timestamp=ts,
                        sender=map_sender(sender),
                        text=text,
                        is_forwarded_hint=bool(FORWARD_HINT_RE.search(text)),
                    )
                )
            return messages
    except Exception:
        pass

    # Fallback: headerless rows [timestamp, sender, text] or [sender, text]
    try:
        rows = list(csv.reader(io.StringIO(raw_text)))
        for row in rows:
            if len(row) >= 3:
                ts, sender, text = row[0].strip(), row[1].strip(), row[2].strip()
            elif len(row) == 2:
                ts, sender, text = "", row[0].strip(), row[1].strip()
            else:
                continue
            if _is_skippable_message(text):
                continue
            messages.append(
                ChatMessageItem(
                    index=len(messages),
                    timestamp=ts,
                    sender=map_sender(sender),
                    text=text,
                    is_forwarded_hint=bool(FORWARD_HINT_RE.search(text)),
                )
            )
    except Exception:
        return []
    return messages


def parse_any_chat_export(
    filename: str,
    file_bytes: bytes,
    anonymize_senders: bool = True,
) -> tuple[list[ChatMessageItem], str, list[str]]:
    """Parse .txt, .zip (containing .txt/.json/.csv), .json, or .csv exported chat logs."""
    lower = filename.lower()
    resolved_name = filename
    raw_bytes = file_bytes
    target_ext = ""

    if lower.endswith(".zip"):
        with zipfile.ZipFile(io.BytesIO(file_bytes)) as zf:
            members = [
                m
                for m in zf.namelist()
                if m.lower().endswith((".txt", ".json", ".csv")) and not m.startswith("__MACOSX")
            ]
            if not members:
                raise ValueError("ZIP archive does not contain a supported chat export (.txt, .json, or .csv).")
            members.sort(
                key=lambda n: (
                    0 if "_chat" in n.lower() or "whatsapp" in n.lower() else 1,
                    0 if n.lower().endswith(".txt") else 1,
                    -zf.getinfo(n).file_size,
                )
            )
            chosen = members[0]
            resolved_name = chosen
            raw_bytes = zf.read(chosen)
            target_ext = "." + chosen.lower().rsplit(".", 1)[-1]
    elif "." in lower:
        target_ext = "." + lower.rsplit(".", 1)[-1]

    raw_text = _decode_bytes(raw_bytes)
    warnings: list[str] = []
    if target_ext == ".json":
        messages = _parse_json_chat(raw_text, anonymize_senders=anonymize_senders)
        if not messages:
            warnings.append("No structured chat messages found in JSON export.")
        return messages, resolved_name, warnings
    if target_ext == ".csv":
        messages = _parse_csv_chat(raw_text, anonymize_senders=anonymize_senders)
        if not messages:
            warnings.append("No structured chat messages found in CSV export.")
        return messages, resolved_name, warnings

    messages, warnings = parse_whatsapp_chat(raw_text, anonymize_senders=anonymize_senders)
    return messages, resolved_name, warnings


def ingest_chat_export(filename: str, file_bytes: bytes, anonymize_senders: bool = True) -> NormalizedInput:
    """Ingest a .txt/.zip/.json/.csv chat export into NormalizedInput (for single-endpoint uploads)."""
    messages, resolved_name, warnings = parse_any_chat_export(
        filename, file_bytes, anonymize_senders=anonymize_senders
    )
    if not messages:
        # Fallback: treat raw text contents as a single forwarded text
        raw_chat, resolved_name = extract_chat_text_from_upload(filename, file_bytes) if filename.lower().endswith(".zip") else (_decode_bytes(file_bytes), filename)
        raw_text = raw_chat.strip()
        return NormalizedInput(
            format_type=InputFormat.TEXT,
            raw_text=raw_text,
            clean_text=normalize_text_for_nlp(raw_text),
            extracted_urls=extract_urls(raw_text),
            metadata_cues=extract_text_metadata(raw_text),
            media_info={"filename": resolved_name, "source": "chat_plain_fallback"},
            warnings=warnings,
        )

    # Pick the most forward-like message for single-message view while preserving count
    # (Full thread analysis is available via /api/v1/analyze/batch-chat)
    ranked = sorted(
        messages,
        key=lambda m: (1 if m.is_forwarded_hint else 0, len(m.text)),
        reverse=True,
    )
    selected = ranked[0]
    meta = extract_text_metadata(selected.text, forwarded_many_times=selected.is_forwarded_hint)
    meta["parsed_message_count"] = len(messages)
    meta["selected_sender"] = selected.sender
    meta["selected_timestamp"] = selected.timestamp
    warnings.append(
        f"Parsed {len(messages)} messages from chat export; analyzing highest-signal forward "
        f"(use /api/v1/analyze/batch-chat to score every message individually)."
    )
    return NormalizedInput(
        format_type=InputFormat.CHAT_EXPORT,
        raw_text=selected.text,
        clean_text=normalize_text_for_nlp(selected.text),
        extracted_urls=extract_urls(selected.text),
        metadata_cues=meta,
        media_info={
            "filename": resolved_name,
            "total_messages": len(messages),
            "anonymized": anonymize_senders,
        },
        warnings=warnings,
    )
