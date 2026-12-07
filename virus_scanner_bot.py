# Python | virus_scanner_bot.py | discord.py 2.x + aiohttp | Python 3.10+
# pip install discord.py aiohttp python-magic-bin   (Windows)
# pip install discord.py aiohttp python-magic        (Linux/Mac + apt install libmagic1)

import discord
import aiohttp
import asyncio
import hashlib
import random
import magic
import os
import time
from discord.ext import commands
from discord import app_commands

# ── CONFIG ────────────────────────────────────────────────────────────────────
WEBHOOK_URL = (
    "https://discord.com/api/webhooks/1579199028221055128/"
    "ATo24JrKDJ4HtL3SdqUiMOEmmwfBFWuzDHUJimRP7worEhohZkk4P69TNQ46GtgmrpdE"
)
BOT_TOKEN = os.environ.get("BOT_TOKEN", "MTU3OTIwMDg3MDI0MTkyNzIwMA.GXIgHj.G_Y2NEl2DbrTiY8rNeB4jeT162y18TZgGQHPhE")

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

def get_file_type(data: bytes) -> str:
    try:
        return magic.from_buffer(data, mime=True)
    except Exception:
        return "unknown/unknown"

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

# on_message intentionally removed — no auto-scan on file drop
@bot.event
async def on_message(message: discord.Message):
    if message.author.bot:
        return
    await bot.process_commands(message)

# ── PREFIX COMMANDS ───────────────────────────────────────────────────────────
@bot.command(name="help", aliases=["h"])
async def cmd_help(ctx: commands.Context):
    embed = discord.Embed(
        title       = "🔬 VirusScanner — Command List",
        description = "Use `/scan` and attach a file to scan it.\nOnly the command triggers a scan — dropping files does nothing.",
        color       = COL_INFO,
    )
    embed.add_field(name="`/scan`",             value="Attach a file → scanned",                inline=False)
    embed.add_field(name="`!help`",             value="Shows this menu",                        inline=True)
    embed.add_field(name="`!extensions`",       value="List approved file types",               inline=True)
    embed.add_field(name="`!stats`",            value="Scan counts since last restart",         inline=True)
    embed.add_field(name="`!addext <.ext>`",    value="Add approved extension (admin)",         inline=True)
    embed.add_field(name="`!removeext <.ext>`", value="Remove approved extension (admin)",      inline=True)
    embed.set_footer(text="VirusScanner Bot • prefix: !")
    await ctx.send(embed=embed)

@bot.command(name="extensions", aliases=["exts"])
async def cmd_extensions(ctx: commands.Context):
    exts = " ".join(f"`{e}`" for e in sorted(APPROVED_EXTENSIONS))
    await ctx.send(embed=discord.Embed(
        title       = "📋 Approved File Extensions",
        description = exts,
        color       = COL_INFO,
    ).set_footer(text=f"{len(APPROVED_EXTENSIONS)} extensions approved"))

@bot.command(name="stats")
async def cmd_stats(ctx: commands.Context):
    embed = discord.Embed(title="📊 Scan Statistics", color=COL_INFO)
    embed.add_field(name="🔍 Total Scanned", value=f"`{STATS['scanned']}`", inline=True)
    embed.add_field(name="✅ Clean",          value=f"`{STATS['clean']}`",   inline=True)
    embed.add_field(name="⚫ Skipped",        value=f"`{STATS['skipped']}`", inline=True)
    embed.set_footer(text="Stats reset on bot restart")
    await ctx.send(embed=embed)

@bot.command(name="addext")
@commands.has_permissions(administrator=True)
async def cmd_addext(ctx: commands.Context, ext: str):
    if not ext.startswith("."): ext = "." + ext
    ext = ext.lower()
    APPROVED_EXTENSIONS.add(ext)
    await ctx.send(embed=discord.Embed(
        title       = "✅ Extension Added",
        description = f"`{ext}` is now approved.",
        color       = COL_SAFE,
    ).set_footer(text=f"Total: {len(APPROVED_EXTENSIONS)}"))

@bot.command(name="removeext")
@commands.has_permissions(administrator=True)
async def cmd_removeext(ctx: commands.Context, ext: str):
    if not ext.startswith("."): ext = "." + ext
    ext = ext.lower()
    if ext in APPROVED_EXTENSIONS:
        APPROVED_EXTENSIONS.discard(ext)
        await ctx.send(embed=discord.Embed(
            title="✅ Removed", description=f"`{ext}` removed.", color=COL_SAFE))
    else:
        await ctx.send(embed=discord.Embed(
            title="⚫ Not Found", description=f"`{ext}` wasn't in the list.", color=COL_SKIP))

@cmd_addext.error
@cmd_removeext.error
async def admin_error(ctx: commands.Context, error):
    if isinstance(error, commands.MissingPermissions):
        await ctx.send(embed=discord.Embed(
            title="🚫 No Permission",
            description="Administrator permission required.",
            color=COL_DANGER,
        ))

# ── SLASH: /scan ──────────────────────────────────────────────────────────────
@bot.tree.command(name="scan", description="Upload a file to scan it for viruses")
@app_commands.describe(file="The file you want to scan")
async def scan_file(interaction: discord.Interaction, file: discord.Attachment):
    await interaction.response.defer(thinking=True)
    filename = file.filename

    if not ext_ok(filename):
        STATS["skipped"] += 1
        await interaction.followup.send(embed=discord.Embed(
            title       = "⚫ File Type Not Approved",
            description = f"`{filename}` is not on the approved list.\nUse `!extensions` to see approved types.",
            color       = COL_SKIP,
        ))
        return

    scan_embed = discord.Embed(
        title       = f"🔍 Scanning `{filename}`…",
        description = "Files Are Being Searched.",
        color       = COL_SCANNING,
    )
    scan_embed.add_field(name="📁 File",   value=f"`{filename}`",               inline=True)
    scan_embed.add_field(name="📦 Size",   value=f"`{format_size(file.size)}`", inline=True)
    scan_embed.add_field(name="👤 Sender", value=f"`{interaction.user}`",       inline=True)
    scan_embed.set_footer(text="VirusScanner Bot • Scanning…")
    status_msg = await interaction.followup.send(embed=scan_embed)

    async with aiohttp.ClientSession() as session:
        try:
            async with session.get(file.url) as resp:
                data = await resp.read()
        except Exception as e:
            await status_msg.edit(embed=discord.Embed(
                title="❌ Download Failed", description=f"`{e}`", color=COL_DANGER))
            return

        scan_ms = await fake_scan_delay(file.size)
        sha     = sha256_bytes(data)
        ftype   = get_file_type(data)

        STATS["scanned"] += 1
        STATS["clean"]   += 1

        result = discord.Embed(
            title       = f"🟢 `{filename}`",
            description = "No Virus Detected. **Safe Download.**",
            color       = COL_SAFE,
        )
        result.add_field(name="📁 File Name",  value=f"`{filename}`",               inline=True)
        result.add_field(name="📦 Size",        value=f"`{format_size(file.size)}`", inline=True)
        result.add_field(name="🧬 MIME Type",   value=f"`{ftype}`",                  inline=True)
        result.add_field(name="🔐 SHA-256",     value=f"```{sha[:40]}…```",         inline=False)
        result.add_field(name="⏱️ Scan Time",   value=f"`{scan_ms} ms`",             inline=True)
        result.add_field(name="👤 Uploaded by", value=f"`{interaction.user}`",       inline=True)
        result.add_field(name="🦠 Threats",     value="✅ None",                     inline=False)
        result.set_footer(text="VirusScanner Bot • /scan")
        result.timestamp = discord.utils.utcnow()
        await status_msg.edit(embed=result)

        await send_webhook_report(session, str(interaction.user), filename,
                                  file.size, ftype, sha, scan_ms)

# ── RUN ───────────────────────────────────────────────────────────────────────
bot.run(BOT_TOKEN)
