"""Axolotl Pinball: bounce a pearl off sleepy axolotls and spell their name."""
import functools
import math
import sys
from pathlib import Path

import pygame

from table import (ARCH_RADIUS, ARCH_X, ARCH_Y, BALL_RADIUS, BUMPER_RADIUS, BUMPERS, DIVIDER, GATE,
                   HEIGHT, LANE_Y, LANES, LAUNCH_X, LAUNCH_Y, LEFT, MIDDLE, RIGHT, SLING,
                   START_BALLS, TARGETS, WALL_RADIUS, WIDTH, WORD, Flipper, Table, make_walls,
                   mirror)

sys.path.append(str(Path(__file__).resolve().parent.parent))
from shared import (ASLEEP, AWAKE, CHRISTMAS, FULLSCREEN, HAPPY, HAT_RED, INK, PAD, PAD_DARK,
                    SKINS, WHITE, Snow, back_to_menu, draw_face, draw_flipper, draw_lights,
                    draw_menu_button, make_sprite, mix, show_scene, to_scene)

pygame.init()

FPS = 60
HUD_HEIGHT = 56
SIZE = (WIDTH, HEIGHT + HUD_HEIGHT)
MENU_BUTTON = pygame.Rect(14, 15, 76, 28)
SS = 3  # The table is drawn this much larger, then scaled down for smooth edges

NAVY = (14, 28, 62)
FRAME = (20, 40, 84)
ACCENT = (255, 120, 156)
TITLE_COLOR = (255, 200, 215)
GOLD = (255, 214, 102)
UNLIT = (78, 122, 166)
WATER_TOP, WATER_BOTTOM = (32, 122, 150), (14, 56, 100)
RAIL, SLING_COLOR = (150, 214, 224), (240, 120, 110)
if CHRISTMAS:
    WATER_TOP, WATER_BOTTOM = (48, 80, 138), (18, 30, 76)
    RAIL, SLING_COLOR = (226, 236, 250), HAT_RED

AWAKE_TIME = 0.8  # How long a bumper axolotl stays awake after a hit
FLASH_TIME = 0.15
POPUP_TIME = 0.8
MESSAGE_TIME = 2.0

LEFT_KEYS = (pygame.K_LEFT, pygame.K_a, pygame.K_z, pygame.K_LSHIFT)
RIGHT_KEYS = (pygame.K_RIGHT, pygame.K_d, pygame.K_SLASH, pygame.K_RSHIFT)
PLUNGER_KEYS = (pygame.K_SPACE, pygame.K_DOWN)

clock = pygame.time.Clock()
FONT_NAMES = "arialroundedmtbold,verdana,dejavusans"  # Falls back to pygame's own
font = pygame.font.SysFont(FONT_NAMES, 24)
small_font = pygame.font.SysFont(FONT_NAMES, 17)
big_font = pygame.font.SysFont(FONT_NAMES, 52)


# --- Sprites -----------------------------------------------------------------

def draw_ball(surface, size):
    """A pearl, or a silver bauble in Christmas mode."""
    light, dark = ((255, 255, 255), (138, 150, 176)) if CHRISTMAS else (
        (255, 252, 246), (196, 160, 190))
    for i in range(24):
        f = i / 23
        center = size * (0.5 - 0.12 * f)
        pygame.draw.circle(surface, mix(dark, light, f ** 0.7), (center, center),
                           size * 0.48 * (1 - f * 0.8))


def draw_bumper(surface, size):
    """A lily pad for an axolotl to sleep on, or a wreath in Christmas mode."""
    middle = (size / 2, size / 2)
    pygame.draw.circle(surface, PAD_DARK, middle, size * 0.5)
    pygame.draw.circle(surface, PAD, middle, size * 0.46)
    pygame.draw.circle(surface, mix(PAD, PAD_DARK, 0.5), middle, size * 0.38)
    if CHRISTMAS:
        for i in range(10):
            angle = i * math.tau / 10
            spot = (size * (0.5 + math.cos(angle) * 0.43), size * (0.5 + math.sin(angle) * 0.43))
            pygame.draw.circle(surface, HAT_RED if i % 2 else GOLD, spot, size * 0.04)


@functools.cache
def flipper_sprite(side, degrees):
    """A flipper at an angle, with its pivot at the center of the sprite."""
    def draw(surface, size):
        scale = size / extent
        angle = math.radians(degrees)
        tip = (size / 2 + side * math.cos(angle) * Flipper.LENGTH * scale,
               size / 2 + math.sin(angle) * Flipper.LENGTH * scale)
        draw_flipper(surface, (size / 2, size / 2), tip, Flipper.RADIUS * scale)

    extent = 2 * (Flipper.LENGTH + Flipper.RADIUS + 2)
    return make_sprite(extent, SKINS[0]["dark"], draw)


def make_background():
    """The water, walls and slingshots: everything on the table that never moves."""
    surface = pygame.Surface((WIDTH * SS, HEIGHT * SS))

    def scaled(points):
        return [(x * SS, y * SS) for x, y in points]

    surface.fill(FRAME)
    arch = [(ARCH_X + math.cos(i * math.pi / 90) * ARCH_RADIUS,
             ARCH_Y - math.sin(i * math.pi / 90) * ARCH_RADIUS) for i in range(91)]
    outline = [(RIGHT, HEIGHT + 10), *arch, (LEFT, HEIGHT + 10)]
    mask = pygame.Surface(surface.get_size(), pygame.SRCALPHA)
    pygame.draw.polygon(mask, WHITE, scaled(outline))
    water = pygame.Surface(surface.get_size(), pygame.SRCALPHA)
    for y in range(HEIGHT * SS):
        color = mix(WATER_TOP, WATER_BOTTOM, y / (HEIGHT * SS))
        pygame.draw.line(water, color, (0, y), (WIDTH * SS, y))
    water.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
    surface.blit(water, (0, 0))

    def rail(a, b, color=RAIL):
        a, b = pygame.Vector2(a) * SS, pygame.Vector2(b) * SS
        across = (b - a).normalize().rotate(90) * WALL_RADIUS * SS
        pygame.draw.polygon(surface, color, [a + across, b + across, b - across, a - across])
        for end in (a, b):
            pygame.draw.circle(surface, color, end, WALL_RADIUS * SS)

    for shape in (SLING, [mirror(point) for point in SLING]):
        pygame.draw.polygon(surface, mix(SLING_COLOR, INK, 0.35), scaled(shape))
    for a, b in zip(arch, arch[1:]):
        rail(a, b)
    for wall in make_walls():
        if wall.target is None:
            rail(wall.a, wall.b, RAIL if wall.sling is None else SLING_COLOR)
    rail(*GATE, color=ACCENT)
    return pygame.transform.smoothscale(surface, (WIDTH, HEIGHT))


# --- Game --------------------------------------------------------------------

class Game:
    def __init__(self):
        self.now = 0.0
        self.best = 0
        self.fullscreen = FULLSCREEN
        self.open_window()
        self.screen = pygame.Surface(SIZE)
        self.field = pygame.Surface((WIDTH, HEIGHT))
        self.background = make_background()
        self.ball = make_sprite(BALL_RADIUS * 2, (196, 160, 190), draw_ball)
        self.small_ball = pygame.transform.smoothscale(self.ball, (16, 16))
        self.bumper = make_sprite(BUMPER_RADIUS * 2, PAD_DARK, draw_bumper)
        self.faces = [{mood: make_sprite(60, skin["dark"],
                                         lambda s, size: draw_face(s, size, skin, mood))
                       for mood in (ASLEEP, AWAKE, HAPPY)} for skin in SKINS]
        self.snow = Snow(*SIZE) if CHRISTMAS else None
        self.restart()

    def restart(self):
        self.table = Table()
        self.held = set()
        self.hits = {}  # When each bumper or slingshot was last hit
        self.popups = []  # (text, position, time)
        self.message, self.message_at = "", -MESSAGE_TIME
        self.shaken_at = -1.0

    def open_window(self):
        if self.fullscreen:
            self.window = pygame.display.set_mode((0, 0), pygame.FULLSCREEN)
        else:
            self.window = pygame.display.set_mode(SIZE)
        pygame.display.set_caption("Axolotl Pinball")

    def set_fullscreen(self, enabled):
        self.fullscreen = enabled
        self.open_window()

    def handle_click(self, pos):
        if MENU_BUTTON.collidepoint(to_scene(pos, self.window.get_size(), SIZE)):
            back_to_menu(self.fullscreen)

    def handle_key(self, key):
        if key == pygame.K_f:
            self.set_fullscreen(not self.fullscreen)
        elif key == pygame.K_ESCAPE:
            if self.fullscreen:
                self.set_fullscreen(False)
            else:
                pygame.quit()
                sys.exit()
        elif key == pygame.K_r or (key == pygame.K_SPACE and self.table.over):
            self.restart()
        elif key in PLUNGER_KEYS:
            self.table.press_plunger()
        elif key == pygame.K_UP:
            self.table.nudge()
        else:
            self.held.add(key)
            self.move_flippers()

    def handle_key_up(self, key):
        if key in PLUNGER_KEYS:
            self.table.release_plunger()
        self.held.discard(key)
        self.move_flippers()

    def release_all(self):
        """Let go of everything, as key releases are missed while unfocused."""
        self.held.clear()
        self.move_flippers()
        self.table.release_plunger()

    def move_flippers(self):
        for flipper, keys in zip(self.table.flippers, (LEFT_KEYS, RIGHT_KEYS)):
            flipper.held = not self.held.isdisjoint(keys)

    def say(self, message):
        self.message, self.message_at = message, self.now

    def update(self, dt):
        self.now += dt
        if self.snow:
            self.snow.update(dt)
        self.table.update(dt)
        for kind, index, points, position in self.table.events:
            self.hits[kind, index] = self.now
            if kind == "word":
                self.say("Extra ball!")
            elif kind == "save":
                self.say("Ball saved!")
            elif kind == "nudge":
                self.shaken_at = self.now
            if points and kind != "sling":
                self.popups.append((str(points), position, self.now))
        self.table.events.clear()
        self.popups = [popup for popup in self.popups if self.now - popup[2] < POPUP_TIME]
        self.best = max(self.best, self.table.score)

    def since_hit(self, kind, index):
        return self.now - self.hits.get((kind, index), -math.inf)

    def draw_text(self, surface, text, text_font, color, alpha=255, **position):
        label = text_font.render(text, True, color)
        label.set_alpha(alpha)
        surface.blit(label, label.get_rect(**position))

    def draw_letters(self):
        """The letters to light, on the lanes and targets and across the middle."""
        lit = self.table.lit
        flashing = self.since_hit("word", 0) < 1.2 and int(self.now * 10) % 2
        for i, x in enumerate(LANES):
            on = i in lit
            pygame.draw.circle(self.field, GOLD if on else UNLIT, (x, LANE_Y), 13)
            self.draw_text(self.field, WORD[i], small_font, INK if on else WHITE,
                           center=(x, LANE_Y))
        for i, (a, b) in enumerate(TARGETS, len(LANES)):
            on = i in lit
            pygame.draw.line(self.field, GOLD if on else ACCENT, a, b, 7)
            x = a[0] + (20 if a[0] < MIDDLE else -20)
            self.draw_text(self.field, WORD[i], small_font, GOLD if on else WHITE,
                           center=(x, (a[1] + b[1]) / 2))
        for i, letter in enumerate(WORD):
            on = i in lit or flashing
            self.draw_text(self.field, letter, font, GOLD if on else UNLIT,
                           center=(MIDDLE + (i - 3) * 27, 430))
        if self.table.multiplier > 1:
            self.draw_text(self.field, f"x{self.table.multiplier}", font, GOLD,
                           center=(MIDDLE, 464))
        if self.table.save_left > 0:
            self.draw_text(self.field, "Ball save", small_font, TITLE_COLOR, center=(MIDDLE, 700))

    def draw_bumpers(self):
        for i, center in enumerate(BUMPERS):
            since = self.since_hit("bumper", i)
            if since < FLASH_TIME:
                pygame.draw.circle(self.field, WHITE, center, BUMPER_RADIUS + 4)
            self.field.blit(self.bumper, self.bumper.get_rect(center=center))
            mood = AWAKE if since < AWAKE_TIME else ASLEEP
            if self.table.over:
                mood = HAPPY
            face = self.faces[i][mood]
            self.field.blit(face, face.get_rect(center=center))
            if mood == ASLEEP:
                phase = (self.now * 0.5 + i * 0.37) % 1
                self.draw_text(self.field, "z", small_font, WHITE,
                               int(255 * math.sin(phase * math.pi)),
                               center=(center[0] + 24 + phase * 6, center[1] - 24 - phase * 16))

    def draw_plunger(self):
        top = LAUNCH_Y + BALL_RADIUS + self.table.charge * 16
        pygame.draw.rect(self.field, ACCENT, (LAUNCH_X - 9, top, 18, 6), border_radius=3)
        pygame.draw.rect(self.field, RAIL, (LAUNCH_X - 3, top + 6, 6, HEIGHT - top))
        if self.table.charging:
            height = 120 * self.table.charge
            pygame.draw.rect(self.field, mix(GOLD, ACCENT, self.table.charge),
                             (LAUNCH_X - 4, 650 - height, 8, height), border_radius=4)

    def draw_field(self):
        table = self.table
        self.field.blit(self.background, (0, 0))
        self.draw_letters()
        self.draw_bumpers()
        for side, shape in enumerate((SLING, [mirror(point) for point in SLING])):
            if self.since_hit("sling", side) < FLASH_TIME:
                pygame.draw.line(self.field, WHITE, shape[0], shape[1], 8)
        self.draw_plunger()
        for flipper in table.flippers:
            sprite = flipper_sprite(flipper.side, round(math.degrees(flipper.angle)))
            self.field.blit(sprite, sprite.get_rect(center=flipper.pivot))
        for ball in table.balls:
            drop = LAUNCH_Y + table.charge * 16 if ball is table.waiting_ball else ball.y
            self.field.blit(self.ball, self.ball.get_rect(center=(round(ball.x), round(drop))))
        for text, (x, y), start in self.popups:
            f = (self.now - start) / POPUP_TIME
            self.draw_text(self.field, text, small_font, WHITE, int(255 * (1 - f * f)),
                           center=(x, y - 30 - 26 * f))
        if self.now - self.message_at < MESSAGE_TIME:
            self.draw_text(self.field, self.message, font, GOLD, center=(MIDDLE, 380))
        elif table.waiting_ball and not table.charging:
            self.draw_text(self.field, "Hold Space, then let go", small_font, WHITE,
                           center=(MIDDLE, 380))
            if table.score == 0:
                self.draw_text(self.field, "Left and right arrows: flippers", small_font,
                               TITLE_COLOR, center=(MIDDLE, 500))
                self.draw_text(self.field, "Up arrow: nudge", small_font, TITLE_COLOR,
                               center=(MIDDLE, 526))

    def draw_hud(self):
        middle = HUD_HEIGHT // 2 + 2
        self.screen.fill(NAVY, (0, 0, WIDTH, HUD_HEIGHT))
        if CHRISTMAS:
            draw_lights(self.screen, WIDTH, self.now)
        draw_menu_button(self.screen, MENU_BUTTON, small_font)
        self.draw_text(self.screen, f"{self.table.score:,}", font, WHITE, center=(MIDDLE, middle))
        self.draw_text(self.screen, f"Best {self.best:,}", small_font, TITLE_COLOR,
                       midright=(WIDTH - 90, middle))
        for i in range(START_BALLS):
            self.small_ball.set_alpha(255 if i < self.table.balls_left else 60)
            self.screen.blit(self.small_ball, (WIDTH - 72 + i * 20, middle - 8))

    def draw_game_over(self):
        panel = pygame.Surface((380, 190), pygame.SRCALPHA)
        pygame.draw.rect(panel, (*NAVY, 235), panel.get_rect(), border_radius=24)
        self.draw_text(panel, "Game over", big_font, TITLE_COLOR, center=(190, 52))
        self.draw_text(panel, f"Score  {self.table.score:,}", font, WHITE, center=(190, 108))
        self.draw_text(panel, "Press Space to play again", small_font, WHITE, center=(190, 152))
        self.screen.blit(panel, panel.get_rect(center=(MIDDLE, HUD_HEIGHT + 460)))

    def draw(self):
        self.draw_field()
        shake = max(0.0, 0.25 - (self.now - self.shaken_at)) * 4
        self.screen.fill(FRAME)
        self.screen.blit(self.field, (round(math.sin(self.now * 70) * 6 * shake), HUD_HEIGHT))
        if self.table.over:
            self.draw_game_over()
        if self.snow:
            self.snow.draw(self.screen)
        self.draw_hud()
        show_scene(self.window, self.screen)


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
            elif event.type == pygame.KEYUP:
                game.handle_key_up(event.key)
            elif event.type == pygame.WINDOWFOCUSLOST:
                game.release_all()
            elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                game.handle_click(event.pos)
        game.update(dt)
        game.draw()


if __name__ == "__main__":
    main()
