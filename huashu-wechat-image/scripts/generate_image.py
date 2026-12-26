#!/usr/bin/env python3
# /// script
# requires-python = ">=3.10"
# dependencies = [
#     "google-genai>=1.0.0",
#     "pillow>=10.0.0",
# ]
# ///
"""
Generate images for WeChat Official Account (公众号) articles using Gemini 3 Pro Image API.

Supports multiple aspect ratios:
  --aspect cover    → 2.35:1 (1800x766, 头条封面)
  --aspect wide     → 16:9 (1920x1080, 正文宽图)
  --aspect standard → 4:3 (1440x1080, 正文方图)
  --aspect square   → 1:1 (1080x1080, 方图)

Default: 2K resolution.

Usage:
    uv run generate_image.py --prompt "description" --filename "output.png" [--aspect cover|wide|standard|square] [--resolution 1K|2K|4K]
    uv run generate_image.py --prompt "edit instructions" --filename "output.png" --input-image "input.png"
"""

import argparse
import os
import sys
from pathlib import Path

# Aspect ratio presets for WeChat
ASPECT_PRESETS = {
    "cover": {"ratio": "2.35:1", "pixels": "1800x766", "desc": "头条封面 ultra-wide landscape"},
    "wide": {"ratio": "16:9", "pixels": "1920x1080", "desc": "正文宽图 landscape"},
    "standard": {"ratio": "4:3", "pixels": "1440x1080", "desc": "正文方图 landscape"},
    "square": {"ratio": "1:1", "pixels": "1080x1080", "desc": "方图"},
}


def get_api_key(provided_key: str | None) -> str | None:
    """Get API key from argument first, then environment."""
    if provided_key:
        return provided_key
    return os.environ.get("GEMINI_API_KEY")


def main():
    parser = argparse.ArgumentParser(
        description="Generate images for WeChat (公众号) using Gemini 3 Pro Image"
    )
    parser.add_argument(
        "--prompt", "-p",
        required=True,
        help="Image description/prompt"
    )
    parser.add_argument(
        "--filename", "-f",
        required=True,
        help="Output filename (e.g., wechat-cover.png)"
    )
    parser.add_argument(
        "--input-image", "-i",
        help="Optional input image path for editing/modification"
    )
    parser.add_argument(
        "--aspect", "-a",
        choices=["cover", "wide", "standard", "square"],
        default="wide",
        help="Aspect ratio preset: cover (2.35:1), wide (16:9, default), standard (4:3), square (1:1)"
    )
    parser.add_argument(
        "--resolution", "-r",
        choices=["1K", "2K", "4K"],
        default="2K",
        help="Output resolution: 1K, 2K (default), or 4K"
    )
    parser.add_argument(
        "--api-key", "-k",
        help="Gemini API key (overrides GEMINI_API_KEY env var)"
    )

    args = parser.parse_args()

    # Get API key
    api_key = get_api_key(args.api_key)
    if not api_key:
        print("Error: No API key provided.", file=sys.stderr)
        print("Please either:", file=sys.stderr)
        print("  1. Provide --api-key argument", file=sys.stderr)
        print("  2. Set GEMINI_API_KEY environment variable", file=sys.stderr)
        sys.exit(1)

    # Import here after checking API key to avoid slow import on error
    from google import genai
    from google.genai import types
    from PIL import Image as PILImage

    # Initialise client (GEMINI_BASE_URL overrides the official endpoint, e.g. for a proxy)
    base_url = os.environ.get("GEMINI_BASE_URL")
    if base_url:
        client = genai.Client(api_key=api_key, http_options=types.HttpOptions(base_url=base_url))
    else:
        client = genai.Client(api_key=api_key)

    # Set up output path
    output_path = Path(args.filename)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    # Get aspect ratio info
    aspect = ASPECT_PRESETS[args.aspect]

    # Load input image if provided
    input_image = None
    output_resolution = args.resolution
    if args.input_image:
        try:
            input_image = PILImage.open(args.input_image)
            print(f"Loaded input image: {args.input_image}")

            if args.resolution == "2K":  # Default value
                width, height = input_image.size
                max_dim = max(width, height)
                if max_dim >= 3000:
                    output_resolution = "4K"
                elif max_dim >= 1500:
                    output_resolution = "2K"
                else:
                    output_resolution = "1K"
                print(f"Auto-detected resolution: {output_resolution} (from input {width}x{height})")
        except Exception as e:
            print(f"Error loading input image: {e}", file=sys.stderr)
            sys.exit(1)

    # Build contents (image first if editing, prompt only if generating)
    if input_image:
        contents = [input_image, args.prompt]
        print(f"Editing image with resolution {output_resolution}...")
    else:
        contents = args.prompt
        print(f"Generating WeChat image ({aspect['desc']}, {aspect['ratio']}) with resolution {output_resolution}...")

    try:
        response = client.models.generate_content(
            model="gemini-3-pro-image-preview",
            contents=contents,
            config=types.GenerateContentConfig(
                response_modalities=["TEXT", "IMAGE"],
                image_config=types.ImageConfig(
                    image_size=output_resolution, aspect_ratio=("21:9" if args.aspect == "cover" else aspect["ratio"])
                )
            )
        )

        # Process response and convert to PNG
        image_saved = False
        for part in response.parts:
            if part.text is not None:
                print(f"Model response: {part.text}")
            elif part.inline_data is not None:
                from io import BytesIO

                image_data = part.inline_data.data
                if isinstance(image_data, str):
                    import base64
                    image_data = base64.b64decode(image_data)

                image = PILImage.open(BytesIO(image_data))

                from PIL import ImageOps
                target = tuple(map(int, aspect["pixels"].split("x")))
                requested = ("21:9" if args.aspect == "cover" else aspect["ratio"])
                rw, rh = map(float, requested.split(":"))
                image = ImageOps.exif_transpose(image)
                if abs(image.width / image.height / (rw / rh) - 1) > 0.03:
                    pending = output_path.with_name(output_path.stem + ".pending.png")
                    image.save(pending, "PNG")
                    raise SystemExit(f"比例不合格，已保留待修稿 {pending}，未交付或重试")
                image = ImageOps.fit(image, target, method=PILImage.Resampling.LANCZOS)
                if image.mode == "RGBA":
                    rgb = PILImage.new("RGB", image.size, "white")
                    rgb.paste(image, mask=image.getchannel("A"))
                    image = rgb
                image.convert("RGB").save(output_path, "PNG")
                with PILImage.open(output_path) as checked:
                    checked.load()
                    if checked.size != target:
                        raise SystemExit("保存后尺寸核验失败")
                print(f"Image saved: {output_path.resolve()} ({target[0]}x{target[1]})")
                image_saved = True
                break
        if not image_saved:
            raise SystemExit("未返回图像")

    except Exception as e:
        print(f"Error generating image: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
