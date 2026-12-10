#!/bin/bash
# Launcher for the live subtitle pipeline (ffmpeg -> whisper.cpp -> Ollama).
#
#   ./tint.sh start [options]   start whisper-server if needed, load the Ollama model, run live subtitles
#   ./tint.sh test  [options]   synthesize English speech with `say` and run the whole pipeline on it
#   ./tint.sh devices           list audio input devices (look for "BlackHole 2ch")
#   ./tint.sh warm              load the Ollama model into memory ahead of time
#   ./tint.sh stop              stop whisper-server
#   ./tint.sh route "EarPods"   rebuild the Multi-Output Device around another speaker/headphone
#
# [options] are passed to live_subs.py, e.g. --device "BlackHole" --threshold-db -45 --vu
#
# Settings: copy config.env.example to config.env and edit it, or export the variables:
#   OLLAMA_MODEL     Ollama model used for translation        (default qwen3:8b)
#   OLLAMA_URL       Ollama endpoint                           (default http://127.0.0.1:11434)
#   WHISPER_LANG     spoken language(s): code, list like en,ja, or auto   (default en,ja)
#   WHISPER_MODEL    path to a ggml whisper model              (default: newest large-v3-turbo in models/)
#   WHISPER_PORT     whisper-server port                       (default 8178)
#   WHISPER_THREADS  CPU threads for whisper-server            (default 4)
set -euo pipefail

HERE="$(cd "$(dirname "$0")" && pwd)"
if [ -f "$HERE/config.env" ]; then
  set -a
  # shellcheck disable=SC1091
  . "$HERE/config.env"
  set +a
fi
WHISPER_PORT="${WHISPER_PORT:-8178}"
WHISPER_THREADS="${WHISPER_THREADS:-4}"
WHISPER_MODEL="${WHISPER_MODEL:-}"
export WHISPER_LANG="${WHISPER_LANG:-en,ja}"
export WHISPER_URL="http://127.0.0.1:${WHISPER_PORT}"
export OLLAMA_MODEL="${OLLAMA_MODEL:-qwen3:8b}"
export OLLAMA_URL="${OLLAMA_URL:-http://127.0.0.1:11434}"
mkdir -p "$HERE/logs" "$HERE/transcripts"

require() {
  if ! command -v "$1" >/dev/null 2>&1; then
    echo "Missing dependency: $1  ($2)" >&2
    exit 1
  fi
}

# The TINT title: printed once at startup by start and test, and only when stdout is a terminal
# (never into a log file or a pipe, and never again once the subtitles begin).
banner() {
  [ -t 1 ] || return 0
  cat <<'EOF'
████████╗██╗███╗   ██╗████████╗
╚══██╔══╝██║████╗  ██║╚══██╔══╝
   ██║   ██║██╔██╗ ██║   ██║
   ██║   ██║██║╚██╗██║   ██║
   ██║   ██║██║ ╚████║   ██║
   ╚═╝   ╚═╝╚═╝  ╚═══╝   ╚═╝

  T r a n s l a t o r  I N  T e r m i n a l

EOF
}

pick_model() {
  if [ -n "$WHISPER_MODEL" ]; then
    echo "$WHISPER_MODEL"
    return
  fi
  local f
  for f in "$HERE/models/ggml-large-v3-turbo.bin" "$HERE/models/ggml-large-v3-turbo-q5_0.bin" "$HERE"/models/ggml-*.bin; do
    if [ -s "$f" ]; then
      echo "$f"
      return
    fi
  done
  echo ""
}

whisper_up() { nc -z 127.0.0.1 "$WHISPER_PORT" >/dev/null 2>&1; }

start_whisper() {
  require whisper-server "brew install whisper-cpp"
  if whisper_up; then
    echo "whisper-server already running on port $WHISPER_PORT"
    return
  fi
  local model
  model="$(pick_model)"
  if [ -z "$model" ]; then
    echo "No whisper model found. Download one with:  ./models/download.sh" >&2
    exit 1
  fi
  local server_lang="$WHISPER_LANG"
  case "$server_lang" in *,*) server_lang=auto ;; esac   # a list means detect; live_subs.py sets the language per request anyway
  echo "Starting whisper-server with $(basename "$model") (language: $server_lang) ..."
  nohup whisper-server -m "$model" -l "$server_lang" -t "$WHISPER_THREADS" --host 127.0.0.1 --port "$WHISPER_PORT" \
    > "$HERE/logs/whisper-server.log" 2>&1 &
  echo $! > "$HERE/logs/whisper-server.pid"
  local i
  for i in $(seq 1 120); do
    whisper_up && break
    sleep 0.5
  done
  if ! whisper_up; then
    echo "whisper-server failed to start; see $HERE/logs/whisper-server.log" >&2
    tail -20 "$HERE/logs/whisper-server.log" >&2
    exit 1
  fi
  echo "whisper-server ready on port $WHISPER_PORT."
}

warm_ollama() {
  echo "Loading Ollama model $OLLAMA_MODEL (first load may take a while) ..."
  local with_think without_think
  with_think="{\"model\":\"$OLLAMA_MODEL\",\"stream\":false,\"keep_alive\":\"3h\",\"think\":false,\"messages\":[{\"role\":\"user\",\"content\":\"hi\"}],\"options\":{\"num_predict\":1}}"
  without_think="{\"model\":\"$OLLAMA_MODEL\",\"stream\":false,\"keep_alive\":\"3h\",\"messages\":[{\"role\":\"user\",\"content\":\"hi\"}],\"options\":{\"num_predict\":1}}"
  if curl -sS -f -m 600 "$OLLAMA_URL/api/chat" -d "$with_think" >/dev/null 2>&1 \
     || curl -sS -f -m 600 "$OLLAMA_URL/api/chat" -d "$without_think" >/dev/null 2>&1; then
    echo "Ollama model loaded (kept in memory for 3 hours)."
  else
    echo "Could not load $OLLAMA_MODEL from Ollama at $OLLAMA_URL." >&2
    echo "Is Ollama running? Is the model pulled?  ollama pull $OLLAMA_MODEL" >&2
    exit 1
  fi
}

stop_whisper() {
  if [ -f "$HERE/logs/whisper-server.pid" ] && kill "$(cat "$HERE/logs/whisper-server.pid")" 2>/dev/null; then
    echo "whisper-server stopped."
  elif pkill -f "whisper-server .*--port $WHISPER_PORT" 2>/dev/null; then
    echo "whisper-server stopped."
  else
    echo "whisper-server was not running."
  fi
  rm -f "$HERE/logs/whisper-server.pid"
}

cmd="${1:-start}"
if [ $# -gt 0 ]; then shift; fi

case "$cmd" in
  start)
    banner
    require ffmpeg "brew install ffmpeg"
    start_whisper
    warm_ollama
    exec python3 "$HERE/live_subs.py" "$@"
    ;;
  test)
    banner
    require ffmpeg "brew install ffmpeg"
    start_whisper
    warm_ollama
    aiff="$HERE/logs/test-speech.aiff"
    say -o "$aiff" \
      "Welcome back to the channel. [[slnc 900]] In today's video we are going to look at how a GPU schedules thousands of threads at once. [[slnc 900]] If you find this useful, consider subscribing and turning on notifications. [[slnc 1200]] Before we start, a quick note: the benchmark numbers are from the latest driver, so your results may differ. [[slnc 900]] Alright, let's get started."
    exec python3 "$HERE/live_subs.py" --file "$aiff" "$@"
    ;;
  devices)
    require ffmpeg "brew install ffmpeg"
    python3 "$HERE/live_subs.py" --list-devices
    ;;
  warm)
    warm_ollama
    ;;
  stop)
    stop_whisper
    ;;
  route)
    # Rebuild the Multi-Output Device around another speaker/headphone, e.g. ./tint.sh route "EarPods"
    name="${1:?usage: $0 route \"<speaker or headphone name>\"}"
    require swift "install Xcode or the Command Line Tools"
    swift "$HERE/tools/create-multi-output.swift" --remove >/dev/null 2>&1 || true
    exec swift "$HERE/tools/create-multi-output.swift" --primary "$name"
    ;;
  *)
    echo "usage: $0 {start|test|devices|warm|stop|route} [live_subs.py options]" >&2
    exit 2
    ;;
esac
