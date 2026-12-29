"""Колбочки: сортировка цветной воды. Python + Kivy."""
import os
import json
import math
import random

from kivy.app import App
from kivy.clock import Clock
from kivy.core.window import Window
from kivy.graphics import (Color, Line, Rectangle, RoundedRectangle, Ellipse,
                           PushMatrix, PopMatrix, Rotate)
from kivy.graphics.texture import Texture
from kivy.metrics import dp, sp
from kivy.utils import platform
from kivy.uix.behaviors import ButtonBehavior
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.floatlayout import FloatLayout
from kivy.uix.gridlayout import GridLayout
from kivy.uix.label import Label
from kivy.uix.widget import Widget

CAP = 4  # сколько порций входит в колбу
COLORS = [
    (0.96, 0.26, 0.36), (0.20, 0.60, 1.00), (0.25, 0.82, 0.45),
    (1.00, 0.80, 0.15), (0.66, 0.38, 0.95), (1.00, 0.52, 0.15),
    (0.10, 0.85, 0.85), (1.00, 0.48, 0.74), (0.60, 0.42, 0.28),
    (0.66, 0.72, 0.82), (0.45, 0.62, 0.10),
]


# ---------- логика игры (без графики) ----------
def top_run(tube):
    """Сколько одинаковых порций лежит сверху."""
    n = 0
    for c in reversed(tube):
        if c != tube[-1]:
            break
        n += 1
    return n


def can_pour(src, dst):
    return bool(src) and len(dst) < CAP and (not dst or dst[-1] == src[-1])


def is_done(tube):
    return len(tube) == CAP and len(set(tube)) == 1


def is_solved(tubes):
    return all(not t or is_done(t) for t in tubes)


def solvable(tubes, limit=40000):
    """Поиск в глубину: проверяет, что уровень можно пройти."""
    stack = [tuple(tuple(t) for t in tubes)]
    seen = set()
    while stack and len(seen) < limit:
        state = stack.pop()
        key = tuple(sorted(state))
        if key in seen:
            continue
        seen.add(key)
        if is_solved(state):
            return True
        to_empty, to_color = [], []
        for i, src in enumerate(state):
            if not src or is_done(src):
                continue
            for j, dst in enumerate(state):
                if i == j or not can_pour(src, dst):
                    continue
                n = min(top_run(src), CAP - len(dst))
                new = list(state)
                new[i] = src[:-n]
                new[j] = dst + src[-n:]
                (to_color if dst else to_empty).append(tuple(new))
        stack += to_empty + to_color
    return False


def make_level(level):
    """Один и тот же номер уровня всегда даёт одну и ту же раскладку."""
    colors = min(8 + (level - 1) // 5, len(COLORS))  # 10-13 колб
    rng = random.Random(level * 7919)
    while True:
        cells = [c for c in range(colors) for _ in range(CAP)]
        rng.shuffle(cells)
        tubes = [cells[i:i + CAP] for i in range(0, len(cells), CAP)]
        mixed = all(top_run(t) < 3 for t in tubes)
        if mixed and solvable(tubes + [[], []]):
            return tubes + [[], []]


# ---------- игровое поле ----------
class Board(Widget):
    def __init__(self, on_change, on_win, **kw):
        super().__init__(**kw)
        self.on_change, self.on_win = on_change, on_win
        self.tubes, self.history, self.rects, self.lift = [], [], [], []
        self.selected = None
        self.anim = None
        self.confetti = []
        self.time = 0.0
        self.bubbles = [(random.random(), random.random(), random.uniform(4, 22),
                         random.uniform(0.015, 0.05)) for _ in range(22)]
        self.won = False
        self.extra_used = False
        self.bind(pos=self.layout, size=self.layout)
        Clock.schedule_interval(self.tick, 1 / 60)

    def load(self, level):
        self.level = level
        self.tubes = make_level(level)
        self.history, self.confetti = [], []
        self.selected = self.anim = None
        self.won = self.extra_used = False
        self.layout()
        self.on_change()

    def layout(self, *_):
        n = len(self.tubes)
        if not n:
            return
        rows = 1 if n <= 5 else 2
        per_row = math.ceil(n / rows)
        row_h = self.height / rows
        w = min(dp(54), self.width / (per_row * 1.4))
        h = min(w * 3.5, row_h * 0.68)
        self.rects = []
        for i in range(n):
            row, col = divmod(i, per_row)
            in_row = min(per_row, n - row * per_row)
            step = self.width / in_row
            x = self.x + step * col + (step - w) / 2
            y = self.top - row_h * (row + 1) + (row_h - h) * 0.35
            self.rects.append((x, y, w, h))
        self.lift = [0.0] * n

    def on_touch_down(self, touch):
        if self.anim or self.won or not self.collide_point(*touch.pos):
            return False
        for i, (x, y, w, h) in enumerate(self.rects):
            if x - w * 0.2 <= touch.x <= x + w * 1.2 and y - dp(8) <= touch.y <= y + h + dp(30):
                self.tap(i)
                return True
        self.selected = None
        return True

    def tap(self, i):
        s = self.selected
        if s is None:
            if self.tubes[i] and not is_done(self.tubes[i]):
                self.selected = i
        elif s == i:
            self.selected = None
        elif can_pour(self.tubes[s], self.tubes[i]):
            n = min(top_run(self.tubes[s]), CAP - len(self.tubes[i]))
            self.anim = {"a": s, "b": i, "n": n, "t": 0.0,
                         "color": self.tubes[s][-1]}
            self.selected = None
        else:
            self.selected = i if self.tubes[i] and not is_done(self.tubes[i]) else None

    def finish_pour(self):
        a, b, n = self.anim["a"], self.anim["b"], self.anim["n"]
        self.history.append([t[:] for t in self.tubes])
        for _ in range(n):
            self.tubes[b].append(self.tubes[a].pop())
        self.anim = None
        self.on_change()
        if is_solved(self.tubes):
            self.won = True
            self.confetti = [[random.uniform(self.x, self.right),
                              self.top + random.uniform(0, self.height),
                              random.uniform(dp(90), dp(220)),
                              random.choice(COLORS)] for _ in range(110)]
            self.on_win()

    def undo(self):
        if self.history and not self.anim and not self.won:
            old = self.history.pop()
            # добавленная колба остаётся после отмены
            self.tubes = old + [[] for _ in range(len(self.tubes) - len(old))]
            self.selected = None
            self.on_change()

    def add_tube(self):
        if not self.extra_used and not self.anim and not self.won:
            self.extra_used = True
            self.tubes.append([])
            self.selected = None
            self.layout()
            self.on_change()

    def tick(self, dt):
        self.time += dt
        for i in range(len(self.lift)):
            target = dp(20) if i == self.selected else 0
            self.lift[i] += (target - self.lift[i]) * min(1, dt * 16)
        if self.anim:
            self.anim["t"] += dt / 0.85
            if self.anim["t"] >= 1:
                self.finish_pour()
        for p in self.confetti:
            p[1] -= p[2] * dt
        self.draw()

    # ---------- отрисовка ----------
    def draw(self):
        self.canvas.clear()
        if not self.rects:
            return
        an = self.anim
        with self.canvas:
            for bx, by, size, speed in self.bubbles:
                Color(0.6, 0.7, 1, 0.07)
                d = dp(size)
                Ellipse(pos=(self.x + bx * self.width,
                             self.y + (by + self.time * speed) % 1 * self.height), size=(d, d))
            for x, y, w, _ in self.rects:
                Color(0, 0, 0, 0.3)
                Ellipse(pos=(x - dp(4), y - dp(8)), size=(w + dp(8), dp(12)))
            moving = an["a"] if an else None
            for i in range(len(self.tubes)):
                if i != moving:
                    self.draw_tube(i)
            if an:
                self.draw_pour()
            for x, y, _, c in self.confetti:
                Color(*c)
                Rectangle(pos=(x + math.sin(y / dp(25)) * dp(8), y), size=(dp(6), dp(10)))

    def layers(self, i):
        """Слои колбы [цвет, высота]; во время переливания высота дробная."""
        result = [[c, 1.0] for c in self.tubes[i]]
        an = self.anim
        if an and i in (an["a"], an["b"]):
            p = min(1, max(0, (an["t"] - 0.3) / 0.4))
            if i == an["a"]:
                left = an["n"] * p
                for layer in reversed(result):
                    cut = min(layer[1], left)
                    layer[1] -= cut
                    left -= cut
            else:
                result.append([an["color"], an["n"] * p])
        return result

    def draw_tube(self, i, x=None, y=None):
        rx, ry, w, h = self.rects[i]
        x = rx if x is None else x
        y = ry + self.lift[i] if y is None else y
        r = w / 2
        round_bottom = [(0, 0), (0, 0), (r, r), (r, r)]

        if i == self.selected:
            Color(1, 1, 1, 0.12)
            RoundedRectangle(pos=(x - dp(5), y - dp(5)), size=(w + dp(10), h + dp(8)),
                             radius=[(dp(8),) * 2, (dp(8),) * 2, (r + dp(5),) * 2, (r + dp(5),) * 2])
        Color(1, 1, 1, 0.07)
        RoundedRectangle(pos=(x, y), size=(w, h), radius=round_bottom)

        pad = dp(3)
        unit = (h - dp(16)) / CAP
        base = y + pad
        for k, (c, amount) in enumerate(self.layers(i)):
            height = unit * amount
            if height <= 0.5:
                continue
            Color(*COLORS[c])
            if k == 0:
                br = min(r - pad, height)
                RoundedRectangle(pos=(x + pad, base), size=(w - 2 * pad, height),
                                 radius=[(0, 0), (0, 0), (br, br), (br, br)])
            else:
                Rectangle(pos=(x + pad, base), size=(w - 2 * pad, height))
            Color(1, 1, 1, 0.25)
            Rectangle(pos=(x + pad, base + height - dp(2)), size=(w - 2 * pad, dp(2)))
            Color(1, 1, 1, 0.3)  # пузырёк в воде
            Ellipse(pos=(x + w * (0.6 if k % 2 else 0.35), base + height * 0.3), size=(dp(4), dp(4)))
            base += height

        Color(1, 1, 1, 0.55)
        Line(points=[x, y + h, x, y + r], width=dp(1.3))
        Line(points=self.bottom_arc(x + r, y + r, r), width=dp(1.3))
        Line(points=[x + w, y + r, x + w, y + h], width=dp(1.3))
        Line(points=[x - dp(4), y + h, x + w + dp(4), y + h], width=dp(2))
        Color(1, 1, 1, 0.18)  # блик на стекле
        RoundedRectangle(pos=(x + w * 0.16, y + r), size=(w * 0.12, h - r - dp(10)),
                         radius=[(w * 0.06,) * 2] * 4)
        if is_done(self.tubes[i]) and not self.anim_touches(i):
            Color(*COLORS[self.tubes[i][0]])
            RoundedRectangle(pos=(x - dp(2), y + h - dp(4)), size=(w + dp(4), dp(13)),
                             radius=[(dp(5),) * 2] * 4)
            Color(1, 1, 1, 0.9)
            Ellipse(pos=(x + r - dp(3), y + h - dp(1)), size=(dp(6), dp(6)))

    def anim_touches(self, i):
        return bool(self.anim) and i in (self.anim["a"], self.anim["b"])

    @staticmethod
    def bottom_arc(cx, cy, r):
        pts = []
        for step in range(19):
            a = math.pi + math.pi * step / 18
            pts += [cx + r * math.cos(a), cy + r * math.sin(a)]
        return pts

    def draw_pour(self):
        an = self.anim
        a, b, t = an["a"], an["b"], an["t"]
        x, y, w, h = self.rects[a]
        bx, by, bw, bh = self.rects[b]
        right = bx + bw / 2 > self.center_x  # льём вправо или влево
        sign = 1 if right else -1
        lip_dx = w if right else 0
        # куда приходит край горлышка
        goal_x = bx + bw / 2 - sign * bw * 0.12
        goal_y = by + bh + dp(16)

        k = min(1, t / 0.3) if t < 0.7 else max(0, (1 - t) / 0.3)
        k = k * k * (3 - 2 * k)  # плавный разгон и торможение
        lx = x + lip_dx + (goal_x - x - lip_dx) * k
        ly = y + h + (goal_y - y - h) * k

        PushMatrix()
        Rotate(angle=-sign * 65 * k, origin=(lx, ly))
        self.draw_tube(a, lx - lip_dx, ly - h)
        PopMatrix()

        if 0.3 <= t <= 0.7:
            unit = (bh - dp(16)) / CAP
            level = by + dp(3) + unit * sum(v for _, v in self.layers(b))
            Color(*COLORS[an["color"]])
            Line(points=[lx, ly, bx + bw / 2, ly - dp(8), bx + bw / 2, level], width=dp(2.6))


# ---------- интерфейс ----------
class PillButton(ButtonBehavior, Label):
    def __init__(self, color=(0.36, 0.30, 0.75), **kw):
        kw.setdefault("font_size", sp(15))
        super().__init__(bold=True, **kw)
        self.color_bg = color
        self.bind(pos=self.paint, size=self.paint, state=self.paint)

    def paint(self, *_):
        k = 0.75 if self.state == "down" else 1
        self.canvas.before.clear()
        with self.canvas.before:
            Color(0, 0, 0, 0.3)
            RoundedRectangle(pos=(self.x, self.y - dp(4)), size=self.size, radius=[dp(16)])
            Color(*[c * k for c in self.color_bg])
            RoundedRectangle(pos=self.pos, size=self.size, radius=[dp(16)])


class LevelMenu(BoxLayout):
    """Экран выбора уровня: по 20 уровней на странице."""

    def __init__(self, unlocked, on_pick, **kw):
        super().__init__(orientation="vertical", padding=dp(18), spacing=dp(14), **kw)
        self.unlocked, self.on_pick = unlocked, on_pick
        self.page = (unlocked - 1) // 20
        with self.canvas.before:
            Color(0.07, 0.05, 0.17, 1)
            self.bg = Rectangle()
        self.bind(pos=self.paint, size=self.paint)
        self.add_widget(Label(text="Колбочки", font_size=sp(38), bold=True,
                              size_hint_y=None, height=dp(90)))
        self.grid = GridLayout(cols=4, spacing=dp(12))
        self.add_widget(self.grid)
        nav = BoxLayout(size_hint_y=None, height=dp(52), spacing=dp(12))
        for text, step in (("<  Назад", -1), ("Дальше  >", 1)):
            button = PillButton(text=text)
            button.bind(on_release=lambda _, s=step: self.turn(s))
            nav.add_widget(button)
        self.add_widget(nav)
        self.fill()

    def paint(self, *_):
        self.bg.pos, self.bg.size = self.pos, self.size

    def turn(self, step):
        self.page = max(0, self.page + step)
        self.fill()

    def fill(self):
        self.grid.clear_widgets()
        for n in range(self.page * 20 + 1, self.page * 20 + 21):
            if n < self.unlocked:
                color = (0.10, 0.55, 0.50)  # пройден
            elif n == self.unlocked:
                color = (0.95, 0.45, 0.20)  # текущий
            else:
                color = (0.20, 0.18, 0.32)  # закрыт
            button = PillButton(text=str(n), color=color, font_size=sp(20))
            button.opacity = 1 if n <= self.unlocked else 0.5
            button.bind(on_release=lambda _, k=n: k <= self.unlocked and self.on_pick(k))
            self.grid.add_widget(button)

    def on_touch_down(self, touch):
        super().on_touch_down(touch)
        return True  # не пропускаем касания на поле под меню


class Game(FloatLayout):
    def __init__(self, save_path, **kw):
        super().__init__(**kw)
        self.save_path = save_path
        self.unlocked = self.level = self.read_level()
        self.overlay = self.menu = None

        # градиентный фон: текстура 1x2 пикселя растягивается на весь экран
        tex = Texture.create(size=(1, 2), colorfmt="rgb")
        tex.blit_buffer(bytes([14, 12, 34, 52, 34, 92]), colorfmt="rgb", bufferfmt="ubyte")
        tex.mag_filter = "linear"
        tex.wrap = "clamp_to_edge"
        tex.uvpos, tex.uvsize = (0, 0.25), (1, 0.5)
        with self.canvas.before:
            self.bg = Rectangle(texture=tex)
        self.bind(pos=self.resize, size=self.resize)

        root = BoxLayout(orientation="vertical", padding=dp(14), spacing=dp(12))
        self.title = Label(font_size=sp(26), bold=True)
        self.board = Board(self.refresh, self.show_win)
        bar = BoxLayout(size_hint_y=None, height=dp(54), spacing=dp(10))
        self.undo_btn = PillButton(text="Отменить")
        self.undo_btn.bind(on_release=lambda *_: self.board.undo())
        restart = PillButton(text="Заново")
        restart.bind(on_release=lambda *_: self.restart())
        self.add_btn = PillButton(text="+ Колба", color=(0.10, 0.55, 0.50))
        self.add_btn.bind(on_release=lambda *_: self.board.add_tube())
        for b in (self.undo_btn, restart, self.add_btn):
            bar.add_widget(b)
        header = BoxLayout(size_hint_y=None, height=dp(56), spacing=dp(10))
        menu_btn = PillButton(text="Меню", size_hint_x=None, width=dp(84))
        menu_btn.bind(on_release=lambda *_: self.open_menu())
        header.add_widget(menu_btn)
        header.add_widget(self.title)
        header.add_widget(Widget(size_hint_x=None, width=dp(84)))
        for part in (header, self.board, bar):
            root.add_widget(part)
        self.add_widget(root)
        Clock.schedule_once(lambda *_: self.board.load(self.level), 0)
        self.open_menu()

    def open_menu(self):
        if not self.menu:
            self.menu = LevelMenu(self.unlocked, self.pick)
            self.add_widget(self.menu)

    def pick(self, level):
        self.remove_widget(self.menu)
        self.menu = None
        if level != self.level or self.board.won:
            self.level = level
            self.close_overlay()
            self.board.load(level)

    def resize(self, *_):
        self.bg.pos, self.bg.size = self.pos, self.size

    def refresh(self):
        self.title.text = f"Уровень {self.level}"
        self.undo_btn.opacity = 1 if self.board.history else 0.45
        self.add_btn.opacity = 0.45 if self.board.extra_used else 1

    def restart(self):
        if self.board.anim:
            return
        self.close_overlay()
        self.board.load(self.level)

    def show_win(self):
        self.level += 1
        self.unlocked = max(self.unlocked, self.level)
        self.write_level()
        self.overlay = PillButton(text="Победа!  Дальше", color=(0.95, 0.45, 0.20),
                              font_size=sp(20), size_hint=(0.7, None), height=dp(64),
                              pos_hint={"center_x": 0.5, "center_y": 0.5})
        self.overlay.bind(on_release=lambda *_: self.restart())
        self.add_widget(self.overlay)

    def close_overlay(self):
        if self.overlay:
            self.remove_widget(self.overlay)
            self.overlay = None

    def read_level(self):
        try:
            with open(self.save_path, encoding="utf-8") as f:
                return max(1, int(json.load(f)["level"]))
        except (OSError, ValueError, KeyError, TypeError):
            return 1

    def write_level(self):
        with open(self.save_path, "w", encoding="utf-8") as f:
            json.dump({"level": self.unlocked}, f)


class WaterSortApp(App):
    title = "Колбочки"

    def build(self):
        Window.clearcolor = (0.05, 0.04, 0.12, 1)
        if platform not in ("android", "ios"):
            Window.size = (dp(420), dp(720))  # вертикальное окно на компьютере
        return Game(os.path.join(self.user_data_dir, "save.json"))

    def on_pause(self):
        return True


if __name__ == "__main__":
    WaterSortApp().run()
