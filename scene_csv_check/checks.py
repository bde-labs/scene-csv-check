from fractions import Fraction
from typing import Optional

from . import rates
from .load import parse_rows, read_rows
from .model import Cut, Finding, Report


def n_frames(n: int) -> str:
    return '{} frame{}'.format(n, '' if n == 1 else 's')


def check_csv(data: bytes, fps: Optional[Fraction] = None, frames: Optional[int] = None, cuts: bool = False) -> Report:
    findings, scenes = parse_rows(read_rows(data))
    report = Report(findings=findings)
    if scenes is None:
        return report
    report.scenes = len(scenes)
    if fps is not None:
        report.rate, report.rate_source = fps, 'option'
    else:
        scores = []
        for rate in rates.CANDIDATES:
            score = sum(sum((rates.close(rates.seconds(s.start_s), (s.start_frame - 1) / rate),
                             rates.close(rates.seconds(s.end_s), s.end_frame / rate),
                             rates.close(rates.seconds(s.length_s), s.length_frames / rate))) for s in scenes)
            if score * 2 >= len(scenes) * 3:
                scores.append((rate, score))
        if not scores:
            findings.append(Finding(None, 'rate-unknown', 'error', 'no standard frame rate fits the time columns; pass --fps N/D'))
        else:
            top = max(score for _, score in scores)
            tied = [rate for rate, score in scores if score == top]
            report.rate, report.rate_source = tied[0], 'fit'
            if len(tied) > 1:
                findings.append(Finding(None, 'rate-ambiguous', 'warning', 'rates {} fit equally; using {}; pass --fps to choose'.format(' and '.join(map(rates.label, tied)), rates.label(tied[0]))))
    previous = None
    for i, s in enumerate(scenes, 1):
        def add(check_id: str, message: str) -> None:
            findings.append(Finding(i, check_id, 'error', message))
        if s.number != i:
            add('scene-number', 'Scene Number {}, expected {}'.format(s.number, i))
        if s.start_frame < 1:
            add('start-below-1', 'Start Frame {} is below 1; scene list frames count from 1'.format(s.start_frame))
        if s.end_frame < s.start_frame:
            add('end-before-start', 'End Frame {} is before Start Frame {}'.format(s.end_frame, s.start_frame))
        length = s.end_frame - s.start_frame + 1
        if s.length_frames != length:
            add('length-frames', 'Length (frames) {}, but End Frame - Start Frame + 1 = {}'.format(s.length_frames, length))
        if previous is not None:
            step = s.start_frame - previous.end_frame - 1
            if step > 0:
                add('gap', '{} missing after scene {} (End Frame {}, then Start Frame {})'.format(n_frames(step), i - 1, previous.end_frame, s.start_frame))
            elif step < 0:
                add('overlap', 'overlaps scene {} by {} (End Frame {}, then Start Frame {})'.format(i - 1, n_frames(-step), previous.end_frame, s.start_frame))
        if report.rate is not None:
            rate = report.rate
            for check_id, text, expected, column, rule, suffix in (
                ('start-time', s.start_s, (s.start_frame - 1) / rate, 'Start Time (seconds)', '(Start Frame - 1)', ''),
                ('end-time', s.end_s, s.end_frame / rate, 'End Time (seconds)', 'End Frame', ' (the end time is where the next scene starts)'),
                ('length-seconds', s.length_s, s.length_frames / rate, 'Length (seconds)', 'Length (frames)', ''),
            ):
                if not rates.close(rates.seconds(text), expected):
                    add(check_id, '{} {}, expected {} = {} / {}{}'.format(column, text, rates.fmt4(expected), rule, rates.label(rate), suffix))
        for tc, sec, tc_col, sec_col in (
            (s.start_tc, s.start_s, 'Start Timecode', 'Start Time (seconds)'),
            (s.end_tc, s.end_s, 'End Timecode', 'End Time (seconds)'),
            (s.length_tc, s.length_s, 'Length (timecode)', 'Length (seconds)'),
        ):
            if not rates.close(rates.timecode(tc), rates.seconds(sec)):
                add('timecode-text', '{} {} does not match {} {}'.format(tc_col, tc, sec_col, sec))
        previous = s
    if frames is not None and scenes[-1].end_frame != frames:
        findings.append(Finding(len(scenes), 'last-frame', 'error', 'last End Frame {}, but the video has {} (--frames)'.format(scenes[-1].end_frame, n_frames(frames))))
    if cuts and not report.has_error:
        report.cuts = [Cut(i, s.start_frame, s.end_frame, s.start_frame - 1, s.end_frame - 1, s.start_s, s.end_s) for i, s in enumerate(scenes, 1)]
    return report
