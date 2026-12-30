# Copyright 2023 Adobe
# All Rights Reserved.

# NOTICE: Adobe permits you to use, modify, and distribute this file in
# accordance with the terms of the Adobe license agreement accompanying
# it.

'''
Create samples for a string of characters, set in all fonts that support it.
The choice of fonts is either all installed fonts (no argument), or all fonts
in a given folder tree. The font list can be filtered by supplying a regular
expression.

This proof helps solving the question
“How do other fonts deal with this weird glyph?”

Input:
1. sample characters
2. folder containing font files
   (or no argument, which means parsing all installed fonts)

'''

import drawBot as db

import argparse
import logging
import multiprocessing
import re
import subprocess
import CoreText

from dataclasses import dataclass, field
from fontTools import ttLib
from itertools import repeat
from pathlib import Path

from .proofing_helpers.formatter import RawDescriptionAndDefaultsFormatter
from .proofing_helpers.globals import ADOBE_BLANK, FONT_MONO
from .proofing_helpers.names import get_overlap_index

logger = logging.getLogger('fontTools')
logger.setLevel(level=logging.CRITICAL)
# otherwise a lot of irrelevant output:
# 1 extra bytes in post.stringData array


EXCLUDE_FONTS = [
    'LastResort',
    'AND-Regular',
    'AdobeBlank',
]


def get_args(args=None):

    parser = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=RawDescriptionAndDefaultsFormatter)

    parser.add_argument(
        'chars',
        metavar='',
        nargs='?',
        action='store',
        help='characters to sample')

    parser.add_argument(
        '-r', '--regex',
        action='store',
        metavar='REGEX',
        type=str,
        help='regular expression to filter font list')

    parser.add_argument(
        '--pt',
        action='store',
        metavar='POINTS',
        default=30,
        help='point size')

    parser.add_argument(
        '--headless',
        default=False,
        action='store_true',
        help='do not open result PDF after generating')

    parser.add_argument(
        '-d', '--directory',
        action='store',
        metavar='FOLDER',
        type=Path,
        help='folder to crawl (default is using all installed fonts)')

    parser.add_argument(
        '--pagesize',
        choices=[size for size in db.sizes() if "Landscape" not in size],
        default="Letter",
        help='page size')

    parser.add_argument(
        '--landscape',
        default=False,
        action='store_true',
        help='landscape orientation (default is portrait)')

    return parser.parse_args(args)


@dataclass
class FontFileInfo:
    path: str
    ps_name: str
    family_name: str
    weight_class: int = 400
    width_class: int = 5
    cmap: dict = dict
    font_number: int = 0
    suffix: str = field(init=False)

    def __post_init__(self) -> None:
        self.path = Path(self.path)
        self.suffix = self.path.suffix


def get_installed_font_path(ps_name):
    ctFont = CoreText.CTFontDescriptorCreateWithNameAndSize(ps_name, 10)
    if ctFont is None:
        pass
        # print(f'The font "{ps_name}" is not installed')
    else:
        url = CoreText.CTFontDescriptorCopyAttribute(
            ctFont, CoreText.kCTFontURLAttribute)
        font_path = url.path()
        return Path(font_path)


def path_for_ps_name(ps_name):
    if ps_name.startswith('.'):
        # don't even try to look at system UI fonts: they don't
        # work (sub to Times New Roman) and attempting to access
        # causes an ugly warning message to be emitted.
        pass
    font_path = get_installed_font_path(ps_name)
    return font_path


def filter_fonts_by_regex(fonts, regex):
    rex = re.compile(regex)
    filtered_names = list(
        filter(rex.match, [fo.ps_name for fo in fonts]))
    if filtered_names:
        font_objects = [fo for fo in fonts if fo.ps_name in filtered_names]
    else:
        print('No match for regular expression.')
        font_objects = []

    return font_objects


def supports_chars(ffi, chars):
    support = False
    to_support = set([ord(char) for char in chars])
    if ffi.cmap and to_support <= set(ffi.cmap.keys()):
        support = True

    return ffi, support


def font_path_to_ffi(font_path):
    '''
    Return a list of one (otf/ttf) or multiple (ttc) font file info objects.
    '''
    ffi_objects = []
    if font_path.suffix.lower() == '.ttc':
        try:
            tt_collection = ttLib.TTCollection(font_path)
            for font_number, f in enumerate(tt_collection.fonts):
                ps_name = f['name'].getDebugName(6)
                fn_options = (
                    f['name'].getDebugName(16), f['name'].getDebugName(1), 'None')
                family_name = next(n for n in fn_options if n)

                try:
                    weight_class = f['OS/2'].usWeightClass
                    width_class = f['OS/2'].usWidthClass
                except Exception:
                    weight_class = 400
                    width_class = 5

                cmap = f['cmap'].getBestCmap()
                ffi = FontFileInfo(
                    font_path, ps_name, family_name,
                    weight_class, width_class, cmap, font_number)
                ffi_objects.append(ffi)
        except Exception:
            print(f'problem reading {font_path}')

    else:
        try:
            f = ttLib.TTFont(font_path)
            ps_name = f['name'].getDebugName(6)
            if ps_name is None:
                ps_name = font_path.stem
            fn_options = (
                f['name'].getDebugName(16), f['name'].getDebugName(1), 'None')
            family_name = next(n for n in fn_options if n)

            try:
                weight_class = f['OS/2'].usWeightClass
                width_class = f['OS/2'].usWidthClass
            except Exception:
                weight_class = 400
                width_class = 5

            cmap = f['cmap'].getBestCmap()

            ffi = FontFileInfo(
                font_path, ps_name, family_name,
                weight_class, width_class, cmap)
            ffi_objects.append(ffi)
        except Exception:
            print(f'problem reading {font_path}')

    return ffi_objects


def get_available_fonts(path=None):
    '''
    Return a list of objects, which contain a font’s path, PS name,
    and a font number (if applicable).
    '''
    available_fonts = []
    if path:
        if path.is_dir():  # find fonts in directory
            font_paths = (
                list(path.rglob('*.otf'))
                + list(path.rglob('*.OTF'))
                + list(path.rglob('*.tt[fc]'))
                + list(path.rglob('*.TT[FC]')))

            font_paths = [
                p for p in font_paths
                # The AFE folder contains weird fonts w/o outlines
                if p.parent.name != 'AFE'
                # special-case fonts (like LastResort or Adobe Notdef) are excluded
                and p.stem not in EXCLUDE_FONTS]

            with multiprocessing.Pool() as pool:
                available_fonts = sum(pool.map(font_path_to_ffi, font_paths), [])

        elif path.is_file():
            available_fonts.extend(font_path_to_ffi(path))
        else:
            print(f'{path} seems to be invalid.')

    else:  # use installed fonts
        installed_fonts = db.installedFonts()
        print(f'Processing installed fonts...')

        with multiprocessing.Pool() as pool:
            try:
                font_paths = pool.map(path_for_ps_name, installed_fonts)
                # filter out None values from failed font path lookups,
                # get rid of duplicates added via TTC ps name analysis
                # (all ps names in a TTC have the same path)
                valid_font_paths = set([fp for fp in font_paths if fp is not None])
                available_fonts = sum(pool.map(font_path_to_ffi, valid_font_paths), [])

            except Exception as e:
                print(f'Error processing installed fonts: {e}')
                return []

    return sorted(available_fonts, key=lambda f: f.path)


def collect_font_objects(args):
    available_fonts = get_available_fonts(args.directory)

    # filtering by possible regex
    if args.regex:
        available_fonts = filter_fonts_by_regex(available_fonts, args.regex)

    # filtering for character support
    print(f'Checking character support for {len(available_fonts)} fonts...')
    with multiprocessing.Pool() as pool:
        try:
            support_map = pool.starmap(
                supports_chars, zip(available_fonts, repeat(args.chars)))
            filtered_fonts = [
                ffi for (ffi, support) in support_map if support is True]
            print(
                f'Found {len(filtered_fonts)} fonts supporting "{args.chars}"')
        except Exception as e:
            print(f'Error checking character support: {e}')
            return []

    return sorted(
        # This will alphabetically sort .otf variants before equivalent .ttf versions.
        # Every PS name is only used once, so that means that .ttf files will
        # lose to .otfs if both exist -- but probably that’s ok.
        filtered_fonts, key=lambda fo: (
            fo.family_name, fo.width_class, fo.weight_class,
            fo.ps_name, fo.font_number, fo.suffix))


def make_line(args, ffi):
    '''
    Create a FormattedString with a line of content, using a font indicated
    by ffi.path. Add a label with the font’s PS name.
    '''
    fs = db.FormattedString(
        args.chars + ' ',
        font=ffi.path,
        fontSize=int(args.pt),
        fontNumber=ffi.font_number,
        fallbackFont=ADOBE_BLANK,
    )
    fs.append(
        ffi.ps_name,
        font=FONT_MONO,
        fontSize=10)
    return fs


def make_pdf_name(args):
    chars_safe = args.chars.replace('/', '_')  # remove slash from path

    if args.directory:
        short_dir = Path(args.directory).name
        pdf_name = f'reference proof {chars_safe} ({short_dir}).pdf'

    else:
        pdf_name = f'reference proof {chars_safe} (installed fonts).pdf'

    return pdf_name


def make_document(args, formatted_strings):
    margin = int(args.pt)
    line_number = 0
    line_height = int(args.pt) * 1.2
    pagespec = f'{args.pagesize}{"Landscape" if args.landscape else ""}'

    db.newDrawing()
    db.newPage(pagespec)
    for fs in formatted_strings:
        line_number += 1
        current_baseline = (db.height() - margin - line_height * line_number)
        db.text(fs, (margin, current_baseline))

        if line_number * line_height + 4 * margin >= db.height():
            db.newPage(pagespec)
            line_number = 0

    pdf_name = make_pdf_name(args)
    output_path = Path(f'~/Desktop/{pdf_name}').expanduser()
    db.saveImage(output_path)
    db.endDrawing()
    return output_path


def main(test_args=None):
    args = get_args(test_args)
    if not args.chars:
        print('Please specify sample characters.')
    else:
        font_objects = collect_font_objects(args)

        all_paths = [str(ffi.path) for ffi in font_objects]
        overlap_index = get_overlap_index(all_paths)
        output_path = None
        sample_strings = []

        used_ps_names = []
        for ffi in font_objects:
            if ffi.ps_name not in used_ps_names:
                try:
                    sample_strings.append(make_line(args, ffi))
                    used_ps_names.append(ffi.ps_name)
                    # print(str(ffi.path)[overlap_index:])
                except Exception:
                    # https://github.com/fonttools/fonttools/issues/4021
                    print('xxxx', str(ffi.path)[overlap_index:])

        if sample_strings:
            output_path = make_document(args, sample_strings)

        if not args.headless:
            if output_path and output_path.exists():
                print(output_path)
                subprocess.call(['open', output_path])
            else:
                print('No fonts found.')


if __name__ == '__main__':
    main()
