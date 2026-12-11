"""Tiny hand-written boards for the tests."""


def pcb(*items, thickness=1.0):
    return ('(kicad_pcb (version 20241229) (generator "test")\n (general (thickness %g))\n'
            ' (layers (0 "F.Cu" signal) (2 "B.Cu" signal))\n' % thickness) + "\n".join(items) + "\n)\n"


def part(ref, x, y, pads, rot=0, layer="F.Cu"):
    """pads: [(name, dx, dy, net)], each 0.4 x 0.4 mm."""
    ps = "".join(f' (pad "{n}" smd rect (at {dx} {dy} {rot}) (size 0.4 0.4) (layers "{layer}") (net "{net}"))'
                 for n, dx, dy, net in pads)
    return f' (footprint "t:{ref}" (layer "{layer}") (at {x} {y} {rot}) (property "Reference" "{ref}"){ps})'


def track(net, x1, y1, x2, y2, w=0.3, layer="F.Cu"):
    return f' (segment (start {x1} {y1}) (end {x2} {y2}) (width {w}) (layer "{layer}") (net "{net}"))'


def via(net, x, y):
    return f' (via (at {x} {y}) (size 0.6) (drill 0.3) (layers "F.Cu" "B.Cu") (net "{net}"))'


def pour(net, layer, x0, y0, x1, y1):
    pts = " ".join(f"(xy {x} {y})" for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1)))
    return f' (zone (net "{net}") (layer "{layer}") (filled_polygon (layer "{layer}") (pts {pts})))'


def rectangle_loop(a=20.0, b=10.0, w=0.3):
    """A track rectangle a x b. P1 (the port) sits in the bottom side, J1 (a short) in the top side."""
    x0, y0 = 100.0, 100.0
    return pcb(
        part("P1", x0 + a / 2, y0 + b, [("1", -0.5, 0, "A"), ("2", 0.5, 0, "B")]),
        part("J1", x0 + a / 2, y0, [("1", -0.5, 0, "A"), ("2", 0.5, 0, "B")]),
        track("A", x0 + a / 2 - 0.5, y0 + b, x0, y0 + b, w), track("A", x0, y0 + b, x0, y0, w),
        track("A", x0, y0, x0 + a / 2 - 0.5, y0, w),
        track("B", x0 + a / 2 + 0.5, y0 + b, x0 + a, y0 + b, w), track("B", x0 + a, y0 + b, x0 + a, y0, w),
        track("B", x0 + a, y0, x0 + a / 2 + 0.5, y0, w))


def trace_over_plane(length=20.0, w=0.3, plane=True):
    """A top-side trace from P1 to J1. The return is a GND pour on the bottom, reached through a via at
    each end (plane=True), or a second track 5 mm away on the top side (plane=False)."""
    x0, y0 = 100.0, 100.0
    items = [part("P1", x0, y0, [("1", 0, 0, "SIG"), ("2", 0, 1.0, "GND")]),
             part("J1", x0 + length, y0, [("1", 0, 0, "SIG"), ("2", 0, 1.0, "GND")]),
             track("SIG", x0, y0, x0 + length, y0, w)]
    if plane:
        items += [via("GND", x0, y0 + 1.0), via("GND", x0 + length, y0 + 1.0),
                  pour("GND", "B.Cu", x0 - 5, y0 - 5, x0 + length + 5, y0 + 5)]
    else:
        items += [track("GND", x0, y0 + 1.0, x0, y0 + 5, w), track("GND", x0, y0 + 5, x0 + length, y0 + 5, w),
                  track("GND", x0 + length, y0 + 5, x0 + length, y0 + 1.0, w)]
    return pcb(*items)
