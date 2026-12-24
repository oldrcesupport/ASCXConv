# ASCXConv

<img src="icon.svg" width="72" alt="ASCXConv">

*Every pixel deserves a character.*

ASCXConv turns photos, logos, and text into terminal art. It runs offline and exports TXT, ANSI, HTML, and PNG.

## Get started

Use Python 3.11 or newer and run these commands from the project directory.

```sh
python -m pip install .
ascx
ascx convert examples/fire.png --mode classic --width 80
ascx convert examples/fire.png --quality high -o art.png
ascx logo logo.png --width 60 -o logo.ansi
ascx show logo.ansi
ascx text "HELLO" --font slant
```

Classic uses an ASCII brightness ramp. Fidelity draws in color using half-blocks (Fast), quadrants (Balanced), or block and Braille masks (High). Use `--color 256`, `--color 16`, or `--color none` for other palettes. [Source image](../examples/fire.png) · [Balanced output](../examples/fidelity-balanced.png)

## Show artwork when CMD opens

For regular Command Prompt windows in your Windows account, preview the AutoRun change, then apply it.

```cmd
ascx startup install examples/fire.png --shell cmd --autorun
ascx startup install examples/fire.png --shell cmd --autorun --apply
ascx startup status
```

Open a new CMD window. ASCXConv uses your account's AutoRun entry and leaves another program's existing entry alone. Remove this hook with `ascx startup uninstall --shell cmd --autorun --apply`, or run `cmd /d` to skip AutoRun for one session.

For a separate Windows Terminal tab, install without `--autorun` and open **ASCXConv CMD**. Use `--shell powershell`, `pwsh`, `bash`, `zsh`, or `fish` for those shells. [Startup preview](../examples/startup-card.png)

[Persian README](../README.md) · [Tests and builds](../CONTRIBUTING.md) · [Benchmarks](benchmarks.md) · [Licenses](references.md)

## Batch and SVG export

```sh
ascx convert examples/fire.png --width 80 -o fire.svg
ascx batch ./images --output-dir ./output --format png --quality high
ascx batch ./images --recursive --format svg --output-dir ./output
ascx batch image1.png image2.jpg --format ansi --output-dir ./output
```

Directories are nonrecursive unless `--recursive` is set. Relative subdirectories are preserved; symlinks and images inside the output directory are skipped. Case-insensitive target-name collisions fail before writing; existing files require `--force`. `--dry-run` plans without writing, `--continue-on-error` attempts remaining images, and `--workers N` permits 1–16 bounded workers (default 1). Errors and the summary use stderr; image plans use stdout. No batch-wide transaction is promised: already finished exports remain if a later file fails.

SVG has standalone XML and vector quadrant/block shapes; text and Braille appearance depends on the viewer's monospace font. It loads no external resources. Invalid XML characters fail export. PNG supports a local TrueType/OpenType `--png-font` for text glyphs; geometry stays 8 pixels wide and is governed by `--cell-aspect`. Inputs have a 24-megapixel limit and PNG/SVG outputs a 30-megapixel limit.

Startup is a dry run unless `--apply` is used. Cache and Terminal/AutoRun edits are compensated on later failure where possible, not genuinely atomic across resources. Concurrent external changes are never overwritten by rollback; failures identify the resource needing manual inspection. Shell-profile backups end in `.ascxconv-*.bak`. UTF-8, BOM-marked UTF-16/UTF-32, and the Windows PowerShell local encoding are supported; undecodable POSIX profile bytes round-trip losslessly.
