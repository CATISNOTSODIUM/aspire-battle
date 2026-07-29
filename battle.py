#!/usr/bin/env python3
import subprocess
import sys
import re
from collections import defaultdict

R = "\033[91m"; G = "\033[92m"; Y = "\033[93m"; B = "\033[94m"
M = "\033[95m"; C = "\033[96m"; GRAY = "\033[38;5;240m"; DIM = "\033[2m"
BOLD = "\033[1m"; X = "\033[0m"

ANSI = re.compile(r"\033\[[0-9;]*m")
WIDTH = 62


def vlen(s):
    return len(ANSI.sub("", s))


def parse_pbsnodes():
    out = subprocess.run(["pbsnodes", "-a"], capture_output=True, text=True).stdout
    nodes = {}
    for blk in re.split(r"\n(?=\S)", out):
        nm = re.match(r"(\S+)", blk)
        if not nm:
            continue
        node = nm.group(1)
        jm = re.search(r"jobs\s*=\s*([^\n]+(?:\n\s+[^\n]+)*)", blk)
        counts = defaultdict(int)
        if jm:
            blob = re.sub(r"\s+", "", jm.group(1))
            for entry in blob.split(","):
                jid = entry.split("/")[0]
                if jid:
                    counts[jid] += 1
        pm = re.search(r"pcpus\s*=\s*(\d+)", blk)
        pcpus = int(pm.group(1)) if pm else 0
        nodes[node] = {"jobs": dict(counts), "pcpus": pcpus}
    return nodes


def bar(n, maxn, width=20):
    filled = int(round(width * n / maxn)) if maxn else 0
    return "\u2588" * filled + "\u2591" * (width - filled)


def wrap_line(content, color, width):
    pad = width - 2 - vlen(content)
    if pad < 1:
        pad = 1
    return f"{color}|{X} {content}{' ' * (pad - 1)}{color}|{X}"


def hr(color, width, char="-"):
    return f"{color}+{char * (width - 2)}+{X}"


AVATAR = r"""
   /\_/\
  (o. o)
   >^ <
  /    \
 ( )  ( )
"""

MAX_AV_W = 20
MAX_AV_H = 10


def fit_art(s, max_w, max_h):
    rows = [r for r in s.splitlines() if r.strip() or True]
    while rows and not rows[0].strip():
        rows.pop(0)
    while rows and not rows[-1].strip():
        rows.pop()
    if not rows:
        return [""]
    w = max(len(r) for r in rows)
    rows = [r.ljust(w) for r in rows]
    h = len(rows)
    if h > max_h:
        step = h / max_h
        rows = [rows[int(i * step)] for i in range(max_h)]
    if w > max_w:
        step = w / max_w
        rows = ["".join(r[int(i * step)] for i in range(max_w)) for r in rows]
    return rows


def build_avatar(art_str, color):
    art = fit_art(art_str, MAX_AV_W, MAX_AV_H)
    inner = len(art[0])
    pad = 2
    w = inner + 2 * pad + 2
    lines = [hr(color, w, "=")]
    lines.append(f"{color}|{X}{' ' * (w - 2)}{color}|{X}")
    for row in art:
        lines.append(f"{color}|{X}{' ' * pad}{color}{row}{X}{' ' * pad}{color}|{X}")
    lines.append(f"{color}|{X}{' ' * (w - 2)}{color}|{X}")
    lines.append(hr(color, w, "="))
    return lines


def build_report(target, my_nodes, linked_nodes, color, width):
    lines = [hr(color, width, "=")]
    lines.append(wrap_line(f"{BOLD}report :: job {target}{X}", color, width))
    lines.append(hr(color, width))
    lines.append(wrap_line(f"{DIM}your nodes:{X}    {len(my_nodes)}", color, width))
    lines.append(wrap_line(f"{DIM}linked nodes:{X}  {len(linked_nodes)}", color, width))
    lines.append(wrap_line(f"{DIM}status:{X}        {G}running{X}", color, width))
    lines.append(hr(color, width, "="))
    return lines


def side_by_side(left, right):
    h = max(len(left), len(right))
    left += [" " * vlen(left[0])] * (h - len(left))
    right += [" " * vlen(right[0])] * (h - len(right))
    for l, r in zip(left, right):
        print(f"{l}  {r}")


def render_box(node, info, target, job_to_nodes, kind):
    jobs = info["jobs"]
    pcpus = info["pcpus"]

    if kind == "mine":
        color = G
        label = f"{BOLD}your node{X}"
    else:
        color = GRAY
        label = f"{GRAY}linked node{X}"

    title = f"{label}  {BOLD}{node}{X}"

    print(hr(color, WIDTH, "="))
    print(wrap_line(title, color, WIDTH))
    print(hr(color, WIDTH))

    total_slots = sum(jobs.values())
    used_pct = (100 * total_slots // pcpus) if pcpus else 0
    print(wrap_line(f"{DIM}cores used:{X} {total_slots}/{pcpus}  ({used_pct}%)", color, WIDTH))
    print(hr(color, WIDTH))

    if not jobs:
        print(wrap_line(f"{DIM}(idle){X}", color, WIDTH))
    else:
        maxs = max(jobs.values())
        for jid, slots in sorted(jobs.items(), key=lambda x: -x[1]):
            is_me = jid == target
            spans = len(job_to_nodes[jid])
            multi = spans > 1
            if is_me:
                tag = f"{BOLD}{G}[you]   {X}"
                bcolor = G
            elif multi:
                tag = f"{BOLD}{Y}[linked]{X}"
                bcolor = Y
            else:
                tag = f"{DIM}[other] {X}"
                bcolor = GRAY if kind != "mine" else R
            b = f"{bcolor}{bar(slots, maxs, 18)}{X}"
            span_note = f" {DIM}({spans} nodes){X}" if multi else ""
            row = f"{tag} {jid:15s} {b} {slots:3d}{span_note}"
            print(wrap_line(row, color, WIDTH))
    print(hr(color, WIDTH, "="))
    print()


def main():
    if len(sys.argv) != 2:
        print(f"usage: {sys.argv[0]} <jobid>")
        sys.exit(1)

    target = sys.argv[1]
    nodes = parse_pbsnodes()

    job_to_nodes = defaultdict(list)
    for n, info in nodes.items():
        for jid in info["jobs"]:
            job_to_nodes[jid].append(n)

    my_nodes = sorted(job_to_nodes.get(target, []))
    if not my_nodes:
        print(f"{R}job {target} not found{X}")
        sys.exit(1)

    linked_jobs = set()
    for n in my_nodes:
        for jid in nodes[n]["jobs"]:
            if jid != target and len(job_to_nodes[jid]) > 1:
                linked_jobs.add(jid)

    linked_nodes = set()
    for jid in linked_jobs:
        for n in job_to_nodes[jid]:
            if n not in my_nodes:
                linked_nodes.add(n)

    print()
    avatar = build_avatar(AVATAR, C)
    report = build_report(target, my_nodes, linked_nodes, C, WIDTH - 14)
    side_by_side(avatar, report)
    print()

    for n in my_nodes:
        render_box(n, nodes[n], target, job_to_nodes, "mine")

    for n in sorted(linked_nodes):
        render_box(n, nodes[n], target, job_to_nodes, "linked")


if __name__ == "__main__":
    main()
