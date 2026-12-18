"""Utilitas: /id, info chat, dan pembersih cache."""
from __future__ import annotations

import logging

import config
import cookies_util
import strings as S
from downloader import cleanup_cache
from pyrogram import Client, filters
from pyrogram.types import Message

from plugins.common import HTML
from utils import esc, human_bytes

log = logging.getLogger("musicem.tools")


@Client.on_message(filters.command(["id", "chatid", "userid"]))
async def id_cmd(client: Client, message: Message) -> None:
    lines = [f"💬 <b>Chat</b>: <code>{message.chat.id}</code>"]
    if message.chat.title:
        lines.append(f"📛 <b>Nama</b>: {esc(message.chat.title)}")
    if message.from_user:
        lines.append(f"👤 <b>User</b>: <code>{message.from_user.id}</code>")
        lines.append(f"🏷 <b>Nama</b>: {esc(message.from_user.first_name or '-')}")
    if message.reply_to_message and message.reply_to_message.from_user:
        u = message.reply_to_message.from_user
        lines.append(f"↩️ <b>Target</b>: <code>{u.id}</code> — {esc(u.first_name or '-')}")
    await message.reply_text("\n".join(lines), parse_mode=HTML)


@Client.on_message(filters.command(["cache"]) & filters.user(config.OWNER_ID or 0))
async def cache_cmd(client: Client, message: Message) -> None:
    removed = cleanup_cache()
    total = sum(p.stat().st_size for p in config.DOWNLOAD_DIR.glob("*") if p.is_file())
    await message.reply_text(
        f"🧹 Hapus <code>{removed}</code> file lama.\n"
        f"💾 Sisa cache: <code>{human_bytes(total)}</code>",
        parse_mode=HTML,
    )


@Client.on_message(filters.command(["cookies", "cookie"]))
async def cookies_cmd(client: Client, message: Message) -> None:
    """Kelola cookies YouTube (owner): status / simpan / hapus."""
    uid = message.from_user.id if message.from_user else 0
    if not cookies_util.is_owner(uid):
        await message.reply_text(S.OWNER_ONLY, parse_mode=HTML)
        return

    parts = (message.text or "").split(None, 1)
    args = parts[1].strip() if len(parts) > 1 else ""

    if args and cookies_util.wants_clear(args):
        try:
            removed = cookies_util.clear_cookies()
        except ValueError as exc:
            await message.reply_text(f"❌ {esc(str(exc))}", parse_mode=HTML)
            return
        txt = "🗑 Cookies dihapus." if removed else "ℹ️ Belum ada cookies untuk dihapus."
        await message.reply_text(txt, parse_mode=HTML)
        return

    doc_msg = None
    if message.document:
        doc_msg = message
    elif message.reply_to_message and message.reply_to_message.document:
        doc_msg = message.reply_to_message

    text = args
    if doc_msg is not None:
        try:
            data = await client.download_media(doc_msg, in_memory=True)
            raw = data.getvalue() if hasattr(data, "getvalue") else bytes(data)
            text = raw.decode("utf-8", errors="replace")
        except Exception as exc:
            await message.reply_text(
                f"❌ Gagal baca dokumen: <code>{esc(str(exc)[:150])}</code>",
                parse_mode=HTML,
            )
            return

    if not text.strip():
        await message.reply_text(cookies_util.status_text(), parse_mode=HTML)
        return

    try:
        count = cookies_util.save_cookies(text)
    except ValueError as exc:
        await message.reply_text(f"❌ {exc}", parse_mode=HTML)
        return

    await message.reply_text(cookies_util.success_text(count), parse_mode=HTML)
    # hapus pesan berisi cookies biar tidak tersisa di riwayat chat
    for msg in (message, doc_msg):
        if msg is None:
            continue
        try:
            await msg.delete()
        except Exception:
            pass
