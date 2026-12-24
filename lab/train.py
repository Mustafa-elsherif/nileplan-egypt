"""Teach a small network to know rice by its whole season, not only by the flood.

Nobody labelled the training squares. They are the ones the flood sign settles alone: surely rice,
and surely another crop. In half of the lessons the weeks of the flood are hidden, so the network
has to learn what else sets rice apart: how it closes over the water, stays wet under its leaves
through August and dries at once before harvest. That is what it needs for fields whose flood the
satellite missed.

Ten-kilometre blocks are kept out of the lessons in turn, and squares near the hand-read ones are
never used.

    python lab/train.py ZONES.npy LAB_FOLDER
"""

from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

import numpy as np
import torch
from torch import nn

from nileplan import rice, sky
from nileplan.grid import DELTA

EACH, BLOCK, SEED = 120_000, 500, 7
WIDE, STEPS, BATCH = 16, 6_000, 512


class Reader(nn.Module):
    """Three looks along the season, each wider than the last, then one answer."""

    def __init__(self, wide: int = WIDE):
        super().__init__()
        self.a = nn.Conv1d(3, wide, 5, padding=2)
        self.b = nn.Conv1d(wide, wide, 5, padding=4, dilation=2)
        self.c = nn.Conv1d(wide, wide, 5, padding=8, dilation=4)
        self.last = nn.Linear(2 * wide, 1)

    def forward(self, x):
        x = torch.relu(self.a(x))
        x = x + torch.relu(self.b(x))
        x = x + torch.relu(self.c(x))
        return self.last(torch.cat([x.amax(2), x.mean(2)], 1))[:, 0]


def curves(green, wet, rows, cols) -> tuple[np.ndarray, np.ndarray]:
    """The season's bytes at each square, read in the order they lie on disk."""
    order = np.argsort(rows, kind="stable")
    out = [np.zeros((len(rows), sky.PERIODS), np.uint8) for _ in range(2)]
    for table, stack in zip(out, (green, wet), strict=True):
        for k in range(sky.PERIODS):
            table[order, k] = stack[k][rows[order], cols[order]]
    return out[0], out[1]


def as_input(green: np.ndarray, wet: np.ndarray) -> np.ndarray:
    """Three lines: how green, how wet, and whether the square was seen at all."""
    seen = green > 0
    g = np.where(seen, sky.unpack(green, sky.GREEN), 0)
    w = np.where(seen, sky.unpack(wet, sky.WET), 0)
    return np.stack([g, w, seen], 1).astype(np.float32)


def disturb(x: torch.Tensor, rng: torch.Generator) -> torch.Tensor:
    """Hide the flood in half of the lessons, hide odd weeks in all, move the season a little."""
    n, _, t = x.shape
    x = x.clone()
    draw = torch.rand(n, 4, generator=rng)
    at = torch.arange(t)
    first = (rice.FLOOD[0] - 1 + draw[:, 1] * 3).long()[:, None]
    last = (rice.FLOOD[1] - 4 + draw[:, 2] * 8).long()[:, None]
    hide = (draw[:, 0] < 0.5)[:, None] & (at >= first) & (at < last)
    hide |= torch.rand(n, t, generator=rng) < 0.35 * draw[:, 3:4]
    x = x * (~hide)[:, None]
    gain = 1 + 0.06 * torch.randn(n, 2, 1, generator=rng)
    move = 0.02 * torch.randn(n, 2, 1, generator=rng)
    x[:, :2] = (x[:, :2] * gain + move) * x[:, 2:]
    by = int(torch.randint(-2, 3, (1,), generator=rng))
    x = torch.roll(x, by, 2)
    if by > 0:
        x[:, :, :by] = 0
    elif by < 0:
        x[:, :, by:] = 0
    return x


def teach(x: torch.Tensor, y: torch.Tensor, seed: int) -> Reader:
    torch.manual_seed(seed)
    rng = torch.Generator().manual_seed(seed)
    net = Reader()
    best = torch.optim.AdamW(net.parameters(), lr=4e-3, weight_decay=1e-3)
    pace = torch.optim.lr_scheduler.OneCycleLR(best, 8e-3, STEPS)
    loss = nn.BCEWithLogitsLoss()
    for _ in range(STEPS):
        i = torch.randint(0, len(x), (BATCH,), generator=rng)
        out = loss(net(disturb(x[i], rng)), y[i])
        best.zero_grad()
        out.backward()
        best.step()
        pace.step()
    return net.eval()


def main(zones: str, lab: str) -> None:
    root = Path(__file__).resolve().parents[1]
    green = np.load(root / "data/2026/green.npy", mmap_mode="r")
    wet = np.load(root / "data/2026/wet.npy", mmap_mode="r")
    kinds = rice.strata(*rice.signs(green, wet))
    kinds[np.load(zones, mmap_mode="r") == 0] = rice.NEVER
    with open(Path(lab) / "points.csv") as f:
        for p in csv.DictReader(f):
            r, c = int(p["row"]), int(p["col"])
            kinds[max(r - 10, 0) : r + 11, max(c - 10, 0) : c + 11] = rice.NEVER
    rng = np.random.default_rng(SEED)
    rows, cols, y = [], [], []
    for kind, answer in ((rice.SURE, 1), (rice.OTHER, 0)):
        at = rng.choice(np.flatnonzero(kinds.ravel() == kind), EACH, replace=False)
        rows.append(at // DELTA.width)
        cols.append(at % DELTA.width)
        y.append(np.full(EACH, answer, np.float32))
    rows, cols, y = map(np.concatenate, (rows, cols, y))
    g, w = curves(green, wet, rows, cols)
    np.savez_compressed(Path(lab) / "lessons.npz", rows=rows, cols=cols, y=y, green=g, wet=w)
    x, y = torch.from_numpy(as_input(g, w)), torch.from_numpy(y)

    fold = torch.from_numpy((rows // BLOCK + 2 * (cols // BLOCK)) % 5)
    flood = torch.arange(sky.PERIODS)
    flood = (flood >= rice.FLOOD[0] - 1) & (flood < rice.FLOOD[1] + 2)
    seen = {"whole season": [], "flood hidden": []}
    for k in range(5):
        net = teach(x[fold != k], y[fold != k], k)
        with torch.no_grad():
            for name, part in (("whole season", x), ("flood hidden", x * ~flood)):
                got = net(part[fold == k]) > 0
                seen[name].append(float((got == (y[fold == k] > 0)).float().mean()))
        print(k, {n: round(v[-1], 4) for n, v in seen.items()}, flush=True)
    net = teach(x, y, 99)
    weights = {n: p.detach().numpy().astype(np.float32) for n, p in net.named_parameters()}
    np.savez(root / "src/nileplan/reader.npz", **weights)
    held = {n: round(float(np.mean(v)), 4) for n, v in seen.items()}
    (Path(lab) / "train.json").write_text(json.dumps(held, indent=1) + "\n")
    print(held, sum(v.size for v in weights.values()), "numbers")


if __name__ == "__main__":
    main(*sys.argv[1:])
