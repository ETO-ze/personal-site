from __future__ import annotations

import argparse
import json
import re
import sqlite3
import uuid
import zipfile
from collections import defaultdict, deque
from datetime import datetime, timedelta
from decimal import Decimal, InvalidOperation
from pathlib import Path
from time import time
from xml.etree import ElementTree as ET


SHEET_NS = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
REL_NS = {"r": "http://schemas.openxmlformats.org/package/2006/relationships"}
DOC_REL = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"
EXPECTED_HEADERS = {
    "A": "日期",
    "B": "股票代码",
    "C": "股票名称",
    "D": "方向",
    "E": "数量",
    "F": "成交价(USD)",
    "G": "成交金额(USD)",
    "H": "现金流(USD)",
    "I": "交易编号",
    "J": "状态",
}


def decimal_text(value: Decimal) -> str:
    return format(value.normalize(), "f")


def xml_text(node: ET.Element | None) -> str:
    if node is None:
        return ""
    return "".join(item.text or "" for item in node.iterfind(".//m:t", SHEET_NS))


def read_sheet(path: Path, wanted_name: str) -> list[dict[str, str]]:
    with zipfile.ZipFile(path) as archive:
        shared: list[str] = []
        if "xl/sharedStrings.xml" in archive.namelist():
            root = ET.fromstring(archive.read("xl/sharedStrings.xml"))
            shared = [xml_text(item) for item in root.findall("m:si", SHEET_NS)]

        relationships = ET.fromstring(archive.read("xl/_rels/workbook.xml.rels"))
        targets = {
            relation.attrib["Id"]: relation.attrib["Target"].lstrip("/")
            for relation in relationships.findall("r:Relationship", REL_NS)
        }
        workbook = ET.fromstring(archive.read("xl/workbook.xml"))
        selected = None
        for sheet in workbook.findall("m:sheets/m:sheet", SHEET_NS):
            if sheet.attrib.get("name") == wanted_name:
                selected = targets[sheet.attrib[DOC_REL]]
                break
        if selected is None:
            raise ValueError(f"没有找到工作表：{wanted_name}")
        if not selected.startswith("xl/"):
            selected = "xl/" + selected

        root = ET.fromstring(archive.read(selected))
        rows: list[dict[str, str]] = []
        for row in root.findall("m:sheetData/m:row", SHEET_NS):
            values: dict[str, str] = {"_row": row.attrib["r"]}
            for cell in row.findall("m:c", SHEET_NS):
                column = re.match(r"[A-Z]+", cell.attrib.get("r", ""))
                if not column:
                    continue
                kind = cell.attrib.get("t", "n")
                raw = cell.findtext("m:v", default="", namespaces=SHEET_NS)
                if kind == "s" and raw:
                    raw = shared[int(raw)]
                elif kind == "inlineStr":
                    raw = xml_text(cell.find("m:is", SHEET_NS))
                values[column.group(0)] = raw.strip()
            if len(values) > 1:
                rows.append(values)
        return rows


def excel_date(raw: str) -> str:
    try:
        serial = Decimal(raw)
    except InvalidOperation as error:
        raise ValueError(f"无效 Excel 日期：{raw}") from error
    base = datetime(1899, 12, 30)
    return (base + timedelta(days=float(serial))).date().isoformat()


def load_trades(path: Path) -> list[dict[str, str]]:
    rows = read_sheet(path, "交易明细")
    if not rows:
        raise ValueError("交易明细为空。")
    for column, expected in EXPECTED_HEADERS.items():
        if rows[0].get(column) != expected:
            raise ValueError(f"交易明细列 {column} 应为“{expected}”。")

    trades: list[dict[str, str]] = []
    seen_ids: set[str] = set()
    for row in rows[1:]:
        if row.get("J") != "全部执行":
            continue
        side = {"买入": "buy", "卖出": "sell"}.get(row.get("D", ""))
        if side is None:
            raise ValueError(f"第 {row['_row']} 行方向无效：{row.get('D', '')}")
        symbol = row.get("B", "").upper()
        if not re.fullmatch(r"[A-Z0-9][A-Z0-9.\-]{0,11}", symbol):
            raise ValueError(f"第 {row['_row']} 行股票代码无效：{symbol}")
        quantity = Decimal(row.get("E", "0"))
        price = Decimal(row.get("F", "0"))
        source_gross = Decimal(row.get("G", "0"))
        if quantity <= 0 or price <= 0:
            raise ValueError(f"第 {row['_row']} 行数量或成交价无效。")
        gross = quantity * price
        if abs(gross - source_gross) > Decimal("0.0001"):
            raise ValueError(f"第 {row['_row']} 行成交金额不等于数量×成交价。")
        trade_id = row.get("I", "")
        if not trade_id or trade_id in seen_ids:
            raise ValueError(f"第 {row['_row']} 行交易编号为空或重复：{trade_id}")
        seen_ids.add(trade_id)
        trades.append(
            {
                "source_row": row["_row"],
                "trade_date": excel_date(row.get("A", "")),
                "transaction_type": side,
                "symbol": symbol,
                "name": row.get("C", ""),
                "quantity": decimal_text(quantity),
                "unit_price": decimal_text(price),
                "amount": decimal_text(gross),
                "source_cashflow": decimal_text(Decimal(row.get("H", "0"))),
                "trade_id": trade_id,
            }
        )

    # HSBC export is newest-first. Reverse same-day source order while sorting oldest-first.
    trades.sort(key=lambda item: (item["trade_date"], -int(item["source_row"])))
    return trades


def summarize(trades: list[dict[str, str]]) -> dict[str, object]:
    lots: dict[str, deque[list[Decimal]]] = defaultdict(deque)
    realized = Decimal("0")
    buy_gross = Decimal("0")
    sell_gross = Decimal("0")
    for trade in trades:
        symbol = trade["symbol"]
        quantity = Decimal(trade["quantity"])
        amount = Decimal(trade["amount"])
        if trade["transaction_type"] == "buy":
            lots[symbol].append([quantity, amount])
            buy_gross += amount
            continue
        sell_gross += amount
        remaining = quantity
        consumed = Decimal("0")
        while remaining > 0 and lots[symbol]:
            lot = lots[symbol][0]
            used = min(remaining, lot[0])
            used_cost = lot[1] * used / lot[0]
            lot[0] -= used
            lot[1] -= used_cost
            remaining -= used
            consumed += used_cost
            if lot[0] == 0:
                lots[symbol].popleft()
        if remaining > Decimal("0.0000001"):
            raise ValueError(f"FIFO 校验失败：{trade['trade_date']} 卖出 {symbol} 超过已有持仓。")
        realized += amount - consumed

    holdings = {
        symbol: decimal_text(sum((lot[0] for lot in symbol_lots), Decimal("0")))
        for symbol, symbol_lots in sorted(lots.items())
        if sum((lot[0] for lot in symbol_lots), Decimal("0")) > 0
    }
    return {
        "trades": len(trades),
        "buys": sum(item["transaction_type"] == "buy" for item in trades),
        "sells": sum(item["transaction_type"] == "sell" for item in trades),
        "buy_gross": decimal_text(buy_gross),
        "sell_gross": decimal_text(sell_gross),
        "net_trade_cashflow": decimal_text(sell_gross - buy_gross),
        "realized_fifo_before_fees": decimal_text(realized),
        "holdings": holdings,
        "source_note": "源表明确未计佣金、监管费及其他结算费用；导入 fee/tax 均为 0。",
    }


def apply_import(database: Path, account_public_id: str, trades: list[dict[str, str]]) -> dict[str, object]:
    now = int(time())
    connection = sqlite3.connect(database)
    try:
        connection.execute("PRAGMA foreign_keys = ON")
        connection.execute("BEGIN IMMEDIATE")
        account = connection.execute(
            "SELECT id, name FROM investment_accounts WHERE public_id = ?", (account_public_id,)
        ).fetchone()
        if account is None:
            raise ValueError("没有找到指定的投资账户。")
        old_count = connection.execute(
            "SELECT COUNT(*) FROM investment_transactions WHERE account_id = ?", (account[0],)
        ).fetchone()[0]
        connection.execute("DELETE FROM investment_transactions WHERE account_id = ?", (account[0],))
        for trade in trades:
            note = f"HSBC导入 · 交易编号 {trade['trade_id']} · {trade['name']}"
            connection.execute(
                "INSERT INTO investment_transactions(public_id, account_id, transaction_type, trade_date, trade_time, symbol, "
                "quantity, unit_price, amount, fee, tax, fee_mode, note, created_at, updated_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, '0', '0', 'manual', ?, ?, ?)",
                (
                    str(uuid.uuid4()),
                    account[0],
                    trade["transaction_type"],
                    trade["trade_date"],
                    "12:00",
                    trade["symbol"],
                    trade["quantity"],
                    trade["unit_price"],
                    trade["amount"],
                    note,
                    now,
                    now,
                ),
            )
        new_count = connection.execute(
            "SELECT COUNT(*) FROM investment_transactions WHERE account_id = ?", (account[0],)
        ).fetchone()[0]
        connection.commit()
        return {
            "account": account[1],
            "account_public_id": account_public_id,
            "deleted": old_count,
            "inserted": new_count,
        }
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def main() -> None:
    parser = argparse.ArgumentParser(description="校验并导入 HSBC 美股成交记录。")
    parser.add_argument("xlsx", type=Path)
    parser.add_argument("--database", type=Path)
    parser.add_argument("--account-public-id")
    args = parser.parse_args()

    trades = load_trades(args.xlsx)
    result: dict[str, object] = {"summary": summarize(trades)}
    if args.database or args.account_public_id:
        if not args.database or not args.account_public_id:
            parser.error("写入时必须同时提供 --database 和 --account-public-id。")
        result["import"] = apply_import(args.database, args.account_public_id, trades)
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
