#!/bin/bash
# Test only: replace 65.8-71.8 s of the Dec 30 reel (the "Today that city holds the Reserve Bank..." lines) with the C++ cutaway. Audio untouched.
set -eu
sudo apt-get install -y -qq ffmpeg >/dev/null 2>&1 || true
cd reel
IFS=, read W H R < <(ffprobe -v error -select_streams v:0 -show_entries stream=width,height,r_frame_rate -of csv=p=0 reel.mp4)
FPS=$(python3 -c "a,b=('$R'.split('/')+['1'])[:2];print(round(int(a)/int(b),3))")
echo "reel $W x $H @ $FPS"
S=65.8; L=6
ffmpeg -hide_banner -loglevel error -y -i reel.mp4 -i ../cpp3d-test/mumbai-night-cutaway.mp4 -filter_complex \
 "[0:v]trim=0:$S,setpts=PTS-STARTPTS[a];[1:v]scale=$W:$H:force_original_aspect_ratio=increase,crop=$W:$H,fps=$FPS,trim=0:$L,setpts=PTS-STARTPTS[b];[0:v]trim=$(python3 -c "print($S+$L)"),setpts=PTS-STARTPTS[c];[a][b][c]concat=n=3:v=1:a=0[v]" \
 -map "[v]" -map 0:a -c:v libx264 -pix_fmt yuv420p -crf 20 -c:a copy -movflags +faststart ../reel-cutaway-test.mp4
ls -l ../reel-cutaway-test.mp4; ffprobe -v error -show_entries format=duration -of csv=p=0 ../reel-cutaway-test.mp4
