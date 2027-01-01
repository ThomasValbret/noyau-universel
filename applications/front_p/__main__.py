"""Launch the Tk scene or export an X2 v1 projection with C10a."""

import argparse
from pathlib import Path

from noyau.codec import loads

from .projection import render_projection


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--projection", type=Path, help="published x2.projection v1 JSON")
    parser.add_argument("--svg", type=Path, help="SVG destination for a read-only projection")
    options = parser.parse_args()
    if options.projection is None and options.svg is None:
        from .window import main as launch
        launch()
    else:
        if options.projection is None or options.svg is None:
            parser.error("--projection and --svg must be provided together")
        if options.projection.resolve() == options.svg.resolve():
            parser.error("keep the input projection and SVG output in separate files")
        try:
            svg = render_projection(loads(options.projection.read_text(encoding="utf-8")))
            options.svg.write_text(svg, encoding="utf-8")
        except (ValueError, OSError) as error:
            parser.error(str(error))


if __name__ == "__main__":
    main()
