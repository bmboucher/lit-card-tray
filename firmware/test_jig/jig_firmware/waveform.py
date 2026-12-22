"""Pure analysis of the sampled signals. One sample is GP2 to GP17 (bit 0 PF3, bit 1 PF4, bits 4 to 11 the outputs)."""

from jig_firmware import pins

TYPE_CHECKING = False
if TYPE_CHECKING:
    import typing


def edge_positions(samples: "typing.Sequence[int]", bit: int) -> list[int]:
    """Indices of the samples at which the bit differs from the sample before."""
    mask = 1 << bit
    positions: list[int] = []
    previous = samples[0] & mask if len(samples) else 0
    for index in range(1, len(samples)):
        level = samples[index] & mask
        if level != previous:
            positions.append(index)
            previous = level
    return positions


def two_frames(samples: "typing.Sequence[int]") -> "typing.Sequence[int] | None":
    """The samples of exactly two frames, between the first and third PF3 edge; None without three edges."""
    edges = edge_positions(samples, pins.SAMPLE_BIT_PF3)
    if len(edges) < 3:
        return None
    return samples[edges[0]:edges[2]]


def high_fractions(samples: "typing.Sequence[int]") -> list[float]:
    """Fraction of the samples in which each output is high, in the order of ``pins.LINE_NAMES``."""
    histogram: dict[int, int] = {}
    for sample in samples:
        histogram[sample] = histogram.get(sample, 0) + 1
    totals = [0] * len(pins.LINE_NAMES)
    for sample, count in histogram.items():
        for line in range(len(totals)):
            if sample >> (pins.SAMPLE_BIT_FIRST_LINE + line) & 1:
                totals[line] += count
    return [total / len(samples) for total in totals]


def levels_seen(samples: "typing.Sequence[int]", bit: int) -> tuple[bool, bool]:
    """Whether the bit is low in some sample and whether it is high in some sample."""
    seen_low = False
    seen_high = False
    for sample in samples:
        if sample >> bit & 1:
            seen_high = True
        else:
            seen_low = True
    return seen_low, seen_high
