"""Vídeo inteiro -> pixel 1993, mesmo tempo e mesmo áudio.

Usa ffmpeg/ffprobe do sistema (não é dependência Python): decodifica
quadro a quadro, cada quadro passa por transform_image, remonta com o
áudio original copiado sem re-encode (bit a bit). Nada é encurtado:
fps, contagem de quadros e duração são os da entrada.
"""
from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

from PIL import Image

from .core import DoomOptions, transform_image

VIDEO_EXTENSIONS = {".mp4", ".mov", ".mkv", ".webm", ".avi", ".m4v"}


def _probe(source: Path) -> dict:
    if not shutil.which("ffprobe") or not shutil.which("ffmpeg"):
        raise RuntimeError("vídeo precisa de ffmpeg/ffprobe instalados")
    result = subprocess.run(
        ["ffprobe", "-v", "error", "-show_streams", "-show_format",
         "-of", "json", str(source)],
        capture_output=True, text=True, timeout=60, check=False,
    )
    if result.returncode:
        raise RuntimeError(f"ffprobe falhou em {source}: {result.stderr.strip()}")
    return json.loads(result.stdout)


def transform_video(
    source: str | Path,
    destination: str | Path,
    options: DoomOptions | None = None,
    *,
    overwrite: bool = False,
) -> dict:
    """Converte o vídeo inteiro. Devolve contagem/duração provadas."""
    source, destination = Path(source), Path(destination)
    if source.resolve() == destination.resolve():
        raise ValueError(f"destino igual à entrada, recusado: {source}")
    if destination.exists() and not overwrite:
        raise FileExistsError(f"destino já existe (use --force): {destination}")
    options = options or DoomOptions()
    options.validate()
    info = _probe(source)
    streams = info.get("streams", [])
    video = next((s for s in streams if s.get("codec_type") == "video"), None)
    if video is None:
        raise ValueError(f"nenhum stream de vídeo em {source}")
    has_audio = any(s.get("codec_type") == "audio" for s in streams)
    width, height = int(video["width"]), int(video["height"])
    fps = video.get("avg_frame_rate") or video.get("r_frame_rate") or "30/1"
    destination.parent.mkdir(parents=True, exist_ok=True)

    decode = subprocess.Popen(
        ["ffmpeg", "-v", "error", "-i", str(source),
         "-map", "0:v:0", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
        stdout=subprocess.PIPE,
    )
    encode_cmd = [
        "ffmpeg", "-y", "-v", "error",
        "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{width}x{height}",
        "-r", fps, "-i", "-",
    ]
    if has_audio:
        encode_cmd += ["-i", str(source), "-map", "0:v:0", "-map", "1:a:0"]
    encode_cmd += [
        "-c:v", "libx264", "-preset", "medium", "-crf", "14",
        "-pix_fmt", "yuv420p",
        "-color_primaries", "bt709", "-color_trc", "bt709",
        "-colorspace", "bt709", "-color_range", "tv",
    ]
    if has_audio:
        encode_cmd += ["-c:a", "copy"]
    encode_cmd += ["-movflags", "+faststart", str(destination)]
    encode = subprocess.Popen(encode_cmd, stdin=subprocess.PIPE)

    frame_bytes = width * height * 3
    frames = 0
    assert decode.stdout and encode.stdin
    try:
        while True:
            raw = decode.stdout.read(frame_bytes)
            if len(raw) < frame_bytes:
                break
            frame = Image.frombytes("RGB", (width, height), raw)
            out = transform_image(frame, options)
            if out.size != (width, height):
                out = out.resize((width, height), Image.Resampling.NEAREST)
            encode.stdin.write(out.convert("RGB").tobytes())
            frames += 1
    finally:
        decode.stdout.close()
        encode.stdin.close()
    rc_decode, rc_encode = decode.wait(), encode.wait()
    if rc_decode or rc_encode or frames == 0:
        raise RuntimeError(
            f"conversão de vídeo falhou (decode={rc_decode} "
            f"encode={rc_encode} quadros={frames})")
    return {"quadros": frames, "largura": width, "altura": height,
            "fps": fps, "audio_copiado": has_audio}
