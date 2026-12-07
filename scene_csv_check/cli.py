import json
import re
import sys
from dataclasses import asdict

from . import rates
from .checks import check_csv
from .load import InputError, MAX_BYTES

USAGE = 'usage: python3 -B -m scene_csv_check [--fps N/D] [--frames N] [--cuts] [--json] SCENES.csv'
FOOTER = "not checked: whether the cuts are good, the video itself, PySceneDetect versions other than 0.6.6 and 0.7.3, variable frame rate video; PySceneDetect's own behaviour wins"
CUTS_NOTE = 'cuts: CSV Start Frame and End Frame count from 1 and End Frame is inclusive; the zero-based range is Start Frame - 1 to End Frame - 1; do not use the CSV frame numbers as zero-based select numbers'
CUTS_WITHHELD = 'cuts: not printed because the file has errors'


def read_file(path):
    with open(path, 'rb') as f:
        return f.read(MAX_BYTES + 1)


def render(name, report, cuts):
    lines = ['{} {} {} {}: {}'.format(name, f.scene if f.scene is not None else '-', f.check_id, f.severity, f.message) for f in report.findings]
    lines.append('{} result scenes={} rate={} rate_source={} errors={} warnings={} infos={}'.format(name, report.scenes, rates.label(report.rate) if report.rate is not None else '-', report.rate_source or '-', report.count('error'), report.count('warning'), report.count('info')))
    if cuts:
        if report.cuts is None:
            lines.append('{} {}'.format(name, CUTS_WITHHELD))
        else:
            lines.append('{} {}'.format(name, CUTS_NOTE))
            for c in report.cuts:
                lines.append('{} {} cut frames={}-{} zero_based={}-{} ffmpeg -ss {} -to {}'.format(name, c.scene, c.start_frame, c.end_frame, c.first_zero_based, c.last_zero_based, c.ffmpeg_ss, c.ffmpeg_to))
    return '\n'.join(lines) + '\n'


def to_json(name, report):
    return {'file': name, 'scenes': report.scenes,
            'rate': rates.label(report.rate) if report.rate is not None else None,
            'rate_source': report.rate_source,
            'findings': [{'scene': f.scene, 'check': f.check_id, 'severity': f.severity, 'message': f.message} for f in report.findings],
            'cuts': [asdict(c) for c in report.cuts] if report.cuts is not None else None,
            'not_checked': FOOTER}


def main(argv, stdout, stderr, reader=read_file):
    seen = set()
    files = []
    fps = None
    frames = None
    problem = None
    i = 0
    while i < len(argv):
        arg = argv[i]
        if arg in ('--fps', '--frames', '--cuts', '--json'):
            if arg in seen:
                problem = '{} given twice'.format(arg)
                break
            seen.add(arg)
            if arg in ('--fps', '--frames'):
                i += 1
                if i == len(argv):
                    problem = '{} needs a value'.format(arg)
                    break
                value = argv[i]
                if arg == '--fps':
                    try:
                        fps = rates.parse_fps(value)
                    except ValueError:
                        problem = '--fps must be N or N/D in whole numbers, like 30000/1001'
                        break
                elif not re.fullmatch(r'[1-9][0-9]{0,8}', value):
                    problem = '--frames must be a whole number from 1 to 999999999'
                    break
                else:
                    frames = int(value)
        elif arg.startswith('-'):
            problem = 'unknown option {}'.format(arg)
            break
        else:
            files.append(arg)
        i += 1
    if problem is None and len(files) != 1:
        problem = 'give exactly one SCENES.csv'
    if problem is not None:
        stderr.write('error: {}\n{}\n'.format(problem, USAGE))
        return 2
    name = files[0]
    try:
        data = reader(name)
    except OSError:
        stderr.write('{}: input error: cannot read file\n'.format(name))
        return 2
    try:
        report = check_csv(data, fps=fps, frames=frames, cuts='--cuts' in seen)
    except InputError as exc:
        stderr.write('{}: input error: {}\n'.format(name, exc.message))
        return 2
    if '--json' in seen:
        stdout.write(json.dumps(to_json(name, report), indent=2, sort_keys=True) + '\n')
    else:
        stdout.write(render(name, report, '--cuts' in seen) + FOOTER + '\n')
    return 1 if report.has_error else 0


def main_cli() -> int:
    """Console-script entry point: run main on the process arguments and streams."""
    return main(sys.argv[1:], sys.stdout, sys.stderr)
