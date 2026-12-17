Note: TranslatorINTerminal 線上影片與直播即時字幕翻譯
===

[TOC]

把 Mac 上正在播放的外語影片或直播（YouTube、Twitch、線上課程、任何播放器）即時變成繁體中文字幕。系統聲音經 BlackHole 複製一份，依序通過 ffmpeg、切句、whisper.cpp 語音辨識、Splash 或 Ollama 翻譯，最後顯示在終端機，並存成逐字稿。
語音辨識與翻譯全部在本機執行，不下載影片、不上傳聲音；預設同時支援英文與日文（每句自動判斷），用來解決「直播或課程沒有中文字幕、聽力跟不上」的問題。

* 白話版

就像請了一位坐在旁邊的口譯員：你照常看 YouTube、Twitch 或線上課程，他一邊聽電腦正在播的英文或日文，一邊把繁體中文字幕寫給你看。這位口譯員住在你的 Mac 裡，聽到的聲音不會傳到網路上。

它做的幾件事：

1. **聽**：把電腦正在播的聲音複製一份給自己聽，你的耳機照常有聲音。
2. **辨識**：講者一停頓，就把剛才那句話的聲音變成英文或日文的文字。
3. **翻譯**：把文字翻成繁體中文，一個字一個字跳出來。
4. **記錄**：字幕顯示在終端機（打指令的視窗），並存成逐字稿（每句話的文字紀錄）。

完成「第一次導入」並啟動模型服務後，每次看影片前用這行指令開始收音。

```bash=
./tint.sh start
```

接著打開影片，講者說完一句約 2 到 4 秒後出現中文；按 `Ctrl-C` 結束，逐字稿留在 `transcripts/`。想自己查：

```bash=
./tint.sh test              # 不播影片，用電腦合成的英文語音試跑一遍，看有沒有裝好
./tint.sh start --vu        # 顯示現在收到的音量，沒字幕時先看這個
./tint.sh devices           # 列出電腦上的收音裝置，看有沒有 BlackHole 2ch
```

收聽 Mac 的系統聲音需要 ffmpeg、whisper.cpp 與 BlackHole。字幕翻譯和摘要可以共用 [Splash 上的 Qwen4-35B](#用-splash-執行-qwen4-35b)，舊設定仍沿用 Ollama。若只需原文字幕，執行 `./tint.sh start --no-translate` 即可略過翻譯服務。

* 工作流程
```mermaid
sequenceDiagram
    participant User as 使用者
    participant Run as tint.sh
    participant WS as whisper-server
    participant OL as Splash 或 Ollama
    participant Live as live_subs.py
    participant FF as ffmpeg 與 BlackHole

    User->>Run: ./tint.sh start
    Run->>WS: 沒在跑就啟動，載入 ggml 模型，port 8178
    Run->>Live: 啟動 live_subs.py 並傳入參數
    Live->>OL: 依選用服務和模型暖機
    Live->>FF: 啟動 ffmpeg 讀取 BlackHole 2ch
    User->>FF: 播放影片，聲音經多重輸出裝置分一份到 BlackHole
    loop 每一句話
        FF-->>Live: 16 kHz 單聲道 PCM
        Live->>Live: 依音量與停頓切句
        Live->>WS: POST /inference 送出這一句的 WAV
        WS-->>Live: 原文與語言
        Live->>OL: 串流翻譯本句
        OL-->>Live: 繁體中文逐字回傳
        Live-->>User: 終端機顯示並寫入 transcripts
    end
    User->>Live: Ctrl-C
    Live-->>User: Saved 兩個逐字稿檔的路徑
```

* 檔案結構
```bash
TranslatorINTerminal/                   # git clone 下來的專案目錄
├── .gitignore                          # 排除 config.env、glossary.txt、逐字稿、log、模型權重
├── LICENSE                             # MIT
├── README.md                           # 專案首頁說明
├── playbook.md                         # 本文件：HackMD 操作手冊
├── tint.sh                             # 啟動器：start / test / devices / warm / stop / route
├── live_subs.py                        # 主程式：擷取、切句、辨識、翻譯、顯示、存檔（只用標準函式庫）
├── summarize.sh                        # 看完後用本機模型產生重點摘要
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
│   ├── export_transcript.py            # 把 .jsonl 逐字稿轉成終端機排版的 .txt
│   ├── local_llm.py                    # 字幕、暖機和摘要共用的模型連線與串流解析
│   └── summarize_local.py              # summarize.sh 的實際程式：分段整理再合併成摘要（只用標準函式庫）
├── tests/
│   └── test_local_llm.py               # 模型選擇、串流與錯誤處理測試
├── logs/                               # 執行時產生：whisper-server.log、whisper-server.pid、test-speech.aiff
└── transcripts/                        # 執行時產生：逐字稿 日期-時間.txt 與 .jsonl
```

* 快速上手
```bash=
# 第一次使用：先完成「前置需求與安裝」與「第一次導入」

# 每次使用前，確認選用的 Splash 或 Ollama 已啟動
cd TranslatorINTerminal
./tint.sh start          # 啟動後打開要看的影片；Ctrl-C 結束，逐字稿在 transcripts/
./tint.sh stop           # 沒有其他程式共用時，關掉背景的 whisper-server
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
| Splash | 實測 1.8.1 | `LLM_PROVIDER=openai` 透過本機 port 8000 的相容介面使用 Qwen4-35B-A3B-Unbound Q6_K |
| Ollama | 實測 0.40.15 | `LLM_PROVIDER=ollama` 或未設定時使用，預設 port 11434、`qwen3:8b`，其他選擇見[換翻譯模型](#換翻譯模型) |
| BlackHole 2ch | 實測 0.7.1 | 虛擬音訊裝置，把系統聲音複製一份給程式 |
| OpenCC | 實測 1.4.2（選配） | 翻譯專用模型輸出夾雜簡體字時自動轉成繁體 |

「實測」欄是撰寫本文件時開發機上的版本，不是最低需求。

### 核心設計理念

1. **全程本機、私密**　按照本手冊的本機設定，辨識、翻譯與摘要都在這台 Mac 上處理。`whisper-server` 和 Splash 都只監聽 `127.0.0.1`。
2. **不碰影片本身**：只收聽系統正在播放的聲音，不下載、不解析串流網址，所以任何播放器或網頁播放器都能用。
3. **先切句再辨識**：以 20 ms 為單位算音量，加上會自動適應的噪音底線，停頓 0.7 秒就送出一句；長句在短停頓處切開，最長 12 秒。
4. **翻譯逐字浮現**　兩種模型服務都以串流方式回傳，中文不必等整句翻完才出現。
5. **依模型名稱自動選提示詞格式**：一般對話模型、TranslateGemma、Hy-MT2 各用自己的格式，換模型只要改一個名稱。
6. **零 Python 依賴**：`live_subs.py` 只用標準函式庫，clone 下來就能跑。

以[換翻譯模型](#換翻譯模型)表內的 Ollama 測試為例，停頓偵測 0.7 秒，加語音辨識 0.5 到 0.9 秒和翻譯 0.16 到 1.3 秒，一句話說完後約 2 到 4 秒出現中文。實際延遲可看每句下方的耗時列。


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
brew install --cask blackhole-2ch

# 2. 確認指令都找得到（每一項都要印出路徑）
command -v ffmpeg whisper-server python3 nc

# 3. 確認 ffmpeg 看得到 BlackHole 2ch（有印出含 BlackHole 的那一行即可）
ffmpeg -hide_banner -f avfoundation -list_devices true -i "" 2>&1 | grep -i blackhole
```

若已備妥 Splash 和 Qwen4 權重，取得專案後照[用 Splash 執行 Qwen4-35B](#用-splash-執行-qwen4-35b)設定。若使用預設的 Ollama，執行 `brew install --cask ollama`，開啟 Ollama App，再以 `curl -fsS http://127.0.0.1:11434/api/version` 確認服務有回應。

> [!Warning]
> **BlackHole 裝完卻找不到**
>
> 剛裝好時系統的音訊服務可能還沒載入新裝置。執行 `sudo killall coreaudiod` 或重新開機後再檢查一次。


## 腳本與設定

本章以流程圖說明每支腳本與設定檔的行為，不貼原始碼；實際內容以 repo 內的檔案為準（各小節第一行即路徑）。

### tint.sh

> [!Important]
> **`tint.sh`** 載入 `config.env`，依子指令啟動 `whisper-server`，由 `live_subs.py` 處理模型暖機和字幕。請先啟動選用的模型服務。

子指令分派：

```mermaid
flowchart TD
    A["./tint.sh 子指令 其餘參數"] --> B{"專案目錄有 config.env？"}
    B -->|有| C["set -a 後 source config.env<br/>檔內每個鍵都匯出成環境變數"]
    B -->|沒有| D
    C --> D["補上 Whisper 預設值<br/>WHISPER_PORT=8178、WHISPER_THREADS=4、WHISPER_LANG=en,ja<br/>WHISPER_URL 固定為本機的 WHISPER_PORT"]
    D --> E["mkdir -p logs transcripts"]
    E --> F{"子指令，省略時為 start"}
    F -->|start| G["banner 印 TINT 標題<br/>require ffmpeg、start_whisper<br/>live_subs.py 暖機並開始收音"]
    F -->|test| H["banner 印 TINT 標題<br/>require ffmpeg、start_whisper<br/>say 合成英文語音<br/>live_subs.py 暖機並讀取測試音檔"]
    F -->|devices| I["require ffmpeg<br/>python3 live_subs.py --list-devices"]
    F -->|warm| J["live_subs.py 只做模型暖機"]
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

模型暖機流程適用於 `start`、`test`、`warm`。加上 `--no-translate` 時會略過翻譯服務。

```mermaid
flowchart TD
    A{"LLM_PROVIDER"} -->|openai| B{"Splash 模型清單有指定名稱？"}
    A -->|ollama 或未設定| C["向 Ollama 送出暖機請求<br/>keep_alive=3h"]
    B -->|有| D["向本機 Splash 送出暖機請求"]
    B -->|無| F["印錯誤訊息，結束碼 1"]
    C --> E{"請求成功？"}
    D --> E
    E -->|是| G["warm 結束，start 或 test 繼續執行"]
    E -->|否| F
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
    A["./tint.sh route 耳機名稱"] --> B{"有給名稱？"}
    B -->|沒有| B1["印 usage 那一行<br/>結束碼 1"]
    B -->|有| C{"command -v swift 找得到？"}
    C -->|否| C1["Missing dependency: swift  (install Xcode or the Command Line Tools)<br/>結束碼 1"]
    C -->|是| D["swift tools/create-multi-output.swift --remove<br/>輸出全部丟棄，失敗也繼續"]
    D --> E["exec swift tools/create-multi-output.swift --primary 耳機名稱<br/>結束碼為該腳本的結束碼"]
```

| 子指令 | 作用 |
|------|------|
| `start [參數]` | 必要時啟動 `whisper-server`，將參數傳給 `live_subs.py` 處理暖機和即時字幕 |
| `test [參數]` | 同 `start`，但音訊來源改成 `say` 合成的五句英文，不需要 BlackHole，用來驗證安裝 |
| `devices` | 列出 ffmpeg 看得到的音訊輸入裝置，每行 `[索引] 名稱` |
| `warm [參數]` | 測試翻譯模型並暖機，不收音。Splash 管理自己的記憶體，Ollama 請求保留模型 3 小時 |
| `stop` | 關閉 `whisper-server` |
| `route "名稱"` | 換耳機後重建多重輸出裝置，名稱用耳機在系統裡顯示的名稱 |

`tint.sh` 讀的環境變數與預設值見[環境設定檔](#環境設定檔)。

> [!Note]
> **啟動時的 TINT 標題**
>
> `start` 與 `test` 一開始會印一次 TINT 標題字樣，之後開始辨識與翻譯時不會再出現。輸出被導向檔案或管線（不是終端機）時不印，其他子指令也不印。

> [!Note]
> **為什麼換語言不用重啟 whisper-server？**
>
> `whisper-server` 啟動時帶的 `-l` 只是預設值，`live_subs.py` 每一句請求都會自己指定語言。所以 server 已經在跑時改 `--lang`，下一句就生效。

> [!Warning]
> **換 whisper 模型、執行緒數或 port 要先 `./tint.sh stop`**
>
> `start` 會沿用已在該 port 執行的 `whisper-server`，新設的 `WHISPER_MODEL`、`WHISPER_THREADS` 要在重啟後才生效。若其他程式共用 Whisper，先確認可以中斷再用 `stop`。要停止 Splash，請在啟動它的視窗按 `Ctrl-C`。要卸載 Ollama 模型，請執行 `ollama stop 模型名`。

> [!Warning]
> **`config.env` 會蓋過指令前綴的環境變數**
>
> `tint.sh` 用 `source` 載入 `config.env`。切換服務請編輯 `LLM_PROVIDER`，臨時換成同一服務的其他模型可用 `--model`。

### live_subs.py

> [!Important]
> **`live_subs.py`** 擷取音訊、切句、呼叫 `whisper-server` 與選用的模型服務、輸出到終端機、寫逐字稿。通常由 `./tint.sh start` 執行，也可以直接 `python3 live_subs.py`。

啟動流程：

```mermaid
flowchart TD
    A["python3 live_subs.py 參數"] --> B["load_config_env 讀專案目錄的 config.env<br/>只補上環境裡還沒有的鍵"]
    B --> C{"有 --list-devices？"}
    C -->|有| C1["逐行印 [索引] 裝置名稱<br/>結束碼 0"]
    C -->|沒有| D{"--lang 有內容？<br/>空字串或只有逗號不行"}
    D -->|否| D1["紅字印 --lang needs a whisper language code 開頭的訊息<br/>結束碼 2"]
    D -->|是| W{"有 --warm-only？"}
    W -->|是| W1["只跑模型暖機流程，成功回傳 0，失敗回傳 1"]
    W -->|否| E{"60 秒內連得上 whisper-server？<br/>等待時印 Waiting for whisper-server"}
    E -->|否| E1["whisper-server not reachable at 位址. Start it with ./tint.sh start<br/>結束碼 1"]
    E -->|是| F{"需要翻譯時<br/>模型服務是否就緒？"}
    F -->|連不上| F1["印模型服務錯誤，結束碼 1"]
    F -->|就緒或不需要翻譯| G["load_glossary 讀 glossary.txt<br/>檔案不存在就退回同目錄的 glossary.example.txt"]
    G --> H["印 Speech language 一行<br/>決定 prompt style 與 opencc 設定<br/>印 Translator 一行"]
    H --> K["在 --out-dir 開啟 日期-時間.jsonl 與 .txt<br/>印 Transcript 路徑"]
    K --> L{"有 --file？"}
    L -->|有| M["ffmpeg -re -i 檔案<br/>加了 --fast 就不帶 -re"]
    L -->|沒有| N["pick_device 選輸入裝置<br/>ffmpeg -f avfoundation -i :索引"]
    M --> O["ffmpeg 輸出 -ac 1 -ar 16000 -f s16le pipe:1<br/>印 Listening on 來源  (Ctrl-C to stop)"]
    N --> O
    O --> P["啟動 capture、asr、translate 三條執行緒"]
    P --> Q["Ctrl-C 或音訊結束<br/>終止 ffmpeg、關閉逐字稿檔<br/>印 Saved 與兩個逐字稿路徑，結束碼 0"]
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
    A["從翻譯佇列取出一句"] --> B["終端機印 [時:分:秒] 原文"]
    B --> C{"有 --no-translate？"}
    C -->|有| H
    C -->|沒有| D["依 prompt style 組訊息<br/>Splash 用 /v1/chat/completions<br/>Ollama 用 /api/chat"]
    D --> E["每收到一段譯文就接在 → 後面印出"]
    D -. HTTP 錯誤、逾時或串流中斷 .-> D1["紅字印 !! translate: 錯誤訊息<br/>不儲存部分譯文，也不當作下句的前文"]
    E --> F["clean_zh 去掉 think 區塊、<br/>翻譯： 這類前綴與最外層引號"]
    D1 --> F
    F --> G{"opencc 設定不是 off<br/>而且轉換後文字有變？"}
    G -->|是| G1["多印一行 ⇒ 轉換後的譯文"]
    G -->|否| H
    G1 --> H["印耗時列 seg 與 asr，有翻譯時再加翻譯與首字<br/>.jsonl 與 .txt 各寫入一筆"]
```

提示詞格式（`--prompt-style`，`auto` 時依模型名稱判斷）：

| style | auto 的判斷 | 送給模型的內容 | 詞彙表 | 前文對照 | 取樣參數 |
|------|------|------|------|------|------|
| `chat` | 其他所有模型 | system prompt（口譯員角色、`--topic`、台灣用語與保留專有名詞的規則、詞彙表）加上前幾句對照與本句 | 全部附在 system prompt | `--context-pairs` 句 | temperature 0.2、num_predict 300 |
| `translategemma` | 名稱含 `translategemma` | 單一 user 訊息，TranslateGemma 的固定模板，填入該句的語言 | 不使用 | 不使用 | 同上 |
| `hymt` | 名稱含 `hy-mt`、`hymt` 或 `hunyuan-mt` | 單一 user 訊息：參考翻譯（詞彙表前 30 筆）加上翻譯指令，指令語言由 `--mt-prompt-lang` 決定 | 前 30 筆 | 不使用 | temperature 0.2、top_p 0.6、top_k 20、repeat_penalty 1.05、num_predict 300 |

上表使用 Ollama 參數名稱。Ollama 的 `chat` 模式以 `think=false` 關閉思考，模型回報不支援時會拿掉該欄位重試。Splash 使用 `max_tokens` 設定輸出上限，並以 `reasoning_effort=none` 關閉思考。字幕只顯示串流中的譯文。

參數（`python3 live_subs.py --help` 可看完整清單）：

| 參數 | 預設 | 作用 |
|------|------|------|
| `--lang` | `WHISPER_LANG` 或 `en,ja` | 影片語言。單一 whisper 代碼（en、ja、ko、de、fr…）鎖定；逗號清單如 `en,ja` 每句在清單內自動判斷，判斷落在清單外就用前一句的語言重跑；`auto` 在全部語言中偵測 |
| `--model` | Splash 用 `OPENAI_MODEL`，Ollama 用 `OLLAMA_MODEL` | 指定目前服務上的模型，暖機和翻譯都採用該名稱 |
| `--warm` | 關 | 收音前預熱模型。`./tint.sh start` 與 `./tint.sh test` 會自動加上 |
| `--warm-only` | 關 | 只預熱模型，無需 Whisper 或音訊裝置，對應 `./tint.sh warm` |
| `--topic` | `an online video or live stream (talks, tutorials, news, gaming, vlogs)` | 給一般對話模型的情境提示，例如 `"a keynote about GPU architecture"`；翻譯專用模型不使用 |
| `--no-translate` | 關 | 只出原文字幕，略過模型暖機與翻譯 |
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
| `--ollama-url` | `OLLAMA_URL` 或 `http://127.0.0.1:11434` | 只設定 Ollama 位址，Splash 位址請改 `OPENAI_BASE_URL` |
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
| 1 | 連不上 `whisper-server` 或模型服務、找不到指定模型或音訊裝置、ffmpeg 列不出任何裝置 |
| 2 | `--lang` 是空的（例如只寫逗號），或參數不認得 |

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
> 下載到一半中斷時，正式檔名不會出現，`tint.sh` 的 `pick_model` 就不會挑到壞掉的模型檔。`.bin` 與 `.part` 都列在 `.gitignore`，不會進版本控制。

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
> 裝置的 UID 固定為 `meetingtranslater.multi-output`，與姊妹專案 meetingTranslater 相同。在這裡執行 `--remove` 或 `./tint.sh route` 會刪掉、重建兩個專案共用的那一個裝置。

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
> **`summarize.sh`** 載入 `config.env` 後執行 `tools/summarize_local.py`。它與字幕共用模型服務，依 `prompts/summarize.txt` 產出重點摘要。

```mermaid
flowchart TD
    A["./summarize.sh transcripts/日期-時間.txt"] --> B["載入 config.env<br/>依 LLM_PROVIDER 決定服務及模型"]
    B --> C{"逐字稿存在且有內容？"}
    C -->|否| C1["印錯誤訊息<br/>結束碼 2"]
    C -->|是| E["去掉每句下方的耗時行，估算 token 數<br/>列出模型、網址、上下文長度與分段計畫"]
    E --> P{"有 --plan？"}
    P -->|是| P1["不連模型，結束碼 0"]
    P -->|否| D{"服務有指定模型？<br/>若 Splash 回報上下文上限，分段設定是否符合？"}
    D -->|否| D1["印錯誤訊息與處理方式<br/>結束碼 1"]
    D -->|是| F{"放得進上下文視窗？"}
    F -->|是| G["提示詞加整份逐字稿<br/>一次交給模型"]
    F -->|否| H["在句子邊界切成數段<br/>每段整理成帶時間戳的筆記<br/>再把全部筆記加提示詞合併成摘要"]
    G --> I["寫成 日期-時間-summary.md<br/>同名舊檔先改名為 .md.bak"]
    H --> I
    I --> J["印 Summary written to 輸出檔路徑"]
```

| 參數 | 作用 |
|------|------|
| 逐字稿路徑（必填） | 通常是 `transcripts/日期-時間.txt`；輸出寫到同目錄的 `日期-時間-summary.md` |
| `-o`、`--out` | 指定輸出檔 |
| `--model` | 覆寫摘要模型。沒指定時先看 `SUMMARY_MODEL`，空白則沿用同一服務的字幕模型 |
| `--ollama-url` | 覆寫 Ollama 位址，僅 `LLM_PROVIDER=ollama` 時有效 |
| `--num-ctx` | 摘要分段用的上下文長度，至少 16384。優先採用 `SUMMARY_NUM_CTX`，未設定時使用 32768。Ollama 也會收到這個值，Splash 的實際容量則由啟動參數 `--max-context` 決定 |
| `--chunk-tokens` | 強制分段，每段最多這麼多（估計的）tokens |
| `--prompt` | 改用其他提示詞檔，預設 `prompts/summarize.txt` |
| `--plan` | 只印出會怎麼處理（一次或分幾段），不呼叫模型 |

正常完成回傳 0，服務連線失敗、缺模型、超過 Splash 上下文上限或推論失敗回傳 1，用法錯誤（缺逐字稿、檔案不存在或沒有內容、`--num-ctx` 太小）回傳 2，按了 `Ctrl-C` 則回傳 130。

> [!Note]
> **Ollama 與 Qwen 27B 的耗時與記憶體實測**
>
> 開發機是 48 GB 的 Apple Silicon，模型為 Qwen 27B 4-bit（載入後約 15.6 GB）。讀入逐字稿約每秒 500 個 token，輸出約每秒 17 個 token。
>
> | 情況 | 實測 |
> |------|------|
> | 一次處理：輸入 4,030 tokens、輸出 1,796 tokens | 1 分 51 秒 |
> | 一次處理：輸入 23,760 tokens、輸出 1,938 tokens（`SUMMARY_NUM_CTX=65536`） | 2 分 50 秒，記憶體升到約 21 GB |
> | 同一份約 4,000 tokens 的逐字稿強制切成 4 段再合併 | 4 分 35 秒（每段筆記約 40 秒，合併 2 分 08 秒） |
>
> 逐字稿每多 1000 個 token，記憶體約再多 0.2 GB（KV 快取）。真實影片的摘要通常比測試長，輸出時間會跟著增加；一小時的內容一次處理約 3 到 6 分鐘，需要分段時每段再多約 1 到 2 分鐘。

> [!Warning]
> **同名摘要會被取代，舊檔留一份 `.bak`**
>
> 輸出檔已存在時，舊檔先改名成 `日期-時間-summary.md.bak`（只保留最近一份），再寫入新的摘要。寫到一半失敗或按 `Ctrl-C` 時不會動到舊檔。

> [!Warning]
> **本機模型的摘要要對照逐字稿確認**
>
> 小模型比雲端大模型容易漏掉細節或寫錯數字，摘要裡的名詞、數字與時間戳請抽查。`SUMMARY_NUM_CTX` 設太大而記憶體不夠時，Ollama 會變慢甚至載入失敗，調小即可，太長的逐字稿會自動改成分段處理。

### 環境設定檔

> [!Important]
> **`config.env`：** 放在專案目錄（與 `tint.sh` 同一層）的 `KEY=VALUE` 設定檔，由 `config.env.example` 複製而來，不進 git。沒有這個檔時全部使用預設值。

| 鍵 | 預設值 | 影響 | 誰會讀 |
|------|------|------|------|
| `LLM_PROVIDER` | `ollama` | `openai` 選用 Splash 的本機 OpenAI 相容介面，`ollama` 選用 Ollama | 暖機、字幕和摘要 |
| `OPENAI_MODEL` | `qwen4-35b-a3b-unbound` | Splash 提供的模型名稱或別名，須與模型清單相符 | 暖機、字幕和摘要 |
| `OPENAI_BASE_URL` | `http://127.0.0.1:8000/v1` | 只接受本機 HTTP 位址（`127.0.0.1`、`localhost` 或 `[::1]`），保留 `/v1` | 暖機、字幕和摘要 |
| `OLLAMA_MODEL` | `qwen3:8b` | Ollama 模型，名稱同時決定提示詞格式（`--prompt-style auto`） | 暖機、字幕和摘要 |
| `OLLAMA_URL` | `http://127.0.0.1:11434` | Ollama 位址。設為其他機器時，文字會送往該機器 | 暖機、字幕和摘要 |
| `SUMMARY_MODEL` | 空白 | 留空沿用目前服務的字幕模型。填入名稱則改用該服務上指定的模型 | 只有摘要（`--model` 的預設） |
| `SUMMARY_NUM_CTX` | `32768` | 摘要分段用的上下文長度，至少 16384。使用 Splash 時不超過服務的 `--max-context` | 只有摘要（`--num-ctx` 的預設） |
| `WHISPER_LANG` | `en,ja` | 影片語言：單一代碼、逗號清單或 `auto` | `tint.sh`（啟動 `whisper-server` 的 `-l`）、`live_subs.py`（`--lang` 的預設） |
| `WHISPER_MODEL` | 空白 | whisper 模型路徑；空白時自動挑 `models/` 內的 large-v3-turbo，其次 q5_0，再其次任何 `ggml-*.bin` | 只有 `tint.sh` |
| `WHISPER_PORT` | `8178` | `whisper-server` 的 port | `tint.sh`、`live_subs.py`（組出 `--whisper-url` 的預設） |
| `WHISPER_THREADS` | `4` | `whisper-server` 使用的 CPU 執行緒數 | 只有 `tint.sh` |

同一個設定的優先順序，前面的蓋過後面的：

| 執行方式 | 優先順序 |
|------|------|
| `./tint.sh start`、`test`、`warm` 和 `./summarize.sh` 的模型設定 | 命令列參數 → `config.env` 的值 → 執行前已有的環境變數 → 內建預設值 |
| 直接執行 `python3 live_subs.py` 或 `python3 tools/summarize_local.py` | 命令列參數 → 環境變數 → `config.env` 的值 → 內建預設值 |

> [!Note]
> **`--model` 同時影響暖機和本次翻譯**
>
> 在 Ollama 模式下，`./tint.sh start --model hy-mt2:7b` 會預熱並使用 `hy-mt2:7b`。`./summarize.sh` 會重新讀取設定。若希望兩者長期用同一個模型，請在 `config.env` 指定翻譯模型並留空 `SUMMARY_MODEL`。

> [!Warning]
> **`WHISPER_MODEL` 的相對路徑以執行當下的目錄為準**
>
> `WHISPER_MODEL=models/ggml-large-v3-turbo-q5_0.bin` 只有在專案目錄下執行 `./tint.sh` 時找得到檔案。從其他目錄執行請寫完整路徑。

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
> **`prompts/summarize.txt`：** `summarize.sh` 交給本機模型的提示詞，決定摘要的章節與格式。要調整摘要內容就改這個檔；逐字稿太長而分段處理時，每一段的筆記與最後的合併也依這個檔的章節整理，不必另外維護。

| 章節 | 內容 |
|------|------|
| 影片主題與脈絡 | 兩三句話說明影片在講什麼、影片類型與講者立場 |
| 章節時間軸 | 表格：開始時間、段落主題、一句話重點 |
| 重點內容與結論 | 條列，每條一句話並附時間戳 |
| 提到的名詞、產品、人物與資源 | 條列並附簡短說明，含影片中念出的網址、指令、數據 |
| 辨識可疑段落 | 語音辨識可能錯誤、數字或名稱不確定、翻譯語意不通的片段，附時間戳 |

提示詞同時要求以繁體中文（台灣用語）輸出、技術名詞保留原文，並忽略逐字稿中每段下方的 seg、asr、翻譯耗時（本機流程在送進模型前就已經把這些耗時行去掉）。


## 第一次導入

> [!Tip]
> **本章只需走一次**
>
> 先確認「前置需求與安裝」都已就緒；之後每次使用的操作見「使用方式」。

### 取得方式

```bash=
# 1. 取得專案（下載即可用，不需編譯；live_subs.py 只用 Python 標準函式庫）
git clone https://github.com/ShibaYui/TranslatorINTerminal.git
cd TranslatorINTerminal

# 2. 下載 whisper 辨識模型到 models/（預設 large-v3-turbo，1.6 GB）
./models/download.sh
#    想省空間改抓 574 MB 的量化版（兩個都有時 tint.sh 優先用 1.6 GB 版）
./models/download.sh q5_0

# 3. 確認語音模型，建立本機設定檔（保留已存在的檔案）
ls -lh models/*.bin
cp -n config.env.example config.env
```

模型權重（`models/*.bin`）已列入 `.gitignore`，不隨 repo 散布，每台機器各自下載。本專案沒有編譯步驟，也不分編譯機與執行機，所有東西都裝在看影片的那台 Mac 上。

接著選用 [Splash 與 Qwen4-35B](#用-splash-執行-qwen4-35b) 或 [Ollama](#使用或切回-ollama)。只需原文字幕時可跳過這兩節。

### 用 Splash 執行 Qwen4-35B

在已安裝 Splash 1.8.1 的 Apple Silicon Mac 上，先進入存放模型的目錄。這裡使用現有的 Qwen4-35B-A3B-Unbound Q6_K 權重，`Q6_K/` 應包含兩個 GGUF 分片，`DFlash2/` 應包含草稿模型的 `config.json` 和 `model.safetensors`。專案的 `models/download.sh` 只下載 Whisper 權重。

**第一個終端機視窗**　執行以下離線啟動指令，等到顯示 `Ready`。已經啟動相同服務時，直接到第二個視窗核對名稱。

```bash=
MODEL_DIR="$PWD"
splash serve --offline --language-only \
  --model nokeepai/Qwen4-35B-A3B-Unbound-GGUF:Q6_K \
  --model-dir "$MODEL_DIR/Q6_K" --draft-model "$MODEL_DIR/DFlash2" \
  --host 127.0.0.1 --port 8000 --max-context 65536 --ple-memory auto \
  --served-model-name qwen4-35b-a3b-unbound
```

**第二個終端機視窗**　回到 TranslatorINTerminal 目錄，執行 `curl -fsS http://127.0.0.1:8000/v1/models`。確認 `data` 清單中有 `id` 為 `qwen4-35b-a3b-unbound` 的項目，且 `context_length` 或 `max_model_len` 為 `65536`。若服務設定不同，請依實際回報調整 `config.env` 的模型名稱與摘要容量。

```dotenv
LLM_PROVIDER=openai
OPENAI_BASE_URL=http://127.0.0.1:8000/v1
OPENAI_MODEL=qwen4-35b-a3b-unbound
SUMMARY_MODEL=
SUMMARY_NUM_CTX=65536
```

`openai` 指 Splash 在本機提供的 OpenAI 相容介面。此連線不需要雲端帳號或 API 金鑰。程式會確認模型別名，並在摘要前檢查服務回報的上下文上限。保留 `SUMMARY_MODEL=` 讓字幕和摘要共用 Qwen4。

```bash=
./tint.sh warm
./tint.sh test
# 把範例檔名換成測試結束時 Saved 顯示的 .txt 路徑
./summarize.sh transcripts/20261211-2030.txt
```

正常時暖機會顯示 `Splash model loaded.`，測試會顯示原文與繁中字幕，摘要則寫入逐字稿旁的 `-summary.md`。使用期間保持第一個視窗開啟，結束後在該視窗按 `Ctrl-C` 停止 Splash。下次使用前先重新啟動服務。

### 使用或切回 Ollama

開啟 Ollama 後執行 `ollama pull qwen3:8b`，或從 `ollama list` 選擇已下載的模型。下方列出預設值，舊的 `config.env` 未設定 `LLM_PROVIDER` 時也會走 Ollama。

```dotenv
LLM_PROVIDER=ollama
OLLAMA_URL=http://127.0.0.1:11434
OLLAMA_MODEL=qwen3:8b
SUMMARY_MODEL=
SUMMARY_NUM_CTX=32768
```

編輯完 `config.env` 再執行 `./tint.sh warm`，確認畫面上的模型名稱和網址。其他 Ollama 模型見[換翻譯模型](#換翻譯模型)。

### 環境套件

| 套件 | 版本 | 用途 | 安裝指令 |
|------|------|------|----------|
| ffmpeg | 實測 9.0.2 | 必要：讀取音訊裝置 | 見[前置需求與安裝](#前置需求與安裝) |
| whisper.cpp | 實測 1.9.6 | 必要：提供 `whisper-server` | 見[前置需求與安裝](#前置需求與安裝) |
| Splash | 實測 1.8.1 | 翻譯和摘要選用其中一種服務即可 | 已安裝者見[用 Splash 執行 Qwen4-35B](#用-splash-執行-qwen4-35b) |
| Ollama | 實測 0.40.15 | 翻譯和摘要的預設服務 | 見[前置需求與安裝](#前置需求與安裝) |
| BlackHole 2ch | 實測 0.7.1 | 必要：收系統聲音（`./tint.sh test` 與麥克風收音不需要） | 見[前置需求與安裝](#前置需求與安裝) |
| Python 3 | 實測 3.15.2 | 必要：執行 `live_subs.py`，不需要任何 pip 套件 | Command Line Tools 內附，或 `brew install python` |
| Command Line Tools（swift） | 實測 Swift 6.4.2 | 選配：一行建立多重輸出裝置、`./tint.sh route` | `xcode-select --install` |
| OpenCC | 實測 1.4.2 | 選配：翻譯專用模型輸出的簡體字自動轉繁體 | `brew install opencc` |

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
| `config.env` | `TranslatorINTerminal/config.env` | 模型服務、位址與模型名稱、影片語言、whisper 模型路徑、port 與執行緒數、摘要模型與上下文長度 | [環境設定檔](#環境設定檔) |
| `glossary.txt` | `TranslatorINTerminal/glossary.txt` | 語音辨識的專有名詞拼法、翻譯用詞 | [詞彙表](#詞彙表) |
| `Modelfile.hy-mt2-*` | `TranslatorINTerminal/models/` | 只在改用 Hy-MT2 翻譯模型時，用來 `ollama create` | [翻譯模型定義檔](#翻譯模型定義檔) |
| `summarize.txt` | `TranslatorINTerminal/prompts/summarize.txt` | `./summarize.sh` 摘要的章節與格式 | [摘要提示詞](#摘要提示詞) |

執行時另外會產生這些檔案，都不進 git：

| 檔案 | 產生者 | 內容 |
|------|------|------|
| `logs/whisper-server.log` | `tint.sh` | `whisper-server` 的輸出；每次啟動 server 時重寫 |
| `logs/whisper-server.pid` | `tint.sh` | `whisper-server` 的 PID，`stop` 時刪除 |
| `logs/test-speech.aiff` | `./tint.sh test` | `say` 合成的測試語音 |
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

全部做完後，照[驗證指令](#驗證指令)跑一次 `./tint.sh test` 確認安裝成功。


## 使用方式

### 每次看影片

先啟動 [Splash](#用-splash-執行-qwen4-35b) 或 Ollama。只需要原文字幕時可直接用 `./tint.sh start --no-translate`。

```bash=
# 1. 啟動（字幕會顯示在這個終端機視窗）
./tint.sh start

# 2. 打開要看的影片或直播；終端機開始出現原文與中文

# 3. 看完按 Ctrl-C；終端機會印出 Saved: 與兩個逐字稿檔的路徑

# 4. 沒有其他程式共用時，關掉背景的 whisper-server
./tint.sh stop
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

### 字幕的擺放

字幕只出現在終端機：把終端機視窗放在影片旁邊或下方，或放到第二個螢幕；字級用終端機自己的縮放（`⌘ +`、`⌘ -`）調整。

> [!Tip]
> **影片全螢幕後看不到字幕**
>
> 全螢幕播放時終端機會被擋在另一個桌面空間。改用視窗化播放（把播放器視窗放大即可），或把終端機放到第二個螢幕。

### 選擇語言

```bash=
./tint.sh start                     # 預設 --lang en,ja：每句自動判斷是英文還是日文
./tint.sh start --lang ja           # 整支影片都是日文時鎖定，省掉判斷也不會誤判
./tint.sh start --lang en,ja,ko     # 其他組合
./tint.sh start --lang auto         # 在 whisper 支援的全部語言中偵測
```

想固定下來就在 `config.env` 設 `WHISPER_LANG=ja`。非英文來源的翻譯品質未逐一實測；一般對話模型與 Hy-MT2 都支援多語輸入。

### 換翻譯模型

若用 Splash，請依[用 Splash 執行 Qwen4-35B](#用-splash-執行-qwen4-35b)核對別名。以下比較和安裝指令只適用於 `LLM_PROVIDER=ollama`。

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
./tint.sh start

# 5. 用 1.8B 時多加這個參數，較能維持繁體
./tint.sh start --mt-prompt-lang zh
```

> [!Warning]
> **臨時切換 Ollama 模型**
>
> 例如，安裝好 Hy-MT2 後可執行 `./tint.sh start --model hy-mt2:7b`，下次啟動仍會讀取 `config.env`。

翻譯專用模型的輸出若夾雜簡體字，裝了 OpenCC（`brew install opencc`）就會自動用 `s2t` 轉成繁體；終端機會在原譯文下方多印一行 `⇒` 開頭的轉換結果。

### 自訂詞彙表

```bash=
# 1. 第一次先從範例複製（已存在就不覆蓋）
cp -n glossary.example.txt glossary.txt

# 2. 編輯 glossary.txt：一行一個詞保留原文，或寫成「原文 = 中文」指定譯法

# 3. 重新啟動才會讀到新的詞彙表
./tint.sh start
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
./tint.sh start --vu                                              # 顯示即時音量與門檻
./tint.sh start --threshold-db -45 --no-speech-thold 0.5          # 有背景音樂
./tint.sh start --silence-ms 500 --soft-cut-s 5 --max-seg-s 8     # 字幕更快出現
```

### 換耳機

```bash=
# 1. 先接上新的耳機，再用它在系統裡顯示的名稱重建多重輸出裝置
./tint.sh route "EarPods"

# 2. 確認系統輸出是多重輸出裝置，再照常啟動
./tint.sh start
```

若系統輸出被切成耳機本身，聲音就不會經過 BlackHole，字幕會收不到。

### 看完做重點摘要

```bash=
# 產出 transcripts/20260101-2000-summary.md（用本機模型，要數分鐘）
./summarize.sh transcripts/20260101-2000.txt

# 只看會怎麼處理（一次或分幾段），不呼叫模型
./summarize.sh transcripts/20260101-2000.txt --plan

# 使用 Ollama 時，臨時換一個已安裝的摘要模型
./summarize.sh transcripts/20260101-2000.txt --model qwen3:8b
```

摘要包含主題、章節時間軸、重點、提到的名詞與資源，以及「辨識可疑段落」。啟動時會列出模型名稱與服務位址，方便核對連線。同名的摘要會先備份成 `.bak`。耗時、長影片的分段方式與注意事項見 [summarize.sh](#腳本與設定) 一節。

### 轉換舊版逐字稿

```bash=
# 把只有 .jsonl 的舊逐字稿轉成終端機排版的 .txt
python3 tools/export_transcript.py transcripts/20260101-0900.jsonl

# 指定輸出檔；輸出檔已存在時要加 --force 才會覆寫
python3 tools/export_transcript.py transcripts/20260101-0900.jsonl -o out.txt --force
```

### 其他指令

```bash=
./tint.sh devices                  # 列出音訊輸入裝置
./tint.sh warm                     # 先把翻譯模型載入記憶體
./tint.sh stop                     # 關閉 whisper-server
python3 live_subs.py --help       # 全部參數
```


## 故障排除

### 驗證指令

```bash=
# 1) 整條流程：不需 BlackHole、不用播影片，以 say 合成的英文語音跑一遍
./tint.sh test
# → 依序看到 whisper-server ready（或 already running）、Splash model loaded 或 Ollama model loaded、
#   Listening on .../logs/test-speech.aiff，接著幾句英文與中文翻譯，播完自動結束並印 Saved:

# 2) 收音裝置：BlackHole 2ch 有沒有被 ffmpeg 看到
./tint.sh devices
# → 清單中有一行 [索引] BlackHole 2ch

# 3) 聲音有沒有進來：播放任何影片時看音量
./tint.sh start --vu
# → 沒人講話時顯示 level 與 threshold；level 停在 -90 dB 左右代表完全沒收到聲音

# 4) 檢查 Whisper 連線，以及 config.env 指定的模型能否實際回應
nc -z 127.0.0.1 8178 && echo whisper-server up
./tint.sh warm

# 5) whisper-server 啟動失敗時看 log
tail -20 logs/whisper-server.log

# 6) 執行專案的自動化測試
python3 -m unittest discover -s tests
```

### 常見問題

| 問題 | 原因 | 解決方案 |
|------|------|----------|
| 沒有任何字幕，`--vu` 顯示 -90 dB | 聲音沒進 BlackHole：系統輸出不是多重輸出裝置，或播放器直接選了耳機 | 把系統輸出切回多重輸出裝置；播放器的輸出改選多重輸出裝置 |
| 換耳機後就沒字幕 | 多重輸出裝置綁的是建立當下的耳機 | `./tint.sh route "耳機名稱"` 重建 |
| 有聲音但 `--vu` 的 level 很低、字幕斷斷續續 | 多重輸出裝置會把喇叭音量套到 BlackHole 那一份 | 調高喇叭或耳機音量 |
| 背景音樂時字幕要等 12 秒才出現 | 音樂被當成持續語音，只能靠 `--max-seg-s` 強制切 | 用 `--vu` 看音樂音量，調高 `--threshold-db`（例如 -45），加 `--no-speech-thold 0.5` |
| 日文影片出來的是英文字幕 | whisper 在翻譯而不是辨識：語言沒含 `ja`，或詞彙表裡有整句英文 | `--lang` 含 `ja` 或直接鎖定 `ja`；詞彙表只留專有名詞 |
| 紅字 `!! ffmpeg:` 接 Input/output error 或權限錯誤 | 終端機 App 沒有麥克風權限 | 系統設定 → 隱私權與安全性 → 麥克風，允許你的終端機 App |
| `No BlackHole device found; falling back to ... (microphone)` | BlackHole 沒裝，或剛裝好系統還沒載入 | `brew install --cask blackhole-2ch`，再 `sudo killall coreaudiod` 或重開機 |
| 第一句翻譯等很久 | 翻譯模型剛載入記憶體 | `tint.sh start` 已先預熱；直接跑 `live_subs.py` 前先 `./tint.sh warm` |
| 翻譯出現簡體字或用語不對 | 模型的用字習慣；翻譯專用模型較常輸出簡體 | 在 `glossary.txt` 指定譯法；`brew install opencc`；Hy-MT2 1.8B 加 `--mt-prompt-lang zh`；或換更大的模型 |
| 一句被切成兩半 | `--silence-ms` 太短，講者的停頓被當成句尾 | 加大 `--silence-ms`，例如 900 |
| 兩個人連著講被黏成一段 | 中間沒有夠長的停頓 | 減小 `--soft-cut-s` |
| `No whisper model found` | `models/` 內沒有 `ggml-*.bin`，而且沒設 `WHISPER_MODEL` | `./models/download.sh` |
| `whisper-server failed to start` | 模型檔損壞、`WHISPER_MODEL` 路徑錯誤（相對路徑以執行當下的目錄為準）等 | 看 `logs/whisper-server.log`；`./tint.sh stop` 後重試；在專案目錄下執行或改寫完整路徑 |
| 改了 `WHISPER_MODEL` 或 `WHISPER_THREADS` 沒生效 | `whisper-server` 已在跑，`start` 直接沿用 | `./tint.sh stop` 再 `./tint.sh start` |
| `Cannot reach Splash` | 服務尚未啟動或 port 不對 | 先等 Splash 顯示 `Ready`，核對 `OPENAI_BASE_URL` 的 port 和結尾 `/v1`，再執行 `./tint.sh warm` |
| `is not served by Splash` | 模型名稱未列在服務清單 | 用 `curl -fsS http://127.0.0.1:8000/v1/models` 核對 `OPENAI_MODEL`、`SUMMARY_MODEL` 或 `--model` |
| `exceeds Splash context` | 分段設定超過 Splash 回報的上下文容量 | 將 `SUMMARY_NUM_CTX` 或 `--num-ctx` 降到服務上限內，至少 16384。若容量不足，請用較大的 `--max-context` 重新啟動 Splash |
| `Splash stream ended before` | 串流缺少 `finish_reason` 或 `[DONE]` | 查看 Splash 視窗的錯誤，恢復服務後重試。字幕不會保存未完成的譯文，摘要失敗時保留原檔 |
| Ollama 無法連線或載入模型 | Ollama 沒在跑，或模型還沒下載 | 打開 Ollama App，執行 `ollama pull 模型名`，Hy-MT2 要先 `ollama create` |
| 換了環境變數仍用舊模型 | `config.env` 蓋過了指令前綴的同名環境變數，或修改到其他服務的設定 | 檢查 `LLM_PROVIDER` 和對應的模型名稱，臨時切換可用 `--model` |
| `./summarize.sh` 印 `Cannot reach Ollama` 或 `Model ... is not installed` | Ollama 沒在跑，或摘要用的模型還沒下載 | 打開 Ollama App；`ollama pull 模型名`；或在 `config.env` 設 `SUMMARY_MODEL` |
| 摘要很久才跑完，或印出 `filled the whole context window` | 逐字稿很長、模型大；視窗太小時 Ollama 會丟掉逐字稿的開頭 | 先用 `--plan` 看分幾段；記憶體夠就加大 `SUMMARY_NUM_CTX`；想快一點用 `--model` 換小模型；出現警告時務必加大視窗或加 `--chunk-tokens` 強制分段 |
| 紅字 `!! ASR backlog: N segments waiting` | 辨識速度跟不上說話速度，句子在排隊 | 鎖定單一語言（免去誤判時的重跑）；關掉其他佔用 GPU 的程式 |
| 鍵盤音量鍵沒反應 | 多重輸出裝置的限制 | 在「音訊 MIDI 設定」調整主要裝置那一列的音量 |
| `./tint.sh route` 之後 meetingTranslater 的輸出也變了 | 兩個專案共用同一個多重輸出裝置 | 屬預期行為；兩邊用同一副耳機即可 |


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

###### tags: `Playbook` `macOS` `whisper.cpp` `Splash` `Qwen4` `Ollama` `即時字幕` `BlackHole`
