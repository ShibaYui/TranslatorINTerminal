# TranslatorINTerminal

把 Mac 上正在播放的外語影片或直播（YouTube、Twitch、線上課程）即時變成繁體中文字幕，給想看沒有中文字幕內容的人用；語音辨識與翻譯全部在本機執行，不上傳聲音。

字幕和摘要可以共用 [Splash 上的 Qwen4-35B](#用-splash-執行-qwen4-35b)。未指定 `LLM_PROVIDER` 時沿用 Ollama。完整操作手冊、流程圖與故障排除見 [playbook.md](playbook.md)。

> Local subtitles on macOS. System audio (BlackHole) → ffmpeg → whisper.cpp → Splash or Ollama → Traditional Chinese subtitles in the terminal and a saved transcript.

## 白話版：這是什麼、怎麼用

就像請了一位坐在旁邊的口譯員：你照常看 YouTube、Twitch 或線上課程，他一邊聽電腦正在播的英文或日文，一邊把繁體中文字幕寫給你看。這位口譯員住在你的 Mac 裡，聽到的聲音不會傳到網路上。

它做的幾件事：

1. **聽**：把電腦正在播的聲音複製一份給自己聽，你的耳機照常有聲音。
2. **辨識**：講者一停頓，就把剛才那句話的聲音變成英文或日文的文字。
3. **翻譯**：把文字翻成繁體中文，一個字一個字跳出來。
4. **記錄**：字幕顯示在終端機（打指令的視窗），並存成逐字稿（每句話的文字紀錄）。

裝好並啟動模型服務後，每次看影片前用這行指令開始收音。

```bash
./tint.sh start
```

接著打開影片，講者說完一句約 2 到 4 秒後出現中文；按 `Ctrl-C` 結束，逐字稿留在 `transcripts/`。想自己查：

```bash
./tint.sh test              # 不播影片，用電腦合成的英文語音試跑一遍，看有沒有裝好
./tint.sh start --vu        # 顯示現在收到的音量，沒字幕時先看這個
./tint.sh devices           # 列出電腦上的收音裝置，看有沒有 BlackHole 2ch
```

依照下方本機設定，影片不會被下載，收聽的音訊不會存檔，逐字稿只交給這台 Mac 上的模型處理。音樂比人聲大的影片（MV、遊戲實況）字幕可能出得較慢。

## 支援平台與下載

沒有預先建置的執行檔：用 `git clone` 取得整個專案，下載即可用，不需編譯（主程式只用 Python 標準函式庫）。

| 平台 | 取得方式 |
|------|------|
| Apple Silicon Mac（macOS 13 以上） | `git clone`，whisper.cpp 用 Metal 加速 |
| Intel Mac | `git clone`，可以跑但較慢 |

請確認 `ffmpeg`、`whisper-server`（whisper.cpp）與 `python3` 在 `PATH` 上。收聽系統聲音需要 BlackHole 2ch。翻譯和摘要可選 Splash 或 Ollama，只要原文字幕則可用 `./tint.sh start --no-translate`。選配工具包括 OpenCC（簡體轉繁體）與 Xcode Command Line Tools 的 `swift`（建立多重輸出裝置）。

## 校驗

模型權重不隨專案散布。完成安裝與模型設定後，用以下指令檢查語音模型檔和翻譯服務。

```bash
ls -lh models/*.bin        # 應有 ggml-large-v3-turbo.bin（1.6 GB）或 q5_0 版（574 MB）
./tint.sh warm             # 依 config.env 選擇模型，送出暖機請求，不收音
```

## 安裝

```bash
# 1. 外部工具（BlackHole 安裝時會要求管理者密碼）
brew install ffmpeg whisper-cpp
brew install --cask blackhole-2ch

# 2. 取得專案
git clone https://github.com/ShibaYui/TranslatorINTerminal.git
cd TranslatorINTerminal

# 3. 辨識模型（1.6 GB，改抓 574 MB 版用 ./models/download.sh q5_0）
./models/download.sh
cp -n config.env.example config.env

# 4. 建立「耳機 + BlackHole」多重輸出裝置並設為系統輸出（需要 swift）
swift tools/create-multi-output.swift
```

沒有 `swift` 時的手動做法、換耳機後要重建裝置、音量鍵失效等注意事項，見 [playbook.md](playbook.md) 的「音訊路由設定」。第一次執行時 macOS 會詢問終端機 App 的麥克風權限，請允許。

接著選一種模型服務。兩種方式都要先啟動服務，再執行字幕或摘要指令。

### 用 Splash 執行 Qwen4-35B

以下以已安裝 Splash 1.8.1 並備妥 Qwen4-35B-A3B-Unbound Q6_K 的 Apple Silicon Mac 為例。若 Splash 已在執行，直接到第二個視窗確認模型名稱。

**視窗一**　進入權重目錄。目錄下應有 `Q6_K/`（兩個 GGUF 分片）和 `DFlash2/`（草稿模型）。執行後等到畫面顯示 `Ready`，保持視窗開啟。

```bash
MODEL_DIR="$PWD"
splash serve --offline --language-only \
  --model nokeepai/Qwen4-35B-A3B-Unbound-GGUF:Q6_K \
  --model-dir "$MODEL_DIR/Q6_K" --draft-model "$MODEL_DIR/DFlash2" \
  --host 127.0.0.1 --port 8000 --max-context 65536 --ple-memory auto \
  --served-model-name qwen4-35b-a3b-unbound
```

**視窗二**　在 TranslatorINTerminal 專案目錄執行 `curl -fsS http://127.0.0.1:8000/v1/models`，確認清單有 `qwen4-35b-a3b-unbound`。編輯 `config.env` 的下列設定，保留原有 Whisper 設定。

```dotenv
LLM_PROVIDER=openai
OPENAI_BASE_URL=http://127.0.0.1:8000/v1
OPENAI_MODEL=qwen4-35b-a3b-unbound
SUMMARY_MODEL=
SUMMARY_NUM_CTX=65536
```

`openai` 表示 Splash 使用的相容介面，只允許本機回環位址，無需 API 金鑰。留空 `SUMMARY_MODEL` 讓摘要沿用字幕模型。`SUMMARY_NUM_CTX` 不可超過 Splash 的 `--max-context`。

```bash
./tint.sh warm
./tint.sh test
```

測試會用合成英文語音產生字幕。等摘要也完成後，可在視窗一按 `Ctrl-C` 關閉 Splash。`./tint.sh stop` 只會停止 Whisper。

### 使用或切回 Ollama

首次安裝用 `brew install --cask ollama`。開啟 Ollama App 後執行 `ollama pull qwen3:8b`，或用 `ollama list` 選擇已安裝的模型。在 `config.env` 將 `LLM_PROVIDER` 改為 `ollama`，並確認以下設定。再執行 `./tint.sh warm` 與 `./tint.sh test`。

```dotenv
LLM_PROVIDER=ollama
OLLAMA_URL=http://127.0.0.1:11434
OLLAMA_MODEL=qwen3:8b
SUMMARY_MODEL=
SUMMARY_NUM_CTX=32768
```

## 快速上手

```bash
# 1. 啟動，字幕會顯示在這個終端機視窗
./tint.sh start

# 2. 打開要看的影片；把終端機視窗放在影片旁邊或下方，字級用 ⌘+ 放大

# 3. 整支影片都是日文時鎖定語言（預設 en,ja 每句自動判斷）
./tint.sh start --lang ja

# 4. 看完按 Ctrl-C，逐字稿在 transcripts/。確定沒有其他程式共用 Whisper 才執行
./tint.sh stop

# 5. 想要重點摘要時，將範例路徑換成剛才顯示的 .txt 路徑
./summarize.sh transcripts/20261211-2030.txt --plan  # 只看分段計畫，不連模型
./summarize.sh transcripts/20261211-2030.txt
```

換翻譯模型（Hy-MT2、TranslateGemma 與實測比較）、有背景音樂時的調整、全部參數，見 [playbook.md](playbook.md) 的「使用方式」。

摘要會存成同名的 `-summary.md`（已有的會先備份成 `-summary.md.bak`），逐字稿很長時自動分段處理。詳細用法見 [playbook.md](playbook.md) 的「看完做重點摘要」。

## 設定檔

設定檔都放在專案目錄內，而且都是選配：沒有就用內建預設值。

| 設定檔 | 路徑 | 用途 |
|------|------|------|
| `config.env` | 專案目錄的 `config.env` | `LLM_PROVIDER`、`OPENAI_MODEL` 或 `OLLAMA_MODEL`、服務位址、`WHISPER_LANG`、Whisper 模型與 port、`SUMMARY_MODEL` 與 `SUMMARY_NUM_CTX` |
| `glossary.txt` | 專案目錄的 `glossary.txt` | 專有名詞清單：幫助辨識拼對、指定譯法 |

```bash
cp -n config.env.example config.env        # -n：已存在就不覆蓋
cp -n glossary.example.txt glossary.txt
```

> [!Warning]
> **`config.env` 會蓋過指令前綴的環境變數**
>
> `tint.sh` 與 `summarize.sh` 都會載入 `config.env`。要切換服務請編輯該檔，臨時指定同一服務的其他模型則用 `--model`，暖機也會跟著切換。

每個鍵的說明與優先順序見 [playbook.md](playbook.md) 的「環境設定檔」與「詞彙表」。

## 結束碼

`./tint.sh start` 與 `./tint.sh test` 最後會把 `live_subs.py` 的結束碼原樣傳回。

| 代碼 | 意義 | 常見原因 |
|------|------|------|
| 0 | 正常結束 | 按 `Ctrl-C`、測試語音播完 |
| 1 | 相依工具或服務沒就緒 | 缺 `ffmpeg`、`whisper-server` 或 `swift`、找不到語音模型或音訊裝置、Whisper 啟動失敗、Splash 或 Ollama 連線失敗、模型名稱不符、`route` 沒給名稱 |
| 2 | 用法錯誤 | 子指令不認得、參數不認得、`--lang` 是空的（例如只寫逗號） |

錯誤訊息的對照與處理方式見 [playbook.md](playbook.md) 的「故障排除」。

## 版本紀錄

- `v0.1.0`：首次發佈：英文與日文終端機即時字幕、逐字稿存檔
- 程式目前沒有 `-version` 之類的版本查詢指令，也沒有 `CHANGELOG.md`；變更紀錄見 Release 頁：https://github.com/ShibaYui/TranslatorINTerminal/releases

## 授權

MIT，見 [LICENSE](LICENSE)。本工具只收聽你電腦正在播放的聲音，不下載、不重新散布任何內容；請在遵守各平台使用條款與著作權法的前提下，作為個人觀看時的輔助字幕使用。

## 回報問題

請到 GitHub Issues 回報：https://github.com/ShibaYui/TranslatorINTerminal/issues 。回報時請附上 macOS 版本與晶片（Apple Silicon 或 Intel）、執行的指令、終端機的完整錯誤訊息，以及 `logs/whisper-server.log` 最後 20 行。
