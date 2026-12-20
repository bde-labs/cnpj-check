import hashlib
import os
from pathlib import Path
import stat
import subprocess
import unittest
from unittest import mock

from cnpj_check.cli import WEIGHTS_FIRST, WEIGHTS_SECOND, judge, main

ROOT = Path(__file__).resolve().parent.parent
SUCCESS = b"cnpj 12ABC34501DE35\n"
USAGE = b"usage: cnpj-check <file>\n"
HELP = b"cnpj-check <file>\nCheck one saved Brazilian CNPJ.\n"


def run_cli(*args, data=None, module="cnpj_check.cli"):
    return subprocess.run(["python3", "-B", "-m", module, *args], cwd=ROOT,
                          input=data, stdout=subprocess.PIPE, stderr=subprocess.PIPE)


class TestCli(unittest.TestCase):
    def test_weights_first(self):
        self.assertEqual(WEIGHTS_FIRST, (5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2))

    def test_weights_second(self):
        self.assertEqual(WEIGHTS_SECOND, (6, 5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2))

    def test_example_products(self):
        products = [(b - 48) * w for b, w in zip(b"12ABC34501DE", WEIGHTS_FIRST)]
        self.assertEqual(products, [5, 8, 51, 36, 171, 24, 28, 30, 0, 4, 60, 42])
        self.assertEqual(sum(products), 459)

    def test_example_second_products(self):
        products = [(b - 48) * w for b, w in zip(b"12ABC34501DE3", WEIGHTS_SECOND)]
        self.assertEqual(products, [6, 10, 68, 54, 38, 27, 32, 35, 0, 5, 80, 63, 6])
        self.assertEqual(sum(products), 424)

    def test_reversed_weights_sum(self):
        self.assertEqual(sum((b - 48) * w for b, w in zip(b"12ABC34501DE", (2, 3, 4, 5, 6, 7, 8, 9, 2, 3, 4, 5))), 566)
        self.assertEqual(judge(b"12ABC34501DE65"), (1, b"error bad-check\n"))

    def assert_process(self, result, code, out, err=b""):
        self.assertEqual((result.returncode, result.stdout, result.stderr), (code, out, err))

    def test_no_args_usage(self):
        self.assert_process(run_cli(), 2, b"", USAGE)

    def test_two_paths_usage(self):
        with mock.patch("cnpj_check.cli.os.open", side_effect=AssertionError):
            with mock.patch("sys.stderr", new_callable=__import__("io").StringIO) as err:
                self.assertEqual(main(["samples/clean.txt", "samples/failing.txt"]), 2)
                self.assertEqual(err.getvalue().encode(), USAGE)
        self.assert_process(run_cli("samples/clean.txt", "samples/failing.txt"), 2, b"", USAGE)

    def test_unknown_flag_usage(self):
        self.assert_process(run_cli("--nope"), 2, b"", USAGE)

    def test_double_dash_usage(self):
        self.assert_process(run_cli("--"), 2, b"", USAGE)

    def test_short_unknown_usage(self):
        self.assert_process(run_cli("-n"), 2, b"", USAGE)

    def test_newline_in_flag_usage(self):
        self.assert_process(run_cli("-\n"), 2, b"", USAGE)

    def test_help_short(self):
        self.assert_process(run_cli("-h"), 0, HELP)

    def test_help_long(self):
        self.assert_process(run_cli("--help"), 0, HELP)

    def test_help_with_path_is_usage(self):
        self.assert_process(run_cli("-h", "samples/clean.txt"), 2, b"", USAGE)

    def test_dash_stdin_clean(self):
        self.assert_process(run_cli("-", data=b"12ABC34501DE35\n"), 0, SUCCESS)

    def test_dash_stdin_mask(self):
        self.assert_process(run_cli("-", data=b"12.ABC.345/01DE-35\n"), 0, SUCCESS)

    def test_module_main_usage(self):
        self.assert_process(run_cli(module="cnpj_check"), 2, b"", USAGE)

    def test_module_cli_usage(self):
        self.assert_process(run_cli(), 2, b"", USAGE)

    def test_import_does_not_run_main(self):
        result = subprocess.run(["python3", "-B", "-c", "import cnpj_check.cli; import cnpj_check.__main__"], cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        self.assert_process(result, 0, b"")

    def test_clean_sample_stdout(self):
        result = run_cli("samples/clean.txt")
        self.assert_process(result, 0, SUCCESS)
        self.assertEqual(hashlib.md5(result.stdout).hexdigest(), "8f16ee9a3fc8fa82693e34c9fbc6e241")

    def test_failing_sample_stdout(self):
        result = run_cli("samples/failing.txt")
        self.assert_process(result, 1, b"error bad-check\n")
        self.assertEqual(hashlib.md5(result.stdout).hexdigest(), "de7b50bd37fe82697068743acd95f631")

    def test_missing_path_unreadable(self):
        self.assert_process(run_cli("samples/missing.txt"), 1, b"error unreadable\n")

    def test_directory_unreadable(self):
        self.assert_process(run_cli("tests"), 1, b"error unreadable\n")

    def test_dot_git_path_unreadable(self):
        self.assert_process(run_cli(".git"), 1, b"error unreadable\n")

    def mocked_main(self, mode, open_effect=None, read_effect=None, read_value=None):
        import io
        output = io.TextIOWrapper(io.BytesIO(), encoding="ascii")
        with mock.patch("cnpj_check.cli.os.lstat", return_value=mock.Mock(st_mode=mode)), \
             mock.patch("cnpj_check.cli.os.open", side_effect=open_effect, return_value=123) as opened, \
             mock.patch("cnpj_check.cli.os.read", side_effect=read_effect, return_value=read_value), \
             mock.patch("cnpj_check.cli.os.close") as closed, mock.patch("sys.stdout", output):
            code = main(["example"])
            output.flush()
            result = output.buffer.getvalue()
        return code, result, opened, closed

    def test_symlink_does_not_open(self):
        code, out, opened, _ = self.mocked_main(stat.S_IFLNK, open_effect=AssertionError)
        self.assertEqual((code, out), (1, b"error symlink\n"))
        opened.assert_not_called()

    def test_open_oserror_unreadable(self):
        code, out, _, _ = self.mocked_main(stat.S_IFREG, open_effect=PermissionError)
        self.assertEqual((code, out), (1, b"error unreadable\n"))

    def test_read_oserror_unreadable(self):
        code, out, _, closed = self.mocked_main(stat.S_IFREG, read_effect=IsADirectoryError)
        self.assertEqual((code, out), (1, b"error unreadable\n"))
        closed.assert_called_once_with(123)

    def test_regular_gitdir_file_is_bad_char(self):
        code, out, _, closed = self.mocked_main(stat.S_IFREG, read_value=b"gitdir: unused\n")
        self.assertEqual((code, out), (1, b"error bad-char\n"))
        closed.assert_called_once_with(123)

    def test_check_script_is_offline(self):
        path = ROOT / "check"
        self.assertTrue(path.stat().st_mode & 0o111)
        self.assertIn(b"python3 -B", path.read_bytes())
        self.assertNotIn(b"mktemp", path.read_bytes())

    def test_packaging_metadata(self):
        text = (ROOT / "pyproject.toml").read_text()
        for item in ('name = "cnpj-check"', 'version = "0.1.0"', 'build-backend = "setuptools.build_meta"', 'description = "Check one saved Brazilian CNPJ offline."', 'requires-python = ">=3.9"', 'license = "MIT"', 'cnpj-check = "cnpj_check.cli:main"', 'Homepage = "https://github.com/bde-labs/cnpj-check"', 'Issues = "https://github.com/bde-labs/cnpj-check/issues"', '"setuptools>=77"', 'packages = ["cnpj_check"]'):
            self.assertIn(item, text)

    def test_readme_text(self):
        data = (ROOT / "README.md").read_bytes()
        self.assertEqual(hashlib.md5(data).hexdigest(), "2289611281eda6531493fad101975c5a")
        self.assertEqual(data.splitlines()[0], b"A saved Brazilian CNPJ is twelve letters or digits plus two modulus-11 check digits.")

    def test_example_pass(self):
        self.assertEqual(judge(b'12ABC34501DE35\n'), (0, b'cnpj 12ABC34501DE35\n'))

    def test_example_pass_without_lf(self):
        self.assertEqual(judge(b'12ABC34501DE35'), (0, b'cnpj 12ABC34501DE35\n'))

    def test_example_mask_pass(self):
        self.assertEqual(judge(b'12.ABC.345/01DE-35\n'), (0, b'cnpj 12ABC34501DE35\n'))

    def test_example_mask_without_lf(self):
        self.assertEqual(judge(b'12.ABC.345/01DE-35'), (0, b'cnpj 12ABC34501DE35\n'))

    def test_example_bad_second(self):
        self.assertEqual(judge(b'12ABC34501DE36'), (1, b'error bad-check\n'))

    def test_example_bad_first(self):
        self.assertEqual(judge(b'12ABC34501D035'), (1, b'error bad-check\n'))

    def test_remainder_zero_pass(self):
        self.assertEqual(judge(b'00000000000000'), (0, b'cnpj 00000000000000\n'))
        self.assertEqual(sum((v - 48) * w for v, w in zip(b'00000000000000'[:12], WEIGHTS_FIRST)), 0)
        self.assertEqual(sum((v - 48) * w for v, w in zip(b'00000000000000'[:13], WEIGHTS_SECOND)), 0)

    def test_remainder_zero_bad_check(self):
        self.assertEqual(judge(b'00000000000001'), (1, b'error bad-check\n'))

    def test_remainder_zero_mask(self):
        self.assertEqual(judge(b'00.000.000/0000-00'), (0, b'cnpj 00000000000000\n'))

    def test_goal_remainder_one_pass(self):
        self.assertEqual(judge(b'00000000000604'), (0, b'cnpj 00000000000604\n'))
        self.assertEqual(sum((v - 48) * w for v, w in zip(b'00000000000604'[:12], WEIGHTS_FIRST)), 12)
        self.assertEqual(sum((v - 48) * w for v, w in zip(b'00000000000604'[:13], WEIGHTS_SECOND)), 18)

    def test_goal_remainder_one_bad_check(self):
        self.assertEqual(judge(b'00000000000614'), (1, b'error bad-check\n'))

    def test_stored_first_not_trusted(self):
        self.assertEqual(judge(b'00000000000612'), (1, b'error bad-check\n'))

    def test_letter_z_pass(self):
        self.assertEqual(judge(b'00000000000Z49'), (0, b'cnpj 00000000000Z49\n'))
        self.assertEqual(sum((v - 48) * w for v, w in zip(b'00000000000Z49'[:12], WEIGHTS_FIRST)), 84)
        self.assertEqual(sum((v - 48) * w for v, w in zip(b'00000000000Z49'[:13], WEIGHTS_SECOND)), 134)

    def test_letter_z_bad_check(self):
        self.assertEqual(judge(b'00000000000Z40'), (1, b'error bad-check\n'))

    def test_first_remainder_one_pass(self):
        self.assertEqual(judge(b'90000000000001'), (0, b'cnpj 90000000000001\n'))
        self.assertEqual(sum((v - 48) * w for v, w in zip(b'90000000000001'[:12], WEIGHTS_FIRST)), 45)
        self.assertEqual(sum((v - 48) * w for v, w in zip(b'90000000000001'[:13], WEIGHTS_SECOND)), 54)

    def test_first_remainder_one_bad(self):
        self.assertEqual(judge(b'90000000000000'), (1, b'error bad-check\n'))

    def test_first_remainder_two_pass(self):
        self.assertEqual(judge(b'70000000000096'), (0, b'cnpj 70000000000096\n'))
        self.assertEqual(sum((v - 48) * w for v, w in zip(b'70000000000096'[:12], WEIGHTS_FIRST)), 35)
        self.assertEqual(sum((v - 48) * w for v, w in zip(b'70000000000096'[:13], WEIGHTS_SECOND)), 60)

    def test_first_remainder_two_bad(self):
        self.assertEqual(judge(b'70000000000090'), (1, b'error bad-check\n'))

    def test_first_remainder_three_pass(self):
        self.assertEqual(judge(b'50000000000089'), (0, b'cnpj 50000000000089\n'))
        self.assertEqual(sum((v - 48) * w for v, w in zip(b'50000000000089'[:12], WEIGHTS_FIRST)), 25)
        self.assertEqual(sum((v - 48) * w for v, w in zip(b'50000000000089'[:13], WEIGHTS_SECOND)), 46)

    def test_first_remainder_three_bad(self):
        self.assertEqual(judge(b'50000000000080'), (1, b'error bad-check\n'))

    def test_first_remainder_four_pass(self):
        self.assertEqual(judge(b'30000000000071'), (0, b'cnpj 30000000000071\n'))
        self.assertEqual(sum((v - 48) * w for v, w in zip(b'30000000000071'[:12], WEIGHTS_FIRST)), 15)
        self.assertEqual(sum((v - 48) * w for v, w in zip(b'30000000000071'[:13], WEIGHTS_SECOND)), 32)

    def test_first_remainder_four_bad(self):
        self.assertEqual(judge(b'30000000000070'), (1, b'error bad-check\n'))

    def test_first_remainder_five_pass(self):
        self.assertEqual(judge(b'10000000000064'), (0, b'cnpj 10000000000064\n'))
        self.assertEqual(sum((v - 48) * w for v, w in zip(b'10000000000064'[:12], WEIGHTS_FIRST)), 5)
        self.assertEqual(sum((v - 48) * w for v, w in zip(b'10000000000064'[:13], WEIGHTS_SECOND)), 18)

    def test_first_remainder_five_bad(self):
        self.assertEqual(judge(b'10000000000060'), (1, b'error bad-check\n'))

    def test_first_remainder_six_pass(self):
        self.assertEqual(judge(b'E0000000000057'), (0, b'cnpj E0000000000057\n'))
        self.assertEqual(sum((v - 48) * w for v, w in zip(b'E0000000000057'[:12], WEIGHTS_FIRST)), 105)
        self.assertEqual(sum((v - 48) * w for v, w in zip(b'E0000000000057'[:13], WEIGHTS_SECOND)), 136)

    def test_first_remainder_six_bad(self):
        self.assertEqual(judge(b'E0000000000050'), (1, b'error bad-check\n'))

    def test_first_remainder_seven_pass(self):
        self.assertEqual(judge(b'80000000000040'), (0, b'cnpj 80000000000040\n'))
        self.assertEqual(sum((v - 48) * w for v, w in zip(b'80000000000040'[:12], WEIGHTS_FIRST)), 40)
        self.assertEqual(sum((v - 48) * w for v, w in zip(b'80000000000040'[:13], WEIGHTS_SECOND)), 56)

    def test_first_remainder_seven_bad(self):
        self.assertEqual(judge(b'80000000000041'), (1, b'error bad-check\n'))

    def test_first_remainder_eight_pass(self):
        self.assertEqual(judge(b'60000000000032'), (0, b'cnpj 60000000000032\n'))
        self.assertEqual(sum((v - 48) * w for v, w in zip(b'60000000000032'[:12], WEIGHTS_FIRST)), 30)
        self.assertEqual(sum((v - 48) * w for v, w in zip(b'60000000000032'[:13], WEIGHTS_SECOND)), 42)

    def test_first_remainder_eight_bad(self):
        self.assertEqual(judge(b'60000000000030'), (1, b'error bad-check\n'))

    def test_first_remainder_nine_pass(self):
        self.assertEqual(judge(b'40000000000025'), (0, b'cnpj 40000000000025\n'))
        self.assertEqual(sum((v - 48) * w for v, w in zip(b'40000000000025'[:12], WEIGHTS_FIRST)), 20)
        self.assertEqual(sum((v - 48) * w for v, w in zip(b'40000000000025'[:13], WEIGHTS_SECOND)), 28)

    def test_first_remainder_nine_bad(self):
        self.assertEqual(judge(b'40000000000020'), (1, b'error bad-check\n'))

    def test_first_remainder_ten_pass(self):
        self.assertEqual(judge(b'20000000000018'), (0, b'cnpj 20000000000018\n'))
        self.assertEqual(sum((v - 48) * w for v, w in zip(b'20000000000018'[:12], WEIGHTS_FIRST)), 10)
        self.assertEqual(sum((v - 48) * w for v, w in zip(b'20000000000018'[:13], WEIGHTS_SECOND)), 14)

    def test_first_remainder_ten_bad(self):
        self.assertEqual(judge(b'20000000000010'), (1, b'error bad-check\n'))

    def test_second_remainder_eight_pass(self):
        self.assertEqual(judge(b'01000000000073'), (0, b'cnpj 01000000000073\n'))
        self.assertEqual(sum((v - 48) * w for v, w in zip(b'01000000000073'[:12], WEIGHTS_FIRST)), 4)
        self.assertEqual(sum((v - 48) * w for v, w in zip(b'01000000000073'[:13], WEIGHTS_SECOND)), 19)

    def test_second_remainder_eight_bad(self):
        self.assertEqual(judge(b'01000000000070'), (1, b'error bad-check\n'))

    def test_empty_bad_length(self):
        self.assertEqual(judge(b''), (1, b'error bad-length\n'))

    def test_lone_lf_bad_length(self):
        self.assertEqual(judge(b'\n'), (1, b'error bad-length\n'))

    def test_len_13_bad_length(self):
        self.assertEqual(judge(b'12ABC34501DE3'), (1, b'error bad-length\n'))

    def test_len_15_bad_length(self):
        self.assertEqual(judge(b'12ABC34501DE350'), (1, b'error bad-length\n'))

    def test_hyphen_in_14_bad_length(self):
        self.assertEqual(judge(b'12ABC34501DE-5'), (1, b'error bad-length\n'))

    def test_short_mask_bad_length(self):
        self.assertEqual(judge(b'12.ABC.345/01DE-3'), (1, b'error bad-length\n'))

    def test_sixty_four_digits_bad_length(self):
        self.assertEqual(judge(b'1111111111111111111111111111111111111111111111111111111111111111'), (1, b'error bad-length\n'))

    def test_sixty_three_digits_plus_lf_bad_length(self):
        self.assertEqual(judge(b'111111111111111111111111111111111111111111111111111111111111111\n'), (1, b'error bad-length\n'))

    def test_sixty_four_digits_plus_lf_too_large(self):
        self.assertEqual(judge(b'1111111111111111111111111111111111111111111111111111111111111111\n'), (1, b'error too-large\n'))

    def test_sixty_five_digits_too_large(self):
        self.assertEqual(judge(b'11111111111111111111111111111111111111111111111111111111111111111'), (1, b'error too-large\n'))

    def test_sixty_five_spaces_too_large(self):
        self.assertEqual(judge(b'                                                                 '), (1, b'error too-large\n'))

    def test_space_bad_char(self):
        self.assertEqual(judge(b'12ABC34501DE35 '), (1, b'error bad-char\n'))

    def test_lower_bad_char(self):
        self.assertEqual(judge(b'12abc34501de35'), (1, b'error bad-char\n'))

    def test_en_dash_bad_char(self):
        self.assertEqual(judge(('\u2013' + '2ABC34501DE35').encode()), (1, b'error bad-char\n'))

    def test_second_lf_bad_char(self):
        self.assertEqual(judge(b'12ABC34501DE35\n\n'), (1, b'error bad-char\n'))

    def test_crlf_bad_char(self):
        self.assertEqual(judge(b'12ABC34501DE35\r\n'), (1, b'error bad-char\n'))

    def test_bare_cr_bad_char(self):
        self.assertEqual(judge(b'12ABC34501DE35\r'), (1, b'error bad-char\n'))

    def test_tab_bad_char(self):
        self.assertEqual(judge(b'\t12ABC34501DE35'), (1, b'error bad-char\n'))

    def test_fullwidth_digit_bad_char(self):
        self.assertEqual(judge(('\uFF11' + '2ABC34501DE35').encode()), (1, b'error bad-char\n'))

    def test_nul_bad_char(self):
        self.assertEqual(judge(b'12ABC34501DE35\x00'), (1, b'error bad-char\n'))

    def test_short_with_space_bad_char(self):
        self.assertEqual(judge(b'12AB 34501DE35'), (1, b'error bad-char\n'))

    def test_shape_second_letter(self):
        self.assertEqual(judge(b'12ABC34501DE3A'), (1, b'error bad-shape\n'))

    def test_shape_first_letter(self):
        self.assertEqual(judge(b'12ABC34501DEA5'), (1, b'error bad-shape\n'))

    def test_mask_shifted_dot_bad_shape(self):
        self.assertEqual(judge(b'12.ABC.345.01DE-35'), (1, b'error bad-shape\n'))

    def test_mask_body_dot_bad_shape(self):
        self.assertEqual(judge(b'12.AB..345/01DE-35'), (1, b'error bad-shape\n'))

    def test_eighteen_dots_bad_shape(self):
        self.assertEqual(judge(b'..................'), (1, b'error bad-shape\n'))

    def test_mask_check_letter_bad_shape(self):
        self.assertEqual(judge(b'12.ABC.345/01DE-3A'), (1, b'error bad-shape\n'))

    def test_mask_hyphen_replaced_bad_shape(self):
        self.assertEqual(judge(b'12.ABC.345/01DE335'), (1, b'error bad-shape\n'))
