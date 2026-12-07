import csv
import io
import json
import re
from typing import List, Optional, Tuple

from .model import Finding, Scene

MAX_BYTES = 5_000_000
CUT_LIST_CELL = 'Timecode List:'
HEADER = ('Scene Number', 'Start Frame', 'Start Timecode', 'Start Time (seconds)',
          'End Frame', 'End Timecode', 'End Time (seconds)', 'Length (frames)',
          'Length (timecode)', 'Length (seconds)')


class InputError(Exception):
    def __init__(self, message: str):
        super().__init__(message)
        self.message = message


def read_rows(data: bytes) -> List[List[str]]:
    if len(data) > MAX_BYTES:
        raise InputError('larger than 5000000 bytes')
    try:
        text = data.decode('utf-8')
    except UnicodeDecodeError:
        raise InputError('not UTF-8')
    if '\x00' in text:
        raise InputError('contains a NUL character')
    try:
        return list(csv.reader(io.StringIO(text, newline='')))
    except csv.Error:
        raise InputError('not a readable CSV file')


def parse_rows(rows: List[List[str]]) -> Tuple[List[Finding], Optional[List[Scene]]]:
    findings = []
    if rows and rows[0] and rows[0][0] == CUT_LIST_CELL:
        findings.append(Finding(None, 'cut-list-row', 'info', 'the first row is the "Timecode List:" cut list; pandas.read_csv and csv.DictReader read that row as the header; write the file with list-scenes --skip-cuts or skip one row'))
        rows = rows[1:]
    if not rows:
        findings.append(Finding(None, 'header', 'error', 'no header row'))
        return findings, None
    if tuple(rows[0]) != HEADER:
        findings.append(Finding(None, 'header', 'error', 'the header is not the PySceneDetect scene list header'))
        return findings, None
    whole = (r'[0-9]{1,9}', 'a whole number')
    sec = (r'[0-9]{1,7}\.[0-9]{3}', 'seconds with three decimals like 3.003')
    tc = (r'[0-9]{2}:[0-5][0-9]:[0-5][0-9]\.[0-9]{3}', 'a timecode like 00:00:03.003')
    patterns = (whole, whole, tc, sec, whole, tc, sec, whole, tc, sec)
    scenes = []
    bad = False
    for position, row in enumerate(rows[1:], 1):
        if len(row) != 10:
            message = 'expected 10 fields, found {}'.format(len(row))
        else:
            message = None
            for i, (pattern, kind) in enumerate(patterns):
                if not re.fullmatch(pattern, row[i]):
                    message = '{} is not {}: {}'.format(HEADER[i], kind, json.dumps(row[i][:40]))
                    break
        if message is not None:
            findings.append(Finding(position, 'row-format', 'error', message))
            bad = True
        else:
            scenes.append(Scene(int(row[0]), int(row[1]), row[2], row[3], int(row[4]), row[5], row[6], int(row[7]), row[8], row[9]))
    if bad:
        return findings, None
    if not scenes:
        findings.append(Finding(None, 'no-scenes', 'error', 'the header has no scene rows'))
        return findings, None
    return findings, scenes
