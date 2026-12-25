"""Axolotl Minesweeper: clear the lily pads without waking the axolotls."""
import math
import random
import sys
from pathlib import Path

import pygame

from board import LOST, PLAYING, WON, Board

sys.path.append(str(Path(__file__).resolve().parent.parent))
from shared import (ASLEEP, AWAKE, CHRISTMAS, HAPPY, INK, PAD_DARK, PRESENT_COLORS, SKINS,
                    WHITE, Snow, draw_face, draw_lights, draw_pad, draw_present, make_sprite,
                    mix)

pygame.init()

FPS = 60
HUD_HEIGHT = 104

# Columns, rows, axolotls, cell size in pixels
LEVELS = {"Easy": (9, 9, 10, 60), "Medium": (16, 16, 40, 40), "Hard": (30, 16, 99, 36)}

NAVY = (14, 28, 62)
TAB = (30, 50, 92)
ACCENT = (255, 120, 156)
TITLE_COLOR = (255, 200, 215)
WATER_TOP, WATER_BOTTOM = (28, 104, 136), (14, 60, 104)
if CHRISTMAS:
    WATER_TOP, WATER_BOTTOM = (44, 74, 128), (18, 30, 76)
NUMBER_COLORS = [None, (150, 220, 255), (150, 240, 160), (255, 150, 150), (214, 180, 255),
                 (255, 206, 110), (120, 240, 226), (255, 170, 220), (255, 255, 255)]

PAD_FRAMES = 8  # Steps in the animation of a lily pad shrinking away
PAD_TIME = 0.16
RIPPLE = 0.035  # Animation delay per cell of distance from the click

clock = pygame.time.Clock()
FONT_NAMES = "arialroundedmtbold,verdana,dejavusans"  # Falls back to pygame's own
font = pygame.font.SysFont(FONT_NAMES, 24)
small_font = pygame.font.SysFont(FONT_NAMES, 17)


# --- Sprites -----------------------------------------------------------------

def draw_flower(surface, size):
    """The flag: a pink water lily."""
    for count, reach, width, color, turn in (
            (8, 0.34, 0.11, (236, 96, 146), 0.0), (8, 0.27, 0.09, (255, 158, 190), 0.39),
            (6, 0.17, 0.07, (255, 222, 234), 0.0)):
        for i in range(count):
            angle = turn + i * math.tau / count
            dx, dy = math.cos(angle), math.sin(angle)
            petal = []
            for k in range(24):
                a = k * math.tau / 24
                along = reach * (0.5 + 0.5 * math.cos(a))
                side = width * math.sin(a)
                petal.append((size * (0.5 + dx * along - dy * side),
                              size * (0.5 + dy * along + dx * side)))
            pygame.draw.polygon(surface, color, petal)
            pygame.draw.polygon(surface, (196, 62, 112), petal, max(1, int(size * 0.008)))
    pygame.draw.circle(surface, (255, 206, 84), (size / 2, size / 2), size * 0.075)


def draw_star(surface, size):
    """The flag in Christmas mode: a gold star."""
    for color, scale in (((112, 58, 12), 0.45), ((255, 206, 64), 0.36), ((255, 236, 150), 0.18)):
        points = []
        for i in range(10):
            angle = -math.pi / 2 + i * math.pi / 5
            radius = size * scale * (0.5 if i % 2 else 1)
            points.append((size * 0.5 + math.cos(angle) * radius,
                           size * 0.52 + math.sin(angle) * radius))
        pygame.draw.polygon(surface, color, points)


def draw_cross(surface, size):
    for color, width in ((WHITE, 0.17), ((214, 40, 60), 0.10)):
        for a, b in (((0.25, 0.25), (0.75, 0.75)), ((0.75, 0.25), (0.25, 0.75))):
            start, end = [(p[0] * size, p[1] * size) for p in (a, b)]
            for i in range(41):
                point = pygame.Vector2(start).lerp(end, i / 40)
                pygame.draw.circle(surface, color, point, size * width / 2)


def make_background(columns, rows, cell):
    width, height = columns * cell, rows * cell
    surface = pygame.Surface((width, height))
    for y in range(height):
        pygame.draw.line(surface, mix(WATER_TOP, WATER_BOTTOM, y / height), (0, y), (width, y))
    overlay = pygame.Surface((width, height), pygame.SRCALPHA)
    for x in range(columns):
        for y in range(rows):
            if (x + y) % 2:
                pygame.draw.rect(overlay, (255, 255, 255, 14), (x * cell, y * cell, cell, cell))
    surface.blit(overlay, (0, 0))
    return surface


class Sprites:
    """Everything that depends on the cell size."""

    def __init__(self, columns, rows, cell):
        self.background = make_background(columns, rows, cell)
        if CHRISTMAS:
            covers = [make_sprite(cell, color, lambda s, size: draw_present(s, size, color))
                      for color in PRESENT_COLORS[:2]]
            self.flag = make_sprite(cell, (112, 58, 12), draw_star)
        else:
            covers = [make_sprite(cell, PAD_DARK, draw_pad)]
            self.flag = make_sprite(cell, (196, 62, 112), draw_flower)
        # For each kind of cover, the frames of it shrinking away
        self.covers = [[pygame.transform.smoothscale(
            cover, [max(1, round(cell * (1 - i / PAD_FRAMES)))] * 2) for i in range(PAD_FRAMES)]
            for cover in covers]
        self.hover_covers = [cover.copy() for cover in covers]
        for cover in self.hover_covers:
            cover.fill((26, 26, 26, 0), special_flags=pygame.BLEND_RGBA_ADD)
        self.cross = make_sprite(cell, WHITE, draw_cross)
        self.faces = [{mood: make_sprite(cell, skin["dark"],
                                         lambda s, size: draw_face(s, size, skin, mood))
                       for mood in (ASLEEP, AWAKE, HAPPY)} for skin in SKINS]
        number_font = pygame.font.SysFont(FONT_NAMES, int(cell * 0.58))
        self.numbers = [None] + [number_font.render(str(n), True, NUMBER_COLORS[n])
                                 for n in range(1, 9)]
        self.z_font = pygame.font.SysFont(FONT_NAMES, max(11, int(cell * 0.28)))
        self.z = self.z_font.render("z", True, WHITE)


# --- Game --------------------------------------------------------------------

class Game:
    def __init__(self):
        self.now = 0.0
        self.fullscreen = False
        self.buttons = {mood: make_sprite(60, SKINS[0]["dark"],
                                          lambda s, size: draw_face(s, size, SKINS[0], mood))
                        for mood in (ASLEEP, AWAKE, HAPPY)}
        self.set_level("Easy")

    def set_level(self, level):
        self.level = level
        self.columns, self.rows, self.count, self.cell = LEVELS[level]
        self.size = (self.columns * self.cell, self.rows * self.cell + HUD_HEIGHT)
        self.open_window()
        self.screen = pygame.Surface(self.size)
        self.sprites = Sprites(self.columns, self.rows, self.cell)
        middle = self.size[0] // 2
        self.face_rect = pygame.Rect(0, 0, 60, 60)
        self.face_rect.center = (middle, 34)
        self.tabs = {name: pygame.Rect(middle - 150 + i * 102, 70, 96, 26)
                     for i, name in enumerate(LEVELS)}
        self.snow = Snow(*self.size) if CHRISTMAS else None
        self.restart()

    def open_window(self):
        if self.fullscreen:
            self.window = pygame.display.set_mode((0, 0), pygame.FULLSCREEN)
        else:
            self.window = pygame.display.set_mode(self.size)
        pygame.display.set_caption("Axolotl Minesweeper (right-click or Space to flag)")

    def set_fullscreen(self, enabled):
        self.fullscreen = enabled
        self.open_window()

    def restart(self):
        self.board = Board(self.columns, self.rows, self.count)
        self.skins = {cell: random.randrange(len(SKINS)) for cell in self.board.cells}
        self.elapsed = 0.0
        self.opened_at = {}  # When each cell's pad starts to shrink
        self.woken_at = {}  # When each axolotl wakes up, after a loss

    # The scene is scaled to fit the window and centered in it
    def view(self):
        width, height = self.window.get_size()
        scale = min(width / self.size[0], height / self.size[1])
        rect = pygame.Rect(0, 0, round(self.size[0] * scale), round(self.size[1] * scale))
        rect.center = (width // 2, height // 2)
        return rect, scale

    def to_scene(self, pos):
        rect, scale = self.view()
        return (pos[0] - rect.x) / scale, (pos[1] - rect.y) / scale

    def cell_at(self, point):
        x = math.floor(point[0] / self.cell)
        y = math.floor((point[1] - HUD_HEIGHT) / self.cell)
        return (x, y) if 0 <= x < self.columns and 0 <= y < self.rows else None

    def reveal(self, cell):
        before = set(self.board.revealed)
        self.board.reveal(cell)
        for new in self.board.revealed - before:
            self.opened_at[new] = self.now + math.dist(cell, new) * RIPPLE
        if self.board.state == LOST and not self.woken_at:
            for axolotl in self.board.axolotls:
                self.woken_at[axolotl] = self.now + math.dist(cell, axolotl) * RIPPLE * 3

    def handle_click(self, pos, flagging):
        point = self.to_scene(pos)
        if self.face_rect.collidepoint(point):
            self.restart()
            return
        for name, rect in self.tabs.items():
            if rect.collidepoint(point):
                self.set_level(name)
                return
        cell = self.cell_at(point)
        if cell and flagging:
            self.board.toggle_flag(cell)
        elif cell:
            self.reveal(cell)

    def handle_key(self, key):
        if key == pygame.K_f:
            self.set_fullscreen(not self.fullscreen)
        elif key == pygame.K_ESCAPE:
            if self.fullscreen:
                self.set_fullscreen(False)
            else:
                pygame.quit()
                sys.exit()
        elif key == pygame.K_r:
            self.restart()
        elif key in (pygame.K_1, pygame.K_2, pygame.K_3):
            self.set_level(list(LEVELS)[key - pygame.K_1])
        elif key == pygame.K_SPACE:
            if self.board.state != PLAYING:
                self.restart()
                return
            cell = self.cell_at(self.to_scene(pygame.mouse.get_pos()))
            if cell:
                self.board.toggle_flag(cell)

    def update(self, dt):
        self.now += dt
        if self.snow:
            self.snow.update(dt)
        if self.board.started and self.board.state == PLAYING:
            self.elapsed += dt

    def draw_cell(self, cell, hovered):
        board, sprites = self.board, self.sprites
        x, y = cell[0] * self.cell, HUD_HEIGHT + cell[1] * self.cell
        center = (x + self.cell // 2, y + self.cell // 2)

        def show(sprite, dx=0, dy=0):
            self.screen.blit(sprite, sprite.get_rect(center=(center[0] + dx, center[1] + dy)))

        faces = sprites.faces[self.skins[cell]]
        kind = (cell[0] + cell[1]) % len(sprites.covers)
        if board.state == LOST and cell in board.axolotls and cell not in board.flags:
            awake = self.now >= self.woken_at[cell]
            if awake or cell in board.revealed:
                if cell in board.revealed:
                    pygame.draw.rect(self.screen, (206, 58, 92), (x, y, self.cell, self.cell))
                hop = abs(math.sin((self.now - self.woken_at[cell]) * 7)) * self.cell * 0.06
                show(faces[AWAKE], dy=-hop)
                return
        if board.state == WON and cell in board.axolotls:
            show(faces[ASLEEP])
            phase = (self.now * 0.6 + cell[0] * 0.37 + cell[1] * 0.61) % 1
            sprites.z.set_alpha(int(255 * math.sin(phase * math.pi)))
            show(sprites.z, self.cell * (0.22 + 0.12 * phase), -self.cell * (0.18 + 0.25 * phase))
            return

        if cell in board.revealed:
            frame = int((self.now - self.opened_at[cell]) / PAD_TIME * PAD_FRAMES)
            if frame < PAD_FRAMES:
                show(sprites.covers[kind][max(0, frame)])
            elif board.count(cell):
                show(sprites.numbers[board.count(cell)])
            return

        show(sprites.hover_covers[kind] if hovered else sprites.covers[kind][0])
        if cell in board.flags:
            show(sprites.flag)
            if board.state == LOST and cell not in board.axolotls:
                show(sprites.cross)

    def draw_text(self, text, text_font, color, **position):
        label = text_font.render(text, True, color)
        self.screen.blit(label, label.get_rect(**position))

    def draw_hud(self):
        width = self.size[0]
        self.screen.fill(NAVY, (0, 0, width, HUD_HEIGHT))
        if CHRISTMAS:
            draw_lights(self.screen, width, self.now)
        self.draw_text(str(self.board.unflagged_count), font, WHITE, midleft=(20, 28))
        self.draw_text("axolotls left", small_font, TITLE_COLOR, midleft=(20, 52))
        self.draw_text(str(min(999, int(self.elapsed))), font, WHITE, midright=(width - 20, 28))
        message = {PLAYING: "seconds", WON: "Sweet dreams!", LOST: "You woke them!"}
        self.draw_text(message[self.board.state], small_font, TITLE_COLOR,
                       midright=(width - 20, 52))
        mood = {PLAYING: ASLEEP, WON: HAPPY, LOST: AWAKE}[self.board.state]
        self.screen.blit(self.buttons[mood], self.face_rect)
        for name, rect in self.tabs.items():
            chosen = name == self.level
            pygame.draw.rect(self.screen, ACCENT if chosen else TAB, rect, border_radius=13)
            self.draw_text(name, small_font, INK if chosen else WHITE, center=rect.center)

    def draw(self):
        self.screen.blit(self.sprites.background, (0, HUD_HEIGHT))
        hovered = None
        if self.board.state == PLAYING:
            hovered = self.cell_at(self.to_scene(pygame.mouse.get_pos()))
        for cell in self.board.cells:
            self.draw_cell(cell, cell == hovered)
        if self.snow:
            self.snow.draw(self.screen)
        self.draw_hud()

        rect, _ = self.view()
        frame = self.screen
        if rect.size != self.size:
            frame = pygame.transform.smoothscale(self.screen, rect.size)
        self.window.fill((8, 16, 38))
        self.window.blit(frame, rect)
        pygame.display.flip()


def main():
    game = Game()
    while True:
        dt = min(clock.tick(FPS) / 1000, 0.05)
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                pygame.quit()
                sys.exit()
            if event.type == pygame.KEYDOWN:
                game.handle_key(event.key)
            elif event.type == pygame.MOUSEBUTTONDOWN and event.button in (1, 3):
                # Ctrl-click also flags, for Mac trackpads
                flagging = event.button == 3 or pygame.key.get_mods() & pygame.KMOD_CTRL
                game.handle_click(event.pos, flagging)
        game.update(dt)
        game.draw()


if __name__ == "__main__":
    main()
