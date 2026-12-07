import re
from fractions import Fraction

CANDIDATES = (Fraction(24000, 1001), Fraction(24), Fraction(25),
              Fraction(30000, 1001), Fraction(30), Fraction(50),
              Fraction(60000, 1001), Fraction(60))
TOLERANCE = Fraction(11, 10000)


def parse_fps(text: str) -> Fraction:
    match = re.fullmatch(r'([1-9][0-9]{0,5})(?:/([1-9][0-9]{0,5}))?', text)
    if not match:
        raise ValueError('invalid frame rate')
    return Fraction(int(match.group(1)), int(match.group(2) or '1'))


def label(rate: Fraction) -> str:
    return str(rate)


def seconds(text: str) -> Fraction:
    return Fraction(text)


def timecode(text: str) -> Fraction:
    hours, minutes, secs = text.split(':')
    return int(hours) * 3600 + int(minutes) * 60 + Fraction(secs)


def fmt4(value: Fraction) -> str:
    q = round(value * 10000)
    sign = '-' if q < 0 else ''
    q = abs(q)
    return '{}{}.{:04d}'.format(sign, q // 10000, q % 10000)


def close(a: Fraction, b: Fraction) -> bool:
    return abs(a - b) <= TOLERANCE
