#!/bin/bash
# Frame interpolation: RIFE (ncnn on software Vulkan) vs ffmpeg minterpolate, on synthetic pans with known ground truth.
set -e; mkdir -p /tmp/r && cd /tmp/r
IMG=/tmp/r/src.png; ffmpeg -y -loglevel error -f lavfi -i "mandelbrot=s=1080x1920:end_scale=3" -frames:v 1 $IMG
# ground truth 24 fps (72 frames) and 12 fps input (every 2nd)
for mode in slow fast; do
  if [ $mode = slow ]; then Z="zoompan=z='1+0.0015*on':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d=1:s=720x1280:fps=24"; else Z="zoompan=z='1+0.006*on':x='(iw-iw/zoom)*on/72':y='ih/2-(ih/zoom/2)':d=1:s=720x1280:fps=24"; fi
  mkdir -p gt_$mode in_$mode
  ffmpeg -y -loglevel error -loop 1 -i "$IMG" -vf "scale=2160:-1,$Z" -frames:v 73 gt_$mode/%04d.png
  i=1; for f in gt_$mode/*.png; do n=$(basename $f .png); if [ $((10#$n % 2)) -eq 1 ]; then cp $f in_$mode/$(printf %04d $i).png; i=$((i+1)); fi; done
done
curl -sL -o rife.zip https://github.com/nihui/rife-ncnn-vulkan/releases/download/20221029/rife-ncnn-vulkan-20221029-ubuntu.zip
unzip -q rife.zip; R=$(ls -d rife-ncnn-vulkan-*/ | head -1)
sudo apt-get update -qq; sudo apt-get install -y -qq mesa-vulkan-drivers libvulkan1 libgomp1 > /dev/null
for mode in slow fast; do
  n_in=$(ls in_$mode | wc -l); mkdir -p rife_$mode
  s=$(date +%s.%N); $R/rife-ncnn-vulkan -i in_$mode -o rife_$mode -m $R/rife-v4.6 -g -1 -j 1:1:1 2>&1 | tail -2; e=$(date +%s.%N)
  echo "::notice title=rife::$mode RIFE CPU(lavapipe): $(echo "$e - $s" | bc) s for $n_in input frames -> $(ls rife_$mode | wc -l) output"
  ffmpeg -y -loglevel error -framerate 12 -i in_$mode/%04d.png -vf "minterpolate=fps=24:mi_mode=mci" mi_$mode.mp4
  mkdir -p mi_$mode; ffmpeg -y -loglevel error -i mi_$mode.mp4 mi_$mode/%04d.png
  for m in rife mi; do
    ffmpeg -loglevel error -framerate 24 -i gt_$mode/%04d.png -framerate 24 -i ${m}_$mode/$( [ $m = rife ] && echo %08d || echo %04d ).png -lavfi psnr -f null - 2>&1 | tail -1 || true
    P=$(ffmpeg -framerate 24 -i gt_$mode/%04d.png -framerate 24 -i ${m}_$mode/$( [ $m = rife ] && echo %08d || echo %04d ).png -frames:v 72 -lavfi psnr -f null - 2>&1 | grep -o "average:[0-9.]*" | tail -1)
    echo "::notice title=rife::$mode $m PSNR vs ground truth $P"
  done
done
# diagnostics: are RIFE's copied (odd) frames right, and what do interpolated (even) frames look like?
for mode in slow; do
  for par in "mod(n\,2)=0:odd(copied)" "mod(n\,2)=1:even(interpolated)"; do
    e=${par%%:*}; l=${par##*:}
    P=$(ffmpeg -framerate 24 -i gt_$mode/%04d.png -framerate 24 -i rife_$mode/%08d.png -frames:v 72 -lavfi "[0][1]psnr=stats_file=/tmp/p.txt" -f null - 2>&1 | grep -o "average:[0-9.a-z]*")
  done
  awk '{print $1,$6}' /tmp/p.txt | head -6 | tr '\n' ';' | sed 's/^/::notice title=rife::per-frame psnr first 6: /'; echo
  ls rife_$mode | head -3; file rife_$mode/00000001.png rife_$mode/00000002.png gt_$mode/0001.png
done
