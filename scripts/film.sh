#!/bin/sh
# Turn the frames of scripts/film.js into an MP4:  scripts/film.sh FOLDER OUT.mp4   (FFMPEG=path if it isn't on the PATH)
set -eu
"${FFMPEG:-ffmpeg}" -y -loglevel error -f concat -safe 0 -i "$1/frames.txt" -vf "fps=30,scale=1920:1080:flags=lanczos:out_range=tv,format=yuv420p" \
  -color_range tv -c:v libx264 -crf 23 -preset slow -movflags +faststart "$2"
