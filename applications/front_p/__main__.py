"""Launch the Tk scene or export an X2 v1 projection with C10a."""

import argparse
from pathlib import Path

from noyau.codec import loads
from noyau.spatial import Point

from .projection import render_projection


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--projection", type=Path, help="published x2.projection v1 JSON")
    parser.add_argument("--access", type=Path, help="optional scene access Point JSON")
    parser.add_argument("--svg", type=Path, help="SVG destination for a read-only projection")
    native = parser.add_mutually_exclusive_group()
    native.add_argument("--x2-order", action="store_true", help="run one user order on the X2 host")
    native.add_argument("--x2-native", action="store_true", help="step through the X2 diagnostic")
    native.add_argument("--x2-transport", action="store_true", help="transport one parcel in the X2 window")
    parser.add_argument("--obstacle", action="store_true", help="add an obstacle in an X2 order or transport")
    parser.add_argument("--scenario", choices=("complet", "refus", "interruption", "arret"),
                        help="select the scenario for --x2-native")
    options = parser.parse_args()
    if options.scenario is not None and not options.x2_native:
        parser.error("--scenario requires --x2-native")
    if options.obstacle and not (options.x2_order or options.x2_transport):
        parser.error("--obstacle requires --x2-order or --x2-transport")
    if options.x2_order or options.x2_native or options.x2_transport:
        if options.projection or options.access or options.svg:
            parser.error("an X2 window opens its own live projection")
        if options.x2_transport:
            from .x2_transport import launch_transport
            launch_transport(obstacle=options.obstacle)
        elif options.x2_order:
            from .x2_native import launch_order
            launch_order(obstacle=options.obstacle)
        else:
            from .x2_native import launch
            launch(options.scenario or "complet")
    elif options.projection is None and options.svg is None and options.access is None:
        from .window import main as launch
        launch()
    else:
        if options.projection is None or options.svg is None:
            parser.error("--projection and --svg must be provided together")
        inputs = (path.resolve() for path in (options.projection, options.access) if path is not None)
        if options.svg.resolve() in inputs:
            parser.error("keep the input documents and SVG output in separate files")
        try:
            access = None
            if options.access is not None:
                access = Point.from_wire(loads(options.access.read_text(encoding="utf-8")))
            svg = render_projection(loads(options.projection.read_text(encoding="utf-8")), access=access)
            options.svg.write_text(svg, encoding="utf-8")
        except (ValueError, OSError) as error:
            parser.error(str(error))


if __name__ == "__main__":
    main()
