"""Reproducible synthetic rendering/export probes; run from the project root."""

import tracemalloc
from statistics import median
from time import perf_counter

import numpy as np
from PIL import Image

from ascxconv.export import html, ink_for, svg
from ascxconv.render.fidelity import render

WIDTH, HEIGHT = 80, 40
BG = (0, 0, 0)


def inputs():
    rng = np.random.default_rng(42)
    h, w = HEIGHT * 8, WIDTH * 4
    solid = np.empty((h, w, 4), dtype=np.uint8)
    solid[:] = (200, 45, 30, 255)
    gradient = solid.copy()
    gradient[:, :, :3] = np.broadcast_to(
        np.linspace(0, 255, w, dtype=np.uint8)[None, :, None], (h, w, 3)
    )
    noise = rng.integers(0, 256, (h, w, 4), dtype=np.uint8)
    noise[:, :, 3] = 255
    sparse = solid.copy()
    sparse[:, :, 3] = 0
    sparse[::16, ::8, 3] = 255
    checker = solid.copy()
    checker[::2, ::2, :3] = 255
    return {
        "solid": solid,
        "gradient": gradient,
        "noise": noise,
        "sparse": sparse,
        "checker": checker,
    }


def measure(function):
    function()
    times = []
    for _ in range(7):
        start = perf_counter()
        function()
        times.append((perf_counter() - start) * 1000)
    tracemalloc.start()
    function()
    _, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    return median(times), max(times), peak / 2**20


def main():
    print(
        "| Input | Quality | Median ms | Max of 7 ms | Cells/s | Peak MiB | HTML bytes | SVG bytes |"
    )
    print("| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |")
    for name, array in inputs().items():
        image = Image.fromarray(array)
        for quality in ("balanced", "high"):

            def draw(image=image, quality=quality):
                return render(image, (WIDTH, HEIGHT), BG, quality=quality)

            elapsed, tail, peak = measure(draw)
            drawing = draw()
            ink = ink_for(BG)
            html_bytes = len(html(drawing, BG, ink, 0.5).encode())
            svg_bytes = len(svg(drawing, BG, ink, 0.5).encode())
            print(
                f"| {name} | {quality} | {elapsed:.2f} | {tail:.2f} | "
                f"{WIDTH * HEIGHT * 1000 / elapsed:.0f} | {peak:.2f} | "
                f"{html_bytes} | {svg_bytes} |"
            )


if __name__ == "__main__":
    main()
