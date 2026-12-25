"""The pinball table: its layout, physics and scoring, with no drawing."""
import math
import random

WIDTH, HEIGHT = 520, 720
STEP = 1 / 960  # Fixed physics step, short enough that balls can't pass through walls
GRAVITY = 700
MAX_SPEED = 1500
BALL_RADIUS = 10
WALL_RADIUS = 3  # Walls are lines with rounded ends, this thick on each side

# The top of the table is a half circle joining the two outer walls
ARCH_X, ARCH_Y, ARCH_RADIUS = 260, 260, 250
MIDDLE = 244  # The playfield, left of the launch lane, is symmetrical about this
LEFT, DIVIDER, RIGHT = 10, 478, 510
GATE = ((506, 196), (DIVIDER, 234))  # Lets balls out of the launch lane, but not back in

START_BALLS = 3
MAX_BALLS_IN_PLAY = 3
MAX_MULTIPLIER = 5
SAVE_TIME = 8  # A ball lost this soon after its launch is given back
CHARGE_TIME = 1.0
LAUNCH_X, LAUNCH_Y = 494, 680
MIN_LAUNCH, MAX_LAUNCH = 760, 1300
AUTO_LAUNCH = 1150
NUDGE_COOLDOWN = 1.0

WORD = "AXOLOTL"
LANE_Y = 100
LANES = [190, 244, 298]  # The first three letters are lanes; the rest are targets
LANE_POSTS = [163, 217, 271, 325]
BUMPERS = [(184, 215), (304, 215), (244, 305)]
BUMPER_RADIUS = 28
BUMPER_KICK, SLING_KICK = 560, 520

BUMPER_POINTS, SLING_POINTS = 100, 10
LETTER_POINTS, LIT_LETTER_POINTS, WORD_POINTS = 500, 50, 5000


def mirror(point):
    return 2 * MIDDLE - point[0], point[1]


SLING = [(82, 480), (128, 575), (82, 551)]  # The first edge is the one that kicks
GUIDE = [(44, 470), (44, 567), (146, 621)]  # Leads balls down to the flipper
# Holds the targets. The ledge on top throws balls back toward the bumpers.
BANK = [(LEFT, 308), (34, 325), (34, 425), (LEFT, 460)]
TARGETS = [((34, 338), (34, 376)), ((34, 384), (34, 422))]
TARGETS += [tuple(mirror(point) for point in target) for target in TARGETS]


class Wall:
    def __init__(self, a, b, bounce=0.45, sling=None, target=None):
        self.a, self.b = a, b
        self.bounce = bounce
        self.sling = sling  # 0 or 1 for the left or right slingshot
        self.target = target  # Index into WORD
        self.dx, self.dy = b[0] - a[0], b[1] - a[1]
        self.length_squared = self.dx ** 2 + self.dy ** 2

    def closest(self, x, y):
        t = ((x - self.a[0]) * self.dx + (y - self.a[1]) * self.dy) / self.length_squared
        t = max(0.0, min(1.0, t))
        return self.a[0] + t * self.dx, self.a[1] + t * self.dy


def make_walls():
    walls = [Wall((LEFT, ARCH_Y), (LEFT, HEIGHT + 40)), Wall((RIGHT, ARCH_Y), (RIGHT, HEIGHT + 40)),
             Wall(GATE[1], (DIVIDER, HEIGHT + 40))]
    walls += [Wall((x, LANE_Y - 20), (x, LANE_Y + 20)) for x in LANE_POSTS]
    for side, place in enumerate((lambda point: point, mirror)):
        sling, guide, bank = ([place(p) for p in shape] for shape in (SLING, GUIDE, BANK))
        walls.append(Wall(sling[0], sling[1], sling=side))
        walls += [Wall(sling[1], sling[2]), Wall(sling[2], sling[0])]
        walls += [Wall(a, b, bounce=0.2) for a, b in zip(guide, guide[1:])]
        walls.append(Wall(bank[0], bank[1], bounce=0.9))
        walls += [Wall(a, b) for a, b in zip(bank[1:], bank[2:])]
    # Targets stand slightly proud of their bank, so balls touch them first
    for i, (a, b) in enumerate(TARGETS):
        out = 1 if a[0] < MIDDLE else -1
        walls.append(Wall((a[0] + out, a[1]), (b[0] + out, b[1]), target=len(LANES) + i))
    return walls


class Flipper:
    LENGTH, RADIUS = 76, 8
    REST = math.radians(28)  # Angle below horizontal; raised is the same angle above
    SPEED = 15  # Radians per second

    def __init__(self, pivot, side):
        self.pivot = pivot
        self.side = side  # 1 points right, -1 points left
        self.angle = self.REST
        self.velocity = 0.0
        self.held = False

    @property
    def tip(self):
        return (self.pivot[0] + self.side * math.cos(self.angle) * self.LENGTH,
                self.pivot[1] + math.sin(self.angle) * self.LENGTH)

    def step(self):
        goal = -self.REST if self.held else self.REST
        change = max(-self.SPEED * STEP, min(self.SPEED * STEP, goal - self.angle))
        self.angle += change
        self.velocity = change / STEP


class Ball:
    def __init__(self, x=LAUNCH_X, y=LAUNCH_Y, vx=0.0, vy=0.0):
        self.x, self.y, self.vx, self.vy = x, y, vx, vy
        self.launched = False  # Whether it has left the launch lane
        self.lane = None  # The letter lane it is in


class Table:
    def __init__(self, rng=random):
        self.rng = rng
        self.walls = make_walls()
        self.gate = Wall(*GATE)
        pivot = (152, 630)
        self.flippers = [Flipper(pivot, 1), Flipper(mirror(pivot), -1)]
        self.score = 0
        self.balls_left = START_BALLS  # Including the one being played
        self.lit = set()  # Indexes of the letters lit so far
        self.events = []  # (kind, index, points, position), for whoever draws the table
        self.unspent = 0.0
        self.charging = False
        self.charge = 0.0
        self.nudge_wait = 0.0
        self.start_ball()

    @property
    def over(self):
        return self.balls_left == 0

    @property
    def waiting_ball(self):
        """The ball resting on the plunger, if any."""
        for ball in self.balls:
            if not ball.launched and ball.y > LAUNCH_Y - 2 and abs(ball.vy) < 30:
                return ball
        return None

    def start_ball(self):
        self.balls = [Ball()]
        self.multiplier = 1
        self.save_left = 0.0
        self.save_used = False

    def press_plunger(self):
        self.charging = self.waiting_ball is not None

    def release_plunger(self):
        ball = self.waiting_ball
        if self.charging and ball:
            ball.vy = -(MIN_LAUNCH + (MAX_LAUNCH - MIN_LAUNCH) * self.charge)
        self.charging = False
        self.charge = 0.0

    def nudge(self):
        """Jolt the table, which can rescue a ball."""
        if self.nudge_wait > 0:
            return
        self.nudge_wait = NUDGE_COOLDOWN
        for ball in self.balls:
            if ball.launched:
                ball.vx += self.rng.choice((-1, 1)) * 90
                ball.vy -= 130
        self.events.append(("nudge", 0, 0, None))

    def update(self, dt):
        if self.over:
            return
        if self.charging:
            self.charge = min(1.0, self.charge + dt / CHARGE_TIME)
        self.nudge_wait = max(0.0, self.nudge_wait - dt)
        self.save_left = max(0.0, self.save_left - dt)
        self.unspent += dt
        while self.unspent >= STEP and not self.over:
            self.unspent -= STEP
            self.step()

    def step(self):
        for flipper in self.flippers:
            flipper.step()
        for ball in list(self.balls):
            self.move(ball)
        for i, ball in enumerate(self.balls):
            for other in self.balls[i + 1:]:
                self.collide_balls(ball, other)
        if any(ball.y > HEIGHT + 2 * BALL_RADIUS for ball in self.balls):
            self.drain()

    def drain(self):
        self.balls = [ball for ball in self.balls if ball.y <= HEIGHT + 2 * BALL_RADIUS]
        if self.balls:
            return
        if self.save_left > 0:
            self.save_left = 0.0
            self.balls = [Ball()]
            self.events.append(("save", 0, 0, None))
            return
        self.balls_left -= 1
        self.events.append(("lost", 0, 0, None))
        if not self.over:
            self.start_ball()

    def add_score(self, kind, index, points, position):
        points *= self.multiplier
        self.score += points
        self.events.append((kind, index, points, position))

    def light(self, index, position):
        if index in self.lit:
            self.add_score("letter", index, LIT_LETTER_POINTS, position)
            return
        self.lit.add(index)
        self.add_score("letter", index, LETTER_POINTS, position)
        if len(self.lit) == len(WORD):
            self.add_score("word", 0, WORD_POINTS, (MIDDLE, 400))
            self.lit.clear()
            self.multiplier = min(MAX_MULTIPLIER, self.multiplier + 1)
            if len(self.balls) < MAX_BALLS_IN_PLAY:
                self.balls.append(Ball(vy=-AUTO_LAUNCH))

    # --- Physics ---

    def move(self, ball):
        ball.vy += GRAVITY * STEP
        speed = math.hypot(ball.vx, ball.vy)
        if speed > MAX_SPEED:
            ball.vx *= MAX_SPEED / speed
            ball.vy *= MAX_SPEED / speed
        ball.x += ball.vx * STEP
        ball.y += ball.vy * STEP

        if not ball.launched:
            if ball.y > LAUNCH_Y:  # Resting on the plunger
                ball.y = LAUNCH_Y
                ball.vy = -ball.vy * 0.2 if ball.vy > 60 else 0.0
            elif ball.y < 180 or ball.x < DIVIDER - 20:
                ball.launched = True
                if not self.save_used:
                    self.save_used = True
                    self.save_left = SAVE_TIME

        self.collide_arch(ball)
        for wall in self.walls:
            self.collide_wall(ball, wall)
        if ball.launched:
            self.collide_wall(ball, self.gate)
        for i, bumper in enumerate(BUMPERS):
            self.collide_bumper(ball, i, bumper)
        for flipper in self.flippers:
            self.collide_flipper(ball, flipper)
        self.check_lanes(ball)

    def scatter(self, normal):
        """Turn a kick slightly at random, so balls can't repeat a path forever."""
        angle = math.atan2(normal[1], normal[0]) + self.rng.uniform(-0.12, 0.12)
        return math.cos(angle), math.sin(angle)

    @staticmethod
    def push_out(ball, point, reach):
        """Move a ball out of a shape, returning the direction it was pushed."""
        dx, dy = ball.x - point[0], ball.y - point[1]
        if abs(dx) >= reach or abs(dy) >= reach:
            return None
        distance = math.hypot(dx, dy)
        if distance >= reach or distance == 0:
            return None
        nx, ny = dx / distance, dy / distance
        ball.x, ball.y = point[0] + nx * reach, point[1] + ny * reach
        return nx, ny

    @staticmethod
    def bounce(ball, normal, bounce, surface=(0.0, 0.0), kick=0.0):
        """Bounce off a surface, returning the speed at which the ball hit it."""
        nx, ny = normal
        toward = -((ball.vx - surface[0]) * nx + (ball.vy - surface[1]) * ny)
        if toward <= 0:
            return 0.0
        away = max(kick, toward * bounce if toward > 40 else 0.0)  # Slow balls settle
        ball.vx += (toward + away) * nx
        ball.vy += (toward + away) * ny
        return toward

    def collide_arch(self, ball):
        if ball.y >= ARCH_Y:
            return
        dx, dy = ball.x - ARCH_X, ball.y - ARCH_Y
        distance = math.hypot(dx, dy)
        reach = ARCH_RADIUS - WALL_RADIUS - BALL_RADIUS
        if distance > reach:
            nx, ny = dx / distance, dy / distance
            ball.x, ball.y = ARCH_X + nx * reach, ARCH_Y + ny * reach
            self.bounce(ball, (-nx, -ny), 0.3)

    def collide_wall(self, ball, wall):
        normal = self.push_out(ball, wall.closest(ball.x, ball.y), WALL_RADIUS + BALL_RADIUS)
        if not normal:
            return
        facing = normal[0] if wall.sling == 0 else -normal[0]
        kicks = wall.sling is not None and facing > 0.5
        speed = -(ball.vx * normal[0] + ball.vy * normal[1])
        if kicks and speed > 60:
            self.bounce(ball, self.scatter(normal), wall.bounce, kick=SLING_KICK)
            self.add_score("sling", wall.sling, SLING_POINTS, (ball.x, ball.y))
            return
        self.bounce(ball, normal, wall.bounce)
        if wall.target is not None and speed > 40:
            self.light(wall.target, (ball.x, ball.y))

    def collide_bumper(self, ball, index, center):
        normal = self.push_out(ball, center, BUMPER_RADIUS + BALL_RADIUS)
        if not normal:
            return
        if self.bounce(ball, self.scatter(normal), 0.6, kick=BUMPER_KICK):
            self.add_score("bumper", index, BUMPER_POINTS, center)

    def collide_flipper(self, ball, flipper):
        (px, py), (tx, ty) = flipper.pivot, flipper.tip
        dx, dy = tx - px, ty - py
        t = ((ball.x - px) * dx + (ball.y - py) * dy) / flipper.LENGTH ** 2
        t = max(0.0, min(1.0, t))
        point = (px + t * dx, py + t * dy)
        normal = self.push_out(ball, point, flipper.RADIUS + BALL_RADIUS)
        if normal:
            spin = flipper.velocity * flipper.side
            surface = (-spin * (point[1] - py), spin * (point[0] - px))
            self.bounce(ball, normal, 0.35, surface)

    def collide_balls(self, ball, other):
        dx, dy = other.x - ball.x, other.y - ball.y
        distance = math.hypot(dx, dy)
        if distance >= 2 * BALL_RADIUS or distance == 0:
            return
        nx, ny = dx / distance, dy / distance
        overlap = BALL_RADIUS - distance / 2
        ball.x, ball.y = ball.x - nx * overlap, ball.y - ny * overlap
        other.x, other.y = other.x + nx * overlap, other.y + ny * overlap
        toward = (ball.vx - other.vx) * nx + (ball.vy - other.vy) * ny
        if toward > 0:
            change = toward * 0.95
            ball.vx, ball.vy = ball.vx - change * nx, ball.vy - change * ny
            other.vx, other.vy = other.vx + change * nx, other.vy + change * ny

    def check_lanes(self, ball):
        lane = None
        if abs(ball.y - LANE_Y) < 12:
            lane = next((i for i, x in enumerate(LANES) if abs(ball.x - x) < 24), None)
        if lane is not None and lane != ball.lane:
            self.light(lane, (LANES[lane], LANE_Y))
        ball.lane = lane
