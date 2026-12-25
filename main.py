"""Axolotl Games: runs the menu and the games, on the desktop or in a browser."""
import argparse
import asyncio

import pygame

import minesweeper.game
import pinball.game
import snake.game
from menu import GAMES, Menu
from shared import WEB, settings, show_scene

FPS = 60
WEB_SIZE = (1080, 776)  # Big enough for any scene. The page scales it to fit the browser
SCENES = {"Menu": Menu, "Snake": snake.game.Game, "Minesweeper": minesweeper.game.Game,
          "Pinball": pinball.game.Game}


class App:
    def __init__(self, scene_name, fullscreen):
        self.fullscreen = fullscreen
        self.running = True
        self.window_for = None  # The scene size the window was opened for
        self.show(scene_name)

    def show(self, name):
        if name == "Menu" and self.window_for:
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
            if not self.window_for:
                pygame.display.set_mode(WEB_SIZE)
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

    def handle_event(self, event):
        if event.type == pygame.QUIT:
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
    app = App(args.game.title(), args.fullscreen)
    clock = pygame.time.Clock()
    while app.running:
        dt = min(clock.tick(FPS) / 1000, 0.05)
        for event in pygame.event.get():
            app.handle_event(event)
        app.scene.update(dt)
        app.scene.draw()
        app.fit_window()
        show_scene(app.scene.screen)
        await asyncio.sleep(0)  # Lets the browser draw the frame
    pygame.quit()


asyncio.run(main())
