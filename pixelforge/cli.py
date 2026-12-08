import argparse
import sys
from pathlib import Path
from pixelforge.image_io import ImageIOError, load_image, save_image
from pixelforge.pipeline import Effect, Pipeline
from pixelforge.effects.quantize import Quantize, available_palettes
from pixelforge.effects.dither import Dither
from pixelforge.effects.ascii import Ascii
from pixelforge.effects.pixelsort import PixelSort, LOWER, UPPER


class PaletteAction(argparse.Action):
    """Handles --palette NAME: stores the palette name and adds a quantize step at this point in the order."""

    def __call__(self, parser, namespace, values, option_string=None):
        namespace.palette = values
        namespace.effects = (namespace.effects or []) + ["quantize"]


def make_effect(name: str, args: argparse.Namespace) -> Effect:
    """Creates one effect from its name, using the settings from the CLI flags."""
    if name == "quantize":
        return Quantize(palette_num=args.colors, palette=args.palette)
    if name == "dither":
        return Dither()
    if name == "ascii":
        return Ascii(width=args.ascii_width)
    if name == "pixelsort":
        return PixelSort(lower=args.lower, upper=args.upper, reverse=args.reverse)
    raise ValueError(f"Unknown effect: {name}")


def build_pipeline(args: argparse.Namespace) -> Pipeline:
    """Turns the effect flags into a Pipeline, in the order they were typed."""
    return Pipeline([make_effect(name, args) for name in args.effects])


USAGE = "pixelforge INPUT OUTPUT EFFECT [EFFECT ...] [SETTINGS ...]"

EXAMPLES = """\
examples:
  pixelforge photo.png out.png --dither
  pixelforge photo.png out.png --quantize --colors 8
  pixelforge photo.png out.png --palette gameboy --dither
  pixelforge photo.png out.png --pixelsort --lower 80 --upper 200 --reverse
  pixelforge photo.png out.png --ascii --ascii-width 120

Effects run in the order you type them and can be used more than once.
Settings apply to every use of their effect wherever they appear in the command. Run more than one command to adjust settings per effect.
"""


def build_parser() -> argparse.ArgumentParser:
    """Defines every CLI flag and how --help presents them."""
    parser = argparse.ArgumentParser(
        prog="pixelforge",
        usage=USAGE,
        description="Apply retro and glitch effects to an image.\n"
                    "Effects are applied in the order they appear in the command.",
        epilog=EXAMPLES,
        formatter_class=argparse.RawDescriptionHelpFormatter,  # keeps the examples' line breaks
    )
    parser.add_argument("input", metavar="INPUT", help="image to read (e.g. photo.png)")
    parser.add_argument("output", metavar="OUTPUT",
                        help="where to save the result; the extension (.png, .jpg, ...) sets the format")

    # Each effect flag adds its name to args.effects, so the list keeps the typed order
    effects = parser.add_argument_group("effects (pick one or more)")
    effects.add_argument("--quantize", dest="effects", action="append_const", const="quantize",
                         help="reduce to a few colours picked from the image (see --colors)")
    effects.add_argument("--palette", metavar="NAME", choices=available_palettes(), action=PaletteAction,
                         help="reduce to a fixed retro palette instead, one of: "
                              + ", ".join(available_palettes()))
    effects.add_argument("--dither", dest="effects", action="append_const", const="dither",
                         help="ordered (Bayer 4x4) dithering to black and white")
    effects.add_argument("--pixelsort", dest="effects", action="append_const", const="pixelsort",
                         help="sort runs of pixels in each row by brightness (see --lower, --upper, --reverse)")
    effects.add_argument("--ascii", dest="effects", action="append_const", const="ascii",
                         help="redraw the image as ASCII characters (see --ascii-width)")

    settings = parser.add_argument_group("effect settings")
    settings.add_argument("--colors", metavar="N", type=int, default=16,
                          help="--quantize: number of colours (default: %(default)s)")
    settings.add_argument("--lower", metavar="N", type=int, default=LOWER,
                          help="--pixelsort: only sort pixels at least this bright, 0-255 (default: %(default)s)")
    settings.add_argument("--upper", metavar="N", type=int, default=UPPER,
                          help="--pixelsort: only sort pixels at most this bright, 0-255 (default: %(default)s)")
    settings.add_argument("--reverse", action="store_true",
                          help="--pixelsort: sort bright to dark instead of dark to bright")
    settings.add_argument("--ascii-width", metavar="N", type=int, default=100,
                          help="--ascii: width in characters (default: %(default)s)")

    output = parser.add_argument_group("output")
    output.add_argument("--overwrite", action="store_true",
                        help="replace OUTPUT if it already exists")
    output.add_argument("--show", action="store_true",
                        help="open the result in your image viewer after saving")
    return parser


def main() -> None:
    parser = build_parser()

    # Run with nothing after it: introduce the tool instead of showing an error
    if len(sys.argv) == 1:
        parser.print_usage()
        print("\nExample: pixelforge photo.png out.png --palette pico-8 --dither")
        print("Run 'pixelforge --help' for all options.")
        return

    if sys.argv[1:] == ["help"]:
        parser.print_help()
        return

    args = parser.parse_args()
    if not args.effects:
        parser.error("choose at least one effect, e.g. --dither (see 'pixelforge --help')")
    if Path(args.output).exists() and not args.overwrite:
        sys.exit(f"pixelforge: error: {args.output} already exists (use --overwrite to replace it)")

    try:
        image = load_image(args.input)
        pipeline = build_pipeline(args)
        result = pipeline.run(image)
        save_image(result, args.output)
    except ImageIOError as error:
        sys.exit(f"pixelforge: error: {error}")  # prints to stderr and exits with code 1

    print(f"Saved {args.output}")
    if args.show:
        result.show()


if __name__ == "__main__":
    main()
