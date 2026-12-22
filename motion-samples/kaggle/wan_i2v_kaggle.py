# UNTESTED draft: run in a Kaggle notebook (GPU T4 x2/P100, internet on). Animates each painting with Wan 2.2 TI2V-5B (Apache 2.0).
# Put the paintings in the notebook input as /kaggle/input/paintings/*.png, then run this cell.
import subprocess, sys, glob, os
subprocess.run([sys.executable, "-m", "pip", "install", "-q", "diffusers>=0.35", "transformers", "accelerate", "imageio[ffmpeg]", "sentencepiece"], check=True)
import torch
from diffusers import WanImageToVideoPipeline
from diffusers.utils import export_to_video, load_image
pipe = WanImageToVideoPipeline.from_pretrained("Wan-AI/Wan2.2-TI2V-5B-Diffusers", torch_dtype=torch.bfloat16)
pipe.enable_model_cpu_offload()  # fits 16 GB cards; slower
PROMPTS = {"A": "surveyor turns, mist drifts across the plains, soft wind in the trees, gentle camera push-in, watercolor film"}
for f in sorted(glob.glob("/kaggle/input/paintings/*.png")):
    n = os.path.basename(f)[:-4]
    img = load_image(f).resize((480, 832))
    out = pipe(image=img, prompt=PROMPTS.get(n, "slow cinematic camera move, drifting mist, subtle natural motion, painted film look"),
               height=832, width=480, num_frames=65, num_inference_steps=30, guidance_scale=5.0).frames[0]
    export_to_video(out, f"/kaggle/working/{n}.mp4", fps=16)
