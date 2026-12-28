"""Audio/video sync checks (Dec 28 2026, from the Great Hedge long video: 101 frames per 4 s segment instead of 96 drifted the pictures up to
26 s late and cut the last 26 s). Shared by reels and long form.
  python pipeline/avsync.py frames FILE EXPECTED_FRAMES      every segment/chunk must have exactly that many frames
  python pipeline/avsync.py total VIDEO AUDIO [tol_s]        video length must equal the voice length (video may run up to 3 s longer)
Pure helpers (tested): frame_problem(n, expect), length_problem(video_s, audio_s, tol, tail)."""
import subprocess, sys


def frame_count(path):
    r = subprocess.run(["ffprobe", "-v", "error", "-count_frames", "-select_streams", "v:0", "-show_entries", "stream=nb_read_frames", "-of",
                        "default=nw=1:nk=1", path], capture_output=True, text=True).stdout.split()
    return int(r[0]) if r else -1


def duration(path):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=nw=1:nk=1", path], capture_output=True, text=True).stdout.split()
    return float(r[0]) if r else -1.0


def frame_problem(n, expect, name="segment"):
    return None if n == expect else f"{name} has {n} frames, expected exactly {expect}: pictures would drift {abs(n - expect) / 24:.1f} s per segment against the voice"


def length_problem(video_s, audio_s, tol=0.5, tail=3.0):
    if video_s < audio_s - tol:
        return f"the video is {audio_s - video_s:.1f} s shorter than the voice ({video_s:.1f} s vs {audio_s:.1f} s): the end of the narration would have no picture"
    if video_s > audio_s + tail:
        return f"the video is {video_s - audio_s:.1f} s longer than the voice ({video_s:.1f} s vs {audio_s:.1f} s): pictures are out of step with the narration"
    return None


if __name__ == "__main__":
    mode = sys.argv[1]
    if mode == "frames":
        p = frame_problem(frame_count(sys.argv[2]), int(sys.argv[3]), sys.argv[2])
    else:
        p = length_problem(duration(sys.argv[2]), duration(sys.argv[3]), float(sys.argv[4]) if len(sys.argv) > 4 else 0.5)
    if p:
        print("AV SYNC:", p)
        sys.exit(1)
    print("av sync ok")
