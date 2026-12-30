# Copyright 2023 Adobe
# All Rights Reserved.

# NOTICE: Adobe permits you to use, modify, and distribute this file in
# accordance with the terms of the Adobe license agreement accompanying
# it.

'''
Creates two documents of example words for a number of fonts, arranged in
waterfall-like fashion (both vertically and horizontally). The default proof
text can be overridden by the user.

Input:
* folder containing font files

Optional input:
* proofing mode (`-m`) -- `vertical` or `horizontal` or `both` (default is `both`)
* text file for user-defined sample text

'''

import math
import argparse
import subprocess
import drawBot as db
from pathlib import Path

from .proofing_helpers import fontSorter
from .proofing_helpers.files import get_font_paths, read_text_file
from .proofing_helpers.formatter import RawDescriptionAndDefaultsFormatter
from .proofing_helpers.names import get_family_name, get_name_overlap


CONTENT_DIR = Path(__file__).parent / '_content'


def get_args():

    parser = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=RawDescriptionAndDefaultsFormatter)

    parser.add_argument(
        'input',
        action='store',
        metavar='INPUT',
        nargs='+',
        help='font file(s) or folder(s)')

    parser.add_argument(
        '-p', '--pointsize',
        action='store',
        default=40,
        type=int,
        help='point size')

    parser.add_argument(
        '-m',
        '--mode',
        choices=['vertical', 'horizontal', 'both'],
        default='both',
        required=False,
        help='output mode')

    parser.add_argument(
        '-t', '--text_file',
        action='store',
        metavar='FILE',
        help='text file (for user-defined output)')

    parser.add_argument(
        '-k', '--kerning_off',
        default=False,
        action='store_true',
        help='switch off kerning')

    parser.add_argument(
        '--onum',
        default=False,
        action='store_true',
        help='old-style figures')

    parser.add_argument(
        '--pnum',
        default=False,
        action='store_true',
        help='proportional figures')

    return parser.parse_args()


def make_output_name(fonts, vertical=True):
    '''
    Make a sensible filename for the PDF proof created.

    '''
    chunks = ['waterfall proof']
    all_family_names = sorted(set([get_family_name(font) for font in fonts]))

    family_name_overlap = get_name_overlap(all_family_names)

    if family_name_overlap:
        chunks.append(family_name_overlap)
    else:
        if len(all_family_names) == 1:
            chunks.append(all_family_names[0])
        elif len(all_family_names) == 2:
            chunks.append(', '.join(all_family_names))
        else:
            chunks.append(', '.join(all_family_names[:2]) + ' etc')

    if vertical:
        flag = 'v'
    else:
        flag = 'h'

    pdf_name = f'{" ".join(chunks)}_{flag}.pdf'
    return pdf_name


def make_v_proof(fonts, args):
    # create a new page for each word in the vertical content text file:

    if args.text_file:
        content = read_text_file(args.text_file)
    else:
        content = read_text_file(CONTENT_DIR / 'waterfall_vertical.txt')

    db.newDrawing()
    pt_size = args.pointsize
    leading = pt_size * 1.2
    margin = 48

    feature_dict = {
        'kern': not args.kerning_off,
        'onum': args.onum,
        'pnum': args.pnum,
    }

    for line in content.split('\n'):
        db.newPage('Legal')
        top_baseline = db.height() - margin - leading / 2
        baseline = top_baseline

        for f_index, font in enumerate(fonts):

            if baseline < margin:
                db.newPage('Legal')
                baseline = top_baseline

            fs = db.FormattedString(
                line,
                font=font,
                fontSize=pt_size,
                openTypeFeatures=feature_dict,
            )
            db.text(fs, (margin, baseline))
            baseline -= leading

    output_name = make_output_name(fonts, vertical=True)
    output_path = Path(f'~/Desktop/{output_name}').expanduser()
    db.saveImage(output_path)
    db.endDrawing()
    print(f'saved vertical proof to {output_path}')
    subprocess.call(['open', output_path])


def make_h_proof(fonts, args):
    # Create a page with horizontal waterfall content:

    if args.text_file:
        content = read_text_file(args.text_file)
    else:
        content = read_text_file(CONTENT_DIR / 'waterfall_horizontal.txt')

    db.newDrawing()
    pt_size = args.pointsize
    leading = pt_size * 1.2
    margin = 48

    content_list = content.split('\n')
    page_ht = db.sizes()['LegalLandscape'][1]
    lines_per_page = math.floor((page_ht - margin) / leading)
    num_pages = math.ceil(len(content_list) / lines_per_page)

    feature_dict = {
        'kern': not args.kerning_off,
        'onum': args.onum,
        'pnum': args.pnum,
    }

    for _ in range(num_pages):
        db.newPage('LegalLandscape')
        top_baseline = db.height() - margin - leading / 2
        baseline = top_baseline
        for _ in range(lines_per_page):
            if content_list:
                word = content_list.pop(0)
                fs = db.FormattedString(
                    fontSize=pt_size,
                    openTypeFeatures=feature_dict,
                )
                for font in fonts:
                    fs.append(word, font=font)

                db.text(fs, (margin, baseline))
                baseline -= leading

    output_name = make_output_name(fonts, vertical=False)
    output_path = Path(f'~/Desktop/{output_name}').expanduser()
    db.saveImage(output_path)
    db.endDrawing()
    print(f'saved horizontal proof to {output_path}')
    subprocess.call(['open', output_path])


def collect_fonts(inputs):

    fonts = []
    input_paths = [Path(i) for i in inputs]
    if all([p.exists() for p in input_paths]):
        if all([ip.is_file() for ip in input_paths]):
            # all font files. no sorting
            for ip in input_paths:
                fonts.extend(get_font_paths(ip))
        else:
            # at least some folders. sort per folder
            for ip in input_paths:
                sorted_fonts = fontSorter.sort_fonts(
                    get_font_paths(ip), alternate_italics=True)
                fonts.extend(sorted_fonts)

    return fonts


def main():
    args = get_args()
    fonts = collect_fonts(args.input)

    if args.mode == 'both':
        modes = ['vertical', 'horizontal']
    else:
        modes = [args.mode]

    if fonts:
        if 'vertical' in modes:
            make_v_proof(fonts, args)
        if 'horizontal' in modes:
            make_h_proof(fonts, args)
    else:
        print(f'could not find any fonts')


if __name__ == '__main__':
    main()
