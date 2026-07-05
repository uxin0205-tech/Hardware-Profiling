# Synthetic RTSP Test Stream

Use a synthetic stream when no camera video is available. Prefer generating the RTSP stream on a PC or another machine, while the board only receives and decodes it.

## Option A: MediaMTX RTSP Server

Start MediaMTX on the PC:

```bash
./mediamtx
```

Publish 1080p60 H.264 synthetic video:

```bash
ffmpeg -re \
  -f lavfi -i testsrc2=size=1920x1080:rate=60 \
  -c:v libx264 -preset veryfast -tune zerolatency \
  -pix_fmt yuv420p -g 60 -b:v 12M \
  -f rtsp rtsp://127.0.0.1:8554/test
```

Board-side benchmark:

```bash
python3 rtsp_decode_profile.py \
  --rtsp-url rtsp://PC_IP:8554/test \
  --duration-sec 60 \
  --warmup-sec 5 \
  --width 1920 \
  --height 1080 \
  --fps 60
```

## H.265 Variant

Use this only if the board is expected to decode H.265:

```bash
ffmpeg -re \
  -f lavfi -i testsrc2=size=1920x1080:rate=60 \
  -c:v libx265 -preset ultrafast -tune zerolatency \
  -pix_fmt yuv420p -g 60 -b:v 8M \
  -f rtsp rtsp://127.0.0.1:8554/test_h265
```

## Stress Variants

```bash
# 1080p30
ffmpeg -re -f lavfi -i testsrc2=size=1920x1080:rate=30 \
  -c:v libx264 -preset veryfast -tune zerolatency \
  -pix_fmt yuv420p -g 30 -b:v 8M \
  -f rtsp rtsp://127.0.0.1:8554/test_1080p30

# 720p60
ffmpeg -re -f lavfi -i testsrc2=size=1280x720:rate=60 \
  -c:v libx264 -preset veryfast -tune zerolatency \
  -pix_fmt yuv420p -g 60 -b:v 6M \
  -f rtsp rtsp://127.0.0.1:8554/test_720p60
```

## Notes

- Keep codec, bitrate, GOP, resolution, FPS, and RTSP transport consistent between runs.
- Record the PC/server command together with board-side benchmark results.
- Synthetic content is repeatable, but it may not match real camera compression complexity. Re-run the same benchmark when a real camera stream is available.
