#!/usr/bin/env python3
# /// script
# requires-python = ">=3.10"
# dependencies = [
#     "google-genai>=1.0.0",
#     "pillow>=10.0.0",
#     "httpx[socks]",
# ]
# ///
"""
Generate images for Xiaohongshu (小红书) posts using Gemini 3 Pro Image API.

Default: 3:4 portrait, 2K resolution (optimal for 小红书).

Usage:
    uv run generate_image.py --prompt "image description" --filename "output.png" [--resolution 1K|2K|4K] [--api-key KEY]
    uv run generate_image.py --prompt "editing instructions" --filename "output.png" --input-image "input.png"
    uv run generate_image.py --prompt "create meme with these" --filename "out.png" -i "ref1.png" -i "ref2.png"
"""

import argparse
import os
import sys
from pathlib import Path


def get_api_key(provided_key: str | None) -> str | None:
    """Get API key from argument first, then environment."""
    if provided_key:
        return provided_key
    return os.environ.get("GEMINI_API_KEY")


def main():
    parser = argparse.ArgumentParser(
        description="Generate images for Xiaohongshu (小红书) using Gemini 3 Pro Image"
    )
    parser.add_argument(
        "--prompt", "-p",
        required=True,
        help="Image description/prompt"
    )
    parser.add_argument(
        "--filename", "-f",
        required=True,
        help="Output filename (e.g., xhs-cover.png)"
    )
    parser.add_argument(
        "--input-image", "-i",
        action="append",
        help="Input image path(s) for reference/editing. Can be used multiple times: -i img1.png -i img2.png"
    )
    parser.add_argument(
        "--resolution", "-r",
        choices=["1K", "2K", "4K"],
        default="2K",
        help="Output resolution: 1K, 2K (default for XHS), or 4K"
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

    # Load input images if provided
    input_images = []
    output_resolution = args.resolution
    if args.input_image:
        for img_path in args.input_image:
            try:
                img = PILImage.open(img_path)
                input_images.append(img)
                print(f"Loaded input image: {img_path} ({img.size[0]}x{img.size[1]})")
            except Exception as e:
                print(f"Error loading input image {img_path}: {e}", file=sys.stderr)
                sys.exit(1)

        # Auto-detect resolution from the largest input image
        if args.resolution == "2K":  # Default value for XHS
            max_dim = max(max(img.size) for img in input_images)
            if max_dim >= 3000:
                output_resolution = "4K"
            elif max_dim >= 1500:
                output_resolution = "2K"
            else:
                output_resolution = "1K"
            print(f"Auto-detected resolution: {output_resolution}")

    # Build contents (images first if editing, prompt only if generating)
    if input_images:
        contents = [*input_images, args.prompt]
        print(f"Generating with {len(input_images)} reference image(s), resolution {output_resolution}...")
    else:
        contents = args.prompt
        print(f"Generating XHS image (3:4 portrait) with resolution {output_resolution}...")

    try:
        response = client.models.generate_content(
            model="gemini-3-pro-image-preview",
            contents=contents,
            config=types.GenerateContentConfig(
                response_modalities=["TEXT", "IMAGE"],
                image_config=types.ImageConfig(
                    image_size=output_resolution, aspect_ratio="3:4"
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
                target = (1080, 1440)
                requested = "3:4"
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
