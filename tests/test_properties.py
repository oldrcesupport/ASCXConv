"""Deterministic property tests; no user's shell configuration is touched."""

from pathlib import Path
from tempfile import TemporaryDirectory

from hypothesis import given, settings
from hypothesis import strategies as st

from ascxconv.render import Cell
from ascxconv.render.ansi import serialize, validate
from ascxconv.render.glyphs import QUADRANTS
from ascxconv.startup.manager import profile_change, update_profile


@settings(max_examples=50, deadline=None)
@given(st.lists(st.lists(st.sampled_from(" .#@█<>&سلام"), max_size=12), max_size=5))
def test_serialization_preserves_plain_cells(rows):
    drawing = [[Cell(char) for char in row] for row in rows]
    plain = serialize(drawing, "none")
    assert validate(plain)[1] == plain
    assert validate(serialize(drawing, "truecolor"))[1] == plain


@settings(max_examples=35, deadline=None)
@given(
    st.text(alphabet="abc سلام🐈", max_size=45),
    st.sampled_from(["\n", "\r\n"]),
    st.booleans(),
)
def test_profile_install_remove_preserves_bytes(text, newline, trailing):
    original = text.replace(" ", newline) + (newline if trailing else "")
    with TemporaryDirectory() as directory:
        path = Path(directory) / "shellrc"
        path.write_bytes(original.encode())
        update_profile(profile_change(path, "# hook"), True, report=False)
        update_profile(profile_change(path, None), True, report=False)
        assert path.read_bytes() == original.encode()


@settings(max_examples=120, deadline=None)
@given(st.binary(max_size=128))
def test_malformed_terminal_bytes_never_pass_through(data):
    try:
        styled, plain = validate(data.decode("latin-1"))
    except ValueError:
        return
    assert "\x1b" not in plain
    assert styled == plain or "\x1b[" in styled


@settings(max_examples=70, deadline=None)
@given(st.text(max_size=20))
def test_svg_xml_text_is_escaped_or_rejected(text):
    import xml.etree.ElementTree as ET

    from ascxconv.export import svg

    try:
        output = svg([[Cell(text)]], (0, 0, 0), (255, 255, 255), 0.5)
    except ValueError as exc:
        assert "invalid in XML" in str(exc)
        return
    element = ET.fromstring(output)
    if len(text) == 1 and (text in QUADRANTS[1:] or text == "▎"):
        assert sum(item.tag.endswith("rect") for item in element.iter()) >= 2
    elif text != " ":
        node = next(item for item in element.iter() if item.tag.endswith("text"))
        assert node.text == text or (not text and node.text is None)


@settings(max_examples=70, deadline=None)
@given(st.binary(max_size=96))
def test_unix_profile_byte_roundtrip(data):
    if data.startswith((b"\xff\xfe", b"\xfe\xff", b"\x00\x00\xfe\xff")):
        return
    with TemporaryDirectory() as directory:
        path = Path(directory) / "shellrc"
        path.write_bytes(data)
        update_profile(profile_change(path, "# hook"), True, report=False)
        update_profile(profile_change(path, None), True, report=False)
        assert path.read_bytes() == data
