#!/usr/bin/env python3
"""Draw the maze on my profile.

The date is the random seed, so every day gets its own maze:

    python3 scripts/maze.py              # today's maze
    python3 scripts/maze.py 2026-12-19   # the maze for another day
"""

import random
import sys
from collections import deque
from datetime import date
from pathlib import Path

Cell = tuple[int, int]  # (column, row)

COLS, ROWS = 30, 11
SIZE = 27      # width of one cell in pixels
MARGIN = 15
START: Cell = (0, 0)

# The cat sleeps in a 3 x 2 room in the bottom right corner.
ROOM = {(x, y) for x in range(27, 30) for y in range(9, 11)}
ROOM_DOOR: Cell = (27, 10)
GOAL: Cell = (26, 10)

# Solid cells that spell 42. The maze has to grow around them.
DIGITS = ["#.#.###",
          "#.#...#",
          "###.###",
          "..#.#..",
          "..#.###"]
SIGN = {(x + 11, y + 3)
        for y, row in enumerate(DIGITS)
        for x, char in enumerate(row) if char == "#"}

CAT = ["..d....d..............",
       ".dod..dod....dddddd...",
       ".doodddood.ddosooosdd.",
       "doooooooooddoosooosood",
       "doooooooooodoosooosood",
       "doeeoooeeoodosooosoood",
       "doooopooooodooooooosod",
       "dcccppcccoodooooooosod",
       ".dcccccccodoooooosoood",
       "..ddddddddddoooooosood",
       ".dossoosoosoosooooood.",
       ".dccoosoosoosooooood..",
       "..dddddddddddddddddd.."]
CAT_COLOURS = {"d": "#5b2430", "o": "#f39a3f", "s": "#c9602a",
               "c": "#ffe0ad", "p": "#ff8573", "e": "#5b2430"}


def neighbours(cell: Cell) -> list[Cell]:
    """Return the cells that touch this one and are inside the grid."""
    x, y = cell
    around = [(x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)]
    return [(a, b) for a, b in around if 0 <= a < COLS and 0 <= b < ROWS]


def carve(rng: random.Random) -> dict[Cell, set[Cell]]:
    """Build the maze with a depth-first search (recursive backtracker).

    Walk to a random unvisited neighbour; at a dead end, step back.
    The result maps each cell to the cells you can walk to from it.
    """
    passages: dict[Cell, set[Cell]] = {
        (x, y): set() for x in range(COLS) for y in range(ROWS)}
    visited = {START} | SIGN | ROOM
    stack = [START]
    while stack:
        here = stack[-1]
        options = [c for c in neighbours(here) if c not in visited]
        if not options:
            stack.pop()
            continue
        there = rng.choice(options)
        passages[here].add(there)
        passages[there].add(here)
        visited.add(there)
        stack.append(there)

    # Knock out the walls inside the cat's room, then open its door.
    for cell in ROOM:
        passages[cell] |= ROOM & set(neighbours(cell))
    passages[GOAL].add(ROOM_DOOR)
    passages[ROOM_DOOR].add(GOAL)
    return passages


def solve(passages: dict[Cell, set[Cell]]) -> list[Cell]:
    """Find the shortest path to the cat with a breadth-first search."""
    came_from: dict[Cell, Cell] = {START: START}
    queue = deque([START])
    while queue:
        here = queue.popleft()
        if here == GOAL:
            break
        for there in passages[here] - came_from.keys():
            came_from[there] = here
            queue.append(there)
    if GOAL not in came_from:
        raise ValueError("No path leads to the cat")
    path = [GOAL]
    while path[-1] != START:
        path.append(came_from[path[-1]])
    return path[::-1]


def walls(passages: dict[Cell, set[Cell]]) -> str:
    """Return an SVG path with every wall, joined into long lines."""
    def closed(a: Cell, b: Cell) -> bool:
        if a in SIGN and b in SIGN:
            return False
        return b not in passages.get(a, set())

    def px(n: int) -> int:
        return MARGIN + n * SIZE

    parts = []
    for y in range(ROWS + 1):
        start = None
        for x in range(COLS + 1):
            wall = x < COLS and closed((x, y - 1), (x, y))
            wall = wall and ((x, y) in passages or (x, y - 1) in passages)
            if wall and start is None:
                start = x
            elif not wall and start is not None:
                parts.append(f"M{px(start)} {px(y)}H{px(x)}")
                start = None
    for x in range(COLS + 1):
        start = None
        for y in range(ROWS + 1):
            wall = y < ROWS and closed((x - 1, y), (x, y))
            if wall and start is None:
                start = y
            elif not wall and start is not None:
                parts.append(f"M{px(x)} {px(start)}V{px(y)}")
                start = None
    return "".join(parts)


def thread(path: list[Cell]) -> tuple[str, int, int]:
    """Return the yarn as an SVG path, and the point where it ends."""
    points = [(MARGIN + x * SIZE + SIZE // 2, MARGIN + y * SIZE + SIZE // 2)
              for x, y in path]
    corners = [points[0]]
    for before, here, after in zip(points, points[1:], points[2:]):
        straight = before[0] == after[0] or before[1] == after[1]
        if not straight:
            corners.append(here)
    corners.append(points[-1])
    return "M" + "L".join(f"{x} {y}" for x, y in corners), *points[-1]


def cat(left: int, top: int, pixel: int = 3) -> str:
    """Draw the cat, one rectangle for each run of equal pixels."""
    shapes = []
    for y, row in enumerate(CAT):
        x = 0
        while x < len(row):
            end = x
            while end < len(row) and row[end] == row[x]:
                end += 1
            if row[x] != ".":
                shapes.append(
                    f'<path fill="{CAT_COLOURS[row[x]]}" d="M{x} {y}'
                    f'h{end - x}v1H{x}z"/>')
            x = end
    eyes = ('<g class="awake"><path fill="#caf27a" d="M2 4h2v2H2zM7 4h2v2H7z"/>'
            '<path fill="#24182f" d="M2 4h1v2H2zM7 4h1v2H7z"/></g>')
    return (f'<g transform="translate({left} {top}) scale({pixel})">'
            f'{"".join(shapes)}{eyes}</g>')


def draw(seed: str) -> str:
    """Return the finished SVG picture for a seed."""
    passages = carve(random.Random(seed))
    yarn, end_x, end_y = thread(solve(passages))
    width, height = COLS * SIZE + 2 * MARGIN, ROWS * SIZE + 2 * MARGIN
    sign = "".join(f"M{MARGIN + x * SIZE} {MARGIN + y * SIZE}h{SIZE}v{SIZE}"
                   f"h-{SIZE}z" for x, y in sorted(SIGN))
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{width}" \
height="{height}" viewBox="0 0 {width} {height}" role="img" \
aria-labelledby="name description">
  <title id="name">Maze for {seed}</title>
  <desc id="description">A ball of yarn rolls through a maze built around \
the number 42 and wakes a sleeping orange cat.</desc>
  <defs>
    <linearGradient id="sunset" gradientUnits="userSpaceOnUse" x1="0" \
y1="0" x2="0" y2="{height}">
      <stop stop-color="#5d68dc"/><stop offset=".4" stop-color="#b56fc0"/>
      <stop offset=".72" stop-color="#ff8573"/>
      <stop offset="1" stop-color="#ffd786"/>
    </linearGradient>
    <filter id="glow" x="-30%" y="-30%" width="160%" height="160%">
      <feGaussianBlur stdDeviation="11"/>
    </filter>
  </defs>
  <style>
    .yarn {{fill:none; stroke:#86e7c2; stroke-width:5; \
stroke-linejoin:round; stroke-linecap:round}}
    @media (prefers-reduced-motion:no-preference) {{
      .yarn {{stroke-dasharray:1 1; animation:unroll 18s linear infinite}}
      .ball {{transform:none; offset-path:path("{yarn}"); \
offset-rotate:0deg; animation:roll 18s linear infinite}}
      .awake {{animation:wake 18s steps(1,end) infinite}}
    }}
    @keyframes unroll {{0% {{stroke-dashoffset:1; opacity:1}} \
65%,94% {{stroke-dashoffset:0; opacity:1}} \
99%,100% {{stroke-dashoffset:0; opacity:0}}}}
    @keyframes roll {{0% {{offset-distance:0%}} \
65%,100% {{offset-distance:100%}}}}
    @keyframes wake {{0% {{opacity:0}} 66% {{opacity:1}} \
95%,100% {{opacity:0}}}}
  </style>
  <rect width="{width}" height="{height}" rx="14" fill="#101b33"/>
  <path d="{sign}" fill="#ffb84d" opacity=".55" filter="url(#glow)"/>
  <path class="yarn" pathLength="1" d="{yarn}"/>
  <g shape-rendering="crispEdges">
    <path d="{walls(passages)}" fill="none" stroke="url(#sunset)" \
stroke-width="5" stroke-linecap="square"/>
    <path d="{sign}" fill="#ffe98a" stroke="#ffe98a" stroke-width="5"/>
    {cat(MARGIN + 27 * SIZE + 8, MARGIN + 9 * SIZE + 9)}
  </g>
  <g class="ball" transform="translate({end_x} {end_y})">
    <circle r="9" fill="#101b33"/><circle r="8" fill="#86e7c2"/>
    <path d="M-6-3Q0-7 6-2M-7 1Q0-3 7 2M-5 5Q0 1 5 5" fill="none" \
stroke="#2c8f78" stroke-width="1.6"/>
  </g>
</svg>
"""


def main() -> None:
    seed = sys.argv[1] if len(sys.argv) > 1 else date.today().isoformat()
    target = Path(__file__).resolve().parent.parent / "assets" / "maze.svg"
    target.write_text(draw(seed), encoding="utf-8")
    print(f"Maze for {seed} saved to {target}")


if __name__ == "__main__":
    main()
