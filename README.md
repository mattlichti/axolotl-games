# Axolotl Games

Small axolotl-themed arcade games made with pygame: Snake, Minesweeper and Pinball.

## Play

With [uv](https://docs.astral.sh/uv/) installed:

```bash
uv run menu.py
```

Press C in the menu for Christmas mode, or F for full screen.

Each game also runs on its own, with optional `--christmas` and `--fullscreen` flags:

```bash
uv run snake/main.py --christmas
```

## Test

```bash
uv run pytest
```
