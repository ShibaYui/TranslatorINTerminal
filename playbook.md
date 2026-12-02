Note: streamTranslater 線上影片與直播即時字幕翻譯
===

[TOC]

把 Mac 上正在播放的外語影片或直播（YouTube、Twitch、線上課程、任何播放器）即時變成繁體中文字幕：系統聲音經 BlackHole 複製一份，依序通過 ffmpeg、切句、whisper.cpp 語音辨識、Ollama 翻譯，最後顯示在終端機與瀏覽器置頂字幕，並存成逐字稿。
語音辨識與翻譯全部在本機執行，不下載影片、不上傳聲音；預設同時支援英文與日文（每句自動判斷），用來解決「直播或課程沒有中文字幕、聽力跟不上」的問題。

* 白話版

就像請了一位坐在旁邊的口譯員：你照常看 YouTube、Twitch 或線上課程，他一邊聽電腦正在播的英文或日文，一邊把繁體中文字幕寫給你看。這位口譯員住在你的 Mac 裡，聽到的聲音不會傳到網路上。

它做的幾件事：

1. **聽**：把電腦正在播的聲音複製一份給自己聽，你的耳機照常有聲音。
2. **辨識**：講者一停頓，就把剛才那句話的聲音變成英文或日文的文字。
3. **翻譯**：把文字翻成繁體中文，一個字一個字跳出來。
4. **記錄**：字幕顯示在終端機（打指令的視窗）和一個可以置頂的小視窗，並存成逐字稿（每句話的文字紀錄）。

裝好以後（見「第一次導入」），每次看影片前一句：

```bash=
./run.sh start
```

接著打開影片，講者說完一句約 2 到 4 秒後出現中文；按 `Ctrl-C` 結束，逐字稿留在 `transcripts/`。想自己查：

```bash=
./run.sh test              # 不播影片，用電腦合成的英文語音試跑一遍，看有沒有裝好
./run.sh start --vu        # 顯示現在收到的音量，沒字幕時先看這個
./run.sh devices           # 列出電腦上的收音裝置，看有沒有 BlackHole 2ch
```

它不做的事：不下載影片、不錄音存檔、不把聲音傳上網；音樂比人聲大的影片（MV、遊戲實況）字幕會出得很慢；選用的 `./summarize.sh` 摘要會把逐字稿文字交給雲端的 Claude 處理，那一步不是離線的。要先有的東西：一台 Mac，以及 ffmpeg、whisper.cpp、Ollama、BlackHole 這四個免費工具。

* 工作流程
```mermaid
sequenceDiagram
    participant User as 使用者
    participant Run as run.sh
    participant WS as whisper-server
    participant OL as Ollama
    participant Live as live_subs.py
    participant FF as ffmpeg 與 BlackHole
    participant Web as 瀏覽器字幕頁

    User->>Run: ./run.sh start
    Run->>WS: 沒在跑就啟動，載入 ggml 模型，port 8178
    Run->>OL: POST /api/chat 預熱翻譯模型，keep_alive 3h
    Run->>Live: exec python3 live_subs.py
    Live->>Web: 開啟本機字幕頁，port 8765
    Live->>FF: 啟動 ffmpeg 讀取 BlackHole 2ch
    User->>FF: 播放影片，聲音經多重輸出裝置分一份到 BlackHole
    loop 每一句話
        FF-->>Live: 16 kHz 單聲道 PCM
        Live->>Live: 依音量與停頓切句
        Live->>WS: POST /inference 送出這一句的 WAV
        WS-->>Live: 原文與語言
        Live->>OL: POST /api/chat 串流翻譯
        OL-->>Live: 繁體中文逐字回傳
        Live-->>Web: SSE 推送原文與譯文
        Live-->>User: 終端機顯示並寫入 transcripts
    end
    User->>Live: Ctrl-C
    Live-->>User: Saved 兩個逐字稿檔的路徑
```

* 檔案結構
```bash
streamTranslater/                       # git clone 下來的專案目錄
├── .gitignore                          # 排除 config.env、glossary.txt、逐字稿、log、模型權重
├── LICENSE                             # MIT
├── README.md                           # 專案首頁說明
├── playbook.md                         # 本文件：HackMD 操作手冊
├── run.sh                              # 啟動器：start / test / devices / warm / stop / route
├── live_subs.py                        # 主程式：擷取、切句、辨識、翻譯、顯示、存檔（只用標準函式庫）
├── overlay.html                        # 瀏覽器字幕頁，含置頂浮動視窗
├── summarize.sh                        # 看完後用 Claude Code 產生重點摘要
├── config.env.example                  # 設定範例；複製成 config.env（不進 git）
├── glossary.example.txt                # 詞彙表範例；複製成 glossary.txt（不進 git）
├── prompts/
│   └── summarize.txt                   # 摘要用的提示詞
├── models/
│   ├── download.sh                     # 下載 whisper ggml 模型（.bin 不進 git）
│   ├── Modelfile.hy-mt2-7b             # Hy-MT2 7B 的 Ollama Modelfile（修正過的對話模板）
│   └── Modelfile.hy-mt2-1.8b           # Hy-MT2 1.8B 的 Ollama Modelfile
├── tools/
│   ├── create-multi-output.swift       # 建立「喇叭 + BlackHole」多重輸出裝置
│   └── export_transcript.py            # 把 .jsonl 逐字稿轉成終端機排版的 .txt
├── logs/                               # 執行時產生：whisper-server.log、whisper-server.pid、test-speech.aiff
└── transcripts/                        # 執行時產生：逐字稿 日期-時間.txt 與 .jsonl
```

* 快速上手
```bash=
# 第一次使用：先完成「前置需求與安裝」與「第一次導入」

# 每次使用
cd streamTranslater
./run.sh start          # 啟動後打開要看的影片；Ctrl-C 結束，逐字稿在 transcripts/
./run.sh stop           # 看完後關掉背景的 whisper-server
```


## 技術概述

### 架構摘要

| 元件 | 版本 | 用途 |
|------|---------|------|
| macOS（Apple Silicon） | 13 以上；實測 26.7.1、arm64 | whisper.cpp 用 Metal 加速；Intel Mac 可跑但較慢 |
| Python 3 | 實測 3.15.2 | 執行 `live_subs.py`；只用標準函式庫，不裝任何 pip 套件 |
| ffmpeg | 實測 9.0.2 | 從音訊裝置讀聲音，轉成 16 kHz 單聲道 16-bit PCM |
| whisper.cpp | 實測 1.9.6 | 提供 `whisper-server`，在 port 8178 做語音辨識 |
| whisper 模型 | ggml large-v3-turbo（1.6 GB）或 q5_0（574 MB） | 辨識用的模型權重，放在 `models/` |
| Ollama | 實測 0.40.15 | 在 port 11434 跑翻譯用的 LLM |
| 翻譯模型 | 預設 `qwen3:8b` | 可換成 Hy-MT2、TranslateGemma 等，見[換翻譯模型](#換翻譯模型) |
| BlackHole 2ch | 實測 0.7.1 | 虛擬音訊裝置，把系統聲音複製一份給程式 |
| Google Chrome | 116 以上（選配） | 置頂浮動字幕用到 Document Picture-in-Picture |
| OpenCC | 實測 1.4.2（選配） | 翻譯專用模型輸出夾雜簡體字時自動轉成繁體 |

「實測」欄是撰寫本文件時開發機上的版本，不是最低需求。

### 核心設計理念

1. **全程本機、私密**：辨識與翻譯都在本機；`whisper-server` 與字幕網頁都只綁在 `127.0.0.1`。唯一會把文字送出去的是選用的 `./summarize.sh`（逐字稿交給 Claude Code）。
2. **不碰影片本身**：只收聽系統正在播放的聲音，不下載、不解析串流網址，所以任何播放器或網頁播放器都能用。
3. **先切句再辨識**：以 20 ms 為單位算音量，加上會自動適應的噪音底線，停頓 0.7 秒就送出一句；長句在短停頓處切開，最長 12 秒。
4. **翻譯逐字浮現**：以串流方式呼叫 Ollama，中文不必等整句翻完才出現。
5. **依模型名稱自動選提示詞格式**：一般對話模型、TranslateGemma、Hy-MT2 各用自己的格式，換模型只要改一個名稱。
6. **零 Python 依賴**：`live_subs.py` 只用標準函式庫，clone 下來就能跑。

延遲的組成：停頓偵測 0.7 秒，加語音辨識 0.5 到 0.9 秒，加翻譯（依模型每句 0.16 到 1.3 秒），所以一句話說完後約 2 到 4 秒出現中文。


## 前置需求與安裝

> [!Tip]
> **需要另外準備的東西**
>
> - 一台 Mac（建議 Apple Silicon）與 [Homebrew](https://brew.sh)
> - 管理者密碼：BlackHole 安裝時會要求
> - 磁碟空間：whisper 模型 1.6 GB（或 574 MB 版），加上翻譯模型（大小見[換翻譯模型](#換翻譯模型)的表）
> - `nc`、`curl`、`say` 是 macOS 內建指令，不用另外安裝

```bash=
# 1. 安裝外部工具（Homebrew 已把 whisper-cpp 改名為 whisper.cpp，舊名仍可安裝，只會多一行 renamed 提示）
brew install ffmpeg whisper-cpp
brew install --cask ollama blackhole-2ch

# 2. 確認指令都找得到（每一項都要印出路徑）
command -v ffmpeg whisper-server ollama python3 nc

# 3. 確認 Ollama 服務有在跑（回傳含 version 的 JSON 即可；沒回應就先打開 Ollama App）
curl -s http://127.0.0.1:11434/api/version

# 4. 確認 ffmpeg 看得到 BlackHole 2ch（有印出含 BlackHole 的那一行即可）
ffmpeg -hide_banner -f avfoundation -list_devices true -i "" 2>&1 | grep -i blackhole
```

> [!Warning]
> **BlackHole 裝完卻找不到**
>
> 剛裝好時系統的音訊服務可能還沒載入新裝置。執行 `sudo killall coreaudiod` 或重新開機後再檢查一次。


## 腳本與設定

本章以流程圖說明每支腳本與設定檔的行為，不貼原始碼；實際內容以 repo 內的檔案為準（各小節第一行即路徑）。

### run.sh

> [!Important]
> **`run.sh`：** 啟動器。載入 `config.env`、補上預設值，再依子指令啟動 `whisper-server`、預熱 Ollama 模型、執行 `live_subs.py`。

子指令分派：

```mermaid
flowchart TD
    A["./run.sh 子指令 其餘參數"] --> B{"專案目錄有 config.env？"}
    B -->|有| C["set -a 後 source config.env<br/>檔內每個鍵都匯出成環境變數"]
    B -->|沒有| D
    C --> D["還沒有值的鍵補預設值<br/>WHISPER_PORT=8178、WHISPER_THREADS=4、WHISPER_LANG=en,ja<br/>OLLAMA_MODEL=qwen3:8b、OLLAMA_URL 指向本機 11434<br/>WHISPER_URL 固定為本機的 WHISPER_PORT"]
    D --> E["mkdir -p logs transcripts"]
    E --> F{"子指令，省略時為 start"}
    F -->|start| G["require ffmpeg<br/>start_whisper 再 warm_ollama<br/>exec python3 live_subs.py 其餘參數"]
    F -->|test| H["require ffmpeg<br/>start_whisper 再 warm_ollama<br/>say -o logs/test-speech.aiff 合成一段英文語音<br/>exec python3 live_subs.py --file logs/test-speech.aiff 其餘參數"]
    F -->|devices| I["require ffmpeg<br/>python3 live_subs.py --list-devices"]
    F -->|warm| J["warm_ollama"]
    F -->|stop| K["stop_whisper"]
    F -->|route| L["重建多重輸出裝置，見下方 route 流程"]
    F -->|其他| M["usage 印到 stderr<br/>結束碼 2"]
    G -. 找不到指令 .-> N["Missing dependency: 指令名  (安裝提示)<br/>結束碼 1"]
```

`start_whisper`（`start` 與 `test` 會呼叫）：

```mermaid
flowchart TD
    A["start_whisper"] --> B{"command -v whisper-server 找得到？"}
    B -->|否| B1["Missing dependency: whisper-server  (brew install whisper-cpp)<br/>結束碼 1"]
    B -->|是| C{"nc -z 127.0.0.1 WHISPER_PORT 連得上？"}
    C -->|是| C1["whisper-server already running on port 8178<br/>直接沿用，不重啟"]
    C -->|否| D{"pick_model 找得到模型？<br/>先看 WHISPER_MODEL，否則依序找<br/>models/ggml-large-v3-turbo.bin<br/>models/ggml-large-v3-turbo-q5_0.bin<br/>models 內任一 ggml 開頭的 .bin"}
    D -->|否| D1["No whisper model found. Download one with:  ./models/download.sh<br/>結束碼 1"]
    D -->|是| E["WHISPER_LANG 含逗號時<br/>server 的語言改用 auto"]
    E --> F["印 Starting whisper-server with 模型檔名<br/>nohup whisper-server -m 模型 -l 語言 -t WHISPER_THREADS<br/>--host 127.0.0.1 --port WHISPER_PORT<br/>輸出寫到 logs/whisper-server.log<br/>PID 寫到 logs/whisper-server.pid"]
    F --> G{"60 秒內 port 開始回應？<br/>每 0.5 秒檢查一次，最多 120 次"}
    G -->|是| H["whisper-server ready on port 8178."]
    G -->|否| I["印 whisper-server failed to start 與 log 路徑<br/>再印 log 最後 20 行<br/>結束碼 1"]
```

`warm_ollama`（`start`、`test`、`warm` 會呼叫）：

```mermaid
flowchart TD
    A["warm_ollama"] --> B["印 Loading Ollama model 模型名"]
    B --> C{"curl -f -m 600 對 OLLAMA_URL 的 /api/chat 送出<br/>think=false、keep_alive=3h、num_predict=1<br/>成功？"}
    C -->|成功| E["Ollama model loaded (kept in memory for 3 hours)."]
    C -->|失敗| D{"拿掉 think 欄位再送一次<br/>成功？"}
    D -->|成功| E
    D -->|失敗| F["Could not load 模型名 from Ollama at 位址.<br/>Is Ollama running? Is the model pulled?  ollama pull 模型名<br/>結束碼 1"]
```

`stop_whisper`（`stop` 會呼叫）：

```mermaid
flowchart TD
    A["stop_whisper"] --> B{"logs/whisper-server.pid 存在<br/>而且 kill 該 PID 成功？"}
    B -->|是| S["whisper-server stopped."]
    B -->|否| C{"pkill -f 找到命令列含<br/>whisper-server 與 --port WHISPER_PORT 的程序？"}
    C -->|是| S
    C -->|否| N["whisper-server was not running."]
    S --> R["rm -f logs/whisper-server.pid"]
    N --> R
```

`route`：

```mermaid
flowchart TD
    A["./run.sh route 耳機名稱"] --> B{"有給名稱？"}
    B -->|沒有| B1["印 usage 那一行<br/>結束碼 1"]
    B -->|有| C{"command -v swift 找得到？"}
    C -->|否| C1["Missing dependency: swift  (install Xcode or the Command Line Tools)<br/>結束碼 1"]
    C -->|是| D["swift tools/create-multi-output.swift --remove<br/>輸出全部丟棄，失敗也繼續"]
    D --> E["exec swift tools/create-multi-output.swift --primary 耳機名稱<br/>結束碼為該腳本的結束碼"]
```

| 子指令 | 作用 |
|------|------|
| `start [參數]` | 啟動 `whisper-server`（沒在跑才啟動）、預熱翻譯模型，再執行 `live_subs.py`；`[參數]` 原樣傳給 `live_subs.py` |
| `test [參數]` | 同 `start`，但音訊來源改成 `say` 合成的五句英文，不需要 BlackHole，用來驗證安裝 |
| `devices` | 列出 ffmpeg 看得到的音訊輸入裝置，每行 `[索引] 名稱` |
| `warm` | 只把翻譯模型載入記憶體（保留 3 小時） |
| `stop` | 關閉 `whisper-server` |
| `route "名稱"` | 換耳機後重建多重輸出裝置，名稱用耳機在系統裡顯示的名稱 |

`run.sh` 讀的環境變數與預設值見[環境設定檔](#環境設定檔)。

> [!Note]
> **為什麼換語言不用重啟 whisper-server？**
>
> `whisper-server` 啟動時帶的 `-l` 只是預設值，`live_subs.py` 每一句請求都會自己指定語言。所以 server 已經在跑時改 `--lang`，下一句就生效。

> [!Warning]
> **換 whisper 模型、執行緒數或 port 要先 `./run.sh stop`**
>
> `start` 看到 port 已經有回應就直接沿用現有的 `whisper-server`，不會套用新的 `WHISPER_MODEL`、`WHISPER_THREADS`。另外 `stop` 只關 `whisper-server`；Ollama 的翻譯模型會留在記憶體 3 小時後自動卸載，想立刻釋放可執行 `ollama stop 模型名`。

> [!Warning]
> **`config.env` 會蓋過指令前綴的環境變數**
>
> `run.sh` 是用 `source` 載入 `config.env`，檔內有寫的鍵一律以檔案為準。`config.env` 裡有 `OLLAMA_MODEL=...` 這一行時，`OLLAMA_MODEL=hy-mt2:7b ./run.sh start` 不會生效；要臨時切換，先把 `config.env` 的那一行刪掉或註解。

### live_subs.py

> [!Important]
> **`live_subs.py`：** 主程式。擷取音訊、切句、呼叫 `whisper-server` 與 Ollama、輸出到終端機與字幕網頁、寫逐字稿。通常由 `./run.sh start` 執行，也可以直接 `python3 live_subs.py`。

啟動流程：

```mermaid
flowchart TD
    A["python3 live_subs.py 參數"] --> B["load_config_env 讀專案目錄的 config.env<br/>只補上環境裡還沒有的鍵"]
    B --> C{"有 --list-devices？"}
    C -->|有| C1["逐行印 [索引] 裝置名稱<br/>結束碼 0"]
    C -->|沒有| D{"--lang 寫法正確？"}
    D -->|否| D1["紅字印 --lang needs a whisper language code 開頭的訊息<br/>結束碼 2"]
    D -->|是| E{"60 秒內連得上 whisper-server？<br/>等待時印 Waiting for whisper-server"}
    E -->|否| E1["whisper-server not reachable at 位址. Start it with ./run.sh start<br/>結束碼 1"]
    E -->|是| F{"需要翻譯時<br/>15 秒內連得上 Ollama？"}
    F -->|連不上| F1["Ollama not reachable at 位址.<br/>結束碼 1"]
    F -->|連得上或不需要翻譯| G["load_glossary 讀 glossary.txt<br/>檔案不存在就退回同目錄的 glossary.example.txt"]
    G --> H["印 Speech language 一行<br/>決定 prompt style 與 opencc 設定<br/>印 Translator 一行"]
    H --> I{"有 --no-web？"}
    I -->|有| K
    I -->|沒有| J["在 127.0.0.1 的 --web-port 開字幕網頁伺服器<br/>印 Overlay 網址<br/>沒加 --no-open 就用 open 開瀏覽器"]
    J -. port 被占用 .-> J1["紅字印 Overlay server disabled<br/>程式不中止，只是沒有網頁字幕"]
    J --> K["在 --out-dir 開啟 日期-時間.jsonl 與 .txt<br/>印 Transcript 路徑"]
    J1 --> K
    K --> L{"有 --file？"}
    L -->|有| M["ffmpeg -re -i 檔案<br/>加了 --fast 就不帶 -re"]
    L -->|沒有| N["pick_device 選輸入裝置<br/>ffmpeg -f avfoundation -i :索引"]
    M --> O["ffmpeg 輸出 -ac 1 -ar 16000 -f s16le pipe:1<br/>印 Listening on 來源  (Ctrl-C to stop)"]
    N --> O
    O --> P["啟動 capture、asr、translate 三條執行緒"]
    P --> Q["Ctrl-C 或音訊結束<br/>終止 ffmpeg、關閉網頁伺服器與逐字稿檔<br/>印 Saved 與兩個逐字稿路徑，結束碼 0"]
```

輸入裝置的選法（`pick_device`）：

| 情況 | 行為 | 印出的訊息 |
|------|------|------|
| `--device` 給數字 | 直接當成 ffmpeg 的裝置索引 | 無 |
| `--device` 給名稱 | 不分大小寫比對子字串，用第一個符合的 | `Using audio device [索引] 名稱`；都不符合則 `Audio device not found: ...`，結束碼 1 |
| 沒給 `--device` | 用名稱含 `blackhole` 的第一個裝置 | `Using loopback device [索引] 名稱` |
| 沒給而且沒有 BlackHole | 退回第一個輸入裝置（通常是麥克風） | 紅字 `No BlackHole device found; falling back to [索引] 名稱 (microphone).` |
| ffmpeg 列不出任何裝置 | 中止 | `ffmpeg found no AVFoundation audio devices.`，結束碼 1 |

切句（capture 執行緒，每 20 ms 處理一個 frame）：

```mermaid
flowchart TD
    A["收到一個 20 ms 的 frame，640 bytes"] --> B["算音量 dBFS 並更新噪音底線<br/>門檻取 --threshold-db 與 噪音底線加 15 dB 兩者較高的"]
    B --> C{"正在收句中？"}
    C -->|否| D{"連續 3 個 frame 高於門檻？"}
    D -->|否| D1["frame 只放進 --pre-roll-ms 240 的緩衝<br/>有加 --vu 時每 0.5 秒印一次 level 與 threshold"]
    D -->|是| D2["帶著緩衝裡的前段聲音開始新的一句"]
    C -->|是| E["frame 接到這一句後面<br/>累計尾端停頓長度"]
    E --> F{"停頓達 --silence-ms 700？"}
    F -->|是| X["切句"]
    F -->|否| G{"句長超過 --soft-cut-s 7 秒<br/>而且停頓達 --soft-silence-ms 300？"}
    G -->|是| X
    G -->|否| H{"句長達 --max-seg-s 12 秒？"}
    H -->|是| X
    H -->|否| W["等下一個 frame"]
    X --> Y{"語音 frame 累計滿 --min-speech-ms 400？"}
    Y -->|否| Z1["太短，丟棄不送辨識"]
    Y -->|是| Z2["尾端只保留 --post-roll-ms 200 的靜音<br/>整句放進辨識佇列"]
    Z2 -. 佇列累積到 4 句以上 .-> Z3["紅字印 !! ASR backlog: N segments waiting"]
```

辨識（asr 執行緒）：

```mermaid
flowchart TD
    A["從辨識佇列取出一句，包成 WAV"] --> B{"--lang 的寫法"}
    B -->|單一語言| C["POST whisper-server 的 /inference<br/>language 填該語言"]
    B -->|清單或 auto| D["POST whisper-server 的 /inference<br/>language 填 auto"]
    D --> E{"是清單<br/>而且偵測到的語言不在清單內？"}
    E -->|是| F["改用上一句被接受的語言重送一次<br/>還沒有上一句就用清單第一個"]
    E -->|否| G
    C --> G["丟掉 no_speech_prob 高於 --no-speech-thold 的片段<br/>其餘文字接起來"]
    F --> G
    G --> H["clean_en 去掉 [MUSIC]、(laughs) 與角括號標記"]
    H --> I{"空字串<br/>或 is_hallucination 判定為幻覺？"}
    I -->|是| J["整句丟棄，不顯示也不存檔"]
    I -->|否| K["編號後放進翻譯佇列"]
    A -. 連線錯誤或 120 秒逾時 .-> L["紅字印 !! whisper: 錯誤訊息<br/>跳過這一句，繼續下一句"]
```

送給 `whisper-server` 的欄位固定為 `temperature=0.0`、`temperature_inc=0.2`、`response_format=verbose_json`，加上 `language` 與詞彙表組成的 `prompt`。`is_hallucination` 的判定規則：

| 規則 | 條件 |
|------|------|
| 沒有內容 | 去掉標點後沒有任何字 |
| 常見幻覺句 | 在內建清單內（如 Thanks for watching、Please subscribe、ご視聴ありがとうございました、謝謝觀看），而且這句的語音不到 2.5 秒 |
| 重複上一句 | 與上一句完全相同，而且語音不到 2.5 秒 |
| 退化重複（有空格的語言） | 12 個詞以上，但不同的詞只占四分之一以下 |
| 退化重複（沒有空格的語言） | 30 個字元以上，但只用了 4 種以內的字元（如「はいはいはい…」） |

翻譯與輸出（translate 執行緒）：

```mermaid
flowchart TD
    A["從翻譯佇列取出一句"] --> B["終端機印 [時:分:秒] 原文<br/>SSE 推送 type=en"]
    B --> C{"有 --no-translate？"}
    C -->|有| H
    C -->|沒有| D["依 prompt style 組訊息<br/>POST Ollama 的 /api/chat<br/>stream=true、keep_alive=3h"]
    D --> E["每收到一段譯文就接在 → 後面印出<br/>SSE 推送 type=zh、done=false"]
    D -. HTTP 錯誤或 180 秒逾時 .-> D1["紅字印 !! translate: 錯誤訊息<br/>已收到的部分照用，程式繼續"]
    E --> F["clean_zh 去掉 think 區塊、<br/>翻譯： 這類前綴與最外層引號"]
    D1 --> F
    F --> G{"opencc 設定不是 off<br/>而且轉換後文字有變？"}
    G -->|是| G1["多印一行 ⇒ 轉換後的譯文"]
    G -->|否| H
    G1 --> H["印耗時列 seg 與 asr，有翻譯時再加翻譯與首字<br/>有翻譯時 SSE 推送 type=zh、done=true<br/>.jsonl 與 .txt 各寫入一筆"]
```

提示詞格式（`--prompt-style`，`auto` 時依模型名稱判斷）：

| style | auto 的判斷 | 送給模型的內容 | 詞彙表 | 前文對照 | 取樣參數 |
|------|------|------|------|------|------|
| `chat` | 其他所有模型 | system prompt（口譯員角色、`--topic`、台灣用語與保留專有名詞的規則、詞彙表）加上前幾句對照與本句 | 全部附在 system prompt | `--context-pairs` 句 | temperature 0.2、num_predict 300 |
| `translategemma` | 名稱含 `translategemma` | 單一 user 訊息，TranslateGemma 的固定模板，填入該句的語言 | 不使用 | 不使用 | 同上 |
| `hymt` | 名稱含 `hy-mt`、`hymt` 或 `hunyuan-mt` | 單一 user 訊息：參考翻譯（詞彙表前 30 筆）加上翻譯指令，指令語言由 `--mt-prompt-lang` 決定 | 前 30 筆 | 不使用 | temperature 0.2、top_p 0.6、top_k 20、repeat_penalty 1.05、num_predict 300 |

`chat` 會多送 `think: false` 關閉 Qwen3 這類模型的思考模式；模型回報不支援時自動拿掉這個欄位重送，之後不再帶。

參數（`python3 live_subs.py --help` 可看完整清單）：

| 參數 | 預設 | 作用 |
|------|------|------|
| `--lang` | `WHISPER_LANG` 或 `en,ja` | 影片語言。單一 whisper 代碼（en、ja、ko、de、fr…）鎖定；逗號清單如 `en,ja` 每句在清單內自動判斷，判斷落在清單外就用前一句的語言重跑；`auto` 在全部語言中偵測 |
| `--model` | `OLLAMA_MODEL` 或 `qwen3:8b` | 翻譯用的 Ollama 模型 |
| `--topic` | `an online video or live stream (talks, tutorials, news, gaming, vlogs)` | 給一般對話模型的情境提示，例如 `"a keynote about GPU architecture"`；翻譯專用模型不使用 |
| `--no-translate` | 關 | 只出原文字幕，不連 Ollama |
| `--prompt-style` | `auto` | `chat` / `translategemma` / `hymt`；`auto` 依模型名稱判斷 |
| `--mt-prompt-lang` | `en` | Hy-MT2 指令語言；1.8B 用 `zh` 較能維持繁體 |
| `--opencc` | `auto` | 譯文後處理：`off` / `s2t` / `s2tw` / `s2twp`；`auto` 時翻譯專用模型在裝了 opencc 的情況下用 `s2t`，其餘為 `off` |
| `--context-pairs` | 1 | 給一般對話模型看的前幾句對照，有助上下文一致；設 0 最快 |
| `--glossary` | 專案目錄的 `glossary.txt` | 詞彙表路徑 |
| `--out-dir` | 專案目錄的 `transcripts` | 逐字稿輸出目錄 |
| `--device` | 名稱含 BlackHole 的裝置 | 音訊輸入裝置的名稱（子字串）或索引；與 `--file` 互斥 |
| `--file` | 無 | 改讀音訊或影片檔（測試用） |
| `--fast` | 關 | 搭配 `--file`：不照實際播放速度，盡快解碼 |
| `--list-devices` | 關 | 列出音訊裝置後結束 |
| `--whisper-url` | `WHISPER_URL`，否則本機的 `WHISPER_PORT`（8178） | `whisper-server` 位址 |
| `--ollama-url` | `OLLAMA_URL` 或 `http://127.0.0.1:11434` | Ollama 位址 |
| `--web-port` | 8765 | 字幕網頁 port |
| `--no-web` | 關 | 不開字幕網頁伺服器 |
| `--no-open` | 關 | 開伺服器但不自動開瀏覽器 |
| `--threshold-db` | -60 | 判定為語音的最低音量（dBFS）。多重輸出裝置會把喇叭音量套用到 BlackHole 那一份，所以預設值很低；麥克風收音時由自適應噪音底線（底線加 15 dB）接手 |
| `--silence-ms` | 700 | 停頓多久算一句結束。太短會把一句切成兩半 |
| `--soft-cut-s` | 7 | 超過這個長度後，遇到短停頓就切句 |
| `--soft-silence-ms` | 300 | 上一項所說的短停頓長度 |
| `--max-seg-s` | 12 | 最長一句，超過強制切 |
| `--min-speech-ms` | 400 | 一句裡的語音少於這個長度就丟棄 |
| `--pre-roll-ms` | 240 | 每句開頭往前多帶的聲音，避免第一個字被切掉 |
| `--post-roll-ms` | 200 | 每句結尾保留的靜音 |
| `--no-speech-thold` | 0.7 | whisper 判定「不是語音」的機率超過此值就丟棄該段；音樂多的影片可降到 0.5 |
| `--vu` | 關 | 沒在收句時顯示即時音量與門檻，用來調靈敏度 |

結束碼：

| 結束碼 | 情況 |
|------|------|
| 0 | 正常結束（`Ctrl-C`、音訊檔播完、`--list-devices`） |
| 1 | 連不上 `whisper-server` 或 Ollama、找不到指定的音訊裝置、ffmpeg 列不出任何裝置 |
| 2 | `--lang` 寫法錯誤，或參數不認得 |

字幕網頁的本機端點（只綁 `127.0.0.1`，給 `overlay.html` 用，也可以拿來接自己的顯示工具）：

| 路徑 | 回應 |
|------|------|
| `GET /` | `overlay.html` 的內容（`text/html`）；檔案不見時回 `<h1>overlay.html missing</h1>` |
| `GET /state` | 最近 12 句的目前狀態（JSON 陣列） |
| `GET /events` | Server-Sent Events 串流，每個事件一行 `data:` 加 JSON；閒置 15 秒送一次 `: ping` |
| 其他 | 404，內容為 `not found` |

`GET /state` 沒有參數也沒有 body。回應為 200，`Content-Type: application/json; charset=utf-8`：

```json
[
  {"id": 1, "t": "20:15:02", "en": "Welcome back to the channel.", "zh": "歡迎回到本頻道。", "done": true},
  {"id": 2, "t": "20:15:06", "en": "In today's video we are going to look at how a GPU schedules work.", "zh": "今天的影片我們要來看", "done": false}
]
```

`GET /events` 沒有參數也沒有 body。回應為 200，`Content-Type: text/event-stream; charset=utf-8`，連線保持開啟。一句話從出現到翻完的完整事件順序：

```text
: connected

data: {"type": "en", "id": 2, "t": "20:15:06", "text": "In today's video we are going to look at how a GPU schedules work."}

data: {"type": "zh", "id": 2, "text": "", "done": false}

data: {"type": "zh", "id": 2, "text": "今天的影片我們要來看", "done": false}

data: {"type": "zh", "id": 2, "text": "今天的影片我們要來看 GPU 是怎麼排程工作的。", "done": true}

: ping
```

逐字稿格式（兩個檔同名、同時寫入，每句寫完立刻存檔）：

| 檔案 | 內容 |
|------|------|
| `transcripts/日期-時間.txt` | 與終端機相同的排版：時間與原文、`→` 中文、耗時列 |
| `transcripts/日期-時間.jsonl` | 每句一行 JSON，給程式處理用 |

`.txt` 的一筆：

```text
[20:15:06] In today's video we are going to look at how a GPU schedules work.
→ 今天的影片我們要來看 GPU 是怎麼排程工作的。
   seg 2.8s · asr 0.5s · 翻譯 0.6s (首字 0.2s)
```

`.jsonl` 的一筆（實際是一行；`en` 存原文不論語言，`lang` 是該句的 whisper 語言代碼，`start`、`end` 是從開始收音起算的秒數；加了 `--no-translate` 時 `zh` 為空字串、`tr_ms` 與 `tr_first_ms` 為 `null`）：

```json
{"id": 2, "time": "2026-12-01T20:15:06", "start": 3.42, "end": 6.2, "en": "In today's video we are going to look at how a GPU schedules work.", "zh": "今天的影片我們要來看 GPU 是怎麼排程工作的。", "lang": "en", "asr_ms": 512, "tr_ms": 604, "tr_first_ms": 187}
```

> [!Note]
> **為什麼多個語言時會「重跑一次」？**
>
> whisper 的自動偵測偶爾會把日文聽成中文之類清單外的語言。這時不採用那次結果，改用上一句被接受的語言再辨識一次，所以清單模式下偶爾會有一句的 asr 時間變成兩倍。整支影片只有一種語言時，鎖定單一語言就不會發生。

> [!Warning]
> **同一分鐘內啟動兩次會寫進同一組逐字稿檔**
>
> 檔名只精確到分鐘，而且以附加模式開啟。同一分鐘內重啟，新的句子會接在同一個檔案後面，不會覆蓋。

### overlay.html

> [!Important]
> **`overlay.html`：** 字幕網頁，由 `live_subs.py` 在 `http://127.0.0.1:8765/` 提供。單一檔案，沒有外部相依。

```mermaid
flowchart TD
    A["瀏覽器開啟字幕頁<br/>狀態列顯示 連線中…"] --> B["fetch /state 補上最近的句子"]
    B --> C["EventSource 連上 /events<br/>狀態列顯示 已連線"]
    C --> D["每收到一筆事件就更新該句<br/>畫面顯示最新 3 句，頁面內最多保留 30 句"]
    C -. 連線中斷 .-> C1["狀態列顯示 連線中斷，重試中…<br/>瀏覽器自動重連"]
    D --> E{"按下 浮動置頂視窗"}
    E -->|瀏覽器不支援| E1["狀態列顯示 此瀏覽器不支援浮動視窗（需 Chrome 116 以上）"]
    E -->|支援| F["documentPictureInPicture.requestWindow 開 960x250 的視窗<br/>把字幕區塊搬進去<br/>狀態列顯示 字幕顯示在浮動視窗中"]
    F --> G["關掉浮動視窗<br/>字幕搬回分頁，狀態列顯示 浮動視窗已關閉，字幕移回此分頁"]
    E -. 開啟失敗 .-> E2["狀態列顯示 無法開啟浮動視窗 與錯誤訊息"]
```

| 按鈕 | 鍵盤 | 作用 |
|------|------|------|
| 浮動置頂視窗 | 無 | 開一個永遠在最上層的小視窗，可拖到影片畫面上方 |
| A− | `-` | 字體縮小 4 px，最小 16 px |
| A+ | `+` 或 `=` | 字體放大 4 px，最大 96 px |
| 清空 | 無 | 清掉畫面上的句子（不影響逐字稿檔） |

字體大小預設 34 px，存在瀏覽器的 localStorage（鍵 `subs-fs`），下次開啟沿用。翻譯還沒回來的句子顯示「翻譯中…」，翻譯進行中句尾有游標符號。

### models/download.sh

> [!Important]
> **`models/download.sh`：** 從 Hugging Face 下載 whisper.cpp 的 ggml 模型到 `models/`。

```mermaid
flowchart TD
    A["./models/download.sh 模型名"] --> B["沒給名稱就用 large-v3-turbo<br/>q5_0 與 turbo-q5_0 換成 large-v3-turbo-q5_0<br/>turbo 換成 large-v3-turbo"]
    B --> C{"models 內的 ggml-名稱.bin<br/>已存在而且不是空檔？"}
    C -->|是| C1["印 ggml-名稱.bin already exists<br/>結束碼 0"]
    C -->|否| D["印 Downloading ggml-名稱.bin<br/>curl -L --fail --retry 3 --progress-bar<br/>從 huggingface.co/ggerganov/whisper.cpp 下載<br/>先存成 ggml-名稱.bin.part"]
    D --> E{"curl 成功？"}
    E -->|是| F["mv 把 .part 改成正式檔名<br/>印 Saved 與完整路徑"]
    E -->|否| G["腳本立刻中止，結束碼為 curl 的結束碼<br/>可能留下不完整的 .part，重跑會從頭下載"]
```

| 參數 | 作用 |
|------|------|
| 不給 | 下載 `ggml-large-v3-turbo.bin`（f16，1.6 GB，最準） |
| `q5_0` 或 `turbo-q5_0` | 下載 `ggml-large-v3-turbo-q5_0.bin`（574 MB，準確度接近） |
| `turbo` | 同不給 |
| 其他名稱，如 `small.en` | 下載 `ggml-該名稱.bin`，名稱須是 huggingface.co/ggerganov/whisper.cpp 上有的模型 |

> [!Note]
> **為什麼先存成 `.part`？**
>
> 下載到一半中斷時，正式檔名不會出現，`run.sh` 的 `pick_model` 就不會挑到壞掉的模型檔。`.bin` 與 `.part` 都列在 `.gitignore`，不會進版本控制。

### tools/create-multi-output.swift

> [!Important]
> **`tools/create-multi-output.swift`：** 建立 macOS「多重輸出裝置」，把同一份聲音同時送到喇叭或耳機與 BlackHole，並設為預設輸出；效果等同在「音訊 MIDI 設定」手動建立。需要 Xcode 或 Command Line Tools 的 `swift`。

```mermaid
flowchart TD
    A["swift tools/create-multi-output.swift 參數"] --> B{"參數都認得？"}
    B -->|否| B1["印 unknown argument 與該參數<br/>結束碼 2"]
    B -->|是| C["列出所有音訊裝置<br/>找 UID 為 meetingtranslater.multi-output 的既有裝置"]
    C --> D{"有 --remove？"}
    D -->|有| R1{"找得到既有裝置？"}
    R1 -->|否| R2["印 No device with UID 開頭的訊息<br/>結束碼 0"]
    R1 -->|是| R3["它是目前的預設輸出時<br/>先把預設輸出還給一個實體裝置<br/>印 Default output restored to 裝置名"]
    R3 --> R4{"AudioHardwareDestroyAggregateDevice 成功？"}
    R4 -->|是| R5["Removed 裝置名<br/>結束碼 0"]
    R4 -->|否| R6["AudioHardwareDestroyAggregateDevice failed 與狀態碼<br/>結束碼 1"]
    D -->|沒有| E{"找得到名稱含 --secondary 的輸出裝置？<br/>預設找 BlackHole"}
    E -->|否| E1["印 No output device matching 與 Is BlackHole installed?<br/>結束碼 1"]
    E -->|是| F{"主要裝置怎麼決定"}
    F -->|指定名稱但比對不到| F1["印 No output device matching 與 Available 清單<br/>結束碼 1"]
    F -->|指定名稱且比對得到| G
    F -->|沒指定| F2["用目前的預設輸出<br/>不適用時依序找名稱含 headphone、speaker 的裝置<br/>再不然用第一個實體輸出"]
    F2 -. 完全沒有實體輸出 .-> F3["No speaker/headphone output device found.<br/>結束碼 1"]
    F2 --> G{"既有裝置已存在？"}
    G -->|是| G1["印 Reusing existing device 開頭的訊息<br/>成員不會改變，要換成員得先 --remove"]
    G -->|否| G2["AudioHardwareCreateAggregateDevice<br/>成員為主要裝置與 BlackHole，BlackHole 開 drift correction<br/>印 Created 與裝置組成"]
    G2 -. 建立失敗 .-> G3["AudioHardwareCreateAggregateDevice failed 與狀態碼<br/>結束碼 1"]
    G1 --> H{"有 --no-default？"}
    G2 --> H
    H -->|有| H2["不更動預設輸出"]
    H -->|沒有| H1["等 0.5 秒後設為預設輸出<br/>印 Default sound output is now 開頭的訊息<br/>設定失敗則提示到 系統設定 的 聲音 輸出 手動選"]
```

| 參數 | 作用 |
|------|------|
| 不給 | 以目前正在用的喇叭或耳機加上 BlackHole 建立裝置，並設為預設輸出 |
| `--primary "名稱"` | 指定主要裝置（喇叭或耳機），不分大小寫比對子字串 |
| `--secondary "名稱"` | 指定第二個成員，預設 `BlackHole` |
| `--name "名稱"` | 新裝置的顯示名稱，預設 `Multi-Output Device` |
| `--no-default` | 只建立，不改預設輸出 |
| `--remove` | 刪除這支腳本建立的裝置 |

> [!Note]
> **裝置會一直留著**
>
> 建立的是公開且持久的裝置，重開機後還在；可以用 `--remove` 或在「音訊 MIDI 設定」刪除。主要裝置設為時脈主控，BlackHole 那一側開啟偏移修正（drift correction）。

> [!Warning]
> **與 meetingTranslater 共用同一個裝置**
>
> 裝置的 UID 固定為 `meetingtranslater.multi-output`，與姊妹專案 meetingTranslater 相同。在這裡執行 `--remove` 或 `./run.sh route` 會刪掉、重建兩個專案共用的那一個裝置。

### tools/export_transcript.py

> [!Important]
> **`tools/export_transcript.py`：** 把 `.jsonl` 逐字稿轉成終端機排版的 `.txt`。`live_subs.py` 執行時已經會自己寫 `.txt`，這支工具用在舊版留下的 `.jsonl`，或 `.txt` 被刪掉要重建時。

```mermaid
flowchart TD
    A["python3 tools/export_transcript.py 逐字稿.jsonl"] --> B["輸出檔為 -o 指定的路徑<br/>沒指定就是同名的 .txt"]
    B --> C{"輸出檔已存在<br/>而且沒加 --force？"}
    C -->|是| C1["stderr 印 already exists 與 pass --force 的提示<br/>結束碼 1"]
    C -->|否| D{"讀得到 .jsonl？"}
    D -->|否| D1["stderr 印 cannot read 與路徑<br/>結束碼 1"]
    D -->|是| E["逐行解析 JSON，套用與終端機相同的排版<br/>壞掉的行在 stderr 印 skipped unreadable record 後跳過"]
    E --> F["寫出 .txt<br/>印 Wrote N segments to 路徑<br/>結束碼 0"]
```

| 參數 | 作用 |
|------|------|
| `jsonl`（必填） | `live_subs.py` 寫出的 `transcripts/日期-時間.jsonl` |
| `-o`、`--output` | 輸出檔路徑，預設為同名的 `.txt` |
| `--force` | 輸出檔已存在時覆寫 |

舊版的紀錄沒有 `tr_first_ms` 欄位，轉出來的耗時列會少掉「(首字 …)」那一段。

### summarize.sh

> [!Important]
> **`summarize.sh`：** 用 Claude Code 的非互動模式讀逐字稿，依 `prompts/summarize.txt` 產出重點摘要。

```mermaid
flowchart TD
    A["./summarize.sh transcripts/日期-時間.txt"] --> B{"有給逐字稿路徑？"}
    B -->|沒有| B1["印 usage 那一行<br/>結束碼 1"]
    B -->|有| C["輸出檔為逐字稿路徑去掉副檔名<br/>再加上 -summary.md"]
    C --> D["claude -p 帶入 prompts/summarize.txt 的內容<br/>逐字稿從 stdin 送入<br/>stdout 寫到輸出檔"]
    D --> E{"claude 成功？"}
    E -->|是| F["印 Summary written to 輸出檔路徑"]
    E -->|否| G["腳本立刻中止，結束碼為 claude 的結束碼<br/>輸出檔已被清空或只有部分內容"]
```

| 參數 | 作用 |
|------|------|
| 逐字稿路徑（必填） | 通常是 `transcripts/日期-時間.txt`；輸出寫到同目錄的 `日期-時間-summary.md` |

> [!Warning]
> **會覆寫既有的摘要，而且逐字稿文字會離開本機**
>
> 輸出檔一開始就被清空再寫入，同名的 `-summary.md` 會被蓋掉。另外這一步是把逐字稿全文交給 Claude Code（雲端服務），是整個專案唯一不離線的環節；內容不方便外流時不要用，改把 `prompts/summarize.txt` 與逐字稿交給本機的 LLM。

### 環境設定檔

> [!Important]
> **`config.env`：** 放在專案目錄（與 `run.sh` 同一層）的 `KEY=VALUE` 設定檔，由 `config.env.example` 複製而來，不進 git。沒有這個檔時全部使用預設值。

| 鍵 | 預設值 | 影響 | 誰會讀 |
|------|------|------|------|
| `OLLAMA_MODEL` | `qwen3:8b` | 翻譯模型；名稱同時決定提示詞格式（`--prompt-style auto`） | `run.sh`（預熱）、`live_subs.py`（`--model` 的預設） |
| `OLLAMA_URL` | `http://127.0.0.1:11434` | Ollama 位址；Ollama 跑在別台機器時修改 | `run.sh`、`live_subs.py` |
| `WHISPER_LANG` | `en,ja` | 影片語言：單一代碼、逗號清單或 `auto` | `run.sh`（啟動 `whisper-server` 的 `-l`）、`live_subs.py`（`--lang` 的預設） |
| `WHISPER_MODEL` | 空白 | whisper 模型路徑；空白時自動挑 `models/` 內的 large-v3-turbo，其次 q5_0，再其次任何 `ggml-*.bin` | 只有 `run.sh` |
| `WHISPER_PORT` | `8178` | `whisper-server` 的 port | `run.sh`、`live_subs.py`（組出 `--whisper-url` 的預設） |
| `WHISPER_THREADS` | `4` | `whisper-server` 使用的 CPU 執行緒數 | 只有 `run.sh` |

同一個設定的優先順序，前面的蓋過後面的：

| 執行方式 | 優先順序 |
|------|------|
| `./run.sh start ...` | `config.env` 的值 → 執行前已有的環境變數 → 內建預設值 |
| `python3 live_subs.py ...` | 命令列參數 → 環境變數 → `config.env` 的值 → 內建預設值 |

> [!Note]
> **`./run.sh start` 後面的參數只影響 `live_subs.py`**
>
> 例如 `./run.sh start --model hy-mt2:7b` 會用 `hy-mt2:7b` 翻譯，但 `run.sh` 預熱的仍是 `OLLAMA_MODEL` 指定的模型。要換模型請改 `config.env`，兩邊才會一致。

> [!Warning]
> **`WHISPER_MODEL` 的相對路徑以執行當下的目錄為準**
>
> `WHISPER_MODEL=models/ggml-large-v3-turbo-q5_0.bin` 只有在專案目錄下執行 `./run.sh` 時找得到檔案。從其他目錄執行請寫完整路徑。

### 詞彙表

> [!Important]
> **`glossary.txt`：** 放在專案目錄的專有名詞清單，由 `glossary.example.txt` 複製而來，不進 git。檔案不存在時改讀 `glossary.example.txt`；可用 `--glossary` 指定其他路徑。

| 類型 | 規則 | 目的 |
|------|------|------|
| 保留原文 | 一行一個詞，如 `CUDA` | 翻譯時保持原文，同時幫助語音辨識把專有名詞拼對 |
| 指定譯法 | `原文 = 中文`，如 `benchmark = 效能測試` | 強制翻成指定的中文 |
| 註解 | 以 `#` 開頭的行 | 忽略 |

詞彙表用在三個地方：

| 用途 | 怎麼用 | 限制 |
|------|------|------|
| whisper 的提示詞 | 所有原文詞以逗號接成一串 | 只取前 400 個字元 |
| 一般對話模型（`chat`） | 整份附在 system prompt 的 Glossary 段落 | 無 |
| Hy-MT2（`hymt`） | 當成「參考翻譯」放在指令前面 | 只取前 30 筆 |

TranslateGemma 的模板固定，翻譯時不使用詞彙表（辨識仍會用到）。

> [!Warning]
> **只放專有名詞，不要放整句話**
>
> 詞彙表會當成 whisper 的提示詞。放了整句英文，whisper 可能把日文內容直接翻成英文，而不是辨識出日文原文。

### 翻譯模型定義檔

> [!Important]
> **`models/Modelfile.hy-mt2-7b`、`models/Modelfile.hy-mt2-1.8b`：** 給 `ollama create` 用的 Modelfile，只在使用騰訊 Hy-MT2 翻譯模型時需要。Ollama 直接跑 Hugging Face 上的 Hy-MT2 GGUF 時，自動轉出的對話模板是壞的（輸入送不進模型），所以改用這兩個檔建立。

| 鍵 | 值 | 影響 |
|------|------|------|
| `FROM`（7B） | `hf.co/tencent/Hy-MT2-7B-GGUF:Q4_K_M` | 基底權重，建立出 `hy-mt2:7b` |
| `FROM`（1.8B） | `hf.co/tencent/Hy-MT2-1.8B-GGUF:Q4_K_M` | 基底權重，建立出 `hy-mt2:1.8b` |
| `TEMPLATE` | 各自的對話模板 | 把訊息包成模型認得的格式；兩個模型用的標記不同，不能互換 |
| `PARAMETER stop` | 各自的結束標記 | 模型輸出到結束標記就停 |
| `PARAMETER temperature` | 0.7 | Ollama 端的預設值；`live_subs.py` 每次請求會改用 0.2 |
| `PARAMETER top_p`、`top_k`、`repeat_penalty` | 0.6、20、1.05 | 取樣設定，與 `live_subs.py` 請求時帶的值相同 |

- **7B 用的標記**：`<|startoftext|>`、`<|extra_0|>`、`<|extra_4|>`、`<|eos|>`，結束標記為 `<|eos|>` 與 `<|endoftext|>`
- **1.8B 用的標記**：`<｜hy_begin▁of▁sentence｜>`、`<｜hy_User｜>`、`<｜hy_Assistant｜>`，結束標記為 `<｜hy_place▁holder▁no▁2｜>` 與 `<｜hy_end▁of▁sentence｜>`

### 摘要提示詞

> [!Important]
> **`prompts/summarize.txt`：** `summarize.sh` 交給 Claude Code 的提示詞，決定摘要的章節與格式。要調整摘要內容就改這個檔。

| 章節 | 內容 |
|------|------|
| 影片主題與脈絡 | 兩三句話說明影片在講什麼、影片類型與講者立場 |
| 章節時間軸 | 表格：開始時間、段落主題、一句話重點 |
| 重點內容與結論 | 條列，每條一句話並附時間戳 |
| 提到的名詞、產品、人物與資源 | 條列並附簡短說明，含影片中念出的網址、指令、數據 |
| 辨識可疑段落 | 語音辨識可能錯誤、數字或名稱不確定、翻譯語意不通的片段，附時間戳 |

提示詞同時要求以繁體中文（台灣用語）輸出、技術名詞保留原文，並忽略逐字稿中每段下方的 seg、asr、翻譯耗時。


## 第一次導入

> [!Tip]
> **本章只需走一次**
>
> 先確認「前置需求與安裝」都已就緒；之後每次使用的操作見「使用方式」。

### 取得方式

```bash=
# 1. 取得專案（下載即可用，不需編譯；live_subs.py 只用 Python 標準函式庫）
git clone https://github.com/ShibaYui/streamTranslater.git
cd streamTranslater

# 2. 下載 whisper 辨識模型到 models/（預設 large-v3-turbo，1.6 GB）
./models/download.sh
#    想省空間改抓 574 MB 的量化版（兩個都有時 run.sh 優先用 1.6 GB 版）
./models/download.sh q5_0

# 3. 下載翻譯模型（預設 qwen3:8b；其他選擇見「換翻譯模型」）
ollama pull qwen3:8b

# 4. 確認模型都到位
ls -lh models/*.bin
ollama list
```

模型權重（`models/*.bin`）已列入 `.gitignore`，不隨 repo 散布，每台機器各自下載。本專案沒有編譯步驟，也不分編譯機與執行機，所有東西都裝在看影片的那台 Mac 上。

### 環境套件

| 套件 | 版本 | 用途 | 安裝指令 |
|------|------|------|----------|
| ffmpeg | 實測 9.0.2 | 必要：讀取音訊裝置 | 見[前置需求與安裝](#前置需求與安裝) |
| whisper.cpp | 實測 1.9.6 | 必要：提供 `whisper-server` | 見[前置需求與安裝](#前置需求與安裝) |
| Ollama | 實測 0.40.15 | 必要：跑翻譯模型（只要原文字幕、加 `--no-translate` 時可不裝） | 見[前置需求與安裝](#前置需求與安裝) |
| BlackHole 2ch | 實測 0.7.1 | 必要：收系統聲音（`./run.sh test` 與麥克風收音不需要） | 見[前置需求與安裝](#前置需求與安裝) |
| Python 3 | 實測 3.15.2 | 必要：執行 `live_subs.py`，不需要任何 pip 套件 | Command Line Tools 內附，或 `brew install python` |
| Command Line Tools（swift） | 實測 Swift 6.4.2 | 選配：一行建立多重輸出裝置、`./run.sh route` | `xcode-select --install` |
| OpenCC | 實測 1.4.2 | 選配：翻譯專用模型輸出的簡體字自動轉繁體 | `brew install opencc` |
| Google Chrome | 116 以上 | 選配：浮動置頂字幕視窗 | `brew install --cask google-chrome` |
| Claude Code | 不限 | 選配：`./summarize.sh` 重點摘要 | 見[參考資源](#參考資源) |

### 設定檔位置與影響範圍

> [!Important]
> **設定檔都在專案目錄內，而且都是選配**
>
> 程式以自己所在的目錄找設定檔，不讀 `~/.config`。沒有 `config.env` 就用內建預設值；沒有 `glossary.txt` 就退回 `glossary.example.txt`。需要改設定時再從範例檔複製。

```bash=
# 1. 要換模型、語言或 port 時才需要（-n：檔案已存在就不覆蓋）
cp -n config.env.example config.env

# 2. 要自訂詞彙時才需要
cp -n glossary.example.txt glossary.txt
```

> [!Warning]
> **不加 `-n` 的 `cp` 會蓋掉你改過的設定**
>
> `config.env` 與 `glossary.txt` 是個人設定、不進 git，被蓋掉就救不回來。

| 設定檔 | 路徑 | 影響的功能 | 詳見 |
|------|------|------|------|
| `config.env` | `streamTranslater/config.env` | 翻譯模型、Ollama 位址、影片語言、whisper 模型路徑、port 與執行緒數 | [環境設定檔](#環境設定檔) |
| `glossary.txt` | `streamTranslater/glossary.txt` | 語音辨識的專有名詞拼法、翻譯用詞 | [詞彙表](#詞彙表) |
| `Modelfile.hy-mt2-*` | `streamTranslater/models/` | 只在改用 Hy-MT2 翻譯模型時，用來 `ollama create` | [翻譯模型定義檔](#翻譯模型定義檔) |
| `summarize.txt` | `streamTranslater/prompts/summarize.txt` | `./summarize.sh` 摘要的章節與格式 | [摘要提示詞](#摘要提示詞) |

執行時另外會產生這些檔案，都不進 git：

| 檔案 | 產生者 | 內容 |
|------|------|------|
| `logs/whisper-server.log` | `run.sh` | `whisper-server` 的輸出；每次啟動 server 時重寫 |
| `logs/whisper-server.pid` | `run.sh` | `whisper-server` 的 PID，`stop` 時刪除 |
| `logs/test-speech.aiff` | `./run.sh test` | `say` 合成的測試語音 |
| `transcripts/日期-時間.txt`、`.jsonl` | `live_subs.py` | 逐字稿 |

### 音訊路由設定

要讓程式聽得到系統聲音，得先建立一個「多重輸出裝置」，把聲音同時送到耳機與 BlackHole。

```bash=
# 1. 一行建立並設為預設輸出（會把目前在用的喇叭或耳機與 BlackHole 2ch 綁在一起）
swift tools/create-multi-output.swift

# 2. 不要了就刪掉（預設輸出會還給實體喇叭或耳機）
swift tools/create-multi-output.swift --remove
```

沒有 `swift` 時的手動做法：

1. 打開「音訊 MIDI 設定」（Spotlight 搜尋 Audio MIDI Setup）。
2. 左下角「+」→「建立多重輸出裝置」。
3. 勾選你的耳機或喇叭，**再勾選 BlackHole 2ch**。
4. 「主要裝置」選耳機；BlackHole 那一列勾「偏移修正」（Drift Correction）。
5. 對這個多重輸出裝置按右鍵 →「使用此裝置作為聲音輸出」。

- **播放器**：瀏覽器（YouTube、Twitch、線上課程）跟著系統預設輸出走，不用設定。mpv、IINA、VLC、QuickTime 預設也走系統輸出；若曾在播放器裡手動選過輸出裝置，改選「多重輸出裝置」。
- **麥克風權限**：第一次執行時 macOS 會詢問終端機 App 的麥克風權限，請允許。BlackHole 雖是虛擬裝置，macOS 仍視為錄音來源。

> [!Warning]
> **多重輸出裝置的三個限制**
>
> - 鍵盤音量鍵會失效，音量要在「音訊 MIDI 設定」調整耳機那一列。
> - 送進 BlackHole 的聲音會跟著喇叭或耳機的音量一起縮放（實測喇叭音量 38% 時衰減 24.5 dB），看影片時不要把音量調到接近靜音，否則字幕收不到聲音。
> - 裝置綁的是建立當下的喇叭或耳機。之後改戴其他耳機要重建，見[換耳機](#換耳機)。

全部做完後，照[驗證指令](#驗證指令)跑一次 `./run.sh test` 確認安裝成功。


## 使用方式

### 每次看影片

```bash=
# 1. 啟動（會自動開啟字幕頁 http://127.0.0.1:8765/）
./run.sh start

# 2. 打開要看的影片或直播；終端機與字幕頁開始出現原文與中文

# 3. 看完按 Ctrl-C；終端機會印出 Saved: 與兩個逐字稿檔的路徑

# 4. 不再使用時關掉背景的 whisper-server
./run.sh stop
```

終端機每一句的樣子：

```text
[20:15:06] In today's video we are going to look at how a GPU schedules work.
→ 今天的影片我們要來看 GPU 是怎麼排程工作的。
   seg 2.8s · asr 0.5s · 翻譯 0.6s (首字 0.2s)
```

- **seg**：這一句聲音的長度
- **asr**：語音辨識花的時間
- **翻譯**：翻譯總共花的時間；**首字**是第一個中文字出現前等了多久
- **紅字 `!!` 開頭的行**：單句失敗的訊息（whisper、translate、ffmpeg、ASR backlog），程式會繼續跑

### 置頂浮動字幕

用 Chrome 開啟字幕頁後按「浮動置頂視窗」，會開一個永遠在最上層的小視窗，拖到影片畫面上方即可；關掉它字幕會移回分頁。`A−`、`A+`（或鍵盤 `-`、`+`）調整字體大小。

> [!Tip]
> **影片全螢幕後蓋住浮動視窗**
>
> 改用視窗化播放（把播放器視窗放大即可），浮動視窗才會留在上層。

### 選擇語言

```bash=
./run.sh start                     # 預設 --lang en,ja：每句自動判斷是英文還是日文
./run.sh start --lang ja           # 整支影片都是日文時鎖定，省掉判斷也不會誤判
./run.sh start --lang en,ja,ko     # 其他組合
./run.sh start --lang auto         # 在 whisper 支援的全部語言中偵測
```

想固定下來就在 `config.env` 設 `WHISPER_LANG=ja`。非英文來源的翻譯品質未逐一實測；一般對話模型與 Hy-MT2 都支援多語輸入。

### 換翻譯模型

以 7 句含技術行話的英文口語（driver regression、release branch was cut、take this offline、won't have bandwidth…）在 Apple Silicon 上人工逐句判定語意，單次抽樣：

| 模型 | 下載 | 每句平均 | 語意正確 | 備註 |
|------|------|----------|----------|------|
| Qwen3 27B 類一般模型（4-bit） | 16 GB | 1.3 秒 | 7 / 7 | 最口語、最會用台灣用語，但需 32 GB 以上記憶體 |
| `hy-mt2:7b`（騰訊 Hy-MT2 7B） | 4.6 GB | 0.5 秒 | 6 / 7，加詞彙表後 7 / 7 | 性價比最好；「regression」會誤成「回歸分析」，詞彙表可修正 |
| `translategemma:12b` | 8.1 GB | 0.9 秒 | 6 / 7 | 忠實但句子偏長；模板固定，無法帶詞彙表 |
| `hy-mt2:1.8b` | 1.1 GB | 0.16 秒 | 6 / 7 | 超輕量；慣用語偶爾直譯，建議加 `--mt-prompt-lang zh` |
| `translategemma:4b` | 3.3 GB | 0.3 秒 | 4 / 7 | 技術行話常翻錯，不建議 |

整體延遲還包含停頓偵測 0.7 秒與語音辨識 0.5 到 0.9 秒，因此翻譯從 1.3 秒降到 0.5 秒時，體感約快 1 秒。

```bash=
# 1. Hy-MT2 7B（建議的輕量選擇）：下載 GGUF 後用專案附的 Modelfile 建立
ollama pull hf.co/tencent/Hy-MT2-7B-GGUF:Q4_K_M
ollama create hy-mt2:7b -f models/Modelfile.hy-mt2-7b

# 2. 或超輕量的 1.8B
ollama pull hf.co/tencent/Hy-MT2-1.8B-GGUF:Q4_K_M
ollama create hy-mt2:1.8b -f models/Modelfile.hy-mt2-1.8b

# 3. 或 TranslateGemma
ollama pull translategemma:12b

# 4. 把 config.env 的 OLLAMA_MODEL 改成要用的模型名（例如 OLLAMA_MODEL=hy-mt2:7b），再啟動
./run.sh start

# 5. 用 1.8B 時多加這個參數，較能維持繁體
./run.sh start --mt-prompt-lang zh
```

> [!Warning]
> **臨時切換模型的前提**
>
> `OLLAMA_MODEL=hy-mt2:7b ./run.sh start` 這種寫法，只有在 `config.env` 不存在、或裡面沒有 `OLLAMA_MODEL` 那一行時才有效，原因見 [run.sh](#腳本與設定) 一節的說明。

翻譯專用模型的輸出若夾雜簡體字，裝了 OpenCC（`brew install opencc`）就會自動用 `s2t` 轉成繁體；終端機會在原譯文下方多印一行 `⇒` 開頭的轉換結果。

### 自訂詞彙表

```bash=
# 1. 第一次先從範例複製（已存在就不覆蓋）
cp -n glossary.example.txt glossary.txt

# 2. 編輯 glossary.txt：一行一個詞保留原文，或寫成「原文 = 中文」指定譯法

# 3. 重新啟動才會讀到新的詞彙表
./run.sh start
```

寫法與限制見[詞彙表](#詞彙表)。

### 依影片內容調整

| 情境 | 建議 |
|------|------|
| 想讓字幕更快出現 | `--silence-ms 500 --soft-cut-s 5 --max-seg-s 8`：句子變短、出得快，上下文略差 |
| 有背景音樂或音效 | 先用 `--vu` 看音樂時的音量，把 `--threshold-db` 調到音樂之上（例如 -45），再加 `--no-speech-thold 0.5` 多濾掉純音樂段 |
| 音樂比人聲大（MV、遊戲實況） | 能量式切句會分不出人聲，字幕只能靠 12 秒強制切出現，是目前的已知限制 |
| 整支影片只有一種語言 | 鎖定 `--lang en` 或 `--lang ja`，省掉每句的語言判斷 |
| 知道影片主題 | `--topic "a keynote about GPU architecture"`，一般對話模型的用語會更貼切 |
| 只要原文字幕 | `--no-translate` |
| 沒有 BlackHole，用麥克風收喇叭聲音 | `--device "MacBook Pro Microphone"` |

```bash=
./run.sh start --vu                                              # 顯示即時音量與門檻
./run.sh start --threshold-db -45 --no-speech-thold 0.5          # 有背景音樂
./run.sh start --silence-ms 500 --soft-cut-s 5 --max-seg-s 8     # 字幕更快出現
```

### 換耳機

```bash=
# 1. 先接上新的耳機，再用它在系統裡顯示的名稱重建多重輸出裝置
./run.sh route "EarPods"

# 2. 確認系統輸出是多重輸出裝置，再照常啟動
./run.sh start
```

若系統輸出被切成耳機本身，聲音就不會經過 BlackHole，字幕會收不到。

### 看完做重點摘要

```bash=
# 產出 transcripts/20260101-2000-summary.md
./summarize.sh transcripts/20260101-2000.txt
```

摘要包含主題、章節時間軸、重點、提到的名詞與資源，以及「辨識可疑段落」。這一步會把逐字稿送到雲端，也會覆寫同名的摘要檔，注意事項見 [summarize.sh](#腳本與設定) 一節。沒有 Claude Code 的話，把 `prompts/summarize.txt` 與逐字稿貼給任何 LLM 即可。

### 轉換舊版逐字稿

```bash=
# 把只有 .jsonl 的舊逐字稿轉成終端機排版的 .txt
python3 tools/export_transcript.py transcripts/20260101-0900.jsonl

# 指定輸出檔；輸出檔已存在時要加 --force 才會覆寫
python3 tools/export_transcript.py transcripts/20260101-0900.jsonl -o out.txt --force
```

### 其他指令

```bash=
./run.sh devices                  # 列出音訊輸入裝置
./run.sh warm                     # 先把翻譯模型載入記憶體
./run.sh stop                     # 關閉 whisper-server
python3 live_subs.py --help       # 全部參數
```


## 故障排除

### 驗證指令

```bash=
# 1) 整條流程：不需 BlackHole、不用播影片，以 say 合成的英文語音跑一遍
./run.sh test
# → 依序看到 whisper-server ready（或 already running）、Ollama model loaded、
#   Listening on .../logs/test-speech.aiff，接著幾句英文與中文翻譯，播完自動結束並印 Saved:

# 2) 收音裝置：BlackHole 2ch 有沒有被 ffmpeg 看到
./run.sh devices
# → 清單中有一行 [索引] BlackHole 2ch

# 3) 聲音有沒有進來：播放任何影片時看音量
./run.sh start --vu
# → 沒人講話時顯示 level 與 threshold；level 停在 -90 dB 左右代表完全沒收到聲音

# 4) whisper-server 與 Ollama 是否在線
nc -z 127.0.0.1 8178 && echo whisper-server up
curl -s http://127.0.0.1:11434/api/version
# → 第一行印 whisper-server up；第二行回傳含 version 的 JSON

# 5) whisper-server 啟動失敗時看 log
tail -20 logs/whisper-server.log
```

### 常見問題

| 問題 | 原因 | 解決方案 |
|------|------|----------|
| 沒有任何字幕，`--vu` 顯示 -90 dB | 聲音沒進 BlackHole：系統輸出不是多重輸出裝置，或播放器直接選了耳機 | 把系統輸出切回多重輸出裝置；播放器的輸出改選多重輸出裝置 |
| 換耳機後就沒字幕 | 多重輸出裝置綁的是建立當下的耳機 | `./run.sh route "耳機名稱"` 重建 |
| 有聲音但 `--vu` 的 level 很低、字幕斷斷續續 | 多重輸出裝置會把喇叭音量套到 BlackHole 那一份 | 調高喇叭或耳機音量 |
| 背景音樂時字幕要等 12 秒才出現 | 音樂被當成持續語音，只能靠 `--max-seg-s` 強制切 | 用 `--vu` 看音樂音量，調高 `--threshold-db`（例如 -45），加 `--no-speech-thold 0.5` |
| 日文影片出來的是英文字幕 | whisper 在翻譯而不是辨識：語言沒含 `ja`，或詞彙表裡有整句英文 | `--lang` 含 `ja` 或直接鎖定 `ja`；詞彙表只留專有名詞 |
| 紅字 `!! ffmpeg:` 接 Input/output error 或權限錯誤 | 終端機 App 沒有麥克風權限 | 系統設定 → 隱私權與安全性 → 麥克風，允許你的終端機 App |
| `No BlackHole device found; falling back to ... (microphone)` | BlackHole 沒裝，或剛裝好系統還沒載入 | `brew install --cask blackhole-2ch`，再 `sudo killall coreaudiod` 或重開機 |
| 第一句翻譯等很久 | 翻譯模型剛載入記憶體 | `run.sh start` 已先預熱；直接跑 `live_subs.py` 前先 `./run.sh warm` |
| 翻譯出現簡體字或用語不對 | 模型的用字習慣；翻譯專用模型較常輸出簡體 | 在 `glossary.txt` 指定譯法；`brew install opencc`；Hy-MT2 1.8B 加 `--mt-prompt-lang zh`；或換更大的模型 |
| 一句被切成兩半 | `--silence-ms` 太短，講者的停頓被當成句尾 | 加大 `--silence-ms`，例如 900 |
| 兩個人連著講被黏成一段 | 中間沒有夠長的停頓 | 減小 `--soft-cut-s` |
| `No whisper model found` | `models/` 內沒有 `ggml-*.bin`，而且沒設 `WHISPER_MODEL` | `./models/download.sh` |
| `whisper-server failed to start` | 模型檔損壞、`WHISPER_MODEL` 路徑錯誤（相對路徑以執行當下的目錄為準）等 | 看 `logs/whisper-server.log`；`./run.sh stop` 後重試；在專案目錄下執行或改寫完整路徑 |
| 改了 `WHISPER_MODEL` 或 `WHISPER_THREADS` 沒生效 | `whisper-server` 已在跑，`start` 直接沿用 | `./run.sh stop` 再 `./run.sh start` |
| `Could not load ... from Ollama` | Ollama 沒在跑，或模型還沒下載 | 打開 Ollama App；`ollama pull 模型名`；Hy-MT2 要先 `ollama create` |
| `OLLAMA_MODEL=... ./run.sh start` 沒換模型 | `config.env` 裡同名的鍵蓋過了指令前綴的環境變數 | 直接改 `config.env`，或把那一行註解掉 |
| `Overlay server disabled:` | 字幕網頁的 port 被占用，多半是上一個 `live_subs.py` 還沒結束 | 結束舊的程式，或加 `--web-port 8766` |
| 按「浮動置頂視窗」顯示不支援 | 瀏覽器不是 Chrome 116 以上 | 用 Chrome 開啟 `http://127.0.0.1:8765/` |
| 紅字 `!! ASR backlog: N segments waiting` | 辨識速度跟不上說話速度，句子在排隊 | 鎖定單一語言（免去誤判時的重跑）；關掉其他佔用 GPU 的程式 |
| 鍵盤音量鍵沒反應 | 多重輸出裝置的限制 | 在「音訊 MIDI 設定」調整主要裝置那一列的音量 |
| `./run.sh route` 之後 meetingTranslater 的輸出也變了 | 兩個專案共用同一個多重輸出裝置 | 屬預期行為；兩邊用同一副耳機即可 |


## 參考資源

* whisper.cpp: https://github.com/ggml-org/whisper.cpp
* whisper.cpp 的 ggml 模型: https://huggingface.co/ggerganov/whisper.cpp
* Ollama: https://ollama.com
* BlackHole: https://github.com/ExistentialAudio/BlackHole
* ffmpeg: https://ffmpeg.org
* Homebrew: https://brew.sh
* Hy-MT2 7B GGUF: https://huggingface.co/tencent/Hy-MT2-7B-GGUF
* Hy-MT2 1.8B GGUF: https://huggingface.co/tencent/Hy-MT2-1.8B-GGUF
* OpenCC: https://github.com/BYVoid/OpenCC
* Claude Code: https://claude.com/claude-code

###### tags: `Playbook` `macOS` `whisper.cpp` `Ollama` `即時字幕` `BlackHole`
