import io
import os
import sys
import xml.etree.ElementTree as ET

import pytest
from PIL import Image

from ascxconv.cli import main
from ascxconv.export import svg
from ascxconv.render import Cell


def test_svg_is_standalone_and_escaped(tmp_path):
    data = svg(
        [[Cell('<&"', (255, 0, 0), (1, 2, 3)), Cell("سلام")]],
        (0, 0, 0),
        (255, 255, 255),
        0.5,
    )
    root = ET.fromstring(data)
    assert root.tag.endswith("svg")
    assert root.attrib["width"] == "16"
    assert [item.text for item in root.iter() if item.tag.endswith("text")] == [
        '<&"',
        "سلام",
    ]
    assert "<script" not in data
    assert "&lt;&amp;&quot;" in data
    with pytest.raises(ValueError, match="invalid in XML"):
        svg([[Cell("\x00")]], (0, 0, 0), (255, 255, 255), 0.5)


@pytest.mark.parametrize("format", ["svg", "png", "ansi", "html", "txt"])
def test_batch_matches_single_file(tmp_path, format):
    source = tmp_path / "input"
    source.mkdir()
    Image.new("RGB", (12, 12), "blue").save(source / "one.png")
    destination = tmp_path / "out"
    assert (
        main(
            [
                "batch",
                str(source),
                "--output-dir",
                str(destination),
                "--format",
                format,
                "--width",
                "12",
            ]
        )
        == 0
    )
    standalone = tmp_path / ("single." + format)
    assert (
        main(
            ["convert", str(source / "one.png"), "-o", str(standalone), "--width", "12"]
        )
        == 0
    )
    assert (destination / ("one." + format)).read_bytes() == standalone.read_bytes()


def test_batch_dry_run_and_collisions(tmp_path):
    Image.new("RGB", (8, 8)).save(tmp_path / "x.png")
    Image.new("RGB", (8, 8)).save(tmp_path / "x.jpg")
    out = tmp_path / "out"
    assert main(["batch", str(tmp_path), "--output-dir", str(out), "--dry-run"]) == 1
    assert not out.exists()
    assert (
        main(["batch", str(tmp_path / "x.png"), "--output-dir", str(out), "--dry-run"])
        == 0
    )
    assert not out.exists()
    assert main(["batch", str(tmp_path / "x.png"), "--output-dir", str(out)]) == 0
    assert main(["batch", str(tmp_path / "x.png"), "--output-dir", str(out)]) == 1
    assert (
        main(["batch", str(tmp_path / "x.png"), "--output-dir", str(out), "--force"])
        == 0
    )


def test_batch_recursive_skips_output_and_symlink(tmp_path):
    source = tmp_path / "images"
    nested = source / "sub"
    nested.mkdir(parents=True)
    Image.new("RGB", (8, 8)).save(nested / "x.png")
    (source / "loop").symlink_to(source, target_is_directory=True)
    out = source / "out"
    args = [
        "batch",
        str(source),
        "--recursive",
        "--output-dir",
        str(out),
        "--format",
        "svg",
    ]
    assert main(args) == 0
    assert (out / "sub" / "x.svg").exists()
    assert main([*args, "--force"]) == 0
    assert len(list(out.rglob("*.svg"))) == 1


def test_batch_rejects_symlinked_output_parent(tmp_path):
    source = tmp_path / "images"
    nested = source / "sub"
    nested.mkdir(parents=True)
    Image.new("RGB", (8, 8)).save(nested / "x.png")
    output = tmp_path / "output"
    output.mkdir()
    external = tmp_path / "external"
    external.mkdir()
    (output / "sub").symlink_to(external, target_is_directory=True)
    assert (
        main(
            [
                "batch",
                str(source),
                "--recursive",
                "--output-dir",
                str(output),
                "--format",
                "svg",
                "--force",
            ]
        )
        == 1
    )
    assert not (external / "x.svg").exists()


def test_batch_continue_on_error(tmp_path):
    (tmp_path / "bad.png").write_bytes(b"not an image")
    Image.new("RGB", (8, 8)).save(tmp_path / "ok.png")
    out = tmp_path / "out"
    assert (
        main(["batch", str(tmp_path), "--output-dir", str(out), "--continue-on-error"])
        == 1
    )
    assert (out / "ok.png").exists()


def test_svg_quadrant_uses_vector_geometry():
    data = svg([[Cell("▘", (255, 0, 0))]], (0, 0, 0), (255, 255, 255), 0.5)
    element = ET.fromstring(data)
    rects = [item for item in element.iter() if item.tag.endswith("rect")]
    assert len(rects) == 2
    assert rects[-1].attrib["width"] == "4"
    assert rects[-1].attrib["height"] == "8"
    assert not any(item.tag.endswith("text") for item in element.iter())


def test_batch_parallel_matches_sequential(tmp_path):
    source = tmp_path / "input"
    source.mkdir()
    for index in range(4):
        Image.new("RGB", (12, 12), (index * 40, 20, 30)).save(source / f"{index}.png")
    first = tmp_path / "single"
    second = tmp_path / "parallel"
    assert (
        main(["batch", str(source), "--output-dir", str(first), "--format", "ansi"])
        == 0
    )
    assert (
        main(
            [
                "batch",
                str(source),
                "--output-dir",
                str(second),
                "--format",
                "ansi",
                "--workers",
                "2",
            ]
        )
        == 0
    )
    assert [(p.name, p.read_bytes()) for p in sorted(first.iterdir())] == [
        (p.name, p.read_bytes()) for p in sorted(second.iterdir())
    ]


def test_png_geometry_and_optional_font(tmp_path, monkeypatch):
    from PIL import ImageFont

    from ascxconv.export import raster

    drawing = [[Cell("A"), Cell("▘")], [Cell("█", (255, 0, 0))]]
    assert raster(drawing, (0, 0, 0), (255, 255, 255), 0.5).size == (16, 32)
    default_font = ImageFont.load_default(size=12)
    seen = []

    def font(path, size):
        seen.append((path, size))
        return default_font

    monkeypatch.setattr(ImageFont, "truetype", font)
    assert raster(
        drawing, (0, 0, 0), (255, 255, 255), 0.5, tmp_path / "fake.ttf"
    ).size == (16, 32)
    assert seen == [(str(tmp_path / "fake.ttf"), 12)]


def test_png_font_requires_png_file(tmp_path):
    source = tmp_path / "input.png"
    Image.new("RGB", (8, 8)).save(source)
    font = tmp_path / "font.ttf"
    assert main(["convert", str(source), "--png-font", str(font)]) == 1
    assert (
        main(
            [
                "convert",
                str(source),
                "-o",
                str(tmp_path / "out.svg"),
                "--png-font",
                str(font),
            ]
        )
        == 1
    )
    assert main(["startup", "preview", str(source), "--png-font", str(font)]) == 1
    assert (
        main(
            [
                "startup",
                "preview",
                str(source),
                "-o",
                str(tmp_path / "out.svg"),
                "--png-font",
                str(font),
            ]
        )
        == 1
    )


def test_batch_dry_run_validates_render_options(tmp_path):
    source = tmp_path / "x.png"
    Image.new("RGB", (8, 8)).save(source)
    output = tmp_path / "out"
    assert (
        main(
            [
                "batch",
                str(source),
                "--output-dir",
                str(output),
                "--dry-run",
                "--width",
                "0",
            ]
        )
        == 1
    )
    assert (
        main(
            [
                "batch",
                str(source),
                "--output-dir",
                str(output),
                "--dry-run",
                "--background",
                "bad",
            ]
        )
        == 1
    )
    assert not output.exists()


@pytest.mark.skipif(
    os.name == "nt", reason="Windows rejects control characters in filenames"
)
def test_batch_escapes_untrusted_filenames(tmp_path, capsys):
    source = tmp_path / "unsafe\x1b[2J.png"
    Image.new("RGB", (8, 8)).save(source)
    output = tmp_path / "out"
    assert main(["batch", str(source), "--output-dir", str(output), "--dry-run"]) == 0
    out = capsys.readouterr()
    assert "\x1b" not in out.out + out.err
    assert "\\x1b" in out.out
    source.write_bytes(b"not an image")
    assert main(["batch", str(source), "--output-dir", str(output)]) == 1
    out = capsys.readouterr()
    assert "\x1b" not in out.out + out.err
    assert "\\x1b" in out.err


def test_batch_rejects_output_that_overwrites_another_input(tmp_path):
    source = tmp_path / "images" / "sub"
    source.mkdir(parents=True)
    Image.new("RGB", (8, 8), "red").save(source / "a.jpg")
    out = tmp_path / "out"
    (out / "sub").mkdir(parents=True)
    later_input = out / "sub" / "a.png"
    Image.new("RGB", (8, 8), "blue").save(later_input)
    original = later_input.read_bytes()
    assert (
        main(
            [
                "batch",
                str(source.parent),
                str(later_input),
                "--recursive",
                "--output-dir",
                str(out),
                "--force",
            ]
        )
        == 1
    )
    assert later_input.read_bytes() == original
    assert not (out / "a.png").exists()


def test_batch_detects_aliased_output_directories(tmp_path):
    source = tmp_path / "images"
    for name in ("sub", "alias"):
        nested = source / name
        nested.mkdir(parents=True)
        Image.new("RGB", (8, 8), "red").save(nested / "a.jpg")
    out = tmp_path / "out"
    (out / "sub").mkdir(parents=True)
    (out / "alias").symlink_to(out / "sub", target_is_directory=True)
    assert (
        main(["batch", str(source), "--recursive", "--output-dir", str(out), "--force"])
        == 1
    )
    assert not (out / "sub" / "a.png").exists()


def test_batch_continue_on_existing_output(tmp_path, capsys):
    source = tmp_path / "images"
    source.mkdir()
    for name in ("a", "b"):
        Image.new("RGB", (8, 8)).save(source / f"{name}.png")
    output = tmp_path / "out"
    output.mkdir()
    existing = output / "a.svg"
    existing.write_bytes(b"original")
    args = ["batch", str(source), "--output-dir", str(output), "--format", "svg"]
    assert main([*args, "--continue-on-error"]) == 1
    assert existing.read_bytes() == b"original"
    assert (output / "b.svg").exists()
    assert "1 succeeded, 1 failed" in capsys.readouterr().err


def test_batch_accepts_pillow_jpeg_extensions(tmp_path):
    source = tmp_path / "images"
    source.mkdir()
    for name in ("a.jfif", "b.jpe"):
        Image.new("RGB", (8, 8), "red").save(source / name, format="JPEG")
    output = tmp_path / "out"
    assert main(["batch", str(source), "--output-dir", str(output)]) == 0
    assert {path.name for path in output.iterdir()} == {"a.png", "b.png"}
    explicit = tmp_path / "explicit"
    assert main(["batch", str(source / "a.jfif"), "--output-dir", str(explicit)]) == 0
    assert (explicit / "a.png").exists()


def test_png_vector_cells_keep_backgrounds_without_redundant_draw():
    from ascxconv.export import raster

    red = (255, 0, 0)
    blue = (0, 0, 255)
    green = (0, 255, 0)
    image = raster(
        [[Cell("█", red, blue), Cell("▘", red, blue), Cell(" ", bg=green)]],
        (0, 0, 0),
        (255, 255, 255),
    )
    assert image.size == (24, 16)
    for pos, color in [
        ((0, 0), red),
        ((7, 15), red),
        ((8, 0), red),
        ((15, 15), blue),
        ((16, 0), green),
        ((23, 15), green),
    ]:
        assert image.getpixel(pos) == color


def test_batch_prints_unicode_filenames_readably(tmp_path, capsys):
    source = tmp_path / "سلام.png"
    Image.new("RGB", (8, 8)).save(source)
    assert (
        main(["batch", str(source), "--output-dir", str(tmp_path / "out"), "--dry-run"])
        == 0
    )
    assert "سلام.png" in capsys.readouterr().out


def test_batch_escapes_filenames_for_ascii_output(tmp_path, monkeypatch):
    source = tmp_path / "سلام.png"
    Image.new("RGB", (8, 8)).save(source)
    stdout_bytes = io.BytesIO()
    stderr_bytes = io.BytesIO()
    stdout = io.TextIOWrapper(stdout_bytes, encoding="ascii", errors="strict")
    stderr = io.TextIOWrapper(stderr_bytes, encoding="ascii", errors="strict")
    with monkeypatch.context() as patch:
        patch.setattr(sys, "stdout", stdout)
        patch.setattr(sys, "stderr", stderr)
        result = main(["batch", str(source), "--output-dir", str(tmp_path / "out")])
        stdout.flush()
        stderr.flush()
    assert result == 0
    assert (tmp_path / "out" / "سلام.png").exists()
    assert b"\\u0633" in stdout_bytes.getvalue()
    source.write_bytes(b"invalid")
    with monkeypatch.context() as patch:
        patch.setattr(sys, "stdout", stdout)
        patch.setattr(sys, "stderr", stderr)
        result = main(
            ["batch", str(source), "--output-dir", str(tmp_path / "out"), "--force"]
        )
        stderr.flush()
    assert result == 1
    assert b"\\u0633" in stderr_bytes.getvalue()
