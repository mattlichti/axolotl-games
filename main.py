"""Axolotl Games: runs the menu and the games, on the desktop or in a browser."""
import argparse
import asyncio
import platform

import pygame

import minesweeper.game
import pinball.game
import snake.game
from menu import GAMES, Menu
from shared import WEB, is_portrait, settings, show_scene, to_scene, viewport

FPS = 60
VIEWPORT_CHECK = 0.25  # Seconds between checks for the page being resized or rotated
SCENES = {"Menu": Menu, "Snake": snake.game.Game, "Minesweeper": minesweeper.game.Game,
          "Pinball": pinball.game.Game}
MOUSE_EVENTS = (pygame.MOUSEBUTTONDOWN, pygame.MOUSEBUTTONUP, pygame.MOUSEMOTION)
FINGER_EVENTS = (pygame.FINGERDOWN, pygame.FINGERUP, pygame.FINGERMOTION)


def web_window_size(scene_size, page_size):
    """The smallest window that holds a scene and is the same shape as the page.
    The page then scales it up or down to fit."""
    width, height = scene_size
    ratio = page_size[0] / max(1, page_size[1])
    return max(width, round(height * ratio)), max(height, round(width / ratio))


class App:
    def __init__(self, scene_name, fullscreen):
        self.fullscreen = fullscreen
        self.running = True
        self.name = None
        self.window_for = None  # The scene size the window was opened for
        self.page_size = viewport() if WEB else None
        self.since_check = 0.0
        self.show(scene_name)

    def show(self, name):
        if name == "Menu" and self.name:
            self.scene = Menu(selected=self.name)
        else:
            self.scene = SCENES[name]()
        self.name = name
        self.fit_window()
        pygame.display.set_caption(self.scene.title)

    def fit_window(self):
        """Open a window to suit the scene, if the current one doesn't."""
        size = self.scene.screen.get_size()
        if size == self.window_for:
            return
        if WEB:
            pygame.display.set_mode(web_window_size(size, self.page_size))
            platform.window.window_resize()
        elif self.fullscreen:
            if not pygame.display.get_surface():
                pygame.display.set_mode((0, 0), pygame.FULLSCREEN)
        else:
            pygame.display.set_mode(size)
        self.window_for = size

    def set_fullscreen(self, enabled):
        self.fullscreen = enabled
        if enabled:
            pygame.display.set_mode((0, 0), pygame.FULLSCREEN)
        else:
            pygame.display.set_mode(self.scene.screen.get_size())

    def check_viewport(self, dt):
        """Follow the page being resized, or a phone being rotated."""
        self.since_check += dt
        if self.since_check < VIEWPORT_CHECK:
            return
        self.since_check = 0.0
        if viewport() != self.page_size:
            self.page_size = viewport()
            self.window_for = None
            if self.name == "Menu" and self.scene.portrait != is_portrait():
                self.scene = Menu(self.scene.selected)
            self.fit_window()

    def handle_finger(self, event):
        settings.touch = True
        width, height = pygame.display.get_surface().get_size()
        point = to_scene((event.x * width, event.y * height), self.scene.screen.get_size())
        self.scene.handle_touch(event.type, event.finger_id, point)

    def handle_event(self, event):
        # Fingers are only for browsers, as a Mac's trackpad also sends them.
        # Browsers' touches send mouse events too, which would count them twice.
        if event.type in FINGER_EVENTS:
            if WEB:
                self.handle_finger(event)
        elif WEB and event.type in MOUSE_EVENTS and event.touch:
            return
        elif event.type == pygame.QUIT:
            self.running = False
        elif event.type == pygame.KEYDOWN and event.key == pygame.K_f and not WEB:
            self.set_fullscreen(not self.fullscreen)
        elif event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
            if self.fullscreen:
                self.set_fullscreen(False)
            elif self.name != "Menu":
                self.show("Menu")
            elif not WEB:
                self.running = False
        else:
            if event.type == pygame.KEYDOWN:
                settings.touch = False
            self.scene.handle_event(event)
        if self.scene.next_scene:
            self.show(self.scene.next_scene)


def parse_args():
    parser = argparse.ArgumentParser(description="Axolotl Games")
    parser.add_argument("game", nargs="?", default="menu", type=str.lower,
                        choices=["menu", *(name.lower() for name in GAMES)])
    parser.add_argument("--christmas", action="store_true")
    parser.add_argument("--fullscreen", action="store_true")
    return parser.parse_args([] if WEB else None)


async def main():
    args = parse_args()
    settings.christmas = args.christmas
    if WEB:
        settings.touch = platform.window.matchMedia("(pointer: coarse)").matches
    app = App(args.game.title(), args.fullscreen)
    clock = pygame.time.Clock()
    while app.running:
        dt = min(clock.tick(FPS) / 1000, 0.05)
        for event in pygame.event.get():
            app.handle_event(event)
        if WEB:
            app.check_viewport(dt)
        app.scene.update(dt)
        app.scene.draw()
        app.fit_window()
        show_scene(app.scene.screen)
        await asyncio.sleep(0)  # Lets the browser draw the frame
    pygame.quit()


asyncio.run(main())
