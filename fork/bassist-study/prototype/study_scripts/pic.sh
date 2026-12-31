#!/bin/bash
# pic.sh out.png in1.wav in2.wav ...   side by side: 0-900 Hz spectrogram (log colour) over the waveform, one column per file
out=$1; shift; n=0; ins=(); fl=""
for f in "$@"; do
  ins+=(-i "$f")
  fl+="[$n:a]asplit=2[s$n][w$n];[s$n]showspectrumpic=s=600x360:legend=0:start=0:stop=900:drange=70:fscale=lin[p$n];[w$n]showwavespic=s=600x90:colors=white[v$n];[p$n][v$n]vstack[c$n];"
  n=$((n+1))
done
st=""; for ((i=0;i<n;i++)); do st+="[c$i]"; done
/opt/homebrew/bin/ffmpeg -v error -y "${ins[@]}" -filter_complex "${fl}${st}hstack=inputs=$n" -frames:v 1 "$out"
