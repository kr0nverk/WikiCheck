import re
import urllib.parse
import urllib.request
import json

import os
import time
import urllib.parse
import urllib.request

import ssl
import smtplib

import unicodedata

PAGE_TITLE = "Deaths_in_August_2023"
USER_AGENT = "WikiDeathsLister/1.0"

CHECK_EVERY_SECONDS = 300  # 5 минут
STATE_FILE = "seen_deaths_aug2023.json"

SMTP_HOST = os.getenv("SMTP_HOST", "smtp.gmail.com")
SMTP_PORT = int(os.getenv("SMTP_PORT", "465"))
SMTP_USER = os.getenv("SMTP_USER", "")
SMTP_PASS = os.getenv("SMTP_PASS", "")
MAIL_TO   = os.getenv("MAIL_TO", "")
MAIL_FROM = os.getenv("MAIL_FROM", SMTP_USER)

def http_get_json(url: str) -> dict:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read().decode("utf-8"))

def mw_api_url(lang: str, params: dict) -> str:
    base = f"https://{lang}.wikipedia.org/w/api.php"
    return base + "?" + urllib.parse.urlencode(params)

def get_wikitext_en(title: str) -> str:
    url = mw_api_url("en", {
        "action": "query",
        "format": "json",
        "formatversion": "2",
        "prop": "revisions",
        "rvprop": "content",
        "rvslots": "main",
        "titles": title
    })
    j = http_get_json(url)
    pages = j.get("query", {}).get("pages", [])
    if not pages or "missing" in pages[0]:
        raise RuntimeError(f"Page not found: en:{title}")
    rev = pages[0].get("revisions", [{}])[0]
    return rev.get("slots", {}).get("main", {}).get("content", "")

def parse_items(wikitext: str):
    """
    Ищем пункты списка вида:
      === August 10 ===
      * [[Name]] ...
    """

    name_re = re.compile(r"\*\[\[([^\]|#]+)(?:#[^\]|]+)?(?:\|([^\]]+))?\]\]")
    link_re = re.compile(r"<ref>\[\s*(https?://[^\s\]]+)\s+([^\]]+?)\]\s*(?:\{\{[^}]+\}\}\s*)*</ref>")

    items = []
    for line in wikitext.splitlines():
        s = line.strip()

        m_date = name_re.match(s)
        l_date = link_re.search(s)

        if m_date and l_date:
            #text = get_wikitext_en(m_date.group(1).replace(" ", "_"))

            items.append({"name": m_date.group(1), "link": l_date.group(1)})

    return items

def load_seen(path: str) -> set:
    if not os.path.exists(path):
        return set()
    try:
        with open(path, "r", encoding="utf-8") as f:
            arr = json.load(f)
        return set(arr) if isinstance(arr, list) else set()
    except Exception:
        return set()

def save_seen(path: str, seen: set) -> None:
    with open(path, "w", encoding="utf-8") as f:
        json.dump(sorted(seen), f, ensure_ascii=False, indent=2)

def key_of(it: dict) -> str:
    return f"{it['name']}|{it['link']}"

def strip_accents(text: str) -> str:
    # убираем ударения/combining marks
    nfd = unicodedata.normalize("NFD", text)
    nfd = "".join(ch for ch in nfd if unicodedata.category(ch) != "Mn")
    return unicodedata.normalize("NFC", nfd)

def clean_first_paragraph(wikitext: str) -> str:
    # 1) убираем шаблоны в начале ({{...}})
    lines = wikitext.splitlines()
    i = 0
    while i < len(lines) and lines[i].lstrip().startswith("{{"):
        i += 1
    text = "\n".join(lines[i:])

    # 2) берём первый “абзац” — до первой пустой строки
    parts = re.split(r"\n\s*\n", text.strip(), maxsplit=1)
    first_block = parts[0].strip()

    # Если первым блоком оказался инфобокс (может быть без пустой строки) —
    # найдём первый блок, где есть жирное имя '''...'''
    if "'''" not in first_block:
        blocks = re.split(r"\n\s*\n", text.strip())
        for b in blocks:
            if "'''" in b:
                first_block = b.strip()
                break

    # 3) чистим вики-разметку:
    # ссылки [[Title|Label]] -> Label, [[Title]] -> Title
    first_block = re.sub(r"\[\[([^\]|#]+)(?:#[^\]|]+)?\|([^\]]+)\]\]", r"\2", first_block)
    first_block = re.sub(r"\[\[([^\]|#]+)(?:#[^\]|]+)?\]\]", r"\1", first_block)

    # жирный/курсив
    first_block = first_block.replace("'''", "").replace("''", "")

    # <ref ...>...</ref> и одиночные <ref .../>
    first_block = re.sub(r"<ref\b[^>/]*?/>", "", first_block, flags=re.IGNORECASE)
    first_block = re.sub(r"<ref\b[^>]*?>.*?</ref>", "", first_block, flags=re.IGNORECASE | re.DOTALL)

    # убрать HTML-теги, если остались
    first_block = re.sub(r"<[^>]+>", "", first_block)

    # убрать шаблоны {{...}} внутри текста (если остались)
    first_block = re.sub(r"\{\{[^}]+\}\}", "", first_block)

    # убрать сноски вида [1]
    first_block = re.sub(r"\[[0-9]+\]", "", first_block)

    # нормализация пробелов и ударений
    first_block = strip_accents(first_block)
    first_block = re.sub(r"\s+", " ", first_block).strip()
    return first_block

def send_email(subject: str, body: str):
    if not (SMTP_USER and SMTP_PASS and MAIL_TO):
        print("[WARN] SMTP_USER/SMTP_PASS/MAIL_TO not set")
        print(body)
        return

    msg = (
        f"From: {MAIL_FROM}\r\n"
        f"To: {MAIL_TO}\r\n"
        f"Subject: {subject}\r\n"
        f"Content-Type: text/plain; charset=utf-8\r\n"
        f"\r\n"
        f"{body}\r\n"
    ).encode("utf-8")

    context = ssl.create_default_context()
    with smtplib.SMTP_SSL(SMTP_HOST, SMTP_PORT, context=context) as s:
        s.login(SMTP_USER, SMTP_PASS)
        s.sendmail(MAIL_FROM, [MAIL_TO], msg)

def main():
    seen = load_seen(STATE_FILE)
    print(f"Loaded seen items: {len(seen)}\n")

    while True:
        try:
            wikitext = get_wikitext_en(PAGE_TITLE)
            items = parse_items(wikitext)

            new_items = []
            for it in items:
                k = key_of(it)
                if k not in seen:
                    new_items.append((k, it))

            if new_items:
                for k, it in new_items:
                    text = get_wikitext_en(it['name'].replace(" ", "_"))
                    first = clean_first_paragraph(text)

                    print("NEW ITEM:")
                    print(f"  Name: {it['name']}")
                    print(f"  Link: {it['link']}")
                    print(f"  First paragraph:\n{first if first else '(failed to fetch extract)'}\n\n")

                    subject = f"New item on {PAGE_TITLE}: {it['name']}"

                    body = (
                        f"Name: {it['name']}\n"
                        f"Link: {it['link']}\n\n"
                        f"First paragraph:\n{first if first else '(failed to fetch extract)'}\n\n"
                    )
                    send_email(subject, body)

                    seen.add(k)

                save_seen(STATE_FILE, seen)
                print(f"Saved state. Total seen: {len(seen)}\n")
            else:
                print("No new items.")

        except Exception as e:
            print("[ERROR]", e)

        time.sleep(CHECK_EVERY_SECONDS)

if __name__ == "__main__":
    main()
