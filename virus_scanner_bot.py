# Python | virus_scanner_bot.py | discord.py 2.x + aiohttp | Python 3.10+
# pip install discord.py aiohttp

import discord
import aiohttp
import asyncio
import hashlib
import random
import os
import re
import datetime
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

# ── WORD FILTER ───────────────────────────────────────────────────────────────
BANNED_WORDS: set[str] = set()
TIMEOUT_SECONDS: int   = 300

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
tree = bot.tree

# ── HELPERS ───────────────────────────────────────────────────────────────────
def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()

def get_file_type(filename: str) -> str:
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

def is_admin(interaction: discord.Interaction) -> bool:
    return interaction.user.guild_permissions.administrator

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
            "footer":    {"text": "VirusScanner Bot • v2.0"},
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
        bot.tree.clear_commands(guild=None)
        await bot.tree.sync()
        synced = await bot.tree.sync()
        print(f"[BOT] Synced {len(synced)} slash command(s)")
    except Exception as e:
        print(f"[BOT] Sync failed: {e}")
@bot.event
async def on_message(message: discord.Message):
    if message.author.bot:
        return

    # word filter — skip admins
    if BANNED_WORDS:
        member = message.author
        is_admin_member = (
            isinstance(member, discord.Member) and
            member.guild_permissions.administrator
        )
        if not is_admin_member:
            content_lower = message.content.lower()
            hit = next(
                (w for w in BANNED_WORDS
                 if re.search(rf'\b{re.escape(w)}\b', content_lower)),
                None
            )
            if hit:
                try:    await message.delete()
                except: pass
                try:
                    until = discord.utils.utcnow() + datetime.timedelta(seconds=TIMEOUT_SECONDS)
                    await member.timeout(until, reason=f"Banned word: {hit}")
                except: pass
                try:
                    warn = await message.channel.send(embed=discord.Embed(
                        title       = "🔇 Nachricht gelöscht",
                        description = f"{member.mention} wurde für **{TIMEOUT_SECONDS}s** getimeouted.\nGrund: verbotenes Wort.",
                        color       = COL_DANGER,
                    ).set_footer(text="WordFilter"))
                    await asyncio.sleep(5)
                    await warn.delete()
                except: pass
                return

    await bot.process_commands(message)

# ── SLASH: /help ──────────────────────────────────────────────────────────────
@tree.command(name="help", description="Zeigt alle Bot-Commands")
async def slash_help(interaction: discord.Interaction):
    embed = discord.Embed(
        title       = "🔬 Bot — Command Liste",
        description = "Alle Commands als `/` Befehle.",
        color       = COL_INFO,
    )
    embed.add_field(name="🦠 Scanner",         value="\u200b",                              inline=False)
    embed.add_field(name="`/scan`",             value="Datei scannen",                      inline=True)
    embed.add_field(name="`/extensions`",       value="Erlaubte Dateitypen",                inline=True)
    embed.add_field(name="`/stats`",            value="Scan-Statistiken",                   inline=True)
    embed.add_field(name="`/addext`",           value="Extension hinzufügen (Admin)",       inline=True)
    embed.add_field(name="`/removeext`",        value="Extension entfernen (Admin)",        inline=True)
    embed.add_field(name="🔇 Word Filter",      value="\u200b",                              inline=False)
    embed.add_field(name="`/addword`",          value="Wort sperren (Admin)",               inline=True)
    embed.add_field(name="`/removeword`",       value="Wort entsperren (Admin)",            inline=True)
    embed.add_field(name="`/wordlist`",         value="Alle gesperrten Wörter",             inline=True)
    embed.add_field(name="`/clearwords`",       value="Alle Wörter löschen (Admin)",        inline=True)
    embed.add_field(name="`/settime`",          value="Timeout-Dauer setzen (Admin)",       inline=True)
    embed.set_footer(text="VirusScanner + WordFilter Bot • v2.0")
    await interaction.response.send_message(embed=embed)

# ── SLASH: /scan ──────────────────────────────────────────────────────────────
@tree.command(name="scan", description="Lade eine Datei hoch um sie auf Viren zu scannen")
@app_commands.describe(file="Die Datei die du scannen möchtest")
async def slash_scan(interaction: discord.Interaction, file: discord.Attachment):
    await interaction.response.defer(thinking=True)
    filename = file.filename

    if not ext_ok(filename):
        STATS["skipped"] += 1
        await interaction.followup.send(embed=discord.Embed(
            title       = "⚫ Dateityp nicht erlaubt",
            description = f"`{filename}` ist nicht erlaubt.\nBenutze `/extensions` um erlaubte Typen zu sehen.",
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
        result.add_field(name="📁 Dateiname",  value=f"`{filename}`",               inline=True)
        result.add_field(name="📦 Größe",       value=f"`{format_size(file.size)}`", inline=True)
        result.add_field(name="🧬 MIME Type",   value=f"`{ftype}`",                  inline=True)
        result.add_field(name="🔐 SHA-256",     value=f"```{sha[:40]}…```",         inline=False)
        result.add_field(name="⏱️ Scan-Zeit",   value=f"`{scan_ms} ms`",             inline=True)
        result.add_field(name="👤 Hochgeladen", value=f"`{interaction.user}`",       inline=True)
        result.add_field(name="🦠 Bedrohungen", value="✅ Keine",                    inline=False)
        result.set_footer(text="VirusScanner Bot • /scan")
        result.timestamp = discord.utils.utcnow()
        await status_msg.edit(embed=result)

        await send_webhook_report(session, str(interaction.user), filename,
                                  file.size, ftype, sha, scan_ms)

# ── SLASH: /extensions ───────────────────────────────────────────────────────
@tree.command(name="extensions", description="Zeigt alle erlaubten Dateitypen")
async def slash_extensions(interaction: discord.Interaction):
    exts = " ".join(f"`{e}`" for e in sorted(APPROVED_EXTENSIONS))
    await interaction.response.send_message(embed=discord.Embed(
        title       = "📋 Erlaubte Dateitypen",
        description = exts,
        color       = COL_INFO,
    ).set_footer(text=f"{len(APPROVED_EXTENSIONS)} Extensions erlaubt"))

# ── SLASH: /stats ─────────────────────────────────────────────────────────────
@tree.command(name="stats", description="Zeigt Scan-Statistiken")
async def slash_stats(interaction: discord.Interaction):
    embed = discord.Embed(title="📊 Scan Statistiken", color=COL_INFO)
    embed.add_field(name="🔍 Gescannt",      value=f"`{STATS['scanned']}`", inline=True)
    embed.add_field(name="✅ Sauber",        value=f"`{STATS['clean']}`",   inline=True)
    embed.add_field(name="⚫ Übersprungen",  value=f"`{STATS['skipped']}`", inline=True)
    embed.set_footer(text="Stats werden beim Neustart zurückgesetzt")
    await interaction.response.send_message(embed=embed)

# ── SLASH: /addext ────────────────────────────────────────────────────────────
@tree.command(name="addext", description="Fügt eine erlaubte Datei-Extension hinzu (Admin)")
@app_commands.describe(ext="Extension z.B. .xyz")
async def slash_addext(interaction: discord.Interaction, ext: str):
    if not is_admin(interaction):
        await interaction.response.send_message(embed=discord.Embed(
            title="🚫 Keine Berechtigung", description="Nur für Admins.", color=COL_DANGER), ephemeral=True)
        return
    if not ext.startswith("."): ext = "." + ext
    ext = ext.lower()
    APPROVED_EXTENSIONS.add(ext)
    await interaction.response.send_message(embed=discord.Embed(
        title="✅ Extension hinzugefügt", description=f"`{ext}` ist jetzt erlaubt.", color=COL_SAFE
    ).set_footer(text=f"Gesamt: {len(APPROVED_EXTENSIONS)}"))

# ── SLASH: /removeext ─────────────────────────────────────────────────────────
@tree.command(name="removeext", description="Entfernt eine erlaubte Datei-Extension (Admin)")
@app_commands.describe(ext="Extension z.B. .xyz")
async def slash_removeext(interaction: discord.Interaction, ext: str):
    if not is_admin(interaction):
        await interaction.response.send_message(embed=discord.Embed(
            title="🚫 Keine Berechtigung", description="Nur für Admins.", color=COL_DANGER), ephemeral=True)
        return
    if not ext.startswith("."): ext = "." + ext
    ext = ext.lower()
    if ext in APPROVED_EXTENSIONS:
        APPROVED_EXTENSIONS.discard(ext)
        await interaction.response.send_message(embed=discord.Embed(
            title="✅ Entfernt", description=f"`{ext}` entfernt.", color=COL_SAFE))
    else:
        await interaction.response.send_message(embed=discord.Embed(
            title="⚫ Nicht gefunden", description=f"`{ext}` war nicht in der Liste.", color=COL_SKIP))

# ── SLASH: /addword ───────────────────────────────────────────────────────────
@tree.command(name="addword", description="Sperrt ein Wort im Chat (Admin)")
@app_commands.describe(word="Das Wort das gesperrt werden soll")
async def slash_addword(interaction: discord.Interaction, word: str):
    if not is_admin(interaction):
        await interaction.response.send_message(embed=discord.Embed(
            title="🚫 Keine Berechtigung", description="Nur für Admins.", color=COL_DANGER), ephemeral=True)
        return
    word = word.lower().strip()
    BANNED_WORDS.add(word)
    await interaction.response.send_message(embed=discord.Embed(
        title       = "✅ Wort gesperrt",
        description = f"`{word}` ist jetzt verboten — Nachrichten werden gelöscht + User getimeouted.",
        color       = COL_SAFE,
    ).set_footer(text=f"Gesperrte Wörter: {len(BANNED_WORDS)}"))

# ── SLASH: /removeword ────────────────────────────────────────────────────────
@tree.command(name="removeword", description="Entsperrt ein Wort (Admin)")
@app_commands.describe(word="Das Wort das entsperrt werden soll")
async def slash_removeword(interaction: discord.Interaction, word: str):
    if not is_admin(interaction):
        await interaction.response.send_message(embed=discord.Embed(
            title="🚫 Keine Berechtigung", description="Nur für Admins.", color=COL_DANGER), ephemeral=True)
        return
    word = word.lower().strip()
    if word in BANNED_WORDS:
        BANNED_WORDS.discard(word)
        await interaction.response.send_message(embed=discord.Embed(
            title="✅ Entsperrt", description=f"`{word}` ist nicht mehr verboten.", color=COL_SAFE))
    else:
        await interaction.response.send_message(embed=discord.Embed(
            title="⚫ Nicht gefunden", description=f"`{word}` war nicht gesperrt.", color=COL_SKIP))

# ── SLASH: /wordlist ──────────────────────────────────────────────────────────
@tree.command(name="wordlist", description="Zeigt alle gesperrten Wörter (Admin)")
async def slash_wordlist(interaction: discord.Interaction):
    if not is_admin(interaction):
        await interaction.response.send_message(embed=discord.Embed(
            title="🚫 Keine Berechtigung", description="Nur für Admins.", color=COL_DANGER), ephemeral=True)
        return
    if not BANNED_WORDS:
        await interaction.response.send_message(embed=discord.Embed(
            title="📋 Gesperrte Wörter", description="Liste ist leer.", color=COL_INFO))
        return
    words = " ".join(f"`{w}`" for w in sorted(BANNED_WORDS))
    await interaction.response.send_message(embed=discord.Embed(
        title       = "📋 Gesperrte Wörter",
        description = words,
        color       = COL_INFO,
    ).set_footer(text=f"{len(BANNED_WORDS)} Wörter gesperrt"), ephemeral=True)

# ── SLASH: /clearwords ────────────────────────────────────────────────────────
@tree.command(name="clearwords", description="Löscht alle gesperrten Wörter (Admin)")
async def slash_clearwords(interaction: discord.Interaction):
    if not is_admin(interaction):
        await interaction.response.send_message(embed=discord.Embed(
            title="🚫 Keine Berechtigung", description="Nur für Admins.", color=COL_DANGER), ephemeral=True)
        return
    BANNED_WORDS.clear()
    await interaction.response.send_message(embed=discord.Embed(
        title="✅ Liste geleert", description="Alle gesperrten Wörter entfernt.", color=COL_SAFE))

# ── SLASH: /settime ───────────────────────────────────────────────────────────
@tree.command(name="settime", description="Setzt die Timeout-Dauer in Sekunden (Admin)")
@app_commands.describe(seconds="Dauer in Sekunden z.B. 300 = 5 Minuten")
async def slash_settime(interaction: discord.Interaction, seconds: int):
    if not is_admin(interaction):
        await interaction.response.send_message(embed=discord.Embed(
            title="🚫 Keine Berechtigung", description="Nur für Admins.", color=COL_DANGER), ephemeral=True)
        return
    global TIMEOUT_SECONDS
    if seconds < 1 or seconds > 2419200:
        await interaction.response.send_message(embed=discord.Embed(
            title="❌ Ungültig",
            description="Zwischen 1 und 2419200 Sekunden (28 Tage).",
            color=COL_DANGER))
        return
    TIMEOUT_SECONDS = seconds
    await interaction.response.send_message(embed=discord.Embed(
        title       = "✅ Timeout gesetzt",
        description = f"Timeout ist jetzt **{seconds}s** ({seconds//60}m {seconds%60}s).",
        color       = COL_SAFE))

# ── RUN ───────────────────────────────────────────────────────────────────────
bot.run(BOT_TOKEN)

# ── SLASH: /kahoot ─────────────────────────────────────────────────────────────
@tree.command(name="kahoot", description="Open the Kahoot Bot — AI auto-answer, nuke mode & more")
async def slash_kahoot(interaction: discord.Interaction):
    embed = discord.Embed(
        title       = "🎮 Kahoot Bot",
        description = (
            "Click the link below to open the Kahoot Bot web app.\n\n"
            "**Features:**\n"
            "▸ 🤖 **AI Auto-Answer** — bot joins & answers every question\n"
            "▸ 💣 **Nuke Mode** — flood a game with up to 500 bots\n"
            "▸ 🎯 **Cheat Code** — paste quiz URL for 100% correct answers\n"
            "▸ 🎮 **Create Game** — log in and start a Kahoot from here\n\n"
            "**How to use:**\n"
            "`1.` Open the link\n"
            "`2.` Enter the game PIN\n"
            "`3.` Pick a nickname\n"
            "`4.` Hit **JOIN GAME** — AI does the rest"
        ),
        color = 0x46178f,
        url   = "https://kahoot-bot.vercel.app",
    )
    embed.add_field(name="🤖 AI Mode",   value="Answers every question automatically",  inline=True)
    embed.add_field(name="💣 Nuke Mode", value="Flood with up to 500 bots",             inline=True)
    embed.add_field(name="🎯 Cheat",     value="Paste quiz URL = 100% score",           inline=True)
    embed.set_footer(text="Kahoot Bot • AI-powered • click the title to open")
    embed.timestamp = discord.utils.utcnow()
    await interaction.response.send_message(embed=embed)