#!/usr/bin/env bash
set -euo pipefail
repo=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
work=${EDGEOS_WORK_DIR:-"$HOME/edgeos-qemu"}
output=${1:-"$repo/evidence/qemu/edgeos-ml-demo.mp4"}
output=$(realpath -m "$output")
mkdir -p "$(dirname "$output")"
for tool in xvfb-run xterm ffmpeg ffprobe; do
    command -v "$tool" >/dev/null || { echo "Install xvfb xauth xterm ffmpeg to record the demo." >&2; exit 1; }
done
status_dir=$(mktemp -d)
trap 'rm -f "$status_dir/status"; rmdir "$status_dir"' EXIT
export EDGEOS_EVIDENCE_DIR=${EDGEOS_EVIDENCE_DIR:-"$work/evidence"}

xvfb-run -a -s '-screen 0 1280x800x24 -nolisten tcp' bash -c '
    set -eu
    output=$1
    repo=$2
    status_dir=$3
    ffmpeg -hide_banner -loglevel warning -nostdin -y -f x11grab -framerate 12 \
        -draw_mouse 0 -video_size 1280x800 -i "$DISPLAY" -c:v libx264 -threads 2 \
        -preset ultrafast -crf 26 -pix_fmt yuv420p "$output.part.mp4" &
    recorder=$!
    trap '"'"'kill -INT "$recorder" 2>/dev/null || true; wait "$recorder" || true'"'"' EXIT
    xterm -geometry 137x42+0+0 -fa "DejaVu Sans Mono" -fs 11 -bg "#101820" -fg "#eaf3fb" \
        -T "EdgeOS-ML ARM64 demonstration" -e bash -c '"'"'
        sleep 1
        bash "$1/scripts/demo_qemu.sh"
        result=$?
        printf "%s\n" "$result" > "$2/status"
        sleep 6
    '"'"' bash "$repo" "$status_dir"
    test "$(cat "$status_dir/status")" = 0
' bash "$output" "$repo" "$status_dir"
ffprobe -v error -select_streams v:0 -show_entries stream=codec_name,width,height \
    -show_entries format=duration "$output.part.mp4"
mv "$output.part.mp4" "$output"
