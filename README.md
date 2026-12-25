# dc-m-bot-v2

Discord 音樂機器人，免安裝 exe 版。雙擊就能跑，不需要 Python。

## 功能

- `/play` 點歌（歌名或 YouTube 連結），支援播放佇列
- `/playlist` 一次加入整個播放清單
- `/radio` 電台模式，依曲風自動補歌（動漫、J-POP、K-POP、華語流行等）
- `/queue`、`/skip`、`/shuffle`、`/loop`、`/volume`、`/remove` 佇列管理
- 播放面板：進度條、按鈕控制
- 背景執行：沒有主控台視窗，只在 Windows 系統匣留一個圖示
- 開機自動啟動、斷線自動重連

## 使用方式

1. 到 [Releases](https://github.com/thehskisgood/dc-m-bot-v2/releases) 下載最新版 `dc-m-bot-v2.zip`
2. 解壓縮到固定資料夾（不要只拿出 exe，`ffmpeg.exe` 要跟它放在同一層）
3. 把 YouTube cookies 檔案 `www.youtube.com_cookies.txt` 放進同一個資料夾（用小帳匯出，見下方說明）
4. 雙擊 `dc-m-bot-v2.exe`，第一次啟動會跳出視窗請你貼上 Discord bot token，之後不用再輸入
5. 右下角系統匣出現圖示就代表在背景執行，右鍵圖示可以開啟紀錄或結束
6. 電源設定請改成「永不睡眠」，不然電腦睡著 bot 就離線

> Windows 跳出「Windows 已保護您的電腦」時，點「其他資訊」→「仍要執行」。

## 檔案說明

| 檔案 | 說明 |
|---|---|
| `dc-m-bot-v2.exe` | 主程式 |
| `ffmpeg.exe` | 播歌工具，不要刪 |
| `www.youtube.com_cookies.txt` | YouTube cookies，自己放，不要外傳 |
| `token.txt` | 第一次啟動後自動產生，存 token，不要外傳 |
| `bot.log` | 執行紀錄，出問題看這裡 |

## cookies 說明

YouTube 會擋資料中心 IP，所以 bot 要用 cookies 抓歌。請用**免洗小帳**匯出，不要用主帳：

1. 電腦 Chrome 裝擴充功能「Get cookies.txt LOCALLY」
2. 開無痕視窗，登入小帳，開 youtube.com 隨便看一支影片幾秒
3. 點擴充功能圖示 → Export，存成 `www.youtube.com_cookies.txt`
4. 關掉無痕視窗，之後不要再登入這個小帳（再登入會讓 cookies 失效）

## 自己打包

推 code 到 `main`，GitHub Actions 會用 Windows runner 自動打包 exe 並發布到 Releases（見 `.github/workflows/build.yml`）。

本機跑原始碼：

```powershell
pip install -r requirements.txt
$env:DISCORD_BOT_TOKEN="你的token"
python bot.py
```

需要系統有 FFmpeg。

## 注意

- token 和 cookies 只存在你自己的電腦，不要上傳到 GitHub
- exe 資料夾搬移後，開機自動啟動會指向舊位置，在新位置手動啟動一次即可更新
- 想停用自動啟動：工作管理員 →「啟動」分頁停用 dc-m-bot-v2
