import io
import json
import unittest
from fractions import Fraction

from scene_csv_check import rates
from scene_csv_check.checks import check_csv
from scene_csv_check.cli import CUTS_NOTE, CUTS_WITHHELD, FOOTER, USAGE, main
from scene_csv_check.load import HEADER, MAX_BYTES, InputError

CUT_ROW = "Timecode List:,00:00:03.003,00:00:05.505"
ROWS_2997 = [
    "1,1,00:00:00.000,0.000,90,00:00:03.003,3.003,90,00:00:03.003,3.003",
    "2,91,00:00:03.003,3.003,165,00:00:05.505,5.505,75,00:00:02.502,2.502",
    "3,166,00:00:05.505,5.505,285,00:00:09.509,9.509,120,00:00:04.004,4.004",
]
ROWS_066 = [
    "1,1,00:00:00.000,0.000,90,00:00:03.003,3.003,90,00:00:03.003,3.003",
    "2,91,00:00:03.003,3.003,165,00:00:05.506,5.506,75,00:00:02.502,2.502",
    "3,166,00:00:05.506,5.506,285,00:00:09.510,9.510,120,00:00:04.004,4.004",
]
ROWS_25 = [
    "1,1,00:00:00.000,0.000,75,00:00:03.000,3.000,75,00:00:03.000,3.000",
    "2,76,00:00:03.000,3.000,138,00:00:05.520,5.520,63,00:00:02.520,2.520",
    "3,139,00:00:05.520,5.520,238,00:00:09.520,9.520,100,00:00:04.000,4.000",
]


def csv_bytes(rows, cut_row=False, eol="\n"):
    lines = ([CUT_ROW] if cut_row else []) + [",".join(HEADER)] + list(rows)
    return eol.join(lines).encode("utf-8") + eol.encode("utf-8")


def edit(rows, scene, column, value):
    out = [r.split(",") for r in rows]
    out[scene - 1][column] = value
    return [",".join(r) for r in out]


def ids(report):
    return [(f.scene, f.check_id) for f in report.findings]


def run(argv, files):
    out, err = io.StringIO(), io.StringIO()

    def reader(path):
        if path not in files:
            raise OSError(path)
        return files[path]

    code = main(argv, out, err, reader=reader)
    return code, out.getvalue(), err.getvalue()


class FrameTests(unittest.TestCase):
    def test_clean_2997_no_findings(self):
        r = check_csv(csv_bytes(ROWS_2997))
        self.assertEqual(ids(r), [])
        self.assertEqual((r.scenes, r.rate, r.rate_source), (3, Fraction(30000, 1001), "fit"))

    def test_version_066_file_no_findings(self):
        r = check_csv(csv_bytes(ROWS_066))
        self.assertEqual(ids(r), [])
        self.assertEqual(r.rate, Fraction(30000, 1001))

    def test_gap(self):
        rows = edit(edit(ROWS_2997, 2, 1, "92"), 2, 7, "74")
        r = check_csv(csv_bytes(rows))
        self.assertEqual(ids(r), [(2, "gap"), (2, "start-time"), (2, "length-seconds")])
        self.assertEqual(r.findings[0].message,
                         "1 frame missing after scene 1 (End Frame 90, then Start Frame 92)")

    def test_overlap(self):
        rows = edit(edit(ROWS_2997, 2, 1, "90"), 2, 7, "76")
        r = check_csv(csv_bytes(rows))
        self.assertEqual(ids(r), [(2, "overlap"), (2, "start-time"), (2, "length-seconds")])
        self.assertEqual(r.findings[0].message,
                         "overlaps scene 1 by 1 frame (End Frame 90, then Start Frame 90)")

    def test_zero_based_start_frames(self):
        rows = edit(edit(edit(ROWS_2997, 1, 1, "0"), 2, 1, "90"), 3, 1, "165")
        r = check_csv(csv_bytes(rows))
        self.assertEqual(ids(r), [
            (1, "start-below-1"), (1, "length-frames"), (1, "start-time"),
            (2, "length-frames"), (2, "overlap"), (2, "start-time"),
            (3, "length-frames"), (3, "overlap"), (3, "start-time")])
        self.assertEqual(r.findings[0].message,
                         "Start Frame 0 is below 1; scene list frames count from 1")
        self.assertEqual(r.findings[1].message,
                         "Length (frames) 90, but End Frame - Start Frame + 1 = 91")
        self.assertEqual(r.findings[2].message,
                         "Start Time (seconds) 0.000, expected -0.0334 = (Start Frame - 1) / 30000/1001")

    def test_end_before_start(self):
        rows = ["1,10,00:00:00.300,0.300,9,00:00:00.300,0.300,0,00:00:00.000,0.000"]
        r = check_csv(csv_bytes(rows), fps=Fraction(30))
        self.assertEqual(ids(r), [(1, "end-before-start")])
        self.assertEqual(r.findings[0].message, "End Frame 9 is before Start Frame 10")

    def test_scene_number(self):
        r = check_csv(csv_bytes(edit(ROWS_2997, 2, 0, "3")))
        self.assertEqual(ids(r), [(2, "scene-number")])
        self.assertEqual(r.findings[0].message, "Scene Number 3, expected 2")

    def test_cut_list_row_info(self):
        r = check_csv(csv_bytes(ROWS_2997, cut_row=True))
        self.assertEqual(ids(r), [(None, "cut-list-row")])
        self.assertEqual(r.findings[0].severity, "info")
        self.assertEqual(r.findings[0].message,
                         "the first row is the \"Timecode List:\" cut list; pandas.read_csv and "
                         "csv.DictReader read that row as the header; write the file with "
                         "list-scenes --skip-cuts or skip one row")
        self.assertFalse(r.has_error)


class TimeTests(unittest.TestCase):
    def test_fps_30_gives_8_errors(self):
        r = check_csv(csv_bytes(ROWS_2997), fps=Fraction(30))
        self.assertEqual(ids(r), [
            (1, "end-time"), (1, "length-seconds"),
            (2, "start-time"), (2, "end-time"), (2, "length-seconds"),
            (3, "start-time"), (3, "end-time"), (3, "length-seconds")])
        self.assertEqual(r.rate_source, "option")
        self.assertEqual(r.findings[0].message,
                         "End Time (seconds) 3.003, expected 3.0000 = End Frame / 30 "
                         "(the end time is where the next scene starts)")
        self.assertEqual(r.findings[1].message,
                         "Length (seconds) 3.003, expected 3.0000 = Length (frames) / 30")

    def test_end_time_typed_as_last_frame_time(self):
        rows = ROWS_2997
        for scene, text in ((1, "2.970"), (2, "5.472"), (3, "9.476")):
            rows = edit(edit(rows, scene, 6, text), scene, 5, "00:00:0" + text)
        r = check_csv(csv_bytes(rows))
        self.assertEqual(ids(r), [(1, "end-time"), (2, "end-time"), (3, "end-time")])
        self.assertEqual(r.rate, Fraction(30000, 1001))

    def test_timecode_text_7ms(self):
        r = check_csv(csv_bytes(edit(ROWS_2997, 2, 2, "00:00:03.010")))
        self.assertEqual(ids(r), [(2, "timecode-text")])
        self.assertEqual(r.findings[0].message,
                         "Start Timecode 00:00:03.010 does not match Start Time (seconds) 3.003")

    def test_timecode_text_1ms_passes(self):
        r = check_csv(csv_bytes(edit(ROWS_2997, 2, 2, "00:00:03.004")))
        self.assertEqual(ids(r), [])

    def test_rate_unknown(self):
        rows = ["1,1,00:00:00.000,0.000,90,00:00:07.000,7.000,90,00:00:07.000,7.000"]
        r = check_csv(csv_bytes(rows))
        self.assertEqual(ids(r), [(None, "rate-unknown")])
        self.assertEqual(r.findings[0].message,
                         "no standard frame rate fits the time columns; pass --fps N/D")
        self.assertIsNone(r.rate)

    def test_rate_ambiguous(self):
        rows = ["1,1,00:00:00.000,0.000,30,00:00:01.001,1.001,30,00:00:01.001,1.001"]
        r = check_csv(csv_bytes(rows))
        self.assertEqual(ids(r), [(None, "rate-ambiguous")])
        self.assertEqual(r.findings[0].severity, "warning")
        self.assertEqual(r.findings[0].message,
                         "rates 30000/1001 and 30 fit equally; using 30000/1001; pass --fps to choose")
        self.assertEqual(r.rate, Fraction(30000, 1001))

    def test_25_fps_clip(self):
        r = check_csv(csv_bytes(ROWS_25))
        self.assertEqual(ids(r), [])
        self.assertEqual(r.rate, Fraction(25))

    def test_trimmed_run_keeps_absolute_frames(self):
        rows = [
            "1,51,00:00:02.000,2.000,75,00:00:03.000,3.000,25,00:00:01.000,1.000",
            "2,76,00:00:03.000,3.000,138,00:00:05.520,5.520,63,00:00:02.520,2.520",
            "3,139,00:00:05.520,5.520,200,00:00:08.000,8.000,62,00:00:02.480,2.480",
        ]
        r = check_csv(csv_bytes(rows))
        self.assertEqual(ids(r), [])
        self.assertEqual(r.rate, Fraction(25))

    def test_60_fps_and_fps_option_agree(self):
        rows = ["1,1,00:00:00.000,0.000,180,00:00:03.000,3.000,180,00:00:03.000,3.000",
                "2,181,00:00:03.000,3.000,570,00:00:09.500,9.500,390,00:00:06.500,6.500"]
        self.assertEqual(check_csv(csv_bytes(rows)).rate, Fraction(60))
        self.assertEqual(ids(check_csv(csv_bytes(rows), fps=Fraction(60))), [])


class FileTests(unittest.TestCase):
    def test_header_mismatch_stops(self):
        data = csv_bytes(ROWS_2997).replace(b"Scene Number,", b"Scene,", 1)
        r = check_csv(data)
        self.assertEqual(ids(r), [(None, "header")])
        self.assertEqual(r.findings[0].message,
                         "the header is not the PySceneDetect scene list header")
        self.assertEqual(r.scenes, 0)

    def test_empty_file_and_cut_row_only(self):
        self.assertEqual(ids(check_csv(b"")), [(None, "header")])
        self.assertEqual(check_csv(b"").findings[0].message, "no header row")
        r = check_csv((CUT_ROW + "\n").encode())
        self.assertEqual(ids(r), [(None, "cut-list-row"), (None, "header")])

    def test_no_scenes(self):
        r = check_csv(csv_bytes([]))
        self.assertEqual(ids(r), [(None, "no-scenes")])
        self.assertEqual(r.findings[0].message, "the header has no scene rows")

    def test_row_format_messages(self):
        rows = edit(edit(ROWS_2997, 1, 3, "3"), 3, 5, "9.509")
        rows.insert(1, "2,91")
        r = check_csv(csv_bytes(rows))
        self.assertEqual(ids(r), [(1, "row-format"), (2, "row-format"), (4, "row-format")])
        self.assertEqual([f.message for f in r.findings], [
            "Start Time (seconds) is not seconds with three decimals like 3.003: \"3\"",
            "expected 10 fields, found 2",
            "End Timecode is not a timecode like 00:00:03.003: \"9.509\""])

    def test_row_format_rejects_signs_and_non_ascii_digits(self):
        for bad in ("-1", "+1", " 1", "١", ""):
            r = check_csv(csv_bytes(edit(ROWS_2997, 1, 1, bad)))
            self.assertEqual(ids(r), [(1, "row-format")], bad)

    def test_blank_line_is_row_format(self):
        r = check_csv(csv_bytes(ROWS_2997 + [""]))
        self.assertEqual(ids(r), [(4, "row-format")])

    def test_crlf_line_endings(self):
        self.assertEqual(ids(check_csv(csv_bytes(ROWS_2997, cut_row=True, eol="\r\n"))),
                         [(None, "cut-list-row")])

    def test_input_errors(self):
        cases = [
            (b"\xff\xfe", "not UTF-8"),
            (b"a\x00b", "contains a NUL character"),
            (b"x" * (MAX_BYTES + 1), "larger than 5000000 bytes"),
            (b"a" * 140000, "not a readable CSV file"),
        ]
        for data, message in cases:
            with self.assertRaises(InputError) as ctx:
                check_csv(data)
            self.assertEqual(ctx.exception.message, message)


class VideoTests(unittest.TestCase):
    def test_last_frame(self):
        r = check_csv(csv_bytes(ROWS_2997), frames=280)
        self.assertEqual(ids(r), [(3, "last-frame")])
        self.assertEqual(r.findings[0].message,
                         "last End Frame 285, but the video has 280 frames (--frames)")
        self.assertEqual(ids(check_csv(csv_bytes(ROWS_2997), frames=285)), [])

    def test_cuts(self):
        code, out, err = run(["--cuts", "--frames", "285", "s.csv"],
                             {"s.csv": csv_bytes(ROWS_2997, cut_row=True)})
        self.assertEqual((code, err), (0, ""))
        self.assertEqual(out.splitlines(), [
            "s.csv - cut-list-row info: the first row is the \"Timecode List:\" cut list; "
            "pandas.read_csv and csv.DictReader read that row as the header; write the file "
            "with list-scenes --skip-cuts or skip one row",
            "s.csv result scenes=3 rate=30000/1001 rate_source=fit errors=0 warnings=0 infos=1",
            "s.csv " + CUTS_NOTE,
            "s.csv 1 cut frames=1-90 zero_based=0-89 ffmpeg -ss 0.000 -to 3.003",
            "s.csv 2 cut frames=91-165 zero_based=90-164 ffmpeg -ss 3.003 -to 5.505",
            "s.csv 3 cut frames=166-285 zero_based=165-284 ffmpeg -ss 5.505 -to 9.509",
            FOOTER])

    def test_cuts_withheld_on_error(self):
        code, out, _ = run(["--cuts", "--frames", "280", "s.csv"], {"s.csv": csv_bytes(ROWS_2997)})
        self.assertEqual(code, 1)
        self.assertIn("s.csv " + CUTS_WITHHELD + "\n", out)
        self.assertNotIn(" cut frames=", out)


class CliTests(unittest.TestCase):
    def test_exit_codes(self):
        files = {"ok.csv": csv_bytes(ROWS_2997), "bad.csv": csv_bytes(edit(ROWS_2997, 2, 0, "3")),
                 "warn.csv": csv_bytes(["1,1,00:00:00.000,0.000,30,00:00:01.001,1.001,30,00:00:01.001,1.001"]),
                 "bin.csv": b"\xff"}
        self.assertEqual(run(["ok.csv"], files)[0], 0)
        self.assertEqual(run(["warn.csv"], files)[0], 0)
        self.assertEqual(run(["bad.csv"], files)[0], 1)
        code, out, err = run(["bin.csv"], files)
        self.assertEqual((code, out, err), (2, "", "bin.csv: input error: not UTF-8\n"))
        code, out, err = run(["missing.csv"], files)
        self.assertEqual((code, out, err), (2, "", "missing.csv: input error: cannot read file\n"))

    def test_text_output(self):
        code, out, _ = run(["bad.csv"], {"bad.csv": csv_bytes(edit(ROWS_2997, 2, 0, "3"))})
        self.assertEqual(out, "bad.csv 2 scene-number error: Scene Number 3, expected 2\n"
                              "bad.csv result scenes=3 rate=30000/1001 rate_source=fit errors=1 "
                              "warnings=0 infos=0\n" + FOOTER + "\n")
        code, out, _ = run(["--fps", "30", "h.csv"], {"h.csv": b"x\n"})
        self.assertEqual(out.splitlines()[1],
                         "h.csv result scenes=0 rate=- rate_source=- errors=1 warnings=0 infos=0")

    def test_usage_errors(self):
        cases = [
            ([], "give exactly one SCENES.csv"),
            (["a.csv", "b.csv"], "give exactly one SCENES.csv"),
            (["--json", "--json", "a.csv"], "--json given twice"),
            (["--fps"], "--fps needs a value"),
            (["--fps", "29.97", "a.csv"], "--fps must be N or N/D in whole numbers, like 30000/1001"),
            (["--fps", "0", "a.csv"], "--fps must be N or N/D in whole numbers, like 30000/1001"),
            (["--fps", "30000/0", "a.csv"], "--fps must be N or N/D in whole numbers, like 30000/1001"),
            (["--frames", "0", "a.csv"], "--frames must be a whole number from 1 to 999999999"),
            (["--frames", "-5", "a.csv"], "--frames must be a whole number from 1 to 999999999"),
            (["--verbose", "a.csv"], "unknown option --verbose"),
        ]
        for argv, problem in cases:
            code, out, err = run(argv, {"a.csv": csv_bytes(ROWS_2997)})
            self.assertEqual((code, out, err), (2, "", "error: " + problem + "\n" + USAGE + "\n"), argv)

    def test_json_output(self):
        code, out, _ = run(["--json", "--cuts", "--fps", "30000/1001", "s.csv"],
                           {"s.csv": csv_bytes(ROWS_2997, cut_row=True)})
        self.assertEqual(code, 0)
        data = json.loads(out)
        self.assertEqual(sorted(data), ["cuts", "file", "findings", "not_checked", "rate",
                                        "rate_source", "scenes"])
        self.assertEqual((data["file"], data["scenes"], data["rate"], data["rate_source"]),
                         ("s.csv", 3, "30000/1001", "option"))
        self.assertEqual(data["findings"][0]["scene"], None)
        self.assertEqual(data["findings"][0]["check"], "cut-list-row")
        self.assertEqual(data["cuts"][1], {"scene": 2, "start_frame": 91, "end_frame": 165,
                                           "first_zero_based": 90, "last_zero_based": 164,
                                           "ffmpeg_ss": "3.003", "ffmpeg_to": "5.505"})
        self.assertEqual(data["not_checked"], FOOTER)
        _, out, _ = run(["--json", "s.csv"], {"s.csv": csv_bytes(ROWS_2997)})
        self.assertIsNone(json.loads(out)["cuts"])


class RateTests(unittest.TestCase):
    def test_parse_fps(self):
        self.assertEqual(rates.parse_fps("30000/1001"), Fraction(30000, 1001))
        self.assertEqual(rates.parse_fps("25"), Fraction(25))
        for bad in ("0", "25/0", "025", "29.97", "1/2/3", "", "٢٥"):
            with self.assertRaises(ValueError):
                rates.parse_fps(bad)

    def test_candidates_and_tolerance(self):
        self.assertEqual([str(r) for r in rates.CANDIDATES],
                         ["24000/1001", "24", "25", "30000/1001", "30", "50", "60000/1001", "60"])
        self.assertEqual(rates.TOLERANCE, Fraction(11, 10000))
        self.assertTrue(rates.close(Fraction("5.5066"), Fraction("5.5055")))
        self.assertFalse(rates.close(Fraction("5.5067"), Fraction("5.5055")))


if __name__ == "__main__":
    unittest.main()
