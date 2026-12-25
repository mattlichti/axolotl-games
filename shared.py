"""Settings, window helpers and art shared by the menu and the games."""
import math
import platform
import random
import sys
from pathlib import Path

import pygame

pygame.init()

WEB = sys.platform == "emscripten"  # Running in a browser, through pygbag
FONT_FILE = Path(__file__).resolve().parent / "fonts" / "Nunito-ExtraBold.ttf"
SS = 4  # Sprites are drawn this much larger, then scaled down for smooth edges

WHITE = (255, 255, 255)
INK = (52, 26, 48)
PAD, PAD_LIGHT, PAD_DARK = (84, 170, 98), (122, 200, 122), (38, 104, 74)
HAT_RED = (214, 36, 52)
PRESENT_COLORS = [(188, 40, 56), (34, 122, 78), (70, 96, 176), (138, 66, 148)]
LIGHT_COLORS = [(255, 84, 84), (255, 206, 84), (96, 220, 120), (104, 176, 255)]

SKINS = [  # Pink, orange, blue
    {"body": (255, 164, 190), "light": (255, 200, 215), "dark": (222, 104, 144),
     "gill": (232, 62, 112), "cheek": (255, 126, 160)},
    {"body": (255, 160, 74), "light": (255, 204, 134), "dark": (206, 94, 28),
     "gill": (226, 72, 30), "cheek": (255, 118, 76)},
    {"body": (150, 178, 236), "light": (192, 212, 250), "dark": (84, 108, 184),
     "gill": (112, 78, 190), "cheek": (196, 150, 226)},
]
ASLEEP, AWAKE, HAPPY = "asleep", "awake", "happy"


class Settings:
    christmas = False
    touch = False  # Whether the player is using a touch screen


settings = Settings()


def load_font(size):
    return pygame.font.Font(str(FONT_FILE), size)


def viewport():
    """The size of the browser page."""
    return platform.window.innerWidth, platform.window.innerHeight


def is_portrait():
    """Whether to lay scenes out for a tall screen, such as a phone's."""
    if not WEB:
        return False
    width, height = viewport()
    return height > width


def hits(rect, point, extra):
    """Whether a click is on a button, allowing some extra space for fingers."""
    if settings.touch:
        rect = rect.inflate(extra, extra)
    return rect.collidepoint(point)


def mix(a, b, t):
    return tuple(int(x + (y - x) * t) for x, y in zip(a, b))


def fit(window_size, scene_size):
    """Return the centered rect, and scale, at which a scene fills a window."""
    width, height = window_size
    scale = min(width / scene_size[0], height / scene_size[1])
    rect = pygame.Rect(0, 0, round(scene_size[0] * scale), round(scene_size[1] * scale))
    rect.center = (width // 2, height // 2)
    return rect, scale


def to_scene(pos, scene_size):
    """Convert a mouse position in the window to a point in the scene."""
    rect, scale = fit(pygame.display.get_surface().get_size(), scene_size)
    return (pos[0] - rect.x) / scale, (pos[1] - rect.y) / scale


def show_scene(scene):
    """Show a finished frame, scaled to fit and centered in the window."""
    window = pygame.display.get_surface()
    rect, _ = fit(window.get_size(), scene.get_size())
    if rect.size != scene.get_size():
        scene = pygame.transform.smoothscale(scene, rect.size)
    width, height = window.get_size()
    for bar in ((0, 0, width, rect.top), (0, rect.bottom, width, height - rect.bottom),
                (0, 0, rect.left, height), (rect.right, 0, width - rect.right, height)):
        window.fill((8, 16, 38), bar)
    window.blit(scene, rect)
    pygame.display.flip()


def draw_menu_button(surface, rect, font):
    pygame.draw.rect(surface, (30, 50, 92), rect, border_radius=rect.height // 2)
    label = font.render("Menu", True, WHITE)
    surface.blit(label, label.get_rect(center=rect.center))


def make_sprite(size, edge_color, draw):
    """Call draw(surface, big_size) on a large canvas, then scale it down."""
    big = pygame.Surface((size * SS, size * SS), pygame.SRCALPHA)
    big.fill((*edge_color, 0))  # Avoids dark fringes when edges are smoothed
    draw(big, size * SS)
    return pygame.transform.smoothscale(big, (size, size))


def draw_pad(surface, size):
    """A lily pad: a squarish leaf with veins and a notch."""
    center = size * 0.5

    def leaf(scale, dy=0.0):
        points = [(center, center + size * dy)]
        for i in range(49):
            angle = -0.95 + 0.14 + i / 48 * (math.tau - 0.28)
            square = 1 / max(abs(math.cos(angle)), abs(math.sin(angle)))
            radius = size * scale * (1 + (square - 1) * 0.6)
            points.append((center + math.cos(angle) * radius,
                           center + math.sin(angle) * radius + size * dy))
        return points

    pygame.draw.polygon(surface, PAD_DARK, leaf(0.45, 0.025))
    pygame.draw.polygon(surface, PAD, leaf(0.44, -0.015))
    for i in range(7):
        angle = -0.95 + (i + 1) * math.tau / 8
        tip = (center + math.cos(angle) * size * 0.35, center + math.sin(angle) * size * 0.35)
        pygame.draw.line(surface, PAD_LIGHT, (center, center), tip, max(1, int(size * 0.022)))


def draw_present(surface, size, color):
    """A gift box from above, with a white ribbon and bow."""
    def box(fill, inset, dy=0.0):
        pygame.draw.rect(surface, fill, (size * inset, size * (inset + dy), size * (1 - 2 * inset),
                                         size * (1 - 2 * inset)), border_radius=int(size * 0.09))

    ribbon, shade = (250, 240, 226), (206, 188, 180)
    box(mix(color, (0, 0, 0), 0.45), 0.04, 0.02)
    box(color, 0.05, -0.02)
    for x, y in ((0.2, 0.2), (0.8, 0.2), (0.2, 0.76), (0.8, 0.76)):
        pygame.draw.circle(surface, mix(color, WHITE, 0.28), (size * x, size * y), size * 0.045)
    pygame.draw.rect(surface, ribbon, (size * 0.44, size * 0.03, size * 0.12, size * 0.90))
    pygame.draw.rect(surface, ribbon, (size * 0.05, size * 0.42, size * 0.90, size * 0.12))
    for side in (-1, 1):
        loop = [(size * (0.5 + side * x), size * (0.48 + y))
                for x, y in ((0, 0), (0.10, -0.15), (0.23, -0.13), (0.23, 0.05), (0.10, 0.07))]
        pygame.draw.polygon(surface, ribbon, loop)
        pygame.draw.polygon(surface, shade, loop, max(1, int(size * 0.02)))
    pygame.draw.circle(surface, shade, (size * 0.5, size * 0.48), size * 0.06)


def draw_flipper(surface, pivot, tip, radius):
    """A pinball flipper in axolotl pink."""
    skin = SKINS[0]
    a, b = pygame.Vector2(pivot), pygame.Vector2(tip)
    across = (b - a).normalize().rotate(90)
    for color, r in ((skin["dark"], radius), (skin["body"], radius * 0.7)):
        pygame.draw.polygon(surface, color, [a + across * r, b + across * r,
                                             b - across * r, a - across * r])
        for end in (a, b):
            pygame.draw.circle(surface, color, end, r)
    pygame.draw.circle(surface, skin["gill"], a, radius * 0.4)


def draw_face(surface, size, skin, mood):
    """An axolotl's face, seen from the front."""
    def at(x, y):
        return (size * (0.5 + x), size * (0.54 + y))

    def curve(center_x, y, width, bend, thickness):
        for i in range(25):
            f = i / 12 - 1
            pygame.draw.circle(surface, INK, at(center_x + f * width, y + bend * (1 - f * f)),
                               size * thickness)

    for side in (-1, 1):  # Three feathery gills a side
        for angle, reach in ((-0.85, 0.25), (-0.25, 0.25), (0.35, 0.21)):
            for k in range(15):
                f = k / 14
                bend = angle - f * 0.3
                x, y = 0.24 + math.cos(bend) * reach * f, math.sin(bend) * reach * f - 0.03
                pygame.draw.circle(surface, skin["gill"], at(side * x, y),
                                   size * (0.042 - 0.018 * f))
                if k % 3 == 2:
                    for lean in (-1.1, 1.1):
                        tip = (x + math.cos(bend + lean) * 0.075, y + math.sin(bend + lean) * 0.075)
                        pygame.draw.line(surface, skin["gill"], at(side * x, y),
                                         at(side * tip[0], tip[1]), max(1, int(size * 0.028)))

    def ellipse(color, x, y, rx, ry):
        rect = pygame.Rect(0, 0, size * rx * 2, size * ry * 2)
        rect.center = at(x, y)
        pygame.draw.ellipse(surface, color, rect)

    ellipse(skin["dark"], 0, 0, 0.335, 0.27)
    ellipse(skin["body"], 0, 0, 0.315, 0.25)
    ellipse(skin["light"], 0, -0.10, 0.19, 0.10)
    for side in (-1, 1):
        ellipse(skin["cheek"], side * 0.215, 0.08, 0.055, 0.035)
        if mood == ASLEEP:
            curve(side * 0.17, -0.01, 0.06, 0.035, 0.013)
        elif mood == HAPPY:
            curve(side * 0.17, 0.02, 0.06, -0.06, 0.015)
        else:
            ellipse(WHITE, side * 0.17, -0.02, 0.085, 0.085)
            ellipse(INK, side * 0.17, -0.02, 0.055, 0.055)
            ellipse(WHITE, side * 0.17 - 0.02, -0.045, 0.02, 0.02)
    if mood == AWAKE:
        ellipse((150, 34, 74), 0, 0.125, 0.05, 0.06)
    else:
        curve(0, 0.075, 0.09 if mood == HAPPY else 0.055, 0.05, 0.013)

    if settings.christmas:  # Santa hat
        pygame.draw.polygon(surface, HAT_RED, [at(*p) for p in (
            (-0.19, -0.21), (-0.10, -0.39), (0.04, -0.47), (0.18, -0.43), (0.29, -0.32),
            (0.17, -0.34), (0.19, -0.21))])
        for i in range(9):
            pygame.draw.circle(surface, WHITE, at((i / 4 - 1) * 0.19, -0.21), size * 0.045)
        pygame.draw.circle(surface, WHITE, at(0.29, -0.31), size * 0.055)


def draw_lights(surface, width, now):
    """A twinkling string of fairy lights along the top edge."""
    count = max(2, width // 34)
    points = [(i * width / count, 2 + 4 * abs(math.sin(i * math.pi / 4)))
              for i in range(count + 1)]
    pygame.draw.lines(surface, (40, 84, 66), False, points, 2)
    for i, (x, y) in enumerate(points):
        glow = 0.5 + 0.5 * math.sin(now * 2.5 + i * 1.9)
        color = mix((40, 46, 80), LIGHT_COLORS[i % len(LIGHT_COLORS)], 0.45 + 0.55 * glow)
        pygame.draw.circle(surface, color, (x, y + 5), 4)


class Snow:
    """Gently falling snow, covering a width x height area."""

    def __init__(self, width, height):
        self.width, self.height = width, height
        self.sprites = []
        for radius in (1, 2, 3):
            sprite = pygame.Surface((radius * 2 + 2,) * 2, pygame.SRCALPHA)
            pygame.draw.circle(sprite, (255, 255, 255, 170), (radius + 1, radius + 1), radius)
            self.sprites.append(sprite)
        self.flakes = [[random.uniform(0, width), random.uniform(0, height),
                        random.randrange(3), random.uniform(0, math.tau)]
                       for _ in range(width * height // 7000)]

    def update(self, dt):
        for flake in self.flakes:
            flake[3] += dt
            flake[0] = (flake[0] + math.sin(flake[3]) * 14 * dt) % self.width
            flake[1] = (flake[1] + (26 + 16 * flake[2]) * dt) % self.height

    def draw(self, surface):
        for x, y, kind, _ in self.flakes:
            surface.blit(self.sprites[kind], (x, y))
