"""Exact nonogram solver. One bit in a line's domain denotes one placement."""

import os


def patterns(runs, slack, cache):
    """Build the placement count and per-cell bit sets for each slack value."""
    table = cache.setdefault(runs, [])
    if len(table) <= slack:
        tail = patterns(runs[1:], slack, cache)
        for count, cells in tail[len(table):slack + 1]:
            # Low bits represent placements starting with the first run.
            masks = [(1 << count) - 1] * runs[0] + [0] + cells
            if table:
                # All other placements start with a space. Shift the
                # previous entry one cell right and into disjoint bits.
                more, shifted = table[-1]
                for i, mask in enumerate(shifted, 1):
                    masks[i] |= mask << count
                count += more
            table.append((count, masks))
    return table


def search(options, active, priority, pending):
    """Propagate unanimous cells, then split on one still undecided."""
    while pending:
        i = pending.pop()
        choices = options[i]
        remaining = []
        for link in active[i]:
            here, j, black, white = link
            filled = choices & here
            if filled and filled != choices:
                remaining.append(link)
                continue
            old = options[j]
            keep = old & (black if filled else white)
            if not keep:
                return None
            if keep != old:
                options[j] = keep
                pending.append(j)

        # Replace lists instead of mutating them so branches can share them.
        # Favor lines with many undecided cells but few possible placements.
        active[i] = remaining
        size = len(remaining)
        priority[i] = size * size * size / choices.bit_count()

    best = max(priority)
    if not best:
        return options
    branch = priority.index(best)
    choices = options[branch]
    count = choices.bit_count()
    most = 0
    for mask, j, black, _ in active[branch]:
        cross = options[j]
        filled = choices & mask
        # Use the fill fractions from both lines to rank guesses. The
        # slight bias toward filled tends to pin down adjacent runs early.
        support = (filled.bit_count() / count
                   + (cross & black).bit_count() / cross.bit_count())
        score = priority[j] * support * support
        if score > most:
            most = score
            pick = filled if support >= 0.75 else choices ^ filled

    # The two guesses partition the domain. Reuse the parent state for
    # the second one only after the first has failed.
    child = options.copy()
    child[branch] = pick
    result = search(child, active.copy(), priority.copy(), [branch])
    if result:
        return result
    options[branch] = choices ^ pick
    return search(options, active, priority, [branch])


def solve(rows, cols, clues):
    # Include an unused separator after the last run for a uniform recurrence.
    cache = {(): [(1, [0] * s) for s in range(max(rows, cols) + 2)]}
    domains = []
    masks = []
    for i, clue in enumerate(clues):
        length = cols if i < rows else rows
        runs = () if clue == b'0' else tuple(map(int, clue.split()))
        slack = length + 1 - len(runs) - sum(runs)
        count, supports = patterns(runs, slack, cache)[slack]
        domains.append((1 << count) - 1)
        masks.append(supports)

    # A link translates a forced cell to the crossing line's numbering.
    # Store both colors so a search step needs just one intersection.
    links = [[] for _ in domains]
    for r in range(rows):
        for c in range(cols):
            j = rows + c
            a, b = masks[r][c], masks[j][r]
            links[r].append((a, j, b, domains[j] ^ b))
            links[j].append((b, r, a, domains[r] ^ a))

    solution = search(domains, links, [0] * len(domains), list(range(rows + cols)))
    lines = [''.join('#' if solution[r] & m else '.' for m in masks[r][:cols])
             for r in range(rows)]
    return '\n'.join(lines) + '\n'


if __name__ == '__main__':
    source = os.environ.get('MAKEFUN_INPUT_DIR', '/input')
    target = os.environ.get('MAKEFUN_OUTPUT_DIR', '/output')
    name, = os.listdir(source)
    with open(source + '/' + name, 'rb') as puzzle:
        height, width = map(int, puzzle.readline().split())
        answer = solve(height, width, puzzle.read().splitlines())
    with open(target + '/' + name[:-3] + '.out', 'w', encoding='utf-8') as output:
        output.write(answer)

    # One puzzle per process. Both files are closed, so skip interpreter teardown.
    os._exit(0)
