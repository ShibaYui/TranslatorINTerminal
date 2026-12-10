# TranslatorINTerminal

把 Mac 上正在播放的外語影片或直播（YouTube、Twitch、線上課程）即時變成繁體中文字幕，給想看沒有中文字幕內容的人用；語音辨識與翻譯全部在本機執行，不上傳聲音。

本文件對應版本 `v0.1.0`。完整操作手冊、流程圖、全部參數與故障排除見 [playbook.md](playbook.md)。

> English: local, private real-time subtitles for anything playing on macOS. System audio (BlackHole) → ffmpeg → whisper.cpp → Ollama → Traditional Chinese subtitles in the terminal and a saved transcript.

## 白話版：這是什麼、怎麼用

就像請了一位坐在旁邊的口譯員：你照常看 YouTube、Twitch 或線上課程，他一邊聽電腦正在播的英文或日文，一邊把繁體中文字幕寫給你看。這位口譯員住在你的 Mac 裡，聽到的聲音不會傳到網路上。

它做的幾件事：

1. **聽**：把電腦正在播的聲音複製一份給自己聽，你的耳機照常有聲音。
2. **辨識**：講者一停頓，就把剛才那句話的聲音變成英文或日文的文字。
3. **翻譯**：把文字翻成繁體中文，一個字一個字跳出來。
4. **記錄**：字幕顯示在終端機（打指令的視窗），並存成逐字稿（每句話的文字紀錄）。

裝好以後（見下面的「安裝」與「快速上手」），每次看影片前一句：

```bash
./tint.sh start
```

接著打開影片，講者說完一句約 2 到 4 秒後出現中文；按 `Ctrl-C` 結束，逐字稿留在 `transcripts/`。想自己查：

```bash
./tint.sh test              # 不播影片，用電腦合成的英文語音試跑一遍，看有沒有裝好
./tint.sh start --vu        # 顯示現在收到的音量，沒字幕時先看這個
./tint.sh devices           # 列出電腦上的收音裝置，看有沒有 BlackHole 2ch
```

它不做的事：不下載影片、不錄音存檔、不把聲音或逐字稿傳上網（選用的 `./summarize.sh` 摘要也只用本機模型）；音樂比人聲大的影片（MV、遊戲實況）字幕會出得很慢。要先有的東西：一台 Mac，以及 ffmpeg、whisper.cpp、Ollama、BlackHole 這四個免費工具。

## 支援平台與下載

沒有預先建置的執行檔：用 `git clone` 取得整個專案，下載即可用，不需編譯（主程式只用 Python 標準函式庫）。

| 平台 | 取得方式 |
|------|------|
| Apple Silicon Mac（macOS 13 以上） | `git clone`，whisper.cpp 用 Metal 加速 |
| Intel Mac | `git clone`，可以跑但較慢 |

目標機器另需 `ffmpeg`、`whisper-server`（whisper.cpp）、`ollama`、`python3` 在 `PATH` 上，以及 BlackHole 2ch 虛擬音訊裝置。選配：OpenCC（簡體轉繁體）、Xcode Command Line Tools 的 `swift`（一行建立多重輸出裝置）。

## 校驗

專案沒有附 `SHA256SUMS`；程式碼的完整性由 `git clone` 保證。模型權重不隨 repo 散布，由下面的安裝步驟從 Hugging Face 與 Ollama 下載，下載中斷時不會留下看似完整的模型檔。裝好後用這兩行確認模型到位：

```bash
ls -lh models/*.bin        # 應有 ggml-large-v3-turbo.bin（1.6 GB）或 q5_0 版（574 MB）
ollama list                # 應列出 qwen3:8b
```

## 安裝

```bash
# 1. 外部工具（BlackHole 安裝時會要求管理者密碼）
brew install ffmpeg whisper-cpp
brew install --cask ollama blackhole-2ch

# 2. 取得專案
git clone https://github.com/ShibaYui/TranslatorINTerminal.git
cd TranslatorINTerminal

# 3. 辨識模型（1.6 GB；改抓 574 MB 版用 ./models/download.sh q5_0）與翻譯模型
./models/download.sh
ollama pull qwen3:8b

# 4. 建立「耳機 + BlackHole」多重輸出裝置並設為系統輸出（需要 swift）
swift tools/create-multi-output.swift

# 5. 確認裝對：用合成語音跑完整流程，不需要播影片
./tint.sh test
```

沒有 `swift` 時的手動做法、換耳機後要重建裝置、音量鍵失效等注意事項，見 [playbook.md](playbook.md) 的「音訊路由設定」。第一次執行時 macOS 會詢問終端機 App 的麥克風權限，請允許。

## 快速上手

```bash
# 1. 啟動，字幕會顯示在這個終端機視窗
./tint.sh start

# 2. 打開要看的影片；把終端機視窗放在影片旁邊或下方，字級用 ⌘+ 放大

# 3. 整支影片都是日文時鎖定語言（預設 en,ja 每句自動判斷）
./tint.sh start --lang ja

# 4. 看完按 Ctrl-C，逐字稿在 transcripts/；再關掉背景的 whisper-server
./tint.sh stop

# 5. 想要重點摘要時（選用，用本機的 Ollama 模型，要等幾分鐘）
./summarize.sh transcripts/20261211-2030.txt
```

換翻譯模型（Hy-MT2、TranslateGemma 與實測比較）、有背景音樂時的調整、全部參數，見 [playbook.md](playbook.md) 的「使用方式」。

摘要會存成同名的 `-summary.md`（已有的會先備份成 `-summary.md.bak`），逐字稿很長時自動分段處理，全程只用本機的 Ollama；用法與耗時見 [playbook.md](playbook.md) 的「看完做重點摘要」。

## 設定檔

設定檔都放在專案目錄內，而且都是選配：沒有就用內建預設值。

| 設定檔 | 路徑 | 用途 |
|------|------|------|
| `config.env` | 專案目錄的 `config.env` | 翻譯模型 `OLLAMA_MODEL`、影片語言 `WHISPER_LANG`、whisper 模型與 port、摘要模型 `SUMMARY_MODEL` 與上下文長度 `SUMMARY_NUM_CTX` |
| `glossary.txt` | 專案目錄的 `glossary.txt` | 專有名詞清單：幫助辨識拼對、指定譯法 |

```bash
cp -n config.env.example config.env        # -n：已存在就不覆蓋
cp -n glossary.example.txt glossary.txt
```

> [!Warning]
> **`config.env` 會蓋過指令前綴的環境變數**
>
> `config.env` 裡有 `OLLAMA_MODEL=...` 時，`OLLAMA_MODEL=其他模型 ./tint.sh start` 不會生效；要換模型請直接改 `config.env`。

每個鍵的說明與優先順序見 [playbook.md](playbook.md) 的「環境設定檔」與「詞彙表」。

## 結束碼

`./tint.sh start` 與 `./tint.sh test` 最後會把 `live_subs.py` 的結束碼原樣傳回。

| 代碼 | 意義 | 常見原因 |
|------|------|------|
| 0 | 正常結束 | 按 `Ctrl-C`、測試語音播完 |
| 1 | 相依工具或服務沒就緒 | 缺 `ffmpeg`、`whisper-server` 或 `swift`；找不到 whisper 模型；`whisper-server` 啟動失敗；Ollama 沒開或模型沒下載；找不到指定的音訊裝置；`route` 沒給名稱 |
| 2 | 用法錯誤 | 子指令不認得、參數不認得、`--lang` 是空的（例如只寫逗號） |

錯誤訊息的對照與處理方式見 [playbook.md](playbook.md) 的「故障排除」。

## 版本紀錄

- `v0.1.0`：首次發佈：英文與日文終端機即時字幕、逐字稿存檔
- 程式目前沒有 `-version` 之類的版本查詢指令，也沒有 `CHANGELOG.md`；變更紀錄見 Release 頁：https://github.com/ShibaYui/TranslatorINTerminal/releases

## 授權

MIT，見 [LICENSE](LICENSE)。本工具只收聽你電腦正在播放的聲音，不下載、不重新散布任何內容；請在遵守各平台使用條款與著作權法的前提下，作為個人觀看時的輔助字幕使用。

## 回報問題

請到 GitHub Issues 回報：https://github.com/ShibaYui/TranslatorINTerminal/issues 。回報時請附上 macOS 版本與晶片（Apple Silicon 或 Intel）、執行的指令、終端機的完整錯誤訊息，以及 `logs/whisper-server.log` 最後 20 行。
