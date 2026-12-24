"""$env:DISCORD_BOT_TOKEN="token"
    python bot.py"""
# ==============================================

import asyncio,logging,os,random,re,shutil,sys,tempfile,time,discord,yt_dlp

from collections import deque
from dataclasses import dataclass
from typing import Optional
from discord import app_commands
try:
    if not discord.opus.is_loaded():
        _meipass = getattr(sys, "_MEIPASS", None)
        if _meipass:
            discord.opus.load_opus(os.path.join(_meipass, "discord", "bin", "libopus-0.x64.dll"))
except Exception as _e:
    print(f"Opus 載入失敗：{_e}")

# ==============================================
BASE = os.path.dirname(os.path.abspath(sys.executable if getattr(sys, "frozen", False) else __file__))
def _load_token():
    t = os.environ.get("DISCORD_BOT_TOKEN")
    if t:
        return t
    tf = os.path.join(BASE, "token.txt")
    if os.path.exists(tf):
        t = open(tf, encoding="utf-8").read().strip()
        if t:
            return t
    import tkinter as tk
    from tkinter import simpledialog
    _r = tk.Tk(); _r.withdraw()
    t = (simpledialog.askstring("dc-m-bot-v2", "第一次啟動，請貼上 Discord bot token：", parent=_r) or "").strip()
    _r.destroy()
    open(tf, "w", encoding="utf-8").write(t)
    return t
TOKEN = _load_token()
COOKIE_FILE = os.path.join(BASE, "www.youtube.com_cookies.txt") 

CACHE_DIR = os.path.join(tempfile.gettempdir(), "dcbot_cache")
CACHE_TTL = 30 * 60        # 30mins 刪緩存
CACHE_MAX_MB = 500         # 緩存總容量上限
MAX_DURATION = 20 * 60     # 單曲最長20mins
MAX_QUEUE = 100            # queue最多幾首
PANEL_REFRESH = 7          # 面板進度條更新間隔(s)
ALONE_LEAVE = 60           # 頻道沒人離開(s)
IDLE_LEAVE = 180           # 閒置時離開(s)
DOWNLOAD_PARALLEL = 2      # 同時下載數
DEFAULT_VOLUME = 0.7
RADIO_BATCH = 5            # 電台每次補幾首
PLAYLIST_LIMIT = 30        # /playlist 一次最多加幾首

GENRES = {
    "anime":    ("🌸 動漫", ["anime opening song", "anime ending song", "anime ost best song", "アニメ 主題歌 人気"]),
    "jpop":     ("🇯🇵 J-POP", ["J-pop hits official MV", "邦楽 人気 曲 MV", "J-pop 2020s hits"]),
    "kpop":     ("🇰🇷 K-POP", ["K-pop official MV", "K-pop hit songs", "케이팝 인기곡 MV"]),
    "rock":     ("🎸 搖滾", ["rock hits official video", "alternative rock official video", "classic rock song", "japanese rock band MV"]),
    "hiphop":   ("🎤 Hip-Hop", ["hip hop hits official video", "rap song official video", "hip hop 2020s hits"]),
    "mandopop": ("🇹🇼 華語流行", ["華語 流行 熱門 歌曲 MV", "Mandopop hits official MV", "國語 抒情 歌曲 MV"]),
    "pop":      ("🎧 西洋流行", ["pop hits official video", "billboard hot 100 official video", "pop songs 2020s official"]),
    "citypop":  ("🌃 City Pop", ["city pop 80s japan song", "シティポップ 名曲", "city pop best songs"]),
    "vocaloid": ("🤖 Vocaloid", ["vocaloid song official", "ボカロ 人気 曲", "hatsune miku song MV"]),
    "edm":      ("⚡ EDM", ["edm hits official video", "electronic dance music official", "house music official video"]),
    "jazz":     ("🎷 爵士", ["jazz classics song", "smooth jazz song", "jazz piano track"]),
}

LOOP_NAMES = {"off": "關閉", "single": "單曲", "queue": "清單"}
COLORS = {"playing": 0x1DB954, "paused": 0xF1C40F, "loading": 0x3498DB}
URL_RE = re.compile(r"^https?://", re.I)
ANSI_RE = re.compile(r"\x1b\[[0-9;]*m")

# 啟動時清空舊緩存
shutil.rmtree(CACHE_DIR, ignore_errors=True)
os.makedirs(CACHE_DIR, exist_ok=True)

# ======================= function =======================
def clip(s, n):
    s = str(s or "")
    return s if len(s) <= n else s[: n - 1] + "…"

def err_text(e, n=200):
    return clip(ANSI_RE.sub("", str(e)).strip(), n)

def fmt(sec):
    sec = int(sec or 0)
    h, r = divmod(sec, 3600)
    m, s = divmod(r, 60)
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m:02d}:{s:02d}"

def bar(elapsed, total, width=16):
    if not total:
        return "▬" * width
    pos = min(width - 1, int(elapsed / total * width))
    return "▬" * pos + "🔘" + "▬" * (width - 1 - pos)

_bg_tasks = set()

def spawn(coro):
    t = asyncio.create_task(coro)
    _bg_tasks.add(t)
    t.add_done_callback(_bg_tasks.discard)
    return t

# ======================= yt-dlp =======================
@dataclass
class Track:
    id: str
    title: str
    url: str
    duration: int
    thumb: Optional[str]
    uploader: str
    requester: str
    path: Optional[str] = None
    task: Optional[asyncio.Task] = None

def base_opts():
    opts = {"quiet": True, "no_warnings": True}
    if os.path.exists(COOKIE_FILE):
        opts["cookiefile"] = COOKIE_FILE
    return opts
#yt catch
def _to_track(e, requester):
    vid = e.get("id")
    if not vid:
        return None
    if e.get("is_live") or e.get("live_status") in ("is_live", "is_upcoming"):
        return None
    url = e.get("webpage_url") or e.get("url") or ""
    if not url.startswith("http"):
        url = f"https://www.youtube.com/watch?v={vid}"
    ie = (e.get("ie_key") or e.get("extractor_key") or "").lower()
    is_yt = "youtube" in ie or "youtube.com" in url or "youtu.be" in url
    if is_yt:
        thumb = f"https://i.ytimg.com/vi/{vid}/hqdefault.jpg"
    else:
        thumb = e.get("thumbnail") or ((e.get("thumbnails") or [{}])[-1].get("url"))
    return Track(
        id=str(vid),
        title=e.get("title") or "未知標題",
        url=url,
        duration=int(e.get("duration") or 0),
        thumb=thumb,
        uploader=e.get("channel") or e.get("uploader") or "",
        requester=requester,
    )

def resolve_sync(query, *, playlist=False, n=1, requester="?"):
    #中繼資料 download : F
    opts = base_opts() | {
        "extract_flat": "in_playlist",
        "noplaylist": not playlist,
        "skip_download": True,
        "ignore_no_formats_error": True,
    }
    target = query if URL_RE.match(query) else f"ytsearch{n}:{query}"
    with yt_dlp.YoutubeDL(opts) as ydl:
        info = ydl.extract_info(target, download=False)
    if not info:
        return []
    entries = list(info.get("entries") or []) if "entries" in info else [info]
    out = []
    for e in entries:
        if e and (t := _to_track(e, requester)):
            out.append(t)
    return out

def download_sync(url):
    opts = base_opts() | {
        "format": "ba[abr<=160]/ba/b",
        "noplaylist": True,
        "outtmpl": os.path.join(CACHE_DIR, "%(id)s.%(ext)s"),
        "noprogress": True,
        "retries": 3,
        "fragment_retries": 3,
        "concurrent_fragment_downloads": 4,
        "socket_timeout": 20,
    }
    with yt_dlp.YoutubeDL(opts) as ydl:
        info = ydl.extract_info(url, download=True)
        if "entries" in info:
            info = info["entries"][0]
        rd = info.get("requested_downloads")
        return rd[0]["filepath"] if rd else ydl.prepare_filename(info)

def genre_sync(genre, count, exclude):
    label, queries = GENRES[genre]
    pool = {}
    for q in random.sample(queries, k=min(2, len(queries))):
        try:
            for t in resolve_sync(q, n=25, requester=f"🎲 {label}電台"):
                if t.id not in exclude and 45 <= t.duration <= 600:
                    pool[t.id] = t
        except Exception as e:
            print("電台搜尋失敗：", err_text(e))
    cand = list(pool.values())
    random.shuffle(cand)
    return cand[:count]

# ======================= preload , cache =======================
dl_sem = asyncio.Semaphore(DOWNLOAD_PARALLEL)
inflight: dict[str, asyncio.Task] = {}

def find_cached(vid):
    try:
        for name in os.listdir(CACHE_DIR):
            if name.startswith(vid + ".") and not name.endswith((".part", ".ytdl", ".temp")):
                p = os.path.join(CACHE_DIR, name)
                try:
                    os.utime(p, None)   # 更新時間，避免剛用過就被清掉
                except OSError:
                    pass
                return p
    except FileNotFoundError:
        pass
    return None

async def _fetch(vid, url):
    if cached := find_cached(vid):
        return cached
    async with dl_sem:
        if cached := find_cached(vid):
            return cached
        return await asyncio.to_thread(download_sync, url)

def _inflight_done(vid):
    def cb(t):
        inflight.pop(vid, None)
        if not t.cancelled():
            t.exception()   # 取走例外,避免never retrieved
    return cb

def _set_path(track):
    def cb(t):
        if not t.cancelled() and t.exception() is None:
            track.path = t.result()
    return cb

def start_download(track):
    if track.task is None:
        task = inflight.get(track.id)
        if task is None:
            task = asyncio.create_task(_fetch(track.id, track.url))
            inflight[track.id] = task
            task.add_done_callback(_inflight_done(track.id))
        track.task = task
        task.add_done_callback(_set_path(track))
    return track.task

def cleanup_cache(in_use, force=False):
    #clear cache (using delete:F)
    now = time.time()
    keep = {os.path.normcase(p) for p in in_use}
    freed = removed = 0
    cands = []
    try:
        entries = list(os.scandir(CACHE_DIR))
    except FileNotFoundError:
        return 0, 0
    for e in entries:
        if not e.is_file():
            continue
        try:
            st = e.stat()
        except OSError:
            continue
        if os.path.normcase(e.path) in keep:
            continue
        if e.name.endswith((".part", ".ytdl", ".temp")) and now - st.st_mtime < 600:
            continue 
        cands.append((st.st_mtime, st.st_size, e.path))

    def rm(path, size):
        nonlocal freed, removed
        try:
            os.remove(path)
        except OSError:
            return False
        freed += size
        removed += 1
        return True

    remain = []
    for m, s, p in cands:
        if force or now - m > CACHE_TTL:
            rm(p, s)
        else:
            remain.append((m, s, p))
    total = sum(s for _, s, _ in remain)
    cap = CACHE_MAX_MB * 1024 * 1024
    for m, s, p in sorted(remain):
        if total <= cap:
            break
        if rm(p, s):
            total -= s
    return freed, removed

def collect_in_use():
    used = set()
    for p in list(players.values()):
        for t in ([p.current] if p.current else []) + list(p.queue):
            if t.path:
                used.add(t.path)
    return used

# ======================= 每個伺服器的播放器 =======================
players: dict[int, "GuildPlayer"] = {}

class GuildPlayer:
    def __init__(self, guild: discord.Guild):
        self.guild = guild
        self.queue: deque[Track] = deque()
        self.current: Optional[Track] = None
        self.loop = "off"                 # off / single / queue
        self.volume = DEFAULT_VOLUME
        self.radio: Optional[str] = None
        self.text = None
        self.msg: Optional[discord.Message] = None
        self.lock = asyncio.Lock()
        self.closed = False
        self.skipping = False
        self.refilling = False
        self.history = deque(maxlen=200)
        self.started: Optional[float] = None
        self.paused_at: Optional[float] = None
        self.paused_total = 0.0
        self.idle_since: Optional[float] = time.monotonic()
        self.alone_since: Optional[float] = None
        self.ticker = asyncio.create_task(self._tick())

    # 狀態
    @property
    def vc(self) -> Optional[discord.VoiceClient]:
        return self.guild.voice_client

    def state(self):
        if not self.current:
            return "idle"
        if self.started is None:
            return "loading"
        if self.paused_at is not None:
            return "paused"
        return "playing"

    def elapsed(self):
        if self.started is None:
            return 0
        now = self.paused_at if self.paused_at is not None else time.monotonic()
        return max(0, now - self.started - self.paused_total)

    #面板
    def embed(self):
        st = self.state()
        if st == "idle":
            e = discord.Embed(
                title="🎵 播放結束" if self.msg else "🎵 音樂播放器",
                description="序列是空的\n用 `/play` 點歌，或用 `/radio` 開曲風電台",
                color=0x95A5A6,
            )
            return e
        t = self.current
        label = {"loading": "⏳ 載入中", "paused": "⏸ 已暫停", "playing": "▶️ 播放中"}[st]
        e = discord.Embed(title=clip(t.title, 250), url=t.url, color=COLORS[st])
        e.set_author(name=label)
        if t.thumb:
            e.set_image(url=t.thumb)
        el = self.elapsed()
        e.add_field(name="進度", value=f"`{fmt(el)}` {bar(el, t.duration)} `{fmt(t.duration)}`", inline=False)
        e.add_field(name="頻道", value=clip(t.uploader or "—", 40))
        e.add_field(name="點歌", value=t.requester)
        e.add_field(name="音量", value=f"{int(self.volume * 100)}%")
        if self.queue:
            nxt = "\n".join(f"`{n}.` {clip(x.title, 50)}" for n, x in enumerate(list(self.queue)[:3], 1))
        else:
            nxt = "（無）" + ("，電台會自動補歌" if self.radio else "")
        e.add_field(name=f"接下來（共 {len(self.queue)} 首）", value=nxt, inline=False)
        foot = f"🔁 循環：{LOOP_NAMES[self.loop]}"
        if self.radio:
            foot += f" ｜ 🎲 電台：{GENRES[self.radio][0]}"
        e.set_footer(text=foot)
        return e

    def queue_embed(self):
        lines = []
        if self.current:
            lines.append(f"**正在播放**：{clip(self.current.title, 60)}")
        for n, t in enumerate(list(self.queue)[:15], 1):
            lines.append(f"`{n}.` {clip(t.title, 55)} `{fmt(t.duration)}`")
        if len(self.queue) > 15:
            lines.append(f"…還有 {len(self.queue) - 15} 首")
        if not lines:
            lines.append("序列是空的")
        total = sum(t.duration for t in self.queue)
        e = discord.Embed(title="📜 播放序列", description="\n".join(lines), color=0x5865F2)
        e.set_footer(text=f"共 {len(self.queue)} 首，約 {fmt(total)}")
        return e

    async def say(self, text):
        if self.text:
            try:
                await self.text.send(text)
            except discord.HTTPException:
                pass

    async def refresh(self, *, bump=False):
        if not self.text or self.closed:
            return
        embed = self.embed()
        view = PlayerView(self) if self.current else None
        try:
            if bump and self.msg and getattr(self.text, "last_message_id", None) not in (None, self.msg.id):
                try:
                    await self.msg.delete()   #面板刪掉重發到最下面
                except discord.HTTPException:
                    pass
                self.msg = None
            if self.msg:
                try:
                    await self.msg.edit(embed=embed, view=view)
                    return
                except discord.NotFound:
                    self.msg = None
            self.msg = await self.text.send(embed=embed, view=view)
        except discord.HTTPException as e:
            print("面板更新失敗：", e)

    async def _tick(self):
        try:
            while not self.closed:
                await asyncio.sleep(PANEL_REFRESH)
                if self.msg and self.state() == "playing":
                    try:
                        await self.msg.edit(embed=self.embed())
                    except discord.NotFound:
                        self.msg = None
                    except discord.HTTPException:
                        pass
        except asyncio.CancelledError:
            pass

    # ---------- 序列 ----------
    def add(self, tracks, *, front=False):
        room = max(0, MAX_QUEUE - len(self.queue))
        tracks = tracks[:room]
        if front:
            self.queue.extendleft(reversed(tracks))
        else:
            self.queue.extend(tracks)
        if self.queue:
            start_download(self.queue[0])   # 預載下一首
        return len(tracks)

    def kick(self):
        if self.current is None and not self.lock.locked() and not self.closed:
            spawn(self.play_next())

    async def refill_radio(self, wait=False):
        if not self.radio or self.refilling or self.closed:
            return
        genre = self.radio
        self.refilling = True
        try:
            exclude = set(self.history) | {t.id for t in self.queue}
            if self.current:
                exclude.add(self.current.id)
            tracks = await asyncio.to_thread(genre_sync, genre, RADIO_BATCH, exclude)
            if self.radio == genre and tracks and not self.closed:
                self.add(tracks)
        except Exception as e:
            print("電台補歌失敗：", err_text(e))
        finally:
            self.refilling = False
        if not wait:
            self.kick()

    # ---------- 播放流程 ----------
    async def play_next(self):
        async with self.lock:
            if self.closed or self.current is not None:
                return
            vc = self.vc
            if not vc or not vc.is_connected():
                return
            track = None
            first = True
            while track is None:
                if not self.queue and self.radio:
                    await self.refill_radio(wait=True)
                if not self.queue:
                    break
                cand = self.queue.popleft()
                if cand.path and not os.path.exists(cand.path):
                    cand.path, cand.task = None, None
                self.current = cand
                self.started = None
                self.paused_at = None
                self.paused_total = 0.0
                self.idle_since = None
                await self.refresh(bump=first)
                first = False
                try:
                    cand.path = await asyncio.shield(start_download(cand))
                    track = cand
                except Exception as e:
                    cand.task = None
                    self.current = None
                    msg = err_text(e)
                    hint = "\n（YouTube 擋住了，cookies 可能失效，請重新匯出）" if "Sign in to confirm" in msg else ""
                    await self.say(f"❌ 無法載入 **{clip(cand.title, 60)}**：{clip(msg, 150)}{hint}")
            if self.closed:
                return
            vc = self.vc
            if track is None or not vc or not vc.is_connected():
                self.current = None
                self.started = None
                self.idle_since = time.monotonic()
                await self.refresh()
                return

            self.history.append(track.id)
            source = discord.PCMVolumeTransformer(
                discord.FFmpegPCMAudio(track.path, executable=os.path.join(BASE, "ffmpeg.exe"), options="-vn"), volume=self.volume
            )
            loop = asyncio.get_running_loop()
            vc.play(source, after=lambda err: asyncio.run_coroutine_threadsafe(self.on_finished(err), loop))
            self.started = time.monotonic()
            await self.refresh()
            if self.queue:
                start_download(self.queue[0])
            if self.radio and len(self.queue) < 2:
                spawn(self.refill_radio())

    async def on_finished(self, err):
        if self.closed:
            return
        if err:
            print("播放錯誤：", err)
        t = self.current
        self.current = None
        self.started = None
        skipped, self.skipping = self.skipping, False
        if t:
            if self.loop == "single" and not skipped:
                self.queue.appendleft(t)
            elif self.loop == "queue":
                self.queue.append(t)
        await self.play_next()

    # ---------- 控制 ----------
    def toggle_pause(self):
        vc = self.vc
        if not vc or not self.current or self.started is None:
            return
        if self.paused_at is None:
            vc.pause()
            self.paused_at = time.monotonic()
        else:
            vc.resume()
            self.paused_total += time.monotonic() - self.paused_at
            self.paused_at = None

    def skip(self):
        vc = self.vc
        if vc and (vc.is_playing() or vc.is_paused()):
            self.skipping = True
            vc.stop()

    def shuffle(self):
        items = list(self.queue)
        random.shuffle(items)
        self.queue = deque(items)
        if self.queue:
            start_download(self.queue[0])

    def cycle_loop(self):
        order = ["off", "single", "queue"]
        self.loop = order[(order.index(self.loop) + 1) % 3]

    def set_volume(self, v):
        self.volume = round(max(0.0, min(2.0, v)), 2)
        vc = self.vc
        if vc and isinstance(vc.source, discord.PCMVolumeTransformer):
            vc.source.volume = self.volume

    async def close(self, note=None):
        if self.closed:
            return
        self.closed = True
        if players.get(self.guild.id) is self:
            players.pop(self.guild.id, None)
        self.queue.clear()
        self.current = None
        self.ticker.cancel()
        vc = self.vc
        if vc:
            try:
                vc.stop()
                await vc.disconnect()
            except Exception:
                pass
        if self.msg:
            e = discord.Embed(title="🎵 播放結束", description=note or "已離開語音頻道", color=0x95A5A6)
            try:
                await self.msg.edit(embed=e, view=None)
            except discord.HTTPException:
                pass


def get_player(guild):
    p = players.get(guild.id)
    if p is None or p.closed:
        p = GuildPlayer(guild)
        players[guild.id] = p
    return p


# ======================= 面板按鈕 =======================
class PlayerView(discord.ui.View):
    def __init__(self, p: GuildPlayer):
        super().__init__(timeout=None)
        self.p = p
        self.b_pause.style = discord.ButtonStyle.success if p.paused_at is not None else discord.ButtonStyle.primary
        self.b_loop.emoji = "🔂" if p.loop == "single" else "🔁"
        self.b_loop.style = discord.ButtonStyle.secondary if p.loop == "off" else discord.ButtonStyle.success

    async def interaction_check(self, i: discord.Interaction):
        vc = self.p.vc
        if not vc or not i.user.voice or i.user.voice.channel != vc.channel:
            await i.response.send_message("請先加入機器人所在的語音頻道", ephemeral=True)
            return False
        return True

    @discord.ui.button(emoji="⏯️", style=discord.ButtonStyle.primary, row=0)
    async def b_pause(self, i: discord.Interaction, b: discord.ui.Button):
        self.p.toggle_pause()
        await i.response.edit_message(embed=self.p.embed(), view=PlayerView(self.p))

    @discord.ui.button(emoji="⏭️", style=discord.ButtonStyle.secondary, row=0)
    async def b_skip(self, i: discord.Interaction, b: discord.ui.Button):
        await i.response.defer()
        self.p.skip()

    @discord.ui.button(emoji="⏹️", style=discord.ButtonStyle.danger, row=0)
    async def b_stop(self, i: discord.Interaction, b: discord.ui.Button):
        await i.response.defer()
        await self.p.close("⏹ 已停止播放")

    @discord.ui.button(emoji="🔁", style=discord.ButtonStyle.secondary, row=0)
    async def b_loop(self, i: discord.Interaction, b: discord.ui.Button):
        self.p.cycle_loop()
        await i.response.edit_message(embed=self.p.embed(), view=PlayerView(self.p))

    @discord.ui.button(emoji="🔀", style=discord.ButtonStyle.secondary, row=0)
    async def b_shuffle(self, i: discord.Interaction, b: discord.ui.Button):
        self.p.shuffle()
        await i.response.edit_message(embed=self.p.embed())

    @discord.ui.button(emoji="🔉", style=discord.ButtonStyle.secondary, row=1)
    async def b_vdown(self, i: discord.Interaction, b: discord.ui.Button):
        self.p.set_volume(self.p.volume - 0.1)
        await i.response.edit_message(embed=self.p.embed())

    @discord.ui.button(emoji="🔊", style=discord.ButtonStyle.secondary, row=1)
    async def b_vup(self, i: discord.Interaction, b: discord.ui.Button):
        self.p.set_volume(self.p.volume + 0.1)
        await i.response.edit_message(embed=self.p.embed())

    @discord.ui.button(emoji="📜", style=discord.ButtonStyle.secondary, row=1)
    async def b_queue(self, i: discord.Interaction, b: discord.ui.Button):
        await i.response.send_message(embed=self.p.queue_embed(), ephemeral=True)


# ======================= Bot =======================
class Bot(discord.Client):
    def __init__(self):
        super().__init__(intents=discord.Intents.default())
        self.tree = app_commands.CommandTree(self)

    async def setup_hook(self):
        await self.tree.sync()
        spawn(housekeeping())


bot = Bot()


async def housekeeping():
#30s clear cache routine
    await bot.wait_until_ready()
    while True:
        await asyncio.sleep(30)
        try:
            await asyncio.to_thread(cleanup_cache, collect_in_use())
        except Exception as e:
            print("清理緩存失敗：", e)
        now = time.monotonic()
        for p in list(players.values()):
            try:
                vc = p.vc
                if not vc or p.closed:
                    continue
                humans = [m for m in vc.channel.members if not m.bot]
                if not humans:
                    p.alone_since = p.alone_since or now
                    if now - p.alone_since > ALONE_LEAVE:
                        await p.close("👋 頻道沒人了，我先離開")
                        continue
                else:
                    p.alone_since = None
                if p.idle_since and not p.current and not p.queue and now - p.idle_since > IDLE_LEAVE:
                    await p.close("💤 閒置太久，我先離開")
            except Exception as e:
                print("巡檢錯誤：", e)


@bot.event
async def on_ready():
    print(f"上線了：{bot.user}")
    print("cookies 檔案：", "找到" if os.path.exists(COOKIE_FILE) else "找不到（不使用）")


@bot.event
async def on_voice_state_update(member, before, after):
    if bot.user and member.id == bot.user.id and after.channel is None:
        p = players.get(member.guild.id)
        if p and not p.closed:
            await p.close("被移出語音頻道")


@bot.tree.error
async def on_app_error(i: discord.Interaction, error):
    msg = f"❌ 發生錯誤：{err_text(getattr(error, 'original', error))}"
    try:
        if i.response.is_done():
            await i.followup.send(msg, ephemeral=True)
        else:
            await i.response.send_message(msg, ephemeral=True)
    except discord.HTTPException:
        pass


# ---------- 共用檢查 ----------
async def join(i: discord.Interaction) -> Optional[GuildPlayer]:
    """（已 defer 之後呼叫）加入使用者的語音頻道並取得播放器。"""
    ch = i.user.voice.channel
    vc = i.guild.voice_client
    try:
        if vc is None:
            await ch.connect(self_deaf=True)
        elif vc.channel != ch:
            if vc.is_playing() or vc.is_paused():
                await i.followup.send("機器人正在別的語音頻道播放中")
                return None
            await vc.move_to(ch)
    except Exception as e:
        await i.followup.send(f"❌ 無法加入語音頻道：{err_text(e)}")
        return None
    p = get_player(i.guild)
    p.text = i.channel
    return p


async def controlled(i: discord.Interaction) -> Optional[GuildPlayer]:
    p = players.get(i.guild_id)
    if not p or p.closed or not p.vc:
        await i.response.send_message("機器人目前不在語音頻道", ephemeral=True)
        return None
    if not i.user.voice or i.user.voice.channel != p.vc.channel:
        await i.response.send_message("請先加入機器人所在的語音頻道", ephemeral=True)
        return None
    return p


def playable(t: Track):
    return not (t.duration and t.duration > MAX_DURATION)


# ======================= 指令 =======================
@bot.tree.command(name="play", description="點歌（歌名或 YouTube 網址）")
@app_commands.guild_only()
@app_commands.describe(query="歌名或網址")
async def play(i: discord.Interaction, query: str):
    if not i.user.voice:
        return await i.response.send_message("請先加入語音頻道", ephemeral=True)
    await i.response.defer()
    try:
        tracks = await asyncio.to_thread(resolve_sync, query, requester=i.user.mention)
    except Exception as e:
        return await i.followup.send(f"❌ 搜尋失敗：{err_text(e)}")
    tracks = [t for t in tracks if playable(t)][:1]
    if not tracks:
        return await i.followup.send(f"找不到可播放的歌曲（直播或超過 {MAX_DURATION // 60} 分鐘的會被略過）")
    p = await join(i)
    if not p:
        return
    if p.add(tracks) == 0:
        return await i.followup.send(f"序列已滿（上限 {MAX_QUEUE} 首）")
    t = tracks[0]
    busy = p.current is not None or p.lock.locked()
    where = f"（第 {len(p.queue)} 順位）" if busy else "（即將播放）"
    await i.followup.send(f"✅ 已加入：**{clip(t.title, 80)}** `{fmt(t.duration)}` {where}")
    p.kick()


@bot.tree.command(name="playlist", description="加入整份 YouTube 播放清單")
@app_commands.guild_only()
@app_commands.describe(url="YouTube 播放清單網址")
async def playlist(i: discord.Interaction, url: str):
    if not i.user.voice:
        return await i.response.send_message("請先加入語音頻道", ephemeral=True)
    if not URL_RE.match(url):
        return await i.response.send_message("請貼播放清單網址", ephemeral=True)
    await i.response.defer()
    try:
        tracks = await asyncio.to_thread(resolve_sync, url, playlist=True, requester=i.user.mention)
    except Exception as e:
        return await i.followup.send(f"❌ 讀取失敗：{err_text(e)}")
    tracks = [t for t in tracks if playable(t)][:PLAYLIST_LIMIT]
    if not tracks:
        return await i.followup.send("這個清單裡沒有可播放的歌曲")
    p = await join(i)
    if not p:
        return
    n = p.add(tracks)
    await i.followup.send(f"✅ 已加入 **{n}** 首歌到序列")
    p.kick()


@bot.tree.command(name="radio", description="曲風隨機電台（序列快空時自動補歌）")
@app_commands.guild_only()
@app_commands.describe(genre="選擇曲風", now="立刻切換（清空序列並跳過目前這首）")
@app_commands.choices(
    genre=[app_commands.Choice(name=lab, value=k) for k, (lab, _) in GENRES.items()]
    + [app_commands.Choice(name="⛔ 關閉電台", value="off")]
)
async def radio(i: discord.Interaction, genre: app_commands.Choice[str], now: bool = False):
    if genre.value == "off":
        p = await controlled(i)
        if not p:
            return
        p.radio = None
        await i.response.send_message("⛔ 電台已關閉（序列裡的歌還是會播完）")
        return await p.refresh()
    if not i.user.voice:
        return await i.response.send_message("請先加入語音頻道", ephemeral=True)
    await i.response.defer()
    p = await join(i)
    if not p:
        return
    p.radio = genre.value
    if now:
        p.queue.clear()
    await p.refill_radio(wait=True)
    if not p.queue and p.current is None:
        return await i.followup.send("這次沒搜到歌，請再試一次")
    if now:
        p.skip()
    await i.followup.send(f"🎲 電台開啟：{GENRES[genre.value][0]}")
    p.kick()


@bot.tree.command(name="queue", description="看播放序列")
@app_commands.guild_only()
async def queue_cmd(i: discord.Interaction):
    p = players.get(i.guild_id)
    if not p or (not p.current and not p.queue):
        return await i.response.send_message("序列是空的", ephemeral=True)
    await i.response.send_message(embed=p.queue_embed(), ephemeral=True)


@bot.tree.command(name="skip", description="跳過目前這首")
@app_commands.guild_only()
async def skip(i: discord.Interaction):
    p = await controlled(i)
    if not p:
        return
    if not p.current:
        return await i.response.send_message("現在沒有在播放", ephemeral=True)
    p.skip()
    await i.response.send_message("⏭ 已跳過")


@bot.tree.command(name="shuffle", description="打亂目前的序列")
@app_commands.guild_only()
async def shuffle(i: discord.Interaction):
    p = await controlled(i)
    if not p:
        return
    p.shuffle()
    await i.response.send_message("🔀 序列已打亂")
    await p.refresh()


@bot.tree.command(name="loop", description="循環模式")
@app_commands.guild_only()
@app_commands.choices(mode=[
    app_commands.Choice(name="關閉", value="off"),
    app_commands.Choice(name="單曲循環", value="single"),
    app_commands.Choice(name="清單循環", value="queue"),
])
async def loop_cmd(i: discord.Interaction, mode: app_commands.Choice[str]):
    p = await controlled(i)
    if not p:
        return
    p.loop = mode.value
    await i.response.send_message(f"🔁 循環：{LOOP_NAMES[p.loop]}")
    await p.refresh()


@bot.tree.command(name="volume", description="調整音量（0-200）")
@app_commands.guild_only()
async def volume(i: discord.Interaction, percent: app_commands.Range[int, 0, 200]):
    p = await controlled(i)
    if not p:
        return
    p.set_volume(percent / 100)
    await i.response.send_message(f"🔊 音量：{percent}%")


@bot.tree.command(name="remove", description="從序列移除一首（用 /queue 看編號）")
@app_commands.guild_only()
async def remove(i: discord.Interaction, index: app_commands.Range[int, 1, 100]):
    p = await controlled(i)
    if not p:
        return
    if index > len(p.queue):
        return await i.response.send_message("沒有這個編號", ephemeral=True)
    items = list(p.queue)
    t = items.pop(index - 1)
    p.queue = deque(items)
    await i.response.send_message(f"🗑 已移除：**{clip(t.title, 60)}**")


@bot.tree.command(name="clear", description="清空序列（不會停掉目前這首）")
@app_commands.guild_only()
async def clear(i: discord.Interaction):
    p = await controlled(i)
    if not p:
        return
    n = len(p.queue)
    p.queue.clear()
    await i.response.send_message(f"🗑 已清空 {n} 首")
    await p.refresh()


@bot.tree.command(name="panel", description="把控制面板重新發到最下面")
@app_commands.guild_only()
async def panel(i: discord.Interaction):
    p = await controlled(i)
    if not p:
        return
    p.text = i.channel
    if p.msg:
        try:
            await p.msg.delete()
        except discord.HTTPException:
            pass
        p.msg = None
    await i.response.send_message("📌", ephemeral=True)
    await p.refresh()


@bot.tree.command(name="cc", description="立刻清理下載緩存（使用中的不會刪）(一般情況不需用)")
@app_commands.guild_only()
async def clearcache(i: discord.Interaction):
    await i.response.defer(ephemeral=True)
    freed, n = await asyncio.to_thread(cleanup_cache, collect_in_use(), True)
    await i.followup.send(f"🧹 已清除 {n} 個檔案，釋放 {freed / 1048576:.1f} MB")


@bot.tree.command(name="leave", description="停止播放並離開")
@app_commands.guild_only()
async def leave(i: discord.Interaction):
    p = await controlled(i)
    if not p:
        return
    await i.response.send_message("👋 掰掰")
    await p.close("👋 已離開語音頻道")


def _tray():
    try:
        import pystray
        from PIL import Image, ImageDraw
        img = Image.new("RGB", (64, 64), (88, 101, 242))
        d = ImageDraw.Draw(img)
        d.ellipse((14, 14, 50, 50), fill=(255, 255, 255))
        d.text((26, 22), "♪", fill=(88, 101, 242))
        def _open_log(icon, item):
            os.startfile(os.path.join(BASE, "bot.log"))
        def _quit(icon, item):
            icon.stop()
            os._exit(0)
        pystray.Icon("dc-m-bot-v2", img, "dc-m-bot-v2 音樂機器人",
                     pystray.Menu(pystray.MenuItem("開啟紀錄", _open_log),
                                  pystray.MenuItem("結束", _quit))).run()
    except Exception as e:
        print(f"系統匣圖示啟動失敗（不影響使用）：{e}")

if __name__ == "__main__":
    if getattr(sys, "frozen", False):
        _log = open(os.path.join(BASE, "bot.log"), "a", encoding="utf-8", buffering=1)
        sys.stdout = sys.stderr = _log
        import threading
        threading.Thread(target=_tray, daemon=True).start()
    if sys.platform == "win32" and getattr(sys, "frozen", False):
        try:
            import winreg
            _k = winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Run", 0, winreg.KEY_SET_VALUE)
            winreg.SetValueEx(_k, "dc-m-bot-v2", 0, winreg.REG_SZ, f'"{sys.executable}"')
            winreg.CloseKey(_k)
            print("已設定開機自動啟動")
        except Exception as e:
            print(f"自動啟動設定失敗（不影響使用）：{e}")
    while True:
        try:
            bot.run(TOKEN, log_level=logging.INFO)
            break
        except discord.LoginFailure:
            print("Token 錯誤，請刪除 token.txt 後重新啟動")
            try:
                import tkinter as tk
                from tkinter import messagebox
                _r = tk.Tk(); _r.withdraw()
                messagebox.showerror("dc-m-bot-v2", "Token 錯誤，請刪除 token.txt 後重新啟動")
                _r.destroy()
            except Exception:
                pass
            break
        except Exception as e:
            print(f"連線中斷（{e}），10 秒後自動重連...")
            time.sleep(10)
