"""The menu for choosing a game, with an optional Christmas mode."""
import math

import pygame

from shared import (ASLEEP, HAPPY, INK, PAD_DARK, PRESENT_COLORS, SKINS, WEB, WHITE, Snow,
                    draw_face, draw_flipper, draw_lights, draw_pad, draw_present, is_portrait,
                    load_font, make_sprite, mix, settings, to_scene)

GAMES = ["Snake", "Minesweeper", "Pinball"]

ACCENT = (255, 120, 156)
TITLE_COLOR = (255, 200, 215)
CARD, CARD_CHOSEN = (20, 44, 88), (34, 66, 122)

title_font = load_font(56)
font = load_font(26)
small_font = load_font(17)


class Menu:
    title = "Axolotl Games"

    def __init__(self, selected="Snake"):
        self.selected = selected
        self.next_scene = None
        self.now = 0.0
        self.pressed = False  # Whether a finger is down
        self.portrait = is_portrait()
        self.width, self.height = (520, 1070) if self.portrait else (1020, 560)
        self.middle = self.width // 2
        self.cards = {name: pygame.Rect(120, 140 + i * 265, 280, 250) if self.portrait
                      else pygame.Rect(70 + i * 300, 150, 280, 250)
                      for i, name in enumerate(GAMES)}
        self.toggle = pygame.Rect(0, 0, 260, 42)
        self.toggle.center = (self.middle, self.height - 110)
        self.snow = Snow(self.width, self.height)
        self.screen = pygame.Surface((self.width, self.height))
        self.set_christmas(settings.christmas)

    def set_christmas(self, enabled):
        settings.christmas = enabled
        self.faces = {mood: make_sprite(120, SKINS[0]["dark"], lambda s, size: draw_face(
            s, size, SKINS[0], mood)) for mood in (HAPPY, ASLEEP)}
        if enabled:
            self.covers = [make_sprite(54, color, lambda s, size: draw_present(s, size, color))
                           for color in PRESENT_COLORS[:2]]
        else:
            self.covers = [make_sprite(54, PAD_DARK, draw_pad)] * 2
        top, bottom = ((52, 88, 146), (18, 30, 76)) if enabled else ((38, 140, 166), (14, 60, 104))
        self.background = pygame.Surface((self.width, self.height))
        for y in range(self.height):
            pygame.draw.line(self.background, mix(top, bottom, y / self.height),
                             (0, y), (self.width, y))

    def play(self, name):
        self.selected = name
        self.next_scene = name

    def handle_click(self, point):
        if self.toggle.collidepoint(point):
            self.set_christmas(not settings.christmas)
        for name, card in self.cards.items():
            if card.collidepoint(point):
                self.play(name)

    def handle_key(self, key):
        if key in (pygame.K_LEFT, pygame.K_RIGHT):
            names = list(GAMES)
            step = 1 if key == pygame.K_RIGHT else -1
            self.selected = names[(names.index(self.selected) + step) % len(names)]
        elif key == pygame.K_c:
            self.set_christmas(not settings.christmas)
        elif key in (pygame.K_SPACE, pygame.K_RETURN):
            self.play(self.selected)

    def handle_event(self, event):
        if event.type == pygame.KEYDOWN:
            self.handle_key(event.key)
        elif event.type == pygame.MOUSEMOTION:
            for name, card in self.cards.items():
                if card.collidepoint(to_scene(event.pos, self.screen.get_size())):
                    self.selected = name
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            self.handle_click(to_scene(event.pos, self.screen.get_size()))

    def handle_touch(self, kind, finger, point):
        if kind == pygame.FINGERDOWN:
            self.pressed = True
        elif kind == pygame.FINGERUP and self.pressed:
            self.pressed = False
            self.handle_click(point)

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
        self.draw_text("Axolotl Games", title_font, TITLE_COLOR, (self.middle, 86))
        for name, card in self.cards.items():
            chosen = name == self.selected
            pygame.draw.rect(self.screen, CARD_CHOSEN if chosen else CARD, card, border_radius=24)
            if chosen:
                pygame.draw.rect(self.screen, ACCENT, card, 4, border_radius=24)
            self.draw_text(name, font, WHITE, (card.centerx, card.bottom - 36))
        self.draw_snake_art(self.cards["Snake"])
        self.draw_minesweeper_art(self.cards["Minesweeper"])
        self.draw_pinball_art(self.cards["Pinball"])

        pygame.draw.rect(self.screen, ACCENT if settings.christmas else CARD, self.toggle,
                         border_radius=21)
        self.draw_text(f"Christmas mode: {'on' if settings.christmas else 'off'}", small_font,
                       INK if settings.christmas else WHITE, self.toggle.center)
        if settings.touch:
            lines = ["Tap a game to play"]
        else:
            lines = ["Click a game, or use the arrow keys and Space",
                     "C for Christmas mode" if WEB else "C for Christmas mode, F for full screen"]
        for i, line in enumerate(lines):
            self.draw_text(line, small_font, WHITE, (self.middle, self.height - 58 + i * 26))
        if settings.christmas:
            self.snow.draw(self.screen)
            draw_lights(self.screen, self.width, self.now)
