"""2.5D Living-Photo Engine: separates FLUX AI images into feathered Foreground PNG + OpenCV-inpainted Background JPG with strict Cutout Quality Guard."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np

from src.utils import get_logger

logger = get_logger("living_photo")


def evaluate_mask_quality(alpha_mask: np.ndarray, min_ratio: float = 0.06, max_ratio: float = 0.78) -> tuple[bool, float]:
    """Cutout Quality Guard: ensure foreground subject occupies 6%..78% of the frame for clean 2.5D parallax."""
    if alpha_mask is None or alpha_mask.size == 0:
        return False, 0.0
    fg_pixels = int(np.count_nonzero(alpha_mask > 128))
    ratio = fg_pixels / float(alpha_mask.size)
    return (min_ratio <= ratio <= max_ratio), round(ratio, 3)


def inpaint_background_from_mask(bgr_img: np.ndarray, alpha_mask: np.ndarray) -> np.ndarray:
    """Fill the hole left behind the foreground subject using OpenCV Telea inpainting."""
    import cv2

    binary = (alpha_mask > 90).astype(np.uint8) * 255
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (21, 21))
    dilated = cv2.dilate(binary, kernel, iterations=1)
    # Work at half resolution for fast, smooth painterly inpainting on GitHub Actions CPU
    h, w = bgr_img.shape[:2]
    small_img = cv2.resize(bgr_img, (max(1, w // 2), max(1, h // 2)), interpolation=cv2.INTER_AREA)
    small_mask = cv2.resize(dilated, (max(1, w // 2), max(1, h // 2)), interpolation=cv2.INTER_NEAREST)
    inpainted_small = cv2.inpaint(small_img, small_mask, 7, cv2.INPAINT_TELEA)
    inpainted_full = cv2.resize(inpainted_small, (w, h), interpolation=cv2.INTER_LINEAR)

    # Blend smoothly only inside the dilated mask region so untouched background stays 100% crisp
    feather = cv2.GaussianBlur(dilated.astype(np.float32) / 255.0, (21, 21), 0)[..., None]
    blended = (inpainted_full.astype(np.float32) * feather + bgr_img.astype(np.float32) * (1.0 - feather))
    return np.clip(blended, 0, 255).astype(np.uint8)


def build_living_photo_layers(scenes: list[dict[str, Any]], art_dir: Path) -> list[dict[str, Any]]:
    """Split each generated FLUX scene image into (bgSrc, fgSrc) for independent 2.5D parallax motion."""
    try:
        import cv2
        from rembg import new_session, remove
    except Exception as exc:
        logger.warning("2.5D cutout libs unavailable (%s); falling back to camera + living atmosphere overlays.", exc)
        return scenes

    try:
        # Lightweight u2netp model (~4MB) — fast on CPU & cached in ~/.u2net
        session = new_session("u2netp")
    except Exception as exc:
        logger.warning("Could not initialize rembg u2netp session (%s); skipping 2.5D split.", exc)
        return scenes

    enriched: list[dict[str, Any]] = []
    ok_count = 0

    for idx, sc in enumerate(scenes):
        copy_sc = dict(sc)
        img_rel = str(sc.get("imageSrc", "")).strip()
        if not img_rel:
            enriched.append(copy_sc)
            continue

        src_path = art_dir / Path(img_rel).name
        if not src_path.exists():
            enriched.append(copy_sc)
            continue

        try:
            raw_bytes = src_path.read_bytes()
            fg_rgba_bytes = remove(raw_bytes, session=session)
            fg_arr = cv2.imdecode(np.frombuffer(fg_rgba_bytes, np.uint8), cv2.IMREAD_UNCHANGED)
            bgr_orig = cv2.imread(str(src_path), cv2.IMREAD_COLOR)

            if fg_arr is None or bgr_orig is None or fg_arr.ndim != 3 or fg_arr.shape[2] != 4:
                enriched.append(copy_sc)
                continue

            alpha = fg_arr[:, :, 3]
            passed, ratio = evaluate_mask_quality(alpha)
            if not passed:
                logger.info("Scene %d Cutout Guard skipped 2.5D (subject ratio=%.2f outside 0.06..0.78) — using full-frame + atmosphere.", idx + 1, ratio)
                enriched.append(copy_sc)
                continue

            # Soften foreground alpha edges slightly so cutout blends naturally
            soft_alpha = cv2.GaussianBlur(alpha, (5, 5), 0)
            fg_arr[:, :, 3] = soft_alpha

            bg_inpainted = inpaint_background_from_mask(bgr_orig, alpha)

            fg_name = f"scene_{idx:02d}_fg.png"
            bg_name = f"scene_{idx:02d}_bg.jpg"
            cv2.imwrite(str(art_dir / fg_name), fg_arr)
            cv2.imwrite(str(art_dir / bg_name), bg_inpainted, [int(cv2.IMWRITE_JPEG_QUALITY), 92])

            copy_sc["fgSrc"] = f"art/{fg_name}"
            copy_sc["bgSrc"] = f"art/{bg_name}"
            copy_sc["has25D"] = True
            ok_count += 1
            logger.info("Scene %d/%d 2.5D Living Photo ready (subject=%.0f%% -> %s + %s)", idx + 1, len(scenes), ratio * 100, fg_name, bg_name)
        except Exception as exc:
            logger.warning("Scene %d 2.5D split failed (%s); keeping full-frame image.", idx + 1, exc)

        enriched.append(copy_sc)

    logger.info("2.5D Living-Photo Engine processed %d/%d scenes with independent FG/BG layers.", ok_count, len(scenes))
    return enriched
