#!/usr/bin/env python3
import argparse
import json
import os
import re
from urllib.parse import urlparse

from google.oauth2 import service_account
from googleapiclient.discovery import build

SPREADSHEET_ID = os.environ.get("DOMAIN_UPDATER_SPREADSHEET_ID", "")
SHEET_NAME = os.environ.get("DOMAIN_UPDATER_SHEET_NAME", "")
SA_PATH = os.environ.get("DOMAIN_UPDATER_SA_PATH", "")

# Site -> (cell, direct-label-template)
DIRECT_MAP = {
    "51吃瓜": ("C11", "51吃瓜直连{n}"),
    "51吃瓜轻量版": ("C12", "51吃瓜轻量版直连{n}"),
    "91吃瓜网": ("C6", "91吃瓜网直连{n}"),
    "911爆料": ("C5", "911爆料直连{n}"),
    "51爆料": ("C7", "51爆料直连{n}"),
    "51视频": ("C9", "51视频直连{n}"),
    "每日大赛": ("C10", "每日大赛sns直连{n}"),
    "黑料网": ("C2", "黑料网直连{n}"),
    "黑料不打烊": ("C3", "不打烊直连{n}"),
    "海角网": ("C8", "海角网sns直连{n}"),
    "吃瓜网": ("C4", "吃瓜网直连{n}"),
    "51暗网": ("C4", "51暗网直连{n}"),
}

# share-key -> (cell, relay-label)
RELAY_MAP = {
    "share.chgweb": ("C11", "51吃瓜二级中转"),
    "share.51lite_snszz": ("C12", "51吃瓜轻量版二级中转"),
    "share.mrds_sns": ("C10", "每日大赛sns二级中转"),
    "share.cg91": ("C6", "91吃瓜网二级中转"),
    "share.hlbdyzh": ("C3", "不打烊二级中转"),
    "share.51bl_web": ("C7", "51爆料二级中转"),
    "share.hlj_sns": ("C5", "911爆料二级中转"),
}


def norm_domain(value: str) -> str:
    value = value.strip()
    if "://" in value:
        host = (urlparse(value).hostname or "").lower()
    else:
        host = value.lower().strip("/")
    host = host.lstrip("*.")
    parts = host.split(".")
    return ".".join(parts[-2:]) if len(parts) >= 2 else host


def parse_blocks(text: str):
    return [b.strip() for b in text.split("🔔") if b.strip()]


def parse_direct(block: str):
    m = re.match(r"^([^\s]+)\s+域名自动更换记录:\s*(.*)$", block, re.S)
    if not m:
        return None
    site = m.group(1).strip()
    body = m.group(2)
    updates = {}
    for x in re.finditer(r"直连(\d)新域名：\s*([^\s]+)", body):
        updates[int(x.group(1))] = norm_domain(x.group(2))
    if not updates:
        return None
    return {"type": "direct", "site": site, "updates": updates}


def parse_relay(block: str):
    m = re.match(r"^([^\s]+)\s+中转域名自动更换记录:\s*\{([^}]+)\}\s*替换为：\s*([^\s]+)", block)
    if not m:
        return None
    return {
        "type": "relay",
        "site": m.group(1).strip(),
        "key": m.group(2).strip(),
        "domain": norm_domain(m.group(3)),
    }


class Sheet:
    def __init__(self):
        creds = service_account.Credentials.from_service_account_file(
            SA_PATH, scopes=["https://www.googleapis.com/auth/spreadsheets"]
        )
        self.svc = build("sheets", "v4", credentials=creds)

    def get_cell(self, cell: str):
        r = self.svc.spreadsheets().values().get(
            spreadsheetId=SPREADSHEET_ID, range=f"{SHEET_NAME}!{cell}"
        ).execute()
        return (r.get("values") or [[""]])[0][0]

    def set_cell(self, cell: str, value: str):
        self.svc.spreadsheets().values().update(
            spreadsheetId=SPREADSHEET_ID,
            range=f"{SHEET_NAME}!{cell}",
            valueInputOption="RAW",
            body={"values": [[value]]},
        ).execute()


def fuzzy_label_pattern(label: str) -> str:
    p = re.escape(label)
    p = p.replace(r"\ ", r"\s*")
    p = p.replace("51吃瓜", r"51吃瓜(?:\s*sns)?")
    p = p.replace("51吃瓜(?:\\s*sns)?轻量版", r"51吃瓜轻量版(?:\s*sns)?")
    p = p.replace("91吃瓜网", r"91吃瓜(?:网)?(?:\s*sns)?")
    p = p.replace("911爆料", r"911爆料(?:\s*sns)?")
    p = p.replace("51爆料", r"51爆料(?:\s*sns)?")
    p = p.replace("不打烊", r"(?:黑料不打烊|不打烊)(?:\s*sns)?")
    p = p.replace("每日大赛sns", r"每日大赛\s*sns")
    p = p.replace("海角网sns", r"海角网\s*sns")
    p = p.replace("直连", r"(?:\s*sns)?\s*直连")
    p = p.replace("一级中转", r"(?:\s*sns)?\s*一级中转")
    p = p.replace("二级中转", r"(?:\s*sns)?\s*二级中转")
    p = p.replace("sns", r"sns\s*")
    return p


def apply_direct(sheet: Sheet, site: str, n: int, domain: str):
    if site not in DIRECT_MAP:
        return False, f"UNKNOWN_SITE:{site}"
    cell, label_tpl = DIRECT_MAP[site]
    label = label_tpl.format(n=n)
    txt = sheet.get_cell(cell)
    lp = fuzzy_label_pattern(label)
    pat = re.compile(rf"({lp}：\*\.)[^\s，,;；)]+")
    if not pat.search(txt):
        return False, f"NO_MATCH:{label}@{cell}"
    cur = re.search(rf"{lp}：\*\.([^\s，,;；)]+)", txt)
    if cur and cur.group(1) == domain:
        return True, f"ALREADY_UP_TO_DATE:{label}={domain}"

    new = pat.sub(rf"\1{domain}", txt, count=1)
    sheet.set_cell(cell, new)
    verify = sheet.get_cell(cell)
    m = re.search(rf"{lp}：\*\.([^\s，,;；)]+)", verify)
    ok = bool(m and m.group(1) == domain)
    return ok, f"{label}={m.group(1) if m else 'N/A'}"


def apply_relay(sheet: Sheet, key: str, domain: str):
    if key not in RELAY_MAP:
        return False, f"UNKNOWN_SHARE:{key}"
    cell, label = RELAY_MAP[key]
    txt = sheet.get_cell(cell)
    lp = fuzzy_label_pattern(label)
    pat = re.compile(rf"({lp}：https?://)[^\s，,;；)]+")
    if not pat.search(txt):
        return False, f"NO_MATCH:{label}@{cell}"
    cur = re.search(rf"{lp}：https?://([^\s，,;；)]+)", txt)
    if cur and cur.group(1).endswith(domain):
        return True, f"ALREADY_UP_TO_DATE:{label}=www.{domain}"

    new = pat.sub(rf"\1www.{domain}", txt, count=1)
    sheet.set_cell(cell, new)
    verify = sheet.get_cell(cell)
    m = re.search(rf"{lp}：https?://([^\s，,;；)]+)", verify)
    ok = bool(m and m.group(1).endswith(domain))
    return ok, f"{label}={m.group(1) if m else 'N/A'}"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--text-file", required=True)
    args = ap.parse_args()

    missing = [
        name for name, value in [
            ("DOMAIN_UPDATER_SPREADSHEET_ID", SPREADSHEET_ID),
            ("DOMAIN_UPDATER_SHEET_NAME", SHEET_NAME),
            ("DOMAIN_UPDATER_SA_PATH", SA_PATH),
        ] if not value
    ]
    if missing:
        raise SystemExit(f"Missing env: {', '.join(missing)}")

    text = open(args.text_file, "r", encoding="utf-8").read()
    blocks = parse_blocks(text)
    sheet = Sheet()

    out = {
        "total": len(blocks),
        "done": 0,
        "pending": len(blocks),
        "status": "processing",
        "details": [],
        "skipped": [],
    }

    for idx, b in enumerate(blocks, 1):
        item = parse_direct(b) or parse_relay(b)
        if not item:
            out["skipped"].append({"index": idx, "reason": "parse_failed", "raw": b[:120]})
            out["done"] += 1
            out["pending"] = len(blocks) - out["done"]
            continue

        if item["type"] == "direct":
            for n, d in sorted(item["updates"].items()):
                ok, msg = apply_direct(sheet, item["site"], n, d)
                out["details"].append({"index": idx, "site": item["site"], "slot": f"直连{n}", "ok": ok, "msg": msg})
        else:
            ok, msg = apply_relay(sheet, item["key"], item["domain"])
            out["details"].append({"index": idx, "site": item["site"], "slot": item["key"], "ok": ok, "msg": msg})

        out["done"] += 1
        out["pending"] = len(blocks) - out["done"]

    out["status"] = "completed"
    print(json.dumps(out, ensure_ascii=False))


if __name__ == "__main__":
    main()
