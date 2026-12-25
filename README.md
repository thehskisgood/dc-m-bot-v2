# dc-m-bot-v2

Discord 音樂機器人，免安裝 exe 版。下載、雙擊就能跑，不需要安裝 Python 或任何東西，適合幾個人的小群組自己架。

## 功能

- `/play` 點歌（歌名或 YouTube 連結），支援播放佇列
- `/playlist` 一次加入整個播放清單
- `/radio` 電台模式，依曲風自動補歌（動漫、J-POP、K-POP、華語流行等）
- `/queue`、`/skip`、`/shuffle`、`/loop`、`/volume`、`/remove` 佇列管理
- 播放面板：進度條、按鈕控制
- 背景執行：沒有主控台視窗，只在 Windows 系統匣留一個圖示
- 開機自動啟動、斷線自動重連

## 開始使用

需要先有一個自己的 Discord bot：到 [Discord Developer Portal](https://discord.com/developers/applications) 建立 Application → Bot，複製 token，並用 OAuth2 URL Generator 勾選 `bot` + `applications.commands`，權限勾 Connect、Speak、Send Messages，把 bot 邀進你的伺服器。

1. 到 [Releases](https://github.com/thehskisgood/dc-m-bot-v2/releases) 下載最新版 `dc-m-bot-v2.zip`
2. 解壓縮到固定資料夾（不要只拿出 exe，`ffmpeg.exe` 要跟它放在同一層）
3. 把 YouTube cookies 檔案 `www.youtube.com_cookies.txt` 放進同一個資料夾（用小帳匯出，見下方說明）
4. 雙擊 `dc-m-bot-v2.exe`，第一次啟動會跳出視窗請你貼上 bot token，之後不用再輸入
5. 右下角系統匣出現圖示就代表在背景執行，右鍵圖示可以開啟紀錄或結束
6. 電源設定請改成「永不睡眠」，不然電腦睡著 bot 就離線

> Windows 跳出「Windows 已保護您的電腦」時，點「其他資訊」→「仍要執行」。這是因為 exe 沒有付費簽章，不是病毒，不放心的話原始碼都在這個倉庫。

## 檔案說明

| 檔案 | 說明 |
|---|---|
| `dc-m-bot-v2.exe` | 主程式 |
| `ffmpeg.exe` | 播歌工具，不要刪 |
| `www.youtube.com_cookies.txt` | YouTube cookies，自己放，不要外傳 |
| `token.txt` | 第一次啟動後自動產生，存 token，不要外傳 |
| `bot.log` | 執行紀錄，出問題看這裡 |

## cookies 說明

YouTube 會擋資料中心 IP，bot 抓歌需要 cookies。請用**免洗小帳**匯出，不要用主帳：

1. 電腦 Chrome 裝擴充功能「Get cookies.txt LOCALLY」
2. 開無痕視窗，登入小帳，開 youtube.com 隨便看一支影片幾秒
3. 點擴充功能圖示 → Export，存成 `www.youtube.com_cookies.txt`
4. 關掉無痕視窗，之後不要再登入這個小帳（再登入會讓 cookies 失效）

## 常見問題

- **bot 沒上線**：看同資料夾的 `bot.log`，通常是 token 貼錯。刪掉 `token.txt` 重新啟動就能重貼。
- **點歌抓不到**：多半是 cookies 失效或沒放對位置，重新匯出一份覆蓋即可。
- **搬了資料夾後開機沒自動啟動**：在新位置手動啟動一次，自動啟動路徑會更新。
- **想停用自動啟動**：工作管理員 →「啟動」分頁停用 dc-m-bot-v2。
- **更新版本**：下載新版 zip，只覆蓋 `dc-m-bot-v2.exe` 就好，token 和 cookies 不用動（先從系統匣結束舊 bot 再覆蓋）。
