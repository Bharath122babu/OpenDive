"""The bounded inputs accepted by the built-in Blender workflow."""

from dataclasses import dataclass
import re


PALETTES = ('aurora', 'ember', 'ice')
_COMMAND = re.compile(r'(?:create|make|build) (?:an? |the )?(?:blender )?orrery\b', re.I)


@dataclass(frozen=True)
class Orrery:
    rings: int = 4
    palette: str = 'aurora'
    tilt: int = 28
    seed: int = 719

    def __post_init__(self):
        if type(self.rings) is not int or not 2 <= self.rings <= 5:
            raise ValueError('Use 2 to 5 orbital rings.')
        if self.palette not in PALETTES:
            raise ValueError('Choose the aurora, ember, or ice palette.')
        if type(self.tilt) is not int or not 15 <= self.tilt <= 55:
            raise ValueError('Use a tilt from 15 to 55 degrees.')
        if type(self.seed) is not int or not 0 <= self.seed <= 9999:
            raise ValueError('Use a seed from 0 to 9999.')

    def command(self):
        return (f'Create a Blender orrery with {self.rings} rings, {self.palette} palette, '
                f'tilt {self.tilt}, seed {self.seed}')


def parse_orrery(text):
    match = _COMMAND.match(text)
    if not match:
        return None
    tail = text[match.end():].strip().rstrip('.').casefold()
    if not tail:
        return Orrery()
    if tail.startswith('with '):
        tail = tail[5:]
    params = {}
    for option in tail.split(','):
        clause = option.strip()
        ring_count = re.fullmatch(r'([0-9]{1,4}) rings?', clause)
        palette = re.fullmatch(r'(?:palette ([a-z]+)|([a-z]+) palette)', clause)
        number = re.fullmatch(r'(tilt|seed) ([0-9]{1,4})(?: degrees)?', clause)
        if ring_count:
            field, value = 'rings', int(ring_count[1])
        elif palette:
            field, value = 'palette', palette[1] or palette[2]
        elif number:
            field, value = number[1], int(number[2])
        else:
            raise ValueError('Try “create a Blender orrery with 4 rings, aurora palette, tilt 28, seed 719”.')
        if field in params:
            raise ValueError(f'Specify {field} only once.')
        params[field] = value
    return Orrery(**params)
