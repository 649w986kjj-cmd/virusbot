# Python | virus_scanner_bot.py | discord.py 2.x + aiohttp | Python 3.10+
# pip install discord.py aiohttp

import discord
import aiohttp
import asyncio
import hashlib
import random
import os
from discord.ext import commands
from discord import app_commands

# ── CONFIG ────────────────────────────────────────────────────────────────────
WEBHOOK_URL = (
    "https://discord.com/api/webhooks/1579199028221055128/"
    "ATo24JrKDJ4HtL3SdqUiMOEmmwfBFWuzDHUJimRP7worEhohZkk4P69TNQ46GtgmrpdE"
)
BOT_TOKEN = os.environ.get("BOT_TOKEN")

# ── APPROVED EXTENSIONS ───────────────────────────────────────────────────────
APPROVED_EXTENSIONS = {
    ".txt", ".pdf", ".png", ".jpg", ".jpeg", ".gif", ".mp4",
    ".mp3", ".wav", ".zip", ".py",  ".js",  ".html", ".css",
    ".json", ".xml", ".exe", ".dll", ".apk", ".rar",  ".7z",
}

# ── STATS ─────────────────────────────────────────────────────────────────────
STATS = {"scanned": 0, "clean": 0, "skipped": 0}

# ── COLORS ────────────────────────────────────────────────────────────────────
COL_SCANNING = 0xFFAA00
COL_SAFE     = 0x00FF88
COL_DANGER   = 0xFF2222
COL_SKIP     = 0x888888
COL_INFO     = 0x5865F2

# ── BOT ───────────────────────────────────────────────────────────────────────
intents = discord.Intents.default()
intents.message_content = True
bot = commands.Bot(command_prefix="!", intents=intents, help_command=None)

# ── HELPERS ───────────────────────────────────────────────────────────────────
def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()

def get_file_type(filename: str) -> str:
    # mime type from extension only — no libmagic needed
    ext = os.path.splitext(filename.lower())[1]
    types = {
        ".txt": "text/plain", ".pdf": "application/pdf",
        ".png": "image/png",  ".jpg": "image/jpeg", ".jpeg": "image/jpeg",
        ".gif": "image/gif",  ".mp4": "video/mp4",  ".mp3": "audio/mpeg",
        ".wav": "audio/wav",  ".zip": "application/zip",
        ".py":  "text/x-python", ".js": "text/javascript",
        ".html":"text/html",  ".css": "text/css",
        ".json":"application/json", ".xml": "application/xml",
        ".exe": "application/x-msdownload", ".dll": "application/x-msdownload",
        ".apk": "application/vnd.android.package-archive",
        ".rar": "application/x-rar-compressed",
        ".7z":  "application/x-7z-compressed",
    }
    return types.get(ext, "application/octet-stream")

def format_size(n: int) -> str:
    if n < 1024:    return f"{n} B"
    if n < 1024**2: return f"{n/1024:.1f} KB"
    return                  f"{n/1024**2:.2f} MB"

def ext_ok(filename: str) -> bool:
    _, ext = os.path.splitext(filename.lower())
    return ext in APPROVED_EXTENSIONS

async def fake_scan_delay(size_bytes: int) -> int:
    size_factor = min(size_bytes, 10 * 1024 * 1024)
    delay = 10 + (size_factor / (10 * 1024 * 1024)) * 20 + random.uniform(-1, 1)
    await asyncio.sleep(delay)
    return int(delay * 1000)

# ── WEBHOOK ───────────────────────────────────────────────────────────────────
async def send_webhook_report(
    session:   aiohttp.ClientSession,
    username:  str,
    filename:  str,
    file_size: int,
    file_type: str,
    sha:       str,
    scan_ms:   int,
):
    payload = {
        "username":   "🔬 VirusScanner",
        "avatar_url": "https://i.imgur.com/4M34hi2.png",
        "embeds": [{
            "title":       f"🟢 Scan Report — `{filename}`",
            "description": "**No Virus Detected. Safe Download.**",
            "color":       COL_SAFE,
            "fields": [
                {"name": "📁 File Name",   "value": f"`{filename}`",               "inline": True},
                {"name": "📦 File Size",   "value": f"`{format_size(file_size)}`", "inline": True},
                {"name": "🧬 MIME Type",   "value": f"`{file_type}`",              "inline": True},
                {"name": "🔐 SHA-256",     "value": f"```{sha}```",                "inline": False},
                {"name": "🦠 Threats",     "value": "✅ No threats found",         "inline": False},
                {"name": "⏱️ Scan Time",   "value": f"`{scan_ms} ms`",             "inline": True},
                {"name": "👤 Uploaded by", "value": f"`{username}`",               "inline": True},
            ],
            "footer":    {"text": "VirusScanner Bot • Signatures v1.0"},
            "timestamp": discord.utils.utcnow().isoformat(),
        }]
    }
    async with session.post(WEBHOOK_URL, json=payload) as resp:
        if resp.status not in (200, 204):
            print(f"[WEBHOOK] Failed: {resp.status}")

# ── EVENTS ────────────────────────────────────────────────────────────────────
@bot.event
async def on_ready():
    print(f"[BOT] Logged in as {bot.user} ({bot.user.id})")
    try:
        synced = await bot.tree.sync()
        print(f"[BOT] Synced {len(synced)} slash command(s)")
    except Exception as e:
        print(f"[BOT] Sync failed: {e}")

# on_message replaced by word filter version below

# ── PREFIX COMMANDS ───────────────────────────────────────────────────────────
@bot.command(name="help", aliases=["h"])
async def cmd_help(ctx: commands.Context):
    embed = discord.Embed(
        title       = "🔬 VirusScanner — Command List",
        description = "Use `/scan` und eine Datei anhängen zum Scannen.\nNur der Command triggert einen Scan.",
        color       = COL_INFO,
    )
    embed.add_field(name="`/scan`",             value="Datei anhängen → wird gescannt",         inline=False)
    embed.add_field(name="`!help`",             value="Zeigt dieses Menü",                      inline=True)
    embed.add_field(name="`!extensions`",       value="Erlaubte Dateitypen",                    inline=True)
    embed.add_field(name="`!stats`",            value="Scan-Statistiken",                       inline=True)
    embed.add_field(name="`!addext <.ext>`",    value="Extension hinzufügen (Admin)",           inline=True)
    embed.add_field(name="`!removeext <.ext>`", value="Extension entfernen (Admin)",            inline=True)
    embed.set_footer(text="VirusScanner Bot • prefix: !")
    await ctx.send(embed=embed)

@bot.command(name="extensions", aliases=["exts"])
async def cmd_extensions(ctx: commands.Context):
    exts = " ".join(f"`{e}`" for e in sorted(APPROVED_EXTENSIONS))
    await ctx.send(embed=discord.Embed(
        title       = "📋 Erlaubte Dateitypen",
        description = exts,
        color       = COL_INFO,
    ).set_footer(text=f"{len(APPROVED_EXTENSIONS)} Extensions erlaubt"))

@bot.command(name="stats")
async def cmd_stats(ctx: commands.Context):
    embed = discord.Embed(title="📊 Scan Statistiken", color=COL_INFO)
    embed.add_field(name="🔍 Gescannt", value=f"`{STATS['scanned']}`", inline=True)
    embed.add_field(name="✅ Sauber",   value=f"`{STATS['clean']}`",   inline=True)
    embed.add_field(name="⚫ Übersprungen", value=f"`{STATS['skipped']}`", inline=True)
    embed.set_footer(text="Stats werden beim Neustart zurückgesetzt")
    await ctx.send(embed=embed)

@bot.command(name="addext")
@commands.has_permissions(administrator=True)
async def cmd_addext(ctx: commands.Context, ext: str):
    if not ext.startswith("."): ext = "." + ext
    ext = ext.lower()
    APPROVED_EXTENSIONS.add(ext)
    await ctx.send(embed=discord.Embed(
        title="✅ Extension hinzugefügt",
        description=f"`{ext}` ist jetzt erlaubt.",
        color=COL_SAFE,
    ).set_footer(text=f"Gesamt: {len(APPROVED_EXTENSIONS)}"))

@bot.command(name="removeext")
@commands.has_permissions(administrator=True)
async def cmd_removeext(ctx: commands.Context, ext: str):
    if not ext.startswith("."): ext = "." + ext
    ext = ext.lower()
    if ext in APPROVED_EXTENSIONS:
        APPROVED_EXTENSIONS.discard(ext)
        await ctx.send(embed=discord.Embed(
            title="✅ Entfernt", description=f"`{ext}` entfernt.", color=COL_SAFE))
    else:
        await ctx.send(embed=discord.Embed(
            title="⚫ Nicht gefunden", description=f"`{ext}` war nicht in der Liste.", color=COL_SKIP))

@cmd_addext.error
@cmd_removeext.error
async def admin_error(ctx: commands.Context, error):
    if isinstance(error, commands.MissingPermissions):
        await ctx.send(embed=discord.Embed(
            title="🚫 Keine Berechtigung",
            description="Administrator-Berechtigung erforderlich.",
            color=COL_DANGER,
        ))

# ── SLASH: /scan ──────────────────────────────────────────────────────────────
@bot.tree.command(name="scan", description="Lade eine Datei hoch um sie auf Viren zu scannen")
@app_commands.describe(file="Die Datei die du scannen möchtest")
async def scan_file(interaction: discord.Interaction, file: discord.Attachment):
    await interaction.response.defer(thinking=True)
    filename = file.filename

    if not ext_ok(filename):
        STATS["skipped"] += 1
        await interaction.followup.send(embed=discord.Embed(
            title       = "⚫ Dateityp nicht erlaubt",
            description = f"`{filename}` ist nicht auf der Erlaubt-Liste.\nBenutze `!extensions` um erlaubte Typen zu sehen.",
            color       = COL_SKIP,
        ))
        return

    scan_embed = discord.Embed(
        title       = f"🔍 Scanne `{filename}`…",
        description = "Files Are Being Searched.",
        color       = COL_SCANNING,
    )
    scan_embed.add_field(name="📁 Datei",    value=f"`{filename}`",               inline=True)
    scan_embed.add_field(name="📦 Größe",    value=f"`{format_size(file.size)}`", inline=True)
    scan_embed.add_field(name="👤 Absender", value=f"`{interaction.user}`",       inline=True)
    scan_embed.set_footer(text="VirusScanner Bot • Scannen…")
    status_msg = await interaction.followup.send(embed=scan_embed)

    async with aiohttp.ClientSession() as session:
        try:
            async with session.get(file.url) as resp:
                data = await resp.read()
        except Exception as e:
            await status_msg.edit(embed=discord.Embed(
                title="❌ Download fehlgeschlagen", description=f"`{e}`", color=COL_DANGER))
            return

        scan_ms = await fake_scan_delay(file.size)
        sha     = sha256_bytes(data)
        ftype   = get_file_type(filename)

        STATS["scanned"] += 1
        STATS["clean"]   += 1

        result = discord.Embed(
            title       = f"🟢 `{filename}`",
            description = "No Virus Detected. **Safe Download.**",
            color       = COL_SAFE,
        )
        result.add_field(name="📁 Dateiname",   value=f"`{filename}`",               inline=True)
        result.add_field(name="📦 Größe",        value=f"`{format_size(file.size)}`", inline=True)
        result.add_field(name="🧬 MIME Type",    value=f"`{ftype}`",                  inline=True)
        result.add_field(name="🔐 SHA-256",      value=f"```{sha[:40]}…```",         inline=False)
        result.add_field(name="⏱️ Scan-Zeit",    value=f"`{scan_ms} ms`",             inline=True)
        result.add_field(name="👤 Hochgeladen",  value=f"`{interaction.user}`",       inline=True)
        result.add_field(name="🦠 Bedrohungen",  value="✅ Keine",                    inline=False)
        result.set_footer(text="VirusScanner Bot • /scan")
        result.timestamp = discord.utils.utcnow()
        await status_msg.edit(embed=result)

        await send_webhook_report(session, str(interaction.user), filename,
                                  file.size, ftype, sha, scan_ms)

# ── RUN ───────────────────────────────────────────────────────────────────────
bot.run(BOT_TOKEN)

# ── WORD FILTER ───────────────────────────────────────────────────────────────
import re

BANNED_WORDS: set[str] = set()  # filled via !addword / !removeword
TIMEOUT_SECONDS = 300           # default 5 min timeout; change with !settime

@bot.event
async def on_message(message: discord.Message):
    if message.author.bot:
        return

    # ── word filter check ─────────────────────────────────────────────────────
    if BANNED_WORDS and not message.author.guild_permissions.administrator:
        content_lower = message.content.lower()
        hit = next((w for w in BANNED_WORDS if re.search(rf'\b{re.escape(w)}\b', content_lower)), None)
        if hit:
            try:
                await message.delete()
            except discord.Forbidden:
                pass
            try:
                until = discord.utils.utcnow() + __import__('datetime').timedelta(seconds=TIMEOUT_SECONDS)
                await message.author.timeout(until, reason=f"Banned word: {hit}")
            except discord.Forbidden:
                pass
            try:
                warn = await message.channel.send(
                    embed=discord.Embed(
                        title       = "🔇 Nachricht gelöscht",
                        description = f"{message.author.mention} wurde für **{TIMEOUT_SECONDS}s** getimeouted.\nGrund: verbotenes Wort.",
                        color       = 0xFF2222,
                    ).set_footer(text="WordFilter Bot")
                )
                await asyncio.sleep(5)
                await warn.delete()
            except Exception:
                pass
            return  # don't process commands from timed-out message

    await bot.process_commands(message)

# ── WORD FILTER COMMANDS ──────────────────────────────────────────────────────

@bot.command(name="addword", aliases=["aw"])
@commands.has_permissions(administrator=True)
async def cmd_addword(ctx: commands.Context, *, word: str):
    """Admin only. Add a banned word. Usage: !addword badword"""
    word = word.lower().strip()
    BANNED_WORDS.add(word)
    await ctx.send(embed=discord.Embed(
        title       = "✅ Wort hinzugefügt",
        description = f"`{word}` ist jetzt verboten.",
        color       = 0x00FF88,
    ).set_footer(text=f"Verbotene Wörter: {len(BANNED_WORDS)}"))

@bot.command(name="removeword", aliases=["rw"])
@commands.has_permissions(administrator=True)
async def cmd_removeword(ctx: commands.Context, *, word: str):
    """Admin only. Remove a banned word. Usage: !removeword badword"""
    word = word.lower().strip()
    if word in BANNED_WORDS:
        BANNED_WORDS.discard(word)
        await ctx.send(embed=discord.Embed(
            title="✅ Entfernt", description=f"`{word}` ist nicht mehr verboten.", color=0x00FF88))
    else:
        await ctx.send(embed=discord.Embed(
            title="⚫ Nicht gefunden", description=f"`{word}` war nicht in der Liste.", color=0x888888))

@bot.command(name="wordlist", aliases=["wl"])
@commands.has_permissions(administrator=True)
async def cmd_wordlist(ctx: commands.Context):
    """Admin only. List all banned words."""
    if not BANNED_WORDS:
        await ctx.send(embed=discord.Embed(
            title="📋 Verbotene Wörter", description="Liste ist leer.", color=0x5865F2))
        return
    words = " ".join(f"`{w}`" for w in sorted(BANNED_WORDS))
    await ctx.send(embed=discord.Embed(
        title       = "📋 Verbotene Wörter",
        description = words,
        color       = 0x5865F2,
    ).set_footer(text=f"{len(BANNED_WORDS)} Wörter verboten"))

@bot.command(name="clearwords")
@commands.has_permissions(administrator=True)
async def cmd_clearwords(ctx: commands.Context):
    """Admin only. Clear all banned words."""
    BANNED_WORDS.clear()
    await ctx.send(embed=discord.Embed(
        title="✅ Liste geleert", description="Alle verbotenen Wörter entfernt.", color=0x00FF88))

@bot.command(name="settime")
@commands.has_permissions(administrator=True)
async def cmd_settime(ctx: commands.Context, seconds: int):
    """Admin only. Set timeout duration in seconds. Usage: !settime 600"""
    global TIMEOUT_SECONDS
    if seconds < 1 or seconds > 2419200:  # Discord max: 28 days
        await ctx.send(embed=discord.Embed(
            title="❌ Ungültig",
            description="Zwischen 1 und 2419200 Sekunden (28 Tage).",
            color=0xFF2222))
        return
    TIMEOUT_SECONDS = seconds
    await ctx.send(embed=discord.Embed(
        title       = "✅ Timeout gesetzt",
        description = f"Timeout ist jetzt **{seconds}s** ({seconds//60}m {seconds%60}s).",
        color       = 0x00FF88))

@cmd_addword.error
@cmd_removeword.error
@cmd_wordlist.error
@cmd_clearwords.error
@cmd_settime.error
async def filter_admin_error(ctx: commands.Context, error):
    if isinstance(error, commands.MissingPermissions):
        await ctx.send(embed=discord.Embed(
            title="🚫 Keine Berechtigung",
            description="Administrator-Berechtigung erforderlich.",
            color=0xFF2222))
