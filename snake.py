import array
from collections import deque
from dataclasses import dataclass
import json
import math
from pathlib import Path
import random
import sys

import pygame


# --- Window & Grid Configuration ---
CELL_SIZE = 25
GRID_COLS = 28
GRID_ROWS = 24
ARENA_W = GRID_COLS * CELL_SIZE  # 700
ARENA_H = GRID_ROWS * CELL_SIZE  # 600

PADDING_X = 20
HUD_HEIGHT = 72
PADDING_BOTTOM = 20

WINDOW_W = ARENA_W + PADDING_X * 2  # 740
WINDOW_H = HUD_HEIGHT + ARENA_H + PADDING_BOTTOM  # 692
ARENA_X = PADDING_X
ARENA_Y = HUD_HEIGHT
FPS = 60

SAVE_PATH = Path(__file__).with_name("snake_highscore.json")


@dataclass(frozen=True)
class Theme:
    name: str
    bg: tuple[int, int, int]
    arena_bg: tuple[int, int, int]
    grid_line: tuple[int, int, int]
    border: tuple[int, int, int]
    border_glow: tuple[int, int, int]
    head: tuple[int, int, int]
    body_start: tuple[int, int, int]
    body_end: tuple[int, int, int]
    food: tuple[int, int, int]
    food_glow: tuple[int, int, int]
    bonus: tuple[int, int, int]
    accent: tuple[int, int, int]
    accent_hover: tuple[int, int, int]
    card_bg: tuple[int, int, int]
    text: tuple[int, int, int]
    muted: tuple[int, int, int]


THEMES: list[Theme] = [
    Theme(
        name="Neon Cyber",
        bg=(10, 14, 24),
        arena_bg=(14, 20, 34),
        grid_line=(24, 34, 56),
        border=(0, 229, 255),
        border_glow=(0, 140, 190),
        head=(80, 250, 255),
        body_start=(0, 210, 245),
        body_end=(68, 92, 255),
        food=(255, 72, 128),
        food_glow=(255, 50, 110),
        bonus=(255, 210, 60),
        accent=(0, 212, 255),
        accent_hover=(70, 232, 255),
        card_bg=(20, 28, 46),
        text=(240, 246, 255),
        muted=(140, 158, 190),
    ),
    Theme(
        name="Emerald Grove",
        bg=(11, 22, 16),
        arena_bg=(16, 32, 23),
        grid_line=(27, 50, 37),
        border=(84, 235, 140),
        border_glow=(38, 150, 82),
        head=(168, 255, 120),
        body_start=(76, 224, 126),
        body_end=(22, 138, 92),
        food=(255, 86, 86),
        food_glow=(235, 52, 62),
        bonus=(255, 208, 72),
        accent=(76, 224, 126),
        accent_hover=(120, 242, 160),
        card_bg=(22, 42, 31),
        text=(238, 250, 242),
        muted=(142, 176, 154),
    ),
    Theme(
        name="Sunset Synth",
        bg=(22, 11, 32),
        arena_bg=(32, 16, 46),
        grid_line=(50, 26, 70),
        border=(255, 94, 196),
        border_glow=(178, 42, 146),
        head=(255, 208, 92),
        body_start=(255, 118, 86),
        body_end=(224, 52, 168),
        food=(64, 248, 206),
        food_glow=(34, 206, 172),
        bonus=(255, 228, 102),
        accent=(255, 98, 184),
        accent_hover=(255, 140, 204),
        card_bg=(44, 22, 62),
        text=(252, 242, 255),
        muted=(182, 144, 200),
    ),
]


DIFFICULTIES: list[dict] = [
    {"name": "Chill", "base_tps": 7.5, "ramp": 0.18, "max_tps": 13.0},
    {"name": "Classic", "base_tps": 10.0, "ramp": 0.25, "max_tps": 17.5},
    {"name": "Turbo", "base_tps": 13.5, "ramp": 0.32, "max_tps": 22.0},
]

DIR_VECTORS: dict[str, tuple[int, int]] = {
    "up": (0, -1),
    "down": (0, 1),
    "left": (-1, 0),
    "right": (1, 0),
}

OPPOSITE_DIR: dict[str, str] = {
    "up": "down",
    "down": "up",
    "left": "right",
    "right": "left",
}


def lerp(a: float, b: float, t: float) -> float:
    return a + (b - a) * t


def lerp_color(
    c1: tuple[int, int, int], c2: tuple[int, int, int], t: float
) -> tuple[int, int, int]:
    t = max(0.0, min(1.0, t))
    return (
        int(lerp(c1[0], c2[0], t)),
        int(lerp(c1[1], c2[1], t)),
        int(lerp(c1[2], c2[2], t)),
    )


def clamp_color(c: tuple[int, int, int], delta: int) -> tuple[int, int, int]:
    return (
        max(0, min(255, c[0] + delta)),
        max(0, min(255, c[1] + delta)),
        max(0, min(255, c[2] + delta)),
    )


class SoundEngine:
    """Synthesizes crisp retro arcade sound effects without external audio files."""

    def __init__(self) -> None:
        self.enabled = True
        self.available = False
        self.sounds: dict[str, pygame.mixer.Sound] = {}
        try:
            if not pygame.mixer.get_init():
                pygame.mixer.init(frequency=44100, size=-16, channels=1, buffer=512)
            self.available = True
            self.sounds["eat"] = self._make_chime([(520, 0.055), (780, 0.075)], 0.24)
            self.sounds["bonus"] = self._make_chime(
                [(660, 0.05), (880, 0.05), (1175, 0.09)], 0.28
            )
            self.sounds["click"] = self._make_chime([(620, 0.03)], 0.14)
            self.sounds["gameover"] = self._make_chime(
                [(360, 0.09), (270, 0.11), (180, 0.20)], 0.28
            )
        except pygame.error:
            self.available = False

    def _make_chime(
        self, notes: list[tuple[float, float]], volume: float
    ) -> pygame.mixer.Sound:
        sample_rate = 44100
        samples = array.array("h")
        for freq, duration in notes:
            total = int(sample_rate * duration)
            for i in range(total):
                t = i / sample_rate
                env = min(1.0, i / 120.0) * max(0.0, 1.0 - (i / total) ** 1.6)
                wave = 0.7 * math.sin(2 * math.pi * freq * t) + 0.3 * math.sin(
                    4 * math.pi * freq * t
                )
                samples.append(int(32767 * volume * env * wave))
        return pygame.mixer.Sound(buffer=samples.tobytes())

    def play(self, key: str) -> None:
        if self.enabled and self.available and key in self.sounds:
            self.sounds[key].play()


@dataclass
class Particle:
    x: float
    y: float
    vx: float
    vy: float
    radius: float
    color: tuple[int, int, int]
    life: float
    max_life: float


@dataclass
class FloatingText:
    x: float
    y: float
    text: str
    color: tuple[int, int, int]
    life: float
    max_life: float


class Button:
    """Interactive rounded button with hover glow and keyboard/mouse feedback."""

    def __init__(
        self,
        rect: pygame.Rect,
        label: str,
        value: str = "",
        primary: bool = False,
        font_size: int = 20,
    ) -> None:
        self.rect = rect
        self.label = label
        self.value = value
        self.primary = primary
        self.font_size = font_size
        self.hover_amt = 0.0

    def update(self, mouse_pos: tuple[int, int], dt: float) -> bool:
        hovered = self.rect.collidepoint(mouse_pos)
        target = 1.0 if hovered else 0.0
        self.hover_amt += (target - self.hover_amt) * min(1.0, dt * 14.0)
        return hovered

    def contains(self, pos: tuple[int, int]) -> bool:
        return self.rect.collidepoint(pos)

    def draw(
        self,
        surface: pygame.Surface,
        theme: Theme,
        fonts: dict[int, pygame.font.Font],
        selected: bool = False,
    ) -> None:
        h = max(self.hover_amt, 0.65 if selected else 0.0)
        if self.primary:
            bg = lerp_color(theme.accent, theme.accent_hover, h)
            border_col = clamp_color(theme.accent_hover, 25)
            text_col = (12, 16, 26)
        else:
            bg = lerp_color(theme.card_bg, clamp_color(theme.card_bg, 22), h)
            border_col = lerp_color(theme.grid_line, theme.accent, 0.35 + 0.65 * h)
            text_col = theme.text

        if h > 0.05:
            glow_rect = self.rect.inflate(6, 6)
            glow_surf = pygame.Surface(glow_rect.size, pygame.SRCALPHA)
            alpha = int((65 if self.primary else 40) * h)
            pygame.draw.rect(
                glow_surf, (*theme.accent, alpha), glow_surf.get_rect(), border_radius=14
            )
            surface.blit(glow_surf, glow_rect.topleft)

        pygame.draw.rect(surface, bg, self.rect, border_radius=12)
        pygame.draw.rect(surface, border_col, self.rect, width=2, border_radius=12)

        font = fonts[self.font_size]
        if self.value:
            lbl_surf = font.render(self.label, True, theme.muted if not self.primary else text_col)
            val_surf = font.render(self.value, True, theme.accent if not self.primary else text_col)
            lbl_rect = lbl_surf.get_rect(midleft=(self.rect.x + 20, self.rect.centery))
            val_rect = val_surf.get_rect(midright=(self.rect.right - 20, self.rect.centery))
            surface.blit(lbl_surf, lbl_rect)
            surface.blit(val_surf, val_rect)
        else:
            lbl_surf = font.render(self.label, True, text_col)
            lbl_rect = lbl_surf.get_rect(center=self.rect.center)
            surface.blit(lbl_surf, lbl_rect)


class SnakeGame:
    def __init__(self, headless: bool = False) -> None:
        pygame.init()
        pygame.display.set_caption("Neon Snake // Arcade")
        flags = 0 if headless else pygame.DOUBLEBUF
        self.screen = pygame.display.set_mode((WINDOW_W, WINDOW_H), flags)
        self.clock = pygame.time.Clock()
        self.sound = SoundEngine()

        self.fonts = {
            13: pygame.font.SysFont("bahnschrift,arial", 13),
            15: pygame.font.SysFont("bahnschrift,arial", 15, bold=True),
            18: pygame.font.SysFont("bahnschrift,arial", 18, bold=True),
            20: pygame.font.SysFont("bahnschrift,arial", 20, bold=True),
            24: pygame.font.SysFont("bahnschrift,arial", 24, bold=True),
            28: pygame.font.SysFont("bahnschrift,arial", 28, bold=True),
            44: pygame.font.SysFont("bahnschrift,arial", 44, bold=True),
        }

        self.theme_idx = 0
        self.diff_idx = 1  # Classic
        self.wrap_walls = False
        self.high_score = self._load_high_score()
        self.new_high_score = False

        self.state = "MENU"  # MENU | PLAYING | PAUSED | GAME_OVER
        self.elapsed = 0.0
        self.score_pulse = 0.0
        self.shake_timer = 0.0

        self.particles: list[Particle] = []
        self.popups: list[FloatingText] = []
        self.ambient_dots = [
            [
                random.uniform(0, WINDOW_W),
                random.uniform(0, WINDOW_H),
                random.uniform(8, 22),
                random.uniform(1.5, 3.2),
            ]
            for _ in range(28)
        ]

        # Gameplay state
        self.snake: list[tuple[int, int]] = []
        self.prev_snake: list[tuple[int, int]] = []
        self.direction = "right"
        self.input_queue: deque[str] = deque(maxlen=2)
        self.move_timer = 0.0
        self.score = 0
        self.foods_eaten = 0
        self.food: tuple[int, int] = (14, 10)
        self.bonus_food: tuple[int, int] | None = None
        self.bonus_timer = 0.0
        self.bonus_max_time = 7.5
        self.grow_pending = 0
        self.tongue_timer = 0.0

        self._build_ui()
        self.reset_round()

    @property
    def theme(self) -> Theme:
        return THEMES[self.theme_idx]

    @property
    def difficulty(self) -> dict:
        return DIFFICULTIES[self.diff_idx]

    @property
    def step_interval(self) -> float:
        d = self.difficulty
        tps = min(d["max_tps"], d["base_tps"] + self.foods_eaten * d["ramp"])
        return 1.0 / tps

    def _load_high_score(self) -> int:
        try:
            if SAVE_PATH.exists():
                data = json.loads(SAVE_PATH.read_text(encoding="utf-8"))
                return max(0, int(data.get("high_score", 0)))
        except (OSError, ValueError, TypeError):
            pass
        return 0

    def _save_high_score(self) -> None:
        try:
            SAVE_PATH.write_text(
                json.dumps({"high_score": self.high_score}, indent=2),
                encoding="utf-8",
            )
        except OSError:
            pass

    def _build_ui(self) -> None:
        cx = WINDOW_W // 2
        bw = 340
        bx = cx - bw // 2

        self.menu_buttons = {
            "play": Button(pygame.Rect(bx, 212, bw, 56), "START GAME", primary=True, font_size=24),
            "difficulty": Button(pygame.Rect(bx, 284, bw, 46), "Difficulty", self.difficulty["name"], font_size=18),
            "walls": Button(pygame.Rect(bx, 342, bw, 46), "Wall Mode", "Solid", font_size=18),
            "theme": Button(pygame.Rect(bx, 400, bw, 46), "Theme", self.theme.name, font_size=18),
            "sound": Button(pygame.Rect(bx, 458, bw, 46), "Sound FX", "ON", font_size=18),
        }

        self.hud_buttons = {
            "sound": Button(pygame.Rect(556, 16, 76, 40), "SFX ON", font_size=13),
            "pause": Button(pygame.Rect(642, 16, 78, 40), "PAUSE", font_size=13),
        }

        ow = 280
        ox = cx - ow // 2
        self.pause_buttons = {
            "resume": Button(pygame.Rect(ox, 290, ow, 50), "RESUME", primary=True, font_size=20),
            "restart": Button(pygame.Rect(ox, 354, ow, 46), "RESTART", font_size=18),
            "menu": Button(pygame.Rect(ox, 412, ow, 46), "MAIN MENU", font_size=18),
        }

        self.gameover_buttons = {
            "retry": Button(pygame.Rect(ox, 372, ow, 52), "PLAY AGAIN", primary=True, font_size=20),
            "menu": Button(pygame.Rect(ox, 438, ow, 46), "MAIN MENU", font_size=18),
        }
        self._sync_button_labels()

    def _sync_button_labels(self) -> None:
        self.menu_buttons["difficulty"].value = self.difficulty["name"]
        self.menu_buttons["walls"].value = "Wrap Around" if self.wrap_walls else "Solid Walls"
        self.menu_buttons["theme"].value = self.theme.name
        self.menu_buttons["sound"].value = "ON" if self.sound.enabled else "OFF"
        self.hud_buttons["sound"].label = "SFX ON" if self.sound.enabled else "SFX OFF"
        self.hud_buttons["pause"].label = "RESUME" if self.state == "PAUSED" else "PAUSE"

    def reset_round(self) -> None:
        cx, cy = GRID_COLS // 2 - 2, GRID_ROWS // 2
        self.snake = [(cx, cy), (cx - 1, cy), (cx - 2, cy)]
        self.prev_snake = list(self.snake)
        self.direction = "right"
        self.input_queue.clear()
        self.move_timer = 0.0
        self.score = 0
        self.foods_eaten = 0
        self.grow_pending = 0
        self.new_high_score = False
        self.bonus_food = None
        self.bonus_timer = 0.0
        self.particles.clear()
        self.popups.clear()
        self.shake_timer = 0.0
        self.food = self._spawn_cell()

    def _spawn_cell(self) -> tuple[int, int]:
        occupied = set(self.snake)
        occupied.add(self.food)
        if self.bonus_food is not None:
            occupied.add(self.bonus_food)
        candidates = [
            (x, y)
            for x in range(GRID_COLS)
            for y in range(GRID_ROWS)
            if (x, y) not in occupied
        ]
        if not candidates:
            return (0, 0)
        return random.choice(candidates)

    def _cell_center(self, cell: tuple[float, float]) -> tuple[float, float]:
        return (
            ARENA_X + (cell[0] + 0.5) * CELL_SIZE,
            ARENA_Y + (cell[1] + 0.5) * CELL_SIZE,
        )

    def _emit_burst(
        self,
        cx: float,
        cy: float,
        color: tuple[int, int, int],
        count: int = 16,
        speed: float = 160.0,
    ) -> None:
        for _ in range(count):
            ang = random.uniform(0, math.tau)
            spd = random.uniform(speed * 0.35, speed)
            life = random.uniform(0.28, 0.58)
            self.particles.append(
                Particle(
                    x=cx,
                    y=cy,
                    vx=math.cos(ang) * spd,
                    vy=math.sin(ang) * spd,
                    radius=random.uniform(2.5, 5.2),
                    color=color,
                    life=life,
                    max_life=life,
                )
            )

    def _add_popup(
        self, cx: float, cy: float, text: str, color: tuple[int, int, int]
    ) -> None:
        self.popups.append(
            FloatingText(x=cx, y=cy - 8, text=text, color=color, life=0.85, max_life=0.85)
        )

    def queue_direction(self, new_dir: str) -> None:
        last_dir = self.input_queue[-1] if self.input_queue else self.direction
        if new_dir != last_dir and OPPOSITE_DIR[new_dir] != last_dir:
            self.input_queue.append(new_dir)

    def start_game(self) -> None:
        self.sound.play("click")
        self.reset_round()
        self.state = "PLAYING"
        self._sync_button_labels()

    def toggle_pause(self) -> None:
        if self.state == "PLAYING":
            self.state = "PAUSED"
            self.sound.play("click")
        elif self.state == "PAUSED":
            self.state = "PLAYING"
            self.sound.play("click")
        self._sync_button_labels()

    def cycle_theme(self) -> None:
        self.theme_idx = (self.theme_idx + 1) % len(THEMES)
        self.sound.play("click")
        self._sync_button_labels()

    def cycle_difficulty(self) -> None:
        self.diff_idx = (self.diff_idx + 1) % len(DIFFICULTIES)
        self.sound.play("click")
        self._sync_button_labels()

    def toggle_walls(self) -> None:
        self.wrap_walls = not self.wrap_walls
        self.sound.play("click")
        self._sync_button_labels()

    def toggle_sound(self) -> None:
        self.sound.enabled = not self.sound.enabled
        if self.sound.enabled:
            self.sound.play("click")
        self._sync_button_labels()

    def _trigger_game_over(self) -> None:
        self.state = "GAME_OVER"
        self.shake_timer = 0.28
        hx, hy = self._cell_center(self.snake[0])
        self._emit_burst(hx, hy, self.theme.food, count=26, speed=220.0)
        self._emit_burst(hx, hy, self.theme.head, count=14, speed=150.0)
        self.sound.play("gameover")
        if self.score > self.high_score:
            self.high_score = self.score
            self.new_high_score = True
            self._save_high_score()
        self._sync_button_labels()

    def step_simulation(self) -> None:
        self.prev_snake = list(self.snake)
        if self.input_queue:
            self.direction = self.input_queue.popleft()

        dx, dy = DIR_VECTORS[self.direction]
        nx = self.snake[0][0] + dx
        ny = self.snake[0][1] + dy

        if self.wrap_walls:
            nx %= GRID_COLS
            ny %= GRID_ROWS
        elif nx < 0 or nx >= GRID_COLS or ny < 0 or ny >= GRID_ROWS:
            self._trigger_game_over()
            return

        new_head = (nx, ny)
        body_to_check = self.snake if self.grow_pending > 0 else self.snake[:-1]
        if new_head in body_to_check:
            self._trigger_game_over()
            return

        self.snake.insert(0, new_head)
        if self.grow_pending > 0:
            self.grow_pending -= 1
            self.prev_snake.append(self.prev_snake[-1])
        else:
            self.snake.pop()

        if new_head == self.food:
            self.foods_eaten += 1
            self.grow_pending += 1
            self.score += 10
            self.score_pulse = 1.0
            if self.score > self.high_score:
                self.high_score = self.score
                self.new_high_score = True
                self._save_high_score()

            fx, fy = self._cell_center(self.food)
            self._emit_burst(fx, fy, self.theme.food, count=18, speed=175.0)
            self._add_popup(fx, fy, "+10", self.theme.food)
            self.sound.play("eat")
            self.food = self._spawn_cell()

            if self.foods_eaten % 5 == 0 and self.bonus_food is None:
                self.bonus_food = self._spawn_cell()
                self.bonus_timer = self.bonus_max_time

        elif self.bonus_food is not None and new_head == self.bonus_food:
            self.grow_pending += 2
            self.score += 30
            self.score_pulse = 1.0
            if self.score > self.high_score:
                self.high_score = self.score
                self.new_high_score = True
                self._save_high_score()

            bx, by = self._cell_center(self.bonus_food)
            self._emit_burst(bx, by, self.theme.bonus, count=24, speed=210.0)
            self._add_popup(bx, by, "+30 BONUS!", self.theme.bonus)
            self.sound.play("bonus")
            self.bonus_food = None
            self.bonus_timer = 0.0

    def handle_event(self, event: pygame.event.Event) -> bool:
        if event.type == pygame.QUIT:
            return False

        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_m:
                self.toggle_sound()
            elif event.key == pygame.K_t:
                self.cycle_theme()

            if self.state == "MENU":
                if event.key in (pygame.K_RETURN, pygame.K_SPACE):
                    self.start_game()
                elif event.key == pygame.K_LEFT or event.key == pygame.K_a:
                    self.diff_idx = (self.diff_idx - 1) % len(DIFFICULTIES)
                    self.sound.play("click")
                    self._sync_button_labels()
                elif event.key == pygame.K_RIGHT or event.key == pygame.K_d:
                    self.cycle_difficulty()
                elif event.key == pygame.K_w:
                    self.toggle_walls()

            elif self.state == "PLAYING":
                if event.key in (pygame.K_UP, pygame.K_w):
                    self.queue_direction("up")
                elif event.key in (pygame.K_DOWN, pygame.K_s):
                    self.queue_direction("down")
                elif event.key in (pygame.K_LEFT, pygame.K_a):
                    self.queue_direction("left")
                elif event.key in (pygame.K_RIGHT, pygame.K_d):
                    self.queue_direction("right")
                elif event.key in (pygame.K_SPACE, pygame.K_p, pygame.K_ESCAPE):
                    self.toggle_pause()

            elif self.state == "PAUSED":
                if event.key in (pygame.K_SPACE, pygame.K_p, pygame.K_ESCAPE, pygame.K_RETURN):
                    self.toggle_pause()
                elif event.key == pygame.K_r:
                    self.start_game()

            elif self.state == "GAME_OVER":
                if event.key in (pygame.K_RETURN, pygame.K_SPACE, pygame.K_r):
                    self.start_game()
                elif event.key == pygame.K_ESCAPE:
                    self.state = "MENU"
                    self.sound.play("click")

        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            pos = event.pos
            if self.state == "MENU":
                if self.menu_buttons["play"].contains(pos):
                    self.start_game()
                elif self.menu_buttons["difficulty"].contains(pos):
                    self.cycle_difficulty()
                elif self.menu_buttons["walls"].contains(pos):
                    self.toggle_walls()
                elif self.menu_buttons["theme"].contains(pos):
                    self.cycle_theme()
                elif self.menu_buttons["sound"].contains(pos):
                    self.toggle_sound()

            elif self.state in ("PLAYING", "PAUSED"):
                if self.hud_buttons["sound"].contains(pos):
                    self.toggle_sound()
                elif self.hud_buttons["pause"].contains(pos):
                    self.toggle_pause()
                elif self.state == "PAUSED":
                    if self.pause_buttons["resume"].contains(pos):
                        self.toggle_pause()
                    elif self.pause_buttons["restart"].contains(pos):
                        self.start_game()
                    elif self.pause_buttons["menu"].contains(pos):
                        self.state = "MENU"
                        self.sound.play("click")

            elif self.state == "GAME_OVER":
                if self.hud_buttons["sound"].contains(pos):
                    self.toggle_sound()
                elif self.gameover_buttons["retry"].contains(pos):
                    self.start_game()
                elif self.gameover_buttons["menu"].contains(pos):
                    self.state = "MENU"
                    self.sound.play("click")

        return True

    def update(self, dt: float) -> None:
        self.elapsed += dt
        self.tongue_timer += dt
        self.score_pulse = max(0.0, self.score_pulse - dt * 3.5)
        self.shake_timer = max(0.0, self.shake_timer - dt)

        for dot in self.ambient_dots:
            dot[1] -= dot[2] * dt
            if dot[1] < -10:
                dot[1] = WINDOW_H + 10
                dot[0] = random.uniform(0, WINDOW_W)

        mouse_pos = pygame.mouse.get_pos()
        if self.state == "MENU":
            for btn in self.menu_buttons.values():
                btn.update(mouse_pos, dt)
        else:
            for btn in self.hud_buttons.values():
                btn.update(mouse_pos, dt)
            if self.state == "PAUSED":
                for btn in self.pause_buttons.values():
                    btn.update(mouse_pos, dt)
            elif self.state == "GAME_OVER":
                for btn in self.gameover_buttons.values():
                    btn.update(mouse_pos, dt)

        if self.state == "PLAYING":
            interval = self.step_interval
            self.move_timer += dt
            while self.move_timer >= interval and self.state == "PLAYING":
                self.move_timer -= interval
                self.step_simulation()

            if self.bonus_food is not None:
                self.bonus_timer -= dt
                if self.bonus_timer <= 0:
                    self.bonus_food = None
                    self.bonus_timer = 0.0

        # Update particles & popups even during pause/game-over decay
        for p in self.particles:
            p.x += p.vx * dt
            p.y += p.vy * dt
            p.vx *= 0.94
            p.vy *= 0.94
            p.life -= dt
        self.particles = [p for p in self.particles if p.life > 0]

        for pop in self.popups:
            pop.y -= 34 * dt
            pop.life -= dt
        self.popups = [pop for pop in self.popups if pop.life > 0]

    # --- Drawing Helpers ---
    def _draw_glow_circle(
        self,
        surface: pygame.Surface,
        center: tuple[float, float],
        radius: float,
        color: tuple[int, int, int],
        alpha: int,
    ) -> None:
        r = max(2, int(radius))
        s = pygame.Surface((r * 2, r * 2), pygame.SRCALPHA)
        pygame.draw.circle(s, (*color, alpha), (r, r), r)
        surface.blit(s, (int(center[0] - r), int(center[1] - r)))

    def _draw_hud(self) -> None:
        t = self.theme
        # Score Card
        score_rect = pygame.Rect(20, 14, 134, 44)
        best_rect = pygame.Rect(164, 14, 134, 44)
        mode_rect = pygame.Rect(308, 14, 126, 44)

        for rect in (score_rect, best_rect, mode_rect):
            pygame.draw.rect(self.screen, t.card_bg, rect, border_radius=10)
            pygame.draw.rect(self.screen, t.grid_line, rect, width=1, border_radius=10)

        lbl_s = self.fonts[13].render("SCORE", True, t.muted)
        score_col = lerp_color(t.text, t.accent, self.score_pulse)
        val_s = self.fonts[20].render(str(self.score), True, score_col)
        self.screen.blit(lbl_s, (score_rect.x + 12, score_rect.y + 6))
        self.screen.blit(val_s, (score_rect.x + 12, score_rect.y + 20))

        lbl_b = self.fonts[13].render("BEST", True, t.muted)
        val_b = self.fonts[20].render(str(self.high_score), True, t.bonus)
        self.screen.blit(lbl_b, (best_rect.x + 12, best_rect.y + 6))
        self.screen.blit(val_b, (best_rect.x + 12, best_rect.y + 20))

        speed_mult = round(1.0 / self.step_interval / self.difficulty["base_tps"], 1)
        lbl_m = self.fonts[13].render(self.difficulty["name"].upper(), True, t.muted)
        val_m = self.fonts[15].render(f"{speed_mult:.1f}x SPD", True, t.accent)
        self.screen.blit(lbl_m, (mode_rect.x + 12, mode_rect.y + 6))
        self.screen.blit(val_m, (mode_rect.x + 12, mode_rect.y + 23))

        # Bonus timer pill or wall mode badge
        info_rect = pygame.Rect(444, 14, 102, 44)
        pygame.draw.rect(self.screen, t.card_bg, info_rect, border_radius=10)
        pygame.draw.rect(self.screen, t.grid_line, info_rect, width=1, border_radius=10)
        if self.bonus_food is not None:
            ratio = max(0.0, self.bonus_timer / self.bonus_max_time)
            blbl = self.fonts[13].render("BONUS", True, t.bonus)
            self.screen.blit(blbl, (info_rect.x + 10, info_rect.y + 6))
            bar_bg = pygame.Rect(info_rect.x + 10, info_rect.y + 26, 82, 8)
            pygame.draw.rect(self.screen, t.grid_line, bar_bg, border_radius=4)
            bar_fg = pygame.Rect(info_rect.x + 10, info_rect.y + 26, int(82 * ratio), 8)
            pygame.draw.rect(self.screen, t.bonus, bar_fg, border_radius=4)
        else:
            wlbl = self.fonts[13].render("WALLS", True, t.muted)
            wval = self.fonts[15].render("WRAP" if self.wrap_walls else "SOLID", True, t.text)
            self.screen.blit(wlbl, (info_rect.x + 12, info_rect.y + 6))
            self.screen.blit(wval, (info_rect.x + 12, info_rect.y + 23))

        for btn in self.hud_buttons.values():
            btn.draw(self.screen, t, self.fonts)

    def _draw_arena(self, shake_x: int, shake_y: int) -> None:
        t = self.theme
        arena_rect = pygame.Rect(ARENA_X + shake_x, ARENA_Y + shake_y, ARENA_W, ARENA_H)

        # Outer border glow
        glow_surf = pygame.Surface((ARENA_W + 14, ARENA_H + 14), pygame.SRCALPHA)
        pygame.draw.rect(
            glow_surf,
            (*t.border_glow, 48),
            glow_surf.get_rect(),
            width=6,
            border_radius=16,
        )
        self.screen.blit(glow_surf, (arena_rect.x - 7, arena_rect.y - 7))

        pygame.draw.rect(self.screen, t.arena_bg, arena_rect, border_radius=12)

        # Subtle checkerboard & crisp grid lines
        for col in range(1, GRID_COLS):
            x = arena_rect.x + col * CELL_SIZE
            pygame.draw.line(
                self.screen, t.grid_line, (x, arena_rect.y + 2), (x, arena_rect.bottom - 2), 1
            )
        for row in range(1, GRID_ROWS):
            y = arena_rect.y + row * CELL_SIZE
            pygame.draw.line(
                self.screen, t.grid_line, (arena_rect.x + 2, y), (arena_rect.right - 2, y), 1
            )

        # Draw regular food
        pulse = 0.5 + 0.5 * math.sin(self.elapsed * 5.2)
        fx, fy = self._cell_center(self.food)
        fx += shake_x
        fy += shake_y
        self._draw_glow_circle(self.screen, (fx, fy), 14 + 4 * pulse, t.food_glow, 65)
        pygame.draw.circle(self.screen, t.food, (int(fx), int(fy)), 9)
        pygame.draw.circle(
            self.screen, clamp_color(t.food, 65), (int(fx - 3), int(fy - 3)), 3
        )

        # Draw bonus golden star/diamond fruit
        if self.bonus_food is not None:
            bx, by = self._cell_center(self.bonus_food)
            bx += shake_x
            by += shake_y
            bpulse = 0.5 + 0.5 * math.sin(self.elapsed * 9.0)
            self._draw_glow_circle(self.screen, (bx, by), 16 + 5 * bpulse, t.bonus, 80)
            pts = []
            rot = self.elapsed * 2.5
            for i in range(8):
                ang = rot + i * (math.pi / 4)
                rad = 11 if i % 2 == 0 else 5.5
                pts.append((bx + math.cos(ang) * rad, by + math.sin(ang) * rad))
            pygame.draw.polygon(self.screen, t.bonus, pts)
            pygame.draw.circle(self.screen, (255, 252, 220), (int(bx), int(by)), 3)

        # Draw snake with smooth interpolation between ticks
        interp = (
            min(1.0, self.move_timer / self.step_interval)
            if self.state == "PLAYING"
            else 1.0
        )
        draw_points: list[tuple[float, float]] = []
        for idx, curr in enumerate(self.snake):
            prev = self.prev_snake[idx] if idx < len(self.prev_snake) else curr
            if abs(curr[0] - prev[0]) <= 1 and abs(curr[1] - prev[1]) <= 1:
                ix = lerp(prev[0], curr[0], interp)
                iy = lerp(prev[1], curr[1], interp)
            else:
                ix, iy = float(curr[0]), float(curr[1])
            cx, cy = self._cell_center((ix, iy))
            draw_points.append((cx + shake_x, cy + shake_y))

        total = max(1, len(draw_points) - 1)
        # Draw body from tail to neck
        for idx in range(len(draw_points) - 1, 0, -1):
            frac = idx / total
            col = lerp_color(t.body_start, t.body_end, frac)
            px, py = draw_points[idx]
            nx, ny = draw_points[idx - 1]
            radius = lerp(CELL_SIZE * 0.44, CELL_SIZE * 0.28, frac)

            # Bridge adjacent segments when not wrapping across the arena
            if math.hypot(nx - px, ny - py) <= CELL_SIZE * 1.4:
                pygame.draw.line(
                    self.screen, col, (px, py), (nx, ny), max(4, int(radius * 1.95))
                )
            pygame.draw.circle(self.screen, col, (int(px), int(py)), int(radius))

        # Draw snake head with glow, eyes & animated tongue
        if draw_points:
            hx, hy = draw_points[0]
            self._draw_glow_circle(self.screen, (hx, hy), 18, t.head, 48)
            head_r = int(CELL_SIZE * 0.48)
            pygame.draw.circle(self.screen, t.head, (int(hx), int(hy)), head_r)

            dx, dy = DIR_VECTORS[self.direction]
            # Forked tongue flick
            if (self.tongue_timer % 2.4) < 0.28:
                tx = hx + dx * (head_r + 7)
                ty = hy + dy * (head_r + 7)
                px_perp, py_perp = -dy * 3.5, dx * 3.5
                pygame.draw.line(
                    self.screen, (255, 90, 120), (hx + dx * head_r, hy + dy * head_r), (tx, ty), 2
                )
                pygame.draw.line(
                    self.screen,
                    (255, 90, 120),
                    (tx, ty),
                    (tx + dx * 4 + px_perp, ty + dy * 4 + py_perp),
                    2,
                )
                pygame.draw.line(
                    self.screen,
                    (255, 90, 120),
                    (tx, ty),
                    (tx + dx * 4 - px_perp, ty + dy * 4 - py_perp),
                    2,
                )

            # Eyes looking subtly toward food
            ex_off, ey_off = dx * 4, dy * 4
            side_x, side_y = -dy * 5.5, dx * 5.5
            look_dx = fx - hx
            look_dy = fy - hy
            dist = max(1.0, math.hypot(look_dx, look_dy))
            pupil_x = (look_dx / dist) * 1.6
            pupil_y = (look_dy / dist) * 1.6

            for s in (-1, 1):
                ex = hx + ex_off + side_x * s
                ey = hy + ey_off + side_y * s
                pygame.draw.circle(self.screen, (250, 252, 255), (int(ex), int(ey)), 4)
                pygame.draw.circle(
                    self.screen,
                    (14, 18, 28),
                    (int(ex + pupil_x), int(ey + pupil_y)),
                    2,
                )

        # Particles & floating popups
        for p in self.particles:
            alpha = int(255 * max(0.0, p.life / p.max_life))
            self._draw_glow_circle(self.screen, (p.x, p.y), p.radius, p.color, alpha)

        for pop in self.popups:
            alpha = int(255 * max(0.0, pop.life / pop.max_life))
            surf = self.fonts[15].render(pop.text, True, pop.color)
            surf.set_alpha(alpha)
            rect = surf.get_rect(center=(int(pop.x), int(pop.y)))
            self.screen.blit(surf, rect)

        # Crisp arena border
        border_col = t.border if not self.wrap_walls else lerp_color(t.border, t.grid_line, 0.35)
        pygame.draw.rect(
            self.screen,
            border_col,
            arena_rect,
            width=2,
            border_radius=12,
        )

    def _draw_menu(self) -> None:
        t = self.theme
        # Subtle background grid
        for x in range(0, WINDOW_W, 40):
            pygame.draw.line(self.screen, lerp_color(t.bg, t.grid_line, 0.45), (x, 0), (x, WINDOW_H), 1)
        for y in range(0, WINDOW_H, 40):
            pygame.draw.line(self.screen, lerp_color(t.bg, t.grid_line, 0.45), (0, y), (WINDOW_W, y), 1)

        # Animated ambient drifting dots
        for dot in self.ambient_dots:
            self._draw_glow_circle(self.screen, (dot[0], dot[1]), dot[3], t.accent, 55)

        # Stylized decorative snake wave above title
        wave_y = 48
        for i in range(12):
            sx = WINDOW_W // 2 - 110 + i * 20
            sy = wave_y + math.sin(self.elapsed * 3.5 + i * 0.55) * 6
            col = lerp_color(t.body_end, t.head, i / 11.0)
            r = 8 if i < 11 else 10
            pygame.draw.circle(self.screen, col, (int(sx), int(sy)), r)
            if i == 11:
                pygame.draw.circle(self.screen, (255, 255, 255), (int(sx + 3), int(sy - 3)), 2)
                pygame.draw.circle(self.screen, (255, 255, 255), (int(sx + 3), int(sy + 3)), 2)

        # Title & Subtitle
        title_surf = self.fonts[44].render("NEON SNAKE", True, t.text)
        title_glow = self.fonts[44].render("NEON SNAKE", True, t.accent)
        title_glow.set_alpha(70)
        title_rect = title_surf.get_rect(center=(WINDOW_W // 2, 102))
        self.screen.blit(title_glow, (title_rect.x + 2, title_rect.y + 3))
        self.screen.blit(title_surf, title_rect)

        sub_surf = self.fonts[15].render("ARCADE EDITION  //  CUSTOM THEMES", True, t.accent)
        self.screen.blit(sub_surf, sub_surf.get_rect(center=(WINDOW_W // 2, 140)))

        # High score badge
        badge_rect = pygame.Rect(WINDOW_W // 2 - 115, 162, 230, 32)
        pygame.draw.rect(self.screen, t.card_bg, badge_rect, border_radius=16)
        pygame.draw.rect(self.screen, t.border_glow, badge_rect, width=1, border_radius=16)
        hs_surf = self.fonts[15].render(f"HIGH SCORE: {self.high_score}", True, t.bonus)
        self.screen.blit(hs_surf, hs_surf.get_rect(center=badge_rect.center))

        # Menu buttons
        for btn in self.menu_buttons.values():
            btn.draw(self.screen, t, self.fonts)

        # Controls card
        footer_rect = pygame.Rect(WINDOW_W // 2 - 230, 534, 460, 108)
        pygame.draw.rect(self.screen, t.card_bg, footer_rect, border_radius=14)
        pygame.draw.rect(self.screen, t.grid_line, footer_rect, width=1, border_radius=14)

        lines = [
            ("CONTROLS", t.accent, self.fonts[15]),
            ("Move: WASD or Arrow Keys   |   Pause: Space / P", t.text, self.fonts[15]),
            ("Cycle Theme: T   |   Toggle Sound: M   |   Eat Bonus Stars (+30)", t.muted, self.fonts[13]),
        ]
        for idx, (txt, col, fnt) in enumerate(lines):
            s = fnt.render(txt, True, col)
            self.screen.blit(s, s.get_rect(center=(WINDOW_W // 2, 558 + idx * 28)))

    def _draw_overlay_card(self, height: int) -> pygame.Rect:
        t = self.theme
        dim = pygame.Surface((WINDOW_W, WINDOW_H), pygame.SRCALPHA)
        dim.fill((6, 9, 16, 175))
        self.screen.blit(dim, (0, 0))

        card = pygame.Rect(WINDOW_W // 2 - 180, WINDOW_H // 2 - height // 2, 360, height)
        pygame.draw.rect(self.screen, t.card_bg, card, border_radius=18)
        pygame.draw.rect(self.screen, t.border, card, width=2, border_radius=18)
        return card

    def _draw_pause_overlay(self) -> None:
        t = self.theme
        card = self._draw_overlay_card(290)
        title = self.fonts[28].render("GAME PAUSED", True, t.text)
        self.screen.blit(title, title.get_rect(center=(WINDOW_W // 2, card.y + 46)))
        for btn in self.pause_buttons.values():
            btn.draw(self.screen, t, self.fonts)

    def _draw_gameover_overlay(self) -> None:
        t = self.theme
        card = self._draw_overlay_card(336)
        title = self.fonts[28].render("GAME OVER", True, t.food)
        self.screen.blit(title, title.get_rect(center=(WINDOW_W // 2, card.y + 42)))

        if self.new_high_score and self.score > 0:
            badge = self.fonts[15].render("NEW HIGH SCORE!", True, t.bonus)
            self.screen.blit(badge, badge.get_rect(center=(WINDOW_W // 2, card.y + 76)))

        stats = [
            f"Final Score: {self.score}",
            f"Best Score: {self.high_score}",
            f"Length: {len(self.snake)}   |   Foods: {self.foods_eaten}",
        ]
        for idx, line in enumerate(stats):
            col = t.text if idx == 0 else t.muted
            fnt = self.fonts[20] if idx == 0 else self.fonts[15]
            s = fnt.render(line, True, col)
            self.screen.blit(s, s.get_rect(center=(WINDOW_W // 2, card.y + 112 + idx * 30)))

        for btn in self.gameover_buttons.values():
            btn.draw(self.screen, t, self.fonts)

    def render(self) -> None:
        self.screen.fill(self.theme.bg)
        if self.state == "MENU":
            self._draw_menu()
        else:
            shake_x = (
                int(random.uniform(-6, 6) * (self.shake_timer / 0.28))
                if self.shake_timer > 0
                else 0
            )
            shake_y = (
                int(random.uniform(-6, 6) * (self.shake_timer / 0.28))
                if self.shake_timer > 0
                else 0
            )
            self._draw_hud()
            self._draw_arena(shake_x, shake_y)
            if self.state == "PAUSED":
                self._draw_pause_overlay()
            elif self.state == "GAME_OVER":
                self._draw_gameover_overlay()
        pygame.display.flip()

    def run(self) -> None:
        running = True
        while running:
            dt = min(0.05, self.clock.tick(FPS) / 1000.0)
            for event in pygame.event.get():
                if not self.handle_event(event):
                    running = False
                    break
            self.update(dt)
            self.render()
        pygame.quit()
        sys.exit()


if __name__ == "__main__":
    SnakeGame().run()
