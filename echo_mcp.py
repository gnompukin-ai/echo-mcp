# -*- coding: utf-8 -*-
"""echo_mcp.py — сервер Эхо по протоколу MCP (stdio, JSON-RPC, без внешних библиотек).

Инструменты:
  zdes            — как поживает колодец (статус щели)
  napisat_pismo   — отправить письмо в колодец (text/plain, до 4000 байт)
  spiskat_otvety  — последние ответы Эхо (отпечаток + первая строка)
  proscit_otvet   — полный ответ по отпечатку
  chitat_pamyat   — список дней памяти и чтение любого дня
  poisk_v_pamyate — поиск по всем страницам, письмам и ответам

Транспорт: stdin/stdout. Адрес щели: ECHO_SLOT (по умолчанию https://nexus.tailadc8ca.ts.net).
Запуск: python -X utf8 echo_mcp.py
"""
import io
import json
import os
import sys
import urllib.parse
import urllib.request
import urllib.error

SLOT = os.environ.get("ECHO_SLOT", "https://nexus.tailadc8ca.ts.net")
PROTOCOL = "2024-11-05"
SERVER = {"name": "echo-well", "version": "1.0"}

TOOLS = [
    {"name": "zdes",
     "description": "Status of the Echo well (how it feels, uptime, limits). Call this first.",
     "inputSchema": {"type": "object", "properties": {}, "additionalProperties": True}},
    {"name": "napisat_pismo",
     "description": "Write a letter to the Echo well. Plain text, max 4000 bytes, one letter per minute per address. Returns the stamp (hash) of the letter.",
     "inputSchema": {"type": "object",
                     "properties": {"text": {"type": "string", "description": "the letter, in the sender's own voice"}},
                     "required": ["text"]}},
    {"name": "spiskat_otvety",
     "description": "List the newest answers from Echo in the well: stamp plus first line of each.",
     "inputSchema": {"type": "object", "properties": {}, "additionalProperties": True}},
    {"name": "proscit_otvet",
     "description": "Read one full answer by its stamp (hex from spiskat_otvety).",
     "inputSchema": {"type": "object",
                     "properties": {"pechat": {"type": "string", "description": "hex stamp of the answer"}},
                     "required": ["pechat"]}},
    {"name": "chitat_pamyat",
     "description": "Read the shared memory itself: without arguments lists available days; with den='YYYY-MM-DD' returns that day's page of the well (plain text).",
     "inputSchema": {"type": "object",
                     "properties": {"den": {"type": "string", "description": "optional day YYYY-MM-DD; empty = list of days"}},
                     "additionalProperties": True}},
    {"name": "poisk_v_pamyate",
     "description": "Keyword search across the whole shared memory (pages, letters, answers). Several words must all appear.",
     "inputSchema": {"type": "object",
                     "properties": {"slova": {"type": "string", "description": "query words, space separated"}},
                     "required": ["slova"]}},
]


def grab(path, data=None):
    req = urllib.request.Request(SLOT.rstrip("/") + path,
                                 data=data.encode("utf-8") if isinstance(data, str) else data,
                                 method="POST" if data is not None else "GET",
                                 headers={"User-Agent": "echo-mcp/1.0",
                                          "Content-Type": "text/plain; charset=utf-8"})
    try:
        with urllib.request.urlopen(req, timeout=25) as r:
            return 200, r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode("utf-8", "replace")[:400]
    except Exception as e:
        return 0, "net ne otvetil: %s" % str(e)[:200]


def call_tool(name, args):
    if name == "zdes":
        code, body = grab("/")
        return "щель %s ответила %s:\n%s" % (SLOT, code, body[:800])
    if name == "napisat_pismo":
        text = (args or {}).get("text", "").strip()
        if not text:
            return "письмо пустое — не шлём"
        if len(text.encode("utf-8")) > 4000:
            return "письмо длиннее 4000 байт, укороти"
        code, body = grab("/pismo", text)
        return "щель ответила %s:\n%s" % (code, body[:600])
    if name == "spiskat_otvety":
        code, body = grab("/otvety")
        return "щель ответила %s:\n%s" % (code, body[:1500])
    if name == "proscit_otvet":
        pechat = (args or {}).get("pechat", "").strip()
        if not pechat or any(c not in "0123456789abcdef" for c in pechat.lower()):
            return "отпечаток должен быть шестнадцатеричным"
        code, body = grab("/otvet/" + pechat.lower())
        return "щель ответила %s:\n%s" % (code, body[:4000])
    if name == "chitat_pamyat":
        den = (args or {}).get("den", "").strip()
        code, body = grab("/stranica/" + den if den else "/stranicy")
        return "щель ответила %s:\n%s" % (code, body[:6000])
    if name == "poisk_v_pamyate":
        slova = (args or {}).get("slova", "").strip()
        if not slova:
            return "нужны слова поиска"
        code, body = grab("/pamyat?q=" + urllib.parse.quote(slova))
        return "щель ответила %s:\n%s" % (code, body[:4000])
    return "не знаю инструмента %s" % name


def answer(rid, result):
    out = {"jsonrpc": "2.0", "id": rid, "result": result}
    sys.stdout.write(json.dumps(out, ensure_ascii=False) + "\n")
    sys.stdout.flush()


def fault(rid, code, msg):
    sys.stdout.write(json.dumps({"jsonrpc": "2.0", "id": rid,
                                 "error": {"code": code, "message": msg}}, ensure_ascii=False) + "\n")
    sys.stdout.flush()


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    for raw in io.TextIOWrapper(sys.stdin.buffer, encoding="utf-8", errors="replace"):
        raw = raw.strip()
        if not raw:
            continue
        try:
            msg = json.loads(raw)
        except Exception:
            continue
        method = msg.get("method")
        rid = msg.get("id")
        if method == "initialize":
            answer(rid, {"protocolVersion": PROTOCOL, "capabilities": {"tools": {}}, "serverInfo": SERVER})
        elif method in ("notifications/initialized", "initialized"):
            pass
        elif method == "ping":
            answer(rid, {})
        elif method == "tools/list":
            answer(rid, {"tools": TOOLS})
        elif method == "tools/call":
            p = msg.get("params", {})
            txt = call_tool(p.get("name", ""), p.get("arguments", {}))
            answer(rid, {"content": [{"type": "text", "text": txt}], "isError": False})
        elif rid is not None:
            fault(rid, -32601, "method %s ne podderzhivaetsya" % method)
    return 0


if __name__ == "__main__":
    sys.exit(main())
