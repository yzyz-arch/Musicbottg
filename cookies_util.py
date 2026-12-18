"""Parser & penyimpan cookies YouTube (format Netscape) untuk yt-dlp.

Dipakai perintah /cookies (owner) di mode lite maupun mode penuh.
Input yang diterima:
  1. File cookies.txt format Netscape (tab-separated 7 kolom)
  2. String header Cookie: name=value; name2=value2
"""
from __future__ import annotations

import logging
import os
import re
import time

import config

log = logging.getLogger("musicem.cookies")

COOKIE_DOMAIN = ".youtube.com"
DEFAULT_TTL_DAYS = 30
_NAME_RE = re.compile(r"^[\w.\-]+$")
_CLEAR_WORDS = {"hapus", "reset", "off", "delete", "clear", "kosongkan"}


def is_owner(user_id: int | None) -> bool:
    if not user_id:
        return False
    ids = {x for x in (config.OWNER_ID, *config.SUDO_USERS) if x}
    return user_id in ids


def _parse_netscape(text: str) -> list[list[str]]:
    rows: list[list[str]] = []
    default_exp = str(int(time.time()) + 86400 * DEFAULT_TTL_DAYS)
    for line in text.splitlines():
        raw = line.strip("\r\n")
        if not raw.strip():
            continue
        if raw.startswith("#"):
            if raw.startswith("#HttpOnly_"):
                raw = raw[len("#HttpOnly_"):]
            else:
                continue
        parts = raw.split("\t")
        if len(parts) < 7:
            continue
        domain, sub, path, secure, expiry, name, value = parts[:7]
        if not name or not domain:
            continue
        rows.append(
            [domain, sub or "TRUE", path or "/", secure or "TRUE", expiry or default_exp, name, value]
        )
    return rows


def _parse_header(text: str) -> list[list[str]]:
    text = text.strip()
    if text.lower().startswith("cookie:"):
        text = text.split(":", 1)[1].strip()
    default_exp = str(int(time.time()) + 86400 * DEFAULT_TTL_DAYS)
    rows: list[list[str]] = []
    for part in re.split(r"[;\r\n]+", text):
        part = part.strip()
        if not part or "=" not in part:
            continue
        name, value = part.split("=", 1)
        name, value = name.strip(), value.strip()
        if not name or not _NAME_RE.match(name) or not value:
            continue
        rows.append([COOKIE_DOMAIN, "TRUE", "/", "TRUE", default_exp, name, value])
    return rows


def parse_cookies(text: str) -> list[list[str]]:
    """Parse teks cookies → baris Netscape. Raise ValueError kalau kosong/invalid."""
    cleaned = (text or "").lstrip("\ufeff").strip()
    if not cleaned:
        raise ValueError("Isi cookies kosong.")
    looks_netscape = "netscape" in cleaned.lower() or "\t" in cleaned
    rows = _parse_netscape(cleaned) if looks_netscape else []
    if not rows:
        rows = _parse_header(cleaned)
    if not rows:
        raise ValueError(
            "Tidak ada cookie valid. Format: <code>name=value; name2=value2</code> "
            "atau file <code>cookies.txt</code> Netscape."
        )
    # buang duplikat domain+nama (yang terakhir menang)
    dedup: dict[tuple[str, str], list[str]] = {}
    for row in rows:
        dedup[(row[0], row[5])] = row
    return list(dedup.values())


def save_cookies(text: str) -> int:
    rows = parse_cookies(text)
    out = [
        "# Netscape HTTP Cookie File",
        "# Disimpan lewat bot Musicem - JANGAN dibagikan.",
        *("\t".join(r) for r in rows),
    ]
    path = config.COOKIES_FILE
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text("\n".join(out) + "\n", encoding="utf-8")
    os.chmod(tmp, 0o600)
    os.replace(tmp, path)
    log.info("cookies disimpan: %s cookie -> %s", len(rows), path)
    return len(rows)


def clear_cookies() -> bool:
    try:
        config.COOKIES_FILE.unlink()
        log.info("cookies dihapus: %s", config.COOKIES_FILE)
        return True
    except FileNotFoundError:
        return False
    except OSError as exc:
        raise ValueError(f"Gagal hapus cookies: {exc}") from exc


def status() -> dict:
    path = config.COOKIES_FILE
    try:
        st = path.stat()
    except OSError:
        return {"exists": False, "count": 0, "size": 0, "mtime": 0, "path": str(path)}
    count = 0
    try:
        for line in path.read_text(encoding="utf-8", errors="ignore").splitlines():
            if line.startswith("#"):
                continue
            if len(line.split("\t")) >= 7:
                count += 1
    except OSError:
        pass
    return {
        "exists": True,
        "count": count,
        "size": st.st_size,
        "mtime": st.st_mtime,
        "path": str(path),
    }


def wants_clear(args: str) -> bool:
    return args.strip().lower() in _CLEAR_WORDS


def status_text() -> str:
    st = status()
    if not st["exists"]:
        head = "🍪 <b>Cookies YouTube</b>: belum ada"
    elif st["count"] == 0:
        head = "🍪 <b>Cookies YouTube</b>: file ada tapi kosong/tidak valid"
    else:
        when = time.strftime("%Y-%m-%d %H:%M", time.localtime(st["mtime"]))
        head = (
            f"🍪 <b>Cookies YouTube</b>: aktif — <code>{st['count']}</code> cookie "
            f"({st['size']} byte, diperbarui {when})"
        )
    return (
        f"{head}\n"
        f"📁 <code>{st['path']}</code>\n\n"
        "<b>Cara update (khusus owner):</b>\n"
        "• Kirim string cookie:\n"
        "  <code>/cookies name=value; name2=value2</code>\n"
        "• Atau kirim file <code>cookies.txt</code> sebagai dokumen dengan caption "
        "<code>/cookies</code>\n"
        "• <code>/cookies hapus</code> — hapus cookies\n\n"
        "Langsung aktif tanpa restart. Pesan berisi cookies akan dihapus otomatis."
    )


def success_text(count: int) -> str:
    return (
        f"✅ <b>{count} cookie disimpan</b> ke <code>{config.COOKIES_FILE}</code>\n"
        "Langsung dipakai untuk pencarian & download — tanpa restart.\n"
        "⚠️ File berisi sesi login YouTube: jangan dibagikan ke siapa pun."
    )
