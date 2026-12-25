"""Axolotl Games: a menu for choosing a game, with an optional Christmas mode."""
import math
import subprocess
import sys
from pathlib import Path

import pygame

import shared
from shared import (ASLEEP, HAPPY, INK, PAD_DARK, PRESENT_COLORS, SKINS, WHITE, Snow, draw_face,
                    draw_flipper, draw_lights, draw_pad, draw_present, make_sprite, mix,
                    show_scene, to_scene)

pygame.init()

WIDTH, HEIGHT = 1020, 560
FPS = 60
GAMES_DIR = Path(__file__).resolve().parent
GAMES = {"Snake": GAMES_DIR / "snake" / "main.py",
         "Minesweeper": GAMES_DIR / "minesweeper" / "main.py",
         "Pinball": GAMES_DIR / "pinball" / "main.py"}

ACCENT = (255, 120, 156)
TITLE_COLOR = (255, 200, 215)
CARD, CARD_CHOSEN = (20, 44, 88), (34, 66, 122)

clock = pygame.time.Clock()
FONT_NAMES = "arialroundedmtbold,verdana,dejavusans"  # Falls back to pygame's own
title_font = pygame.font.SysFont(FONT_NAMES, 56)
font = pygame.font.SysFont(FONT_NAMES, 26)
small_font = pygame.font.SysFont(FONT_NAMES, 17)


class Menu:
    def __init__(self):
        self.selected = "Snake"
        self.now = 0.0
        self.snow = Snow(WIDTH, HEIGHT)
        self.cards = {name: pygame.Rect(70 + i * 300, 150, 280, 250)
                      for i, name in enumerate(GAMES)}
        self.toggle = pygame.Rect(0, 0, 260, 42)
        self.toggle.center = (WIDTH // 2, 450)
        self.screen = pygame.Surface((WIDTH, HEIGHT))
        self.set_christmas(shared.CHRISTMAS)
        self.fullscreen = shared.FULLSCREEN
        self.open_window()

    def open_window(self, hidden=False):
        if hidden:
            self.window = pygame.display.set_mode((WIDTH, HEIGHT), pygame.HIDDEN)
        elif self.fullscreen:
            self.window = pygame.display.set_mode((0, 0), pygame.FULLSCREEN)
        else:
            self.window = pygame.display.set_mode((WIDTH, HEIGHT))
        pygame.display.set_caption("Axolotl Games")

    def set_fullscreen(self, enabled):
        self.fullscreen = enabled
        self.open_window()

    def to_scene(self, pos):
        return to_scene(pos, self.window.get_size(), (WIDTH, HEIGHT))

    def set_christmas(self, enabled):
        self.christmas = enabled
        self.faces = {mood: make_sprite(120, SKINS[0]["dark"], lambda s, size: draw_face(
            s, size, SKINS[0], mood, enabled)) for mood in (HAPPY, ASLEEP)}
        if enabled:
            self.covers = [make_sprite(54, color, lambda s, size: draw_present(s, size, color))
                           for color in PRESENT_COLORS[:2]]
        else:
            self.covers = [make_sprite(54, PAD_DARK, draw_pad)] * 2
        top, bottom = ((52, 88, 146), (18, 30, 76)) if enabled else ((38, 140, 166), (14, 60, 104))
        self.background = pygame.Surface((WIDTH, HEIGHT))
        for y in range(HEIGHT):
            pygame.draw.line(self.background, mix(top, bottom, y / HEIGHT), (0, y), (WIDTH, y))

    def play(self, name):
        """Run a game as its own program, hiding the menu until it closes."""
        self.selected = name
        command = [sys.executable, str(GAMES[name]), "--from-menu"]
        if self.christmas:
            command.append("--christmas")
        if self.fullscreen:
            command.append("--fullscreen")
        pygame.display.quit()
        pygame.display.init()
        self.open_window(hidden=True)
        game = subprocess.Popen(command)
        while game.poll() is None:
            pygame.event.pump()  # Keeps the system from marking the menu as frozen
            clock.tick(20)
        pygame.display.quit()
        pygame.display.init()
        self.open_window()
        pygame.event.clear()

    def handle_click(self, pos):
        pos = self.to_scene(pos)
        if self.toggle.collidepoint(pos):
            self.set_christmas(not self.christmas)
        for name, card in self.cards.items():
            if card.collidepoint(pos):
                self.play(name)
                return

    def handle_key(self, key):
        if key in (pygame.K_LEFT, pygame.K_RIGHT):
            names = list(GAMES)
            step = 1 if key == pygame.K_RIGHT else -1
            self.selected = names[(names.index(self.selected) + step) % len(names)]
        elif key == pygame.K_c:
            self.set_christmas(not self.christmas)
        elif key in (pygame.K_SPACE, pygame.K_RETURN):
            self.play(self.selected)
        elif key == pygame.K_f:
            self.set_fullscreen(not self.fullscreen)
        elif key == pygame.K_ESCAPE:
            if self.fullscreen:
                self.set_fullscreen(False)
            else:
                pygame.quit()
                sys.exit()

    def update(self, dt):
        self.now += dt
        self.snow.update(dt)

    def draw_text(self, text, text_font, color, center):
        label = text_font.render(text, True, color)
        self.screen.blit(label, label.get_rect(center=center))

    def draw_snake_art(self, card):
        """An axolotl swimming along with a wavy body."""
        skin = SKINS[0]
        body = []
        for i in range(60):
            f = i / 59
            body.append((card.left + 30 + f * 150,
                         card.top + 105 + math.sin(f * 7 - self.now * 4) * 22 * (1 - f * 0.6),
                         4 + 17 * math.sin(f * math.pi / 2)))
        for color, extra in ((skin["dark"], 3), (skin["body"], 0)):
            for x, y, radius in body:
                pygame.draw.circle(self.screen, color, (x, y), radius + extra)
        x, y, _ = body[-1]
        self.screen.blit(self.faces[HAPPY], self.faces[HAPPY].get_rect(center=(x + 10, y - 6)))

    def draw_minesweeper_art(self, card):
        """An axolotl asleep behind a row of lily pads or presents."""
        face = self.faces[ASLEEP]
        self.screen.blit(face, face.get_rect(center=(card.centerx, card.top + 78)))
        for i in range(4):
            self.screen.blit(self.covers[i % 2], (card.centerx - 112 + i * 57, card.top + 122))
        phase = self.now * 0.5 % 1
        z = font.render("z", True, WHITE)
        z.set_alpha(int(255 * math.sin(phase * math.pi)))
        self.screen.blit(z, (card.centerx + 58 + phase * 12, card.top + 40 - phase * 24))

    def draw_pinball_art(self, card):
        """An axolotl above two flippers, which bat a pearl back and forth."""
        face = self.faces[HAPPY]
        self.screen.blit(face, face.get_rect(center=(card.centerx, card.top + 70)))
        beat = self.now * 0.9
        f = beat % 1
        direction = 1 if int(beat) % 2 else -1  # Which way the pearl is flying
        for side in (-1, 1):
            # Each flipper swings up just as the pearl leaves it
            raised = max(0.0, 1 - f * 4) if side == -direction else 0.0
            angle = 0.45 - 0.9 * raised
            pivot = (card.centerx + side * 92, card.top + 152)
            tip = (pivot[0] - side * math.cos(angle) * 62, pivot[1] + math.sin(angle) * 62)
            draw_flipper(self.screen, pivot, tip, 9)
        x = card.centerx + direction * (f * 2 - 1) * 55
        y = card.top + 148 - 4 * f * (1 - f) * 40
        pygame.draw.circle(self.screen, (196, 160, 190), (x, y), 11)
        pygame.draw.circle(self.screen, WHITE, (x - 2, y - 2), 7)

    def draw(self):
        self.screen.blit(self.background, (0, 0))
        self.draw_text("Axolotl Games", title_font, TITLE_COLOR, (WIDTH // 2, 86))
        for name, card in self.cards.items():
            chosen = name == self.selected
            pygame.draw.rect(self.screen, CARD_CHOSEN if chosen else CARD, card, border_radius=24)
            if chosen:
                pygame.draw.rect(self.screen, ACCENT, card, 4, border_radius=24)
            self.draw_text(name, font, WHITE, (card.centerx, card.bottom - 36))
        self.draw_snake_art(self.cards["Snake"])
        self.draw_minesweeper_art(self.cards["Minesweeper"])
        self.draw_pinball_art(self.cards["Pinball"])

        pygame.draw.rect(self.screen, ACCENT if self.christmas else CARD, self.toggle,
                         border_radius=21)
        self.draw_text(f"Christmas mode: {'on' if self.christmas else 'off'}", small_font,
                       INK if self.christmas else WHITE, self.toggle.center)
        self.draw_text("Click a game, or use the arrow keys and Space",
                       small_font, WHITE, (WIDTH // 2, 502))
        self.draw_text("C for Christmas mode, F for full screen",
                       small_font, WHITE, (WIDTH // 2, 528))
        if self.christmas:
            self.snow.draw(self.screen)
            draw_lights(self.screen, WIDTH, self.now)
        show_scene(self.window, self.screen)


def main():
    menu = Menu()
    while True:
        dt = min(clock.tick(FPS) / 1000, 0.05)
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                pygame.quit()
                sys.exit()
            if event.type == pygame.KEYDOWN:
                menu.handle_key(event.key)
            elif event.type == pygame.MOUSEMOTION:
                for name, card in menu.cards.items():
                    if card.collidepoint(menu.to_scene(event.pos)):
                        menu.selected = name
            elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                menu.handle_click(event.pos)
        menu.update(dt)
        menu.draw()


if __name__ == "__main__":
    main()
