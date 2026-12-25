"""Minesweeper rules, with no drawing. Cells are (x, y) tuples."""
import random
from collections import deque

PLAYING, WON, LOST = "playing", "won", "lost"


class Board:
    def __init__(self, width, height, axolotl_count, rng=random):
        self.width, self.height = width, height
        self.axolotl_count = axolotl_count
        self.rng = rng
        self.axolotls = set()  # Hidden on the first reveal, so it's always safe
        self.revealed = set()
        self.flags = set()
        self.state = PLAYING

    @property
    def cells(self):
        return [(x, y) for y in range(self.height) for x in range(self.width)]

    @property
    def started(self):
        return bool(self.axolotls)

    @property
    def unflagged_count(self):
        return self.axolotl_count - len(self.flags)

    def neighbors(self, cell):
        x, y = cell
        return [(i, j) for j in range(max(0, y - 1), min(self.height, y + 2))
                for i in range(max(0, x - 1), min(self.width, x + 2)) if (i, j) != cell]

    def count(self, cell):
        """How many axolotls are sleeping next to a cell."""
        return sum(n in self.axolotls for n in self.neighbors(cell))

    def hide_axolotls(self, first):
        """Keep the first cell and its neighbors clear, so it opens an area."""
        safe = {first, *self.neighbors(first)}
        spots = [cell for cell in self.cells if cell not in safe]
        self.axolotls = set(self.rng.sample(spots, self.axolotl_count))

    def toggle_flag(self, cell):
        if self.state == PLAYING and cell not in self.revealed:
            self.flags ^= {cell}

    def reveal(self, cell):
        """Reveal a cell. On a number with all its flags placed, reveal the
        rest of its neighbors instead."""
        if self.state != PLAYING or cell in self.flags:
            return
        if cell not in self.revealed:
            if not self.started:
                self.hide_axolotls(cell)
            self._open([cell])
        else:
            around = self.neighbors(cell)
            if sum(n in self.flags for n in around) == self.count(cell):
                self._open([n for n in around if n not in self.flags])

    def _open(self, cells):
        queue = deque(cells)
        while queue:
            cell = queue.popleft()
            if cell in self.revealed or cell in self.flags:
                continue
            self.revealed.add(cell)
            if cell in self.axolotls:
                self.state = LOST
            elif self.count(cell) == 0:
                queue.extend(self.neighbors(cell))
        safe_count = self.width * self.height - self.axolotl_count
        if self.state == PLAYING and len(self.revealed) == safe_count:
            self.state = WON
            self.flags = set(self.axolotls)
