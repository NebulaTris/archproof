"""Thumbnail sizing: keep the aspect ratio, never upscale."""


def fit(width, height, longest):
    if max(width, height) <= longest:
        return width, height
    scale = longest / max(width, height)
    return max(1, round(width * scale)), max(1, round(height * scale))


def plan(width, height, sizes):
    return {size: fit(width, height, size) for size in sizes}
