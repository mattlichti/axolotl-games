"""Axolotl: a snake-style game starring a hungry pink axolotl."""
import math
import random

import pygame

from shared import (HAT_RED, PRESENT_COLORS, WEB, Snow, draw_lights, draw_menu_button,
                    draw_present, hits, load_font, make_sprite, settings, to_scene)

# Layout. The scene is drawn at SS times the window size, then scaled down for
# smooth edges.
GRID_SIZE = 20
CELL_SIZE = 36
BOARD = GRID_SIZE * CELL_SIZE
HUD_HEIGHT = 56
MENU_BUTTON = pygame.Rect(14, 13, 76, 28)
SS = 2
C = CELL_SIZE * SS

POINTS_PER_LEVEL = 50
MAX_LEVEL = 5
START_LIVES = 3
WORM_COUNT = 3  # Worms on the board at a time
TAIL = 1.5  # Decorative tail length in cells, beyond the last solid segment
RESPAWN_PAUSE = 0.7
SWIPE = 26  # How far a finger moves to turn the axolotl
HEAD_SCALE = 1.28

# The axolotl starts each life heading right. Levels with obstacles near the
# middle start it on the open row below them instead.
DEFAULT_SPAWN = (GRID_SIZE // 2, GRID_SIZE // 2)
LEVEL_SPAWNS = {3: (4, 17), 5: (4, 17)}

WHITE = (255, 255, 255)
INK = (52, 26, 48)
TITLE_COLOR = (255, 200, 215)
ACCENT = (255, 120, 156)

SKINS = {
    "Pink": {
        "body": (255, 164, 190), "light": (255, 200, 215), "dark": (222, 104, 144),
        "fin": (255, 186, 208), "gill": (232, 62, 112), "gill_tip": (255, 120, 156),
        "cheek": (255, 126, 160),
    },
    "Orange": {
        "body": (255, 160, 74), "light": (255, 204, 134), "dark": (206, 94, 28),
        "fin": (255, 190, 116), "gill": (226, 72, 30), "gill_tip": (255, 138, 70),
        "cheek": (255, 118, 76),
    },
}

# Speeds are in cells per second
START_SPEEDS = {"Very easy": 3, "Easy": 5, "Medium": 7, "Hard": 10, "Very hard": 13}
SPEED_PER_LEVEL = 1

# Per level: water top, water bottom, rock, moss/coral accent
THEMES = [
    ((38, 156, 172), (14, 84, 122), (104, 116, 128), (112, 190, 120)),
    ((44, 140, 186), (18, 66, 126), (112, 108, 134), (240, 150, 96)),
    ((40, 158, 146), (12, 82, 96), (118, 112, 104), (150, 204, 98)),
    ((84, 112, 190), (36, 44, 116), (106, 98, 142), (246, 128, 160)),
    ((82, 76, 158), (24, 22, 78), (92, 84, 128), (110, 226, 214)),
]

CHRISTMAS_THEMES = [  # Wintry nights, with pine trees and presents
    ((62, 112, 164), (24, 50, 104), (104, 116, 128), (120, 210, 150)),
    ((44, 92, 150), (18, 34, 88), (112, 108, 134), (120, 210, 150)),
    ((40, 116, 132), (14, 50, 84), (118, 112, 104), (140, 220, 150)),
    ((78, 84, 158), (30, 32, 92), (106, 98, 142), (120, 210, 170)),
    ((56, 56, 122), (16, 18, 62), (92, 84, 128), (110, 210, 180)),
]

screen = None  # Made by Game, once there is a window whose pixel format it can match
font = load_font(24)
small_font = load_font(17)
big_font = load_font(76)


def get_level_obstacles(level):
    """Return obstacle positions for each level."""
    obstacles = set()

    if level == 1:
        # No obstacles
        pass

    elif level == 2:
        # Center horizontal bar (offset from center so snake can spawn)
        for x in range(6, 14):
            obstacles.add((x, 7))

    elif level == 3:
        # Two vertical bars
        for y in range(5, 15):
            obstacles.add((5, y))
            obstacles.add((14, y))

    elif level == 4:
        # Four corner blocks
        for x in range(3, 6):
            for y in range(3, 6):
                obstacles.add((x, y))
                obstacles.add((GRID_SIZE - 1 - x, y))
                obstacles.add((x, GRID_SIZE - 1 - y))
                obstacles.add((GRID_SIZE - 1 - x, GRID_SIZE - 1 - y))

    elif level >= 5:
        # Cross pattern
        for i in range(4, 16):
            obstacles.add((10, i))
            obstacles.add((i, 10))
        # Remove center to allow passage
        obstacles.discard((10, 10))
        obstacles.discard((9, 10))
        obstacles.discard((11, 10))
        obstacles.discard((10, 9))
        obstacles.discard((10, 11))

    return obstacles


def get_random_food(snake, obstacles, foods):
    """Get a random position for food that's not on the axolotl, obstacles or other food."""
    while True:
        pos = (random.randint(0, GRID_SIZE - 1), random.randint(0, GRID_SIZE - 1))
        if pos not in snake and pos not in obstacles and pos not in foods:
            return pos


def lerp(a, b, t):
    return a + (b - a) * t


def mix(color_a, color_b, t):
    return tuple(int(lerp(a, b, t)) for a, b in zip(color_a, color_b))


def to_pixels(pos):
    """Convert a grid position to the supersampled pixel at its cell center."""
    return ((pos[0] + 0.5) * C, (pos[1] + 0.5) * C)


def areas_around(circles):
    """The parts of the board touched by (x, y, radius) circles, as rects that
    don't overlap. Only these are redrawn each frame."""
    rows = {}
    for x, y, radius in circles:
        left, right = max(0, int((x - radius) // C)), min(GRID_SIZE - 1, int((x + radius) // C))
        for row in range(max(0, int((y - radius) // C)),
                         min(GRID_SIZE - 1, int((y + radius) // C)) + 1):
            rows.setdefault(row, set()).update(range(left, right + 1))
    areas = []
    for row, columns in rows.items():
        for column in sorted(columns):
            if column - 1 in columns:
                areas[-1].width += C
            else:
                areas.append(pygame.Rect(column * C, row * C, C, C))
    return areas


# --- Scenery -----------------------------------------------------------------

def draw_rock(surface, cell, rock, accent, rng):
    cx, cy = to_pixels(cell)
    outline = []
    for i in range(14):
        angle = i * math.tau / 14
        # A squarish shape, so rocks visibly fill the cell they block
        square = 1 / max(abs(math.cos(angle)), abs(math.sin(angle)))
        radius = C * 0.47 * lerp(1, square, 0.55) * rng.uniform(0.94, 1.05)
        outline.append((math.cos(angle) * radius, math.sin(angle) * radius))

    def layer(color, scale, dx, dy):
        points = [(cx + x * scale + dx, cy + y * scale + dy) for x, y in outline]
        pygame.draw.polygon(surface, color, points)

    shade = rng.uniform(-0.08, 0.08)
    base = mix(rock, WHITE if shade > 0 else (0, 0, 0), abs(shade))
    layer(mix(base, (10, 14, 40), 0.55), 1.04, 0, C * 0.05)
    layer(base, 0.96, 0, 0)
    layer(mix(base, WHITE, 0.16), 0.74, -C * 0.05, -C * 0.07)
    layer(mix(base, WHITE, 0.28), 0.42, -C * 0.10, -C * 0.13)

    if rng.random() < 0.55:  # A tuft of moss or coral
        x, y = cx + rng.uniform(-0.2, 0.2) * C, cy + rng.uniform(-0.2, 0.2) * C
        for _ in range(6):
            dot = (x + rng.uniform(-0.15, 0.15) * C, y + rng.uniform(-0.15, 0.15) * C)
            color = mix(accent, WHITE, rng.uniform(0, 0.35))
            pygame.draw.circle(surface, mix(accent, (0, 0, 0), 0.35),
                               (dot[0], dot[1] + 3), C * 0.085)
            pygame.draw.circle(surface, color, dot, C * 0.075)


def draw_pine(surface, x, y, color):
    """A flat little pine tree standing on (x, y)."""
    pygame.draw.rect(surface, color, (x - C * 0.05, y - C * 0.15, C * 0.1, C * 0.15))
    for i in range(3):
        base, half = y - C * (0.12 + i * 0.26), C * (0.36 - i * 0.08)
        pygame.draw.polygon(surface, color, [(x - half, base), (x + half, base),
                                             (x, base - C * 0.42)])


def make_background(level, obstacles):
    """Pre-render the water, floor and rocks for a level."""
    themes = CHRISTMAS_THEMES if settings.christmas else THEMES
    top, bottom, rock, accent = themes[min(level, MAX_LEVEL) - 1]
    rng = random.Random(level)
    size = BOARD * SS
    surface = pygame.Surface((size, size))
    for y in range(size):
        pygame.draw.line(surface, mix(top, bottom, y / size), (0, y), (size, y))

    # Faint checkerboard, so it's easy to judge distances
    overlay = pygame.Surface((size, size), pygame.SRCALPHA)
    for x in range(GRID_SIZE):
        for y in range(GRID_SIZE):
            if (x + y) % 2:
                pygame.draw.rect(overlay, (255, 255, 255, 11), (x * C, y * C, C, C))
    for _ in range(260):  # Pebbles
        pos = (rng.uniform(0, size), rng.uniform(0, size))
        tint = rng.choice([(255, 255, 255, 26), (0, 20, 50, 34)])
        pygame.draw.circle(overlay, tint, pos, rng.uniform(2, 7))
    surface.blit(overlay, (0, 0))

    # Flat, low-contrast plants that read as decoration rather than obstacles
    for _ in range(26):
        x, y = rng.uniform(0, size), rng.uniform(0, size)
        color = mix(mix(top, bottom, y / size), accent, 0.22)
        if settings.christmas:
            draw_pine(surface, x, y, color)
            continue
        for _ in range(5):
            lean = rng.uniform(-0.5, 0.5)
            for i in range(16):
                f = i / 15
                pygame.draw.circle(surface, color,
                                   (x + lean * f * C + math.sin(f * 5) * 5, y - f * C * 0.9),
                                   lerp(6, 1.5, f))

    shadow = pygame.Surface((size, size), pygame.SRCALPHA)
    for x, y in obstacles:
        pygame.draw.rect(shadow, (0, 10, 40, 80),
                         (x * C + C * 0.08, y * C + C * 0.16, C, C),
                         border_radius=int(C * 0.35))
    surface.blit(shadow, (0, 0))
    for cell in sorted(obstacles, key=lambda c: (c[1], c[0])):
        if settings.christmas:
            color = rng.choice(PRESENT_COLORS)
            present = make_sprite(C, color, lambda s, size: draw_present(s, size, color))
            surface.blit(present, (cell[0] * C, cell[1] * C))
        else:
            draw_rock(surface, cell, rock, accent, rng)
    return surface


def make_light():
    """Soft, blurry shafts of sunlight, added on top of the scene."""
    rng = random.Random(7)
    small = pygame.Surface((600, 400))
    for _ in range(7):
        x, w = rng.uniform(-100, 600), rng.uniform(20, 60)
        shade = rng.randint(12, 26)
        pygame.draw.polygon(small, (shade, shade, shade),
                            [(x, 0), (x + w, 0), (x + w * 2 - 140, 400), (x - 140, 400)])
    blurred = small
    for scale in (8, 4, 6, 3, 5, 2):  # Repeated down/up scaling acts as a blur
        reduced = pygame.transform.smoothscale(blurred, (600 // scale, 400 // scale))
        blurred = pygame.transform.smoothscale(reduced, (600, 400))
    return pygame.transform.smoothscale(blurred, (BOARD + 160, BOARD))


def make_bubble(radius):
    size = radius * 2 + 4
    sprite = pygame.Surface((size, size), pygame.SRCALPHA)
    center = (size / 2, size / 2)
    pygame.draw.circle(sprite, (220, 245, 255, 45), center, radius)
    pygame.draw.circle(sprite, (230, 250, 255, 150), center, radius, max(2, radius // 6))
    pygame.draw.circle(sprite, (255, 255, 255, 220),
                       (center[0] - radius * 0.35, center[1] - radius * 0.35),
                       max(1.5, radius * 0.2))
    return sprite


BUBBLES = {radius: make_bubble(radius) for radius in range(4, 17)}


class Bubble:
    def __init__(self, x, y, vx=0.0, vy=-60.0, life=9.0):
        self.x, self.y, self.vx, self.vy = x, y, vx, vy
        self.life = life
        self.phase = random.uniform(0, math.tau)
        self.sprite = BUBBLES[random.randint(4, 16 if life > 5 else 12)]

    def update(self, dt):
        self.life -= dt
        self.phase += dt * 3
        self.vx *= 0.96
        self.vy = lerp(self.vy, -130, dt * 1.5)
        self.x += (self.vx + math.sin(self.phase) * 18) * dt
        self.y += self.vy * dt
        return self.life > 0 and self.y > -40

    def draw(self, surface):
        surface.blit(self.sprite, self.sprite.get_rect(center=(self.x, self.y)))


# --- Creatures ---------------------------------------------------------------

def draw_candy_cane(surface, cx, cy, now):
    tilt = 0.3 + math.sin(now * 3) * 0.15
    path = [(0.13, 0.34 - 0.44 * i / 24) for i in range(24)]  # Stem, then hook
    path += [(math.cos(a) * 0.13, -0.10 - math.sin(a) * 0.16)
             for a in (i / 20 * math.pi for i in range(21))]
    points = [(cx + (x * math.cos(tilt) - y * math.sin(tilt)) * C,
               cy + (x * math.sin(tilt) + y * math.cos(tilt)) * C) for x, y in path]
    for x, y in points:
        pygame.draw.circle(surface, (110, 20, 40), (x, y + 2), C * 0.09)
    for i, point in enumerate(points):
        color = (226, 36, 54) if i // 5 % 2 else WHITE
        pygame.draw.circle(surface, color, point, C * 0.07)


def draw_worm(surface, food, now):
    """Draw the food: a wriggling red worm, or a candy cane, in a soft glow."""
    cx, cy = to_pixels(food)
    pulse = 0.5 + 0.5 * math.sin(now * 4)
    glow = pygame.Surface((C * 2, C * 2), pygame.SRCALPHA)
    for i in range(8):
        pygame.draw.circle(glow, (255, 236, 150, 8 + i * 9), (C, C),
                           C * (0.72 + 0.08 * pulse) * (1 - i / 11))
    surface.blit(glow, (cx - C, cy - C))
    if settings.christmas:
        draw_candy_cane(surface, cx, cy, now)
        return
    points = []
    for i in range(22):
        f = i / 21
        points.append((cx + (f - 0.5) * C * 0.62,
                       cy + math.sin(f * 7 + now * 7) * C * 0.13))
    for color, radius, dy in (((120, 16, 40), 0.125, 3), ((236, 52, 62), 0.10, 0),
                              ((255, 140, 130), 0.035, -4)):
        for x, y in points:
            pygame.draw.circle(surface, color, (x, y + dy), C * radius)
    x, y = points[-1]
    pygame.draw.circle(surface, WHITE, (x + 1, y - 3), C * 0.05)
    pygame.draw.circle(surface, INK, (x + 2, y - 3), C * 0.028)


class Axolotl:
    """The player. `trail` is every recent cell, newest first; the first
    `length` of them are solid and the rest only shape the drawn tail."""

    def __init__(self):
        self.skin = SKINS["Pink"]
        self.reset(DEFAULT_SPAWN)

    def reset(self, spawn):
        x, y = spawn
        self.trail = [(x - i, y) for i in range(5)]
        self.length = 1
        self.direction = (1, 0)
        self.turns = []
        self.grew = False
        self.angle = 0.0
        self.bulges = []

    @property
    def cells(self):
        return self.trail[:self.length]

    def turn(self, direction):
        """Queue a turn, ignoring 180-degree reversals."""
        last = self.turns[-1] if self.turns else self.direction
        reverse = (-last[0], -last[1])
        if direction not in (last, reverse) and len(self.turns) < 2:
            self.turns.append(direction)

    def next_head(self):
        if self.turns:
            self.direction = self.turns.pop(0)
        x, y = self.trail[0]
        return (x + self.direction[0], y + self.direction[1])

    def move(self, new_head, grow):
        self.trail.insert(0, new_head)
        self.grew = grow
        if grow:
            self.length += 1
            self.bulges.append(0.0)
        del self.trail[self.length + 4:]

    def update(self, dt):
        target = math.atan2(self.direction[1], self.direction[0])
        difference = (target - self.angle + math.pi) % math.tau - math.pi
        self.angle += difference * min(1, dt * 18)
        self.bulges = [b + dt * 13 for b in self.bulges if b < self.length + TAIL]

    def path_point(self, s):
        s = max(0, min(s, len(self.trail) - 1.001))
        i = int(s)
        (ax, ay), (bx, by) = self.trail[i], self.trail[i + 1]
        return lerp(ax, bx, s - i), lerp(ay, by, s - i)

    def spine(self, progress, now):
        """Sample (x, y, normal x, normal y, radius, distance), head to tail."""
        total = self.length - 1 + TAIL - (1 - progress if self.grew else 0)
        taper = min(2.6, total * 0.85)
        count = max(2, int(total / 0.07))
        centers = []
        for i in range(count + 1):
            s = total * i / count
            at = s + 1 - progress
            window = min(0.42, at)  # Averaging nearby points rounds the corners
            samples = [self.path_point(at + window * k / 2) for k in range(-2, 3)]
            centers.append((sum(p[0] for p in samples) / 5,
                            sum(p[1] for p in samples) / 5, s))
        result = []
        for i, (x, y, s) in enumerate(centers):
            ahead, behind = centers[max(0, i - 1)], centers[min(count, i + 1)]
            dx, dy = ahead[0] - behind[0], ahead[1] - behind[1]
            size = math.hypot(dx, dy) or 1
            nx, ny = -dy / size, dx / size
            left = min(1, (total - s) / taper)
            sway = math.sin(now * 9 - s * 2.2) * 0.13 * (1 - left)
            radius = 0.05 + 0.31 * math.sin(left * math.pi / 2)
            radius += sum(0.10 * math.exp(-((s - b) / 0.4) ** 2) for b in self.bulges)
            px, py = to_pixels((x + nx * sway, y + ny * sway))
            result.append((px, py, nx, ny, radius * C, s))
        return result, total, taper

    def draw(self, surface, shadow, areas, body, now, food):
        spine, total, taper = body

        # Shadow
        for area in areas:
            shadow.fill((0, 0, 0, 0), area)
        for x, y, _, _, radius, _ in spine:
            pygame.draw.circle(shadow, (0, 12, 44, 75), (x + C * 0.1, y + C * 0.2), radius)
        hx, hy = spine[0][:2]
        pygame.draw.circle(shadow, (0, 12, 44, 75), (hx + C * 0.1, hy + C * 0.2), C * 0.5)
        for area in areas:
            surface.blit(shadow, area, area)

        # Tail fin
        for color, extra in ((self.skin["dark"], 3), (self.skin["fin"], 0)):
            for x, y, _, _, radius, s in spine:
                f = (s - (total - taper)) / taper
                if f > 0:
                    width = radius + math.sin(min(1, f * 1.1) * math.pi) * C * 0.13
                    pygame.draw.circle(surface, color, (x, y), width + extra)

        # Legs: one pair behind the head, one before the tail
        legs = [min(1.0, total * 0.5)]
        if self.length >= 3:
            legs.append(total - taper * 0.75)
        for index, at in enumerate(legs):
            self.draw_legs(surface, spine, at, total, now, index)

        # Body: outline, fill, then a highlight along the back
        for x, y, _, _, radius, _ in spine:
            pygame.draw.circle(surface, self.skin["dark"], (x, y), radius + 3)
        for x, y, _, _, radius, _ in reversed(spine):
            pygame.draw.circle(surface, self.skin["body"], (x, y), radius)
        for x, y, _, _, radius, _ in spine:
            pygame.draw.circle(surface, self.skin["light"],
                               (x - radius * 0.12, y - radius * 0.22), radius * 0.5)
        for k in range(1, int(total / 0.5)):  # Freckles
            i = int(k * 0.5 / total * (len(spine) - 1))
            x, y, nx, ny, radius, _ = spine[i]
            side = 0.55 if k % 2 else -0.5
            pygame.draw.circle(surface, self.skin["dark"],
                               (x + nx * radius * side, y + ny * radius * side),
                               max(1.5, radius * 0.11))

        self.draw_head(surface, spine[0], now, food)

    def draw_legs(self, surface, spine, at, total, now, index):
        x, y, nx, ny, radius, _ = spine[int(at / total * (len(spine) - 1))]
        fx, fy = ny, -nx  # Forwards along the body
        for side in (-1, 1):
            swing = math.sin(now * 11 + index * 2 + (0 if side > 0 else math.pi)) * 0.13
            knee = (x + nx * side * (radius + C * 0.06), y + ny * side * (radius + C * 0.06))
            foot = (knee[0] + (nx * side * 0.13 + fx * swing) * C,
                    knee[1] + (ny * side * 0.13 + fy * swing) * C)
            toes = [(foot[0] + (nx * side * 0.09 + fx * t) * C,
                     foot[1] + (ny * side * 0.09 + fy * t) * C) for t in (-0.09, 0, 0.09)]
            for color, extra in ((self.skin["dark"], 3), (self.skin["body"], 0)):
                for i in range(7):
                    pygame.draw.circle(surface, color,
                                       (lerp(x, foot[0], i / 6), lerp(y, foot[1], i / 6)),
                                       C * 0.08 + extra)
                for toe in toes:
                    pygame.draw.circle(surface, color, toe, C * 0.042 + extra)

    def draw_head(self, surface, neck, now, food):
        cos, sin = math.cos(self.angle), math.sin(self.angle)
        cx, cy = neck[0], neck[1]
        size = C * HEAD_SCALE

        def at(forward, side):
            """Head-relative position to pixels."""
            return (cx + (forward * cos - side * sin) * size,
                    cy + (forward * sin + side * cos) * size)

        # Feathery gills: three stalks a side, swept back and waving
        for side in (-1, 1):
            for i, (sweep, reach) in enumerate(((1.45, 0.50), (1.95, 0.56), (2.45, 0.50))):
                angle = sweep + math.sin(now * 5 + i * 0.9 + side) * 0.11
                root = (-0.02 - i * 0.10, 0.27)
                stalk = []
                for k in range(9):
                    f = k / 8
                    bend = angle + f * 0.35
                    stalk.append((root[0] + math.cos(bend) * reach * f,
                                  (root[1] + math.sin(bend) * reach * f) * side))
                for k in range(2, 9):  # Fronds
                    f = k / 8
                    length = 0.15 * math.sin(f * math.pi * 0.8 + 0.3)
                    for lean in (-1.0, 1.0):
                        frond = angle + f * 0.35 + lean
                        tip = (stalk[k][0] + math.cos(frond) * length,
                               stalk[k][1] + math.sin(frond) * length * side)
                        pygame.draw.line(surface, self.skin["gill"], at(*stalk[k]), at(*tip), 5)
                        pygame.draw.circle(surface, self.skin["gill_tip"], at(*tip), size * 0.032)
                for k, point in enumerate(stalk):
                    pygame.draw.circle(surface, self.skin["gill"], at(*point), size * lerp(0.062, 0.03, k / 8))

        # Wide, rounded head
        def head_shape(scale, forward=0.0):
            points = []
            for i in range(40):
                a = i * math.tau / 40
                points.append(at(forward + 0.06 + math.cos(a) * 0.43 * scale,
                                 math.sin(a) * (0.46 - 0.05 * math.cos(a)) * scale))
            return points

        pygame.draw.polygon(surface, self.skin["dark"], head_shape(1.07))
        pygame.draw.polygon(surface, self.skin["body"], head_shape(1.0))
        pygame.draw.polygon(surface, self.skin["light"], head_shape(0.62, -0.05))

        # Eyes follow the nearest food, with an occasional blink
        fx, fy = to_pixels(food)
        gaze = math.atan2(fy - cy, fx - cx)
        blinking = now % 3.4 < 0.13
        for side in (-1, 1):
            pygame.draw.circle(surface, self.skin["cheek"], at(0.22, side * 0.35), size * 0.07)
            eye = at(0.12, side * 0.27)
            if blinking:
                pygame.draw.line(surface, INK, at(0.12, side * 0.20), at(0.12, side * 0.34), 5)
                continue
            pygame.draw.circle(surface, WHITE, eye, size * 0.125)
            pupil = (eye[0] + math.cos(gaze) * size * 0.03, eye[1] + math.sin(gaze) * size * 0.03)
            pygame.draw.circle(surface, INK, pupil, size * 0.092)
            pygame.draw.circle(surface, WHITE, (pupil[0] - size * 0.03, pupil[1] - size * 0.035),
                               size * 0.034)

        # Mouth opens when food is close, otherwise it smiles
        near = math.hypot(fx - cx, fy - cy) < size * 2.3
        if near:
            mouth = [at(0.33 + math.cos(i * math.tau / 16) * 0.085,
                        math.sin(i * math.tau / 16) * 0.15) for i in range(16)]
            pygame.draw.polygon(surface, (150, 34, 74), mouth)
            pygame.draw.circle(surface, (255, 120, 140), at(0.30, 0), size * 0.055)
        else:
            for i in range(17):
                f = i / 8 - 1
                pygame.draw.circle(surface, INK, at(0.38 - 0.09 * f * f, f * 0.17), 2.6)
        for side in (-1, 1):
            pygame.draw.circle(surface, self.skin["dark"], at(0.44, side * 0.05), 2.5)

        if settings.christmas:  # Santa hat, its tip trailing behind
            tip = (-0.66, math.sin(now * 4) * 0.10)
            pygame.draw.polygon(surface, HAT_RED, [
                at(-0.08, -0.30), at(-0.30, -0.25), at(tip[0], tip[1] - 0.04),
                at(tip[0], tip[1] + 0.04), at(-0.30, 0.25), at(-0.08, 0.30)])
            for i in range(11):
                f = i / 5 - 1
                pygame.draw.circle(surface, WHITE, at(-0.03 - 0.07 * f * f, f * 0.30), size * 0.065)
            pygame.draw.circle(surface, WHITE, at(*tip), size * 0.09)


# --- Interface ---------------------------------------------------------------

def draw_text(text, text_font, color, center):
    shadow = text_font.render(text, True, (8, 20, 48))
    screen.blit(shadow, shadow.get_rect(center=(center[0] + 2, center[1] + 3)))
    label = text_font.render(text, True, color)
    screen.blit(label, label.get_rect(center=center))


def make_heart(color):
    big = pygame.Surface((104, 104), pygame.SRCALPHA)
    points = []
    for i in range(60):
        t = i * math.tau / 60
        points.append((52 + 2.9 * 16 * math.sin(t) ** 3,
                       48 - 2.9 * (13 * math.cos(t) - 5 * math.cos(2 * t)
                                   - 2 * math.cos(3 * t) - math.cos(4 * t))))
    pygame.draw.polygon(big, color, points)
    if color == ACCENT:
        pygame.draw.circle(big, (255, 214, 226), (32, 32), 8)
    return pygame.transform.smoothscale(big, (28, 28))


HEART = make_heart(ACCENT)
HEART_EMPTY = make_heart((52, 74, 108))


def draw_hud(score, level, level_score, lives):
    pygame.draw.rect(screen, (14, 28, 62), (0, 0, BOARD, HUD_HEIGHT))
    middle = HUD_HEIGHT // 2
    draw_menu_button(screen, MENU_BUTTON, small_font)
    label = font.render(f"Score  {score}", True, WHITE)
    screen.blit(label, label.get_rect(midleft=(MENU_BUTTON.right + 18, middle)))
    for i in range(START_LIVES):
        heart = HEART if i < lives else HEART_EMPTY
        screen.blit(heart, heart.get_rect(center=(BOARD // 2 + (i - 1) * 36, middle)))
    label = font.render(f"Level  {level}", True, WHITE)
    screen.blit(label, label.get_rect(midright=(BOARD - 18, middle)))

    # Progress towards the next level
    fraction = 1 if level >= MAX_LEVEL else level_score / POINTS_PER_LEVEL
    pygame.draw.rect(screen, (30, 50, 92), (0, HUD_HEIGHT - 4, BOARD, 4))
    pygame.draw.rect(screen, ACCENT, (0, HUD_HEIGHT - 4, BOARD * fraction, 4))


def draw_panel(title, title_color, lines):
    """Dim the board and show a title with lines of text."""
    dim = pygame.Surface((BOARD, BOARD))  # Much faster to blend than one with SRCALPHA
    dim.fill((6, 16, 46))
    dim.set_alpha(60)
    screen.blit(dim, (0, HUD_HEIGHT))
    # Sits above the axolotl, which waits in the middle or lower down
    y = HUD_HEIGHT + BOARD * 0.24
    draw_text(title, big_font, title_color, (BOARD // 2, y))
    for i, line in enumerate(lines):
        draw_text(line, font, WHITE, (BOARD // 2, y + 62 + i * 32))


def option_rect(index):
    """Where an option's row goes. Rows are taller on touch screens."""
    spacing, height = (52, 46) if settings.touch else (38, 36)
    rect = pygame.Rect(0, 0, 340, height)
    rect.center = (BOARD // 2, HUD_HEIGHT + BOARD * 0.24 + 66 + index * spacing)
    return rect


def draw_menu(options, choices, selected):
    """Show the title screen, with a row for each option."""
    draw_panel("Axolotl", TITLE_COLOR, [])
    middle = BOARD // 2
    for i, name in enumerate(options):
        row = option_rect(i)
        y = row.centery
        if i == selected or settings.touch:
            pygame.draw.rect(screen, (24, 48, 96), row, border_radius=row.height // 2)
            for side in (-1, 1):
                x = middle + 60 + side * 86
                pygame.draw.polygon(screen, ACCENT, [(x + side * 9, y), (x, y - 8), (x, y + 8)])
        draw_text(name, font, WHITE, (middle - 105, y))
        draw_text(choices[name], font, TITLE_COLOR, (middle + 60, y))
    if settings.touch:
        lines = ["Tap to start", "Swipe to steer"]
    else:
        lines = ["Arrow keys to choose", "Space to start"]
        if not WEB:
            lines.append("F for full screen")
    for i, line in enumerate(lines):
        draw_text(line, font, WHITE, (middle, HUD_HEIGHT + BOARD * 0.68 + i * 34))


# --- Game --------------------------------------------------------------------

class Game:
    title = "Axolotl"
    OPTIONS = {"Speed": list(START_SPEEDS), "Color": list(SKINS)}

    def __init__(self):
        global screen
        screen = self.screen = pygame.Surface((BOARD, BOARD + HUD_HEIGHT))
        self.light = make_light()
        self.next_scene = None
        self.touch_start = None  # Where the current swipe started
        self.swiped = False
        self.choices = {"Speed": "Medium", "Color": "Pink"}
        self.selected = 0
        self.canvas = pygame.Surface((BOARD * SS, BOARD * SS))
        self.shadow = pygame.Surface((BOARD * SS, BOARD * SS), pygame.SRCALPHA)
        self.axolotl = Axolotl()
        self.bubbles = []
        self.snow = Snow(BOARD, BOARD + HUD_HEIGHT) if settings.christmas else None
        self.now = 0.0
        self.restart()

    def restart(self):
        self.score = 0
        self.lives = START_LIVES
        self.game_over = False
        self.start_level(1)

    def start_level(self, level):
        self.level = level
        self.level_score = 0
        self.obstacles = get_level_obstacles(level)
        self.background = make_background(level, self.obstacles)
        self.small_background = pygame.transform.smoothscale(self.background, (BOARD, BOARD))
        self.waiting = True
        self.shake = 0.0
        self.spawn()

    @property
    def in_menu(self):
        return self.waiting and self.level == 1

    @property
    def speed(self):
        return START_SPEEDS[self.choices["Speed"]] + (self.level - 1) * SPEED_PER_LEVEL

    def navigate_menu(self, direction):
        dx, dy = direction
        self.selected = (self.selected + dy) % len(self.OPTIONS)
        name = list(self.OPTIONS)[self.selected]
        values = self.OPTIONS[name]
        index = values.index(self.choices[name]) + dx
        self.choices[name] = values[index % len(values)]
        self.axolotl.skin = SKINS[self.choices["Color"]]

    def spawn(self):
        self.axolotl.reset(LEVEL_SPAWNS.get(self.level, DEFAULT_SPAWN))
        self.foods = []
        for _ in range(WORM_COUNT):
            self.add_food()
        self.progress = 1.0  # How far through the current one-cell move we are
        self.pause = 0.0

    def add_food(self):
        self.foods.append(get_random_food(self.axolotl.cells, self.obstacles, self.foods))

    def burst(self, cell, count, speed):
        x, y = to_pixels(cell)
        for _ in range(count):
            angle, v = random.uniform(0, math.tau), random.uniform(0.3, 1) * speed
            self.bubbles.append(Bubble(x, y, math.cos(angle) * v, math.sin(angle) * v,
                                       random.uniform(0.6, 1.6)))

    def step(self):
        """Advance the axolotl by one cell."""
        head = self.axolotl.next_head()
        in_bounds = 0 <= head[0] < GRID_SIZE and 0 <= head[1] < GRID_SIZE
        if not in_bounds or head in self.obstacles or head in self.axolotl.cells:
            self.burst(self.axolotl.trail[0], 34, 520)
            self.shake = 0.35
            self.lives -= 1
            if self.lives <= 0:
                self.game_over = True
                self.progress = 1.0
            else:
                self.spawn()
                self.pause = RESPAWN_PAUSE
            return

        ate = head in self.foods
        self.axolotl.move(head, ate)
        if ate:
            self.score += 10
            self.level_score += 10
            self.burst(head, 12, 300)
            if self.level_score >= POINTS_PER_LEVEL and self.level < MAX_LEVEL:
                self.start_level(self.level + 1)
            else:
                self.foods.remove(head)
                self.add_food()

    def handle_key(self, key):
        directions = {pygame.K_UP: (0, -1), pygame.K_DOWN: (0, 1),
                      pygame.K_LEFT: (-1, 0), pygame.K_RIGHT: (1, 0)}
        if self.game_over:
            if key == pygame.K_SPACE:
                self.restart()
            elif key == pygame.K_q:
                self.next_scene = "Menu"
        elif self.waiting:
            if key == pygame.K_SPACE:
                self.waiting = False
            elif self.in_menu and key in directions:
                self.navigate_menu(directions[key])
        elif key in directions and self.pause <= 0:
            # Keys are ignored while respawning, so a late press from before the
            # crash can't steer the new life into a wall
            self.axolotl.turn(directions[key])

    def handle_event(self, event):
        if event.type == pygame.KEYDOWN:
            self.handle_key(event.key)
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if MENU_BUTTON.collidepoint(to_scene(event.pos, screen.get_size())):
                self.next_scene = "Menu"

    def handle_touch(self, kind, finger, point):
        if kind == pygame.FINGERDOWN:
            self.touch_start = point
            self.swiped = False
        elif self.touch_start is None:
            return
        elif kind == pygame.FINGERMOTION:
            dx, dy = point[0] - self.touch_start[0], point[1] - self.touch_start[1]
            # While playing, one touch can make several turns
            if max(abs(dx), abs(dy)) < SWIPE or (self.swiped and self.waiting):
                return
            if abs(dx) > abs(dy):
                self.handle_key(pygame.K_RIGHT if dx > 0 else pygame.K_LEFT)
            else:
                self.handle_key(pygame.K_DOWN if dy > 0 else pygame.K_UP)
            self.touch_start = point
            self.swiped = True
        elif kind == pygame.FINGERUP:
            self.touch_start = None
            if not self.swiped:
                self.handle_tap(point)

    def handle_tap(self, point):
        if hits(MENU_BUTTON, point, 32):
            self.next_scene = "Menu"
            return
        if self.in_menu:
            for i in range(len(self.OPTIONS)):
                if option_rect(i).collidepoint(point):
                    self.selected = i
                    on_left_arrow = BOARD // 2 - 60 < point[0] < BOARD // 2 + 10
                    self.navigate_menu((-1 if on_left_arrow else 1, 0))
                    return
        if self.waiting or self.game_over:
            self.handle_key(pygame.K_SPACE)

    def update(self, dt):
        self.now += dt
        self.shake = max(0, self.shake - dt)
        if self.snow:
            self.snow.update(dt)
        elif random.random() < dt * 1.6:
            self.bubbles.append(Bubble(random.uniform(0, BOARD * SS), BOARD * SS + 30))
        self.bubbles = [b for b in self.bubbles if b.update(dt)]
        if self.game_over or self.waiting:
            return
        if self.pause > 0:
            self.pause -= dt
            return
        self.progress += dt * self.speed
        if self.progress >= 1:
            self.progress -= 1
            self.step()
        self.axolotl.update(dt)

    def draw(self):
        # Flicker while respawning
        body = None
        if self.pause <= 0 or int(self.pause * 12) % 2 == 0:
            body = self.axolotl.spine(min(1, self.progress), self.now)
        circles = []
        if body:
            circles += [(x, y, C) for x, y, *_ in body[0][::5]]
            circles.append((*body[0][0][:2], C * 1.4))  # The head, with its gills
        axolotl_areas = areas_around(circles)
        circles += [(*to_pixels(food), C) for food in self.foods]
        circles += [(bubble.x, bubble.y, 20) for bubble in self.bubbles]
        areas = areas_around(circles)

        for area in areas:
            self.canvas.blit(self.background, area, area)
        for food in self.foods:
            draw_worm(self.canvas, food, self.now)
        if body:
            nearest = min(self.foods, key=lambda food: math.dist(food, self.axolotl.trail[0]))
            self.axolotl.draw(self.canvas, self.shadow, axolotl_areas, body, self.now, nearest)
        for bubble in self.bubbles:
            bubble.draw(self.canvas)

        board = self.small_background.copy()
        for area in areas:
            small = pygame.transform.smoothscale(self.canvas.subsurface(area),
                                                 (area.width // SS, area.height // SS))
            board.blit(small, (area.x // SS, area.y // SS))
        board.blit(self.light, (math.sin(self.now * 0.35) * 70 - 80, 0),
                   special_flags=pygame.BLEND_RGB_ADD)
        screen.fill((14, 28, 62))
        wobble = self.shake * 26
        screen.blit(board, (random.uniform(-wobble, wobble),
                            HUD_HEIGHT + random.uniform(-wobble, wobble)))
        if self.snow:
            self.snow.draw(screen)
        draw_hud(self.score, self.level, self.level_score, self.lives)
        if settings.christmas:
            draw_lights(screen, BOARD, self.now)
        if self.game_over:
            draw_panel("Game over", ACCENT,
                       [f"Final score {self.score}, level {self.level}, "
                        f"{self.choices['Speed'].lower()}",
                        "Tap to play again" if settings.touch
                        else "Space to restart, Q for the menu"])
        elif self.in_menu:
            draw_menu(self.OPTIONS, self.choices, self.selected)
        elif self.waiting:
            draw_panel(f"Level {self.level}", TITLE_COLOR, [
                "Tap to start" if settings.touch else "Press Space to start"])
