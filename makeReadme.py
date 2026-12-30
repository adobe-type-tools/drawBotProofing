# Copyright 2023 Adobe
# All Rights Reserved.

# NOTICE: Adobe permits you to use, modify, and distribute this file in
# accordance with the terms of the Adobe license agreement accompanying
# it.

'''
Create/update the README.md file for this repository.

    python3 makeReadme.py

'''

import ast
from pathlib import Path


def get_short_name(file):
    with open('pyproject.toml') as blob:
        toml_lines = blob.read().splitlines()

    commands = [li for li in toml_lines if li.endswith(':main"')]
    for line in commands:
        short_name, module_name = line.split(' = ')
        if module_name == f'"drawbot_proofing.{file.stem}:main"':
            return short_name


def make_doc_snippet(file):
    '''
    Read the doc string of a Python script, and return it in markdown format.
    If an image file (corresponding to the script name) exists in an _images
    folder, add a reference to that image.
    '''
    doc_snippet = None

    # very simple way of looking for related images
    images = sorted([
        img for img in Path('_images/').iterdir() if
        img.name.startswith(file.stem) and
        img.suffix == '.png'])

    if file.suffix == '.py' and file.name != '__init__.py':
        headline = get_short_name(file)
        if not headline:
            headline = file.name
        body = ast.parse(''.join(open(file)))
        docstring = ast.get_docstring(body)

        if docstring:
            doc_snippet = f'### `{headline}`\n\n{docstring}\n'
            if images:
                for image_file in images:
                    doc_snippet += f'\n![{file.name}](_images/{image_file.name})\n'
            doc_snippet += '\n----\n'

    return doc_snippet


header = '''\
# DrawBot scripts for proofing fonts and/or UFOs.

This is a collection of scripts to facilitate making proofing PDFs for fonts – proofs are an inherent part of the typeface design process.

I found these scripts useful in my day-to-day work, and I figured they may be useful for a bigger audience. Please understand that this collection of scripts grew organically, so they may not all follow the exact same structure – some scripts will accept both font and UFO files, while others will accept only fonts (for details, see the [Usage](#usage) section.)

**NB**: While this repository is called _DrawBot Proofing_, the scripts will not run in the DrawBot desktop application. The _DrawBot_ part comes from the use of the DrawBot Python module. Execute all scripts on the command line (run in Terminal) – see [Usage](#usage).


## Installation

Read full installation instructions in [INSTALLATION.md](INSTALLATION.md).


## Usage

After installation, the following commands will be available:

### Proofing Tools accepting fonts and UFOs:
- `glyph-proof` - compare glyphs
- `glyphset-proof` - the whole glyphset on one page
- `figure-spacing-proof` - compare figure spacing proofs
- `vertical-metrics-comparison-proof` - compare vertical metrics across fonts

### Proofing Tools accepting fonts:
- `accent-proof` - check accents and their use accent proofs
- `alphabet-proof` - various basic proofs for different writing systems
- `charset-proof` - check for a given charset on one page
- `context-proof` - see characters in context
- `text-proof` - pages with example paragraphs
- `unicode-chart-proof` - generate Unicode character charts
- `vertical-metrics-proof` - visualize vertical metrics
- `waterfall-proof` - create various waterfalls

### Other Proofing Tools:
- `overlay-font-proof` - overlay two fonts
- `reference-proof` - compare multiple fonts side by side


Once the package is installed, you can start using the tools in the Terminal:

```sh
# Make an Alphabet Proof
alphabet-proof /path/to/your/font.otf

# Make an proof to compare glyphs in 2 UFOs
glyph-proof /path/to/one.ufo /path/to/another.ufo

# Make a text proof using character set AL3
text-proof -c al3 -f /path/to/your/font.otf

# Get help for any command
text-proof --help
alphabet-proof --help

```


## Tools
'''

footer = '''
## Acknowledgements

- "en_10k.txt" is based on [en_50k.txt](https://github.com/hermitdave/FrequencyWords/blob/525f9b560de45753a5ea01069454e72e9aa541c6/content/2016/en/en_50k.txt) from the [FrequencyWords](https://github.com/hermitdave/FrequencyWords) project, Copyright (c) 2016 Hermit Dave
- fonts included in this distribution are subject to the SIL Open Font License, Copyright 2016-2023 Adobe.
- Unicode and the Unicode Logo are registered trademarks of Unicode, Inc. in the United States and other countries.

'''


if __name__ == '__main__':

    output = []
    output.append(header)

    for file in sorted(Path('drawbot_proofing').iterdir()):
        doc_snippet = make_doc_snippet(file)
        if doc_snippet:
            output.append(doc_snippet)

    output.append(footer)

    with open('README.md', 'w') as readme_blob:
        readme_blob.write('\n'.join(output))
