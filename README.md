A saved Brazilian CNPJ is twelve letters or digits plus two modulus-11 check digits.

[![Checks](https://github.com/bde-labs/cnpj-check/actions/workflows/checks.yml/badge.svg)](https://github.com/bde-labs/cnpj-check/actions/workflows/checks.yml) ![Python 3.9+](https://img.shields.io/badge/python-3.9%2B-blue) ![Zero dependencies](https://img.shields.io/badge/dependencies-zero-brightgreen) ![MIT](https://img.shields.io/badge/license-MIT-green)

## Quickstart

```sh
uvx --from git+https://github.com/bde-labs/cnpj-check cnpj-check samples/clean.txt
pipx install git+https://github.com/bde-labs/cnpj-check
python3 -B -m cnpj_check samples/clean.txt
```

```text
cnpj 12ABC34501DE35
```

The failing sample prints:

```text
error bad-check
```

## What it checks

The file holds one token. One trailing line feed is optional. Fourteen letters and digits are the raw form. The masked form is two characters, a dot, three characters, a dot, three characters, a slash, four characters, a hyphen, and two digits. The first twelve characters use ASCII minus 48. Digits are 0 through 9. A is 17 and Z is 42. The first weights from the left are 5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2. The second weights are 6, 5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2. Remainder 0 or 1 makes that check digit 0. Any other remainder makes it 11 minus the remainder.

The worked token 12ABC34501DE35 has first products 5, 8, 51, 36, 171, 24, 28, 30, 0, 4, 60, and 42. The sum is 459 and the first digit is 3. The second sum is 424 and the second digit is 5.

A space, a lowercase letter, or a mark outside the mask is rejected. The tool does not look up a register.

## Scope and non-goals

The tool reads one saved file or standard input. It does not contact a register, accept lowercase letters, or ban a repeated character. It does not apply the weights from the right as a second algorithm.

## Contributing

Issues, fixtures, and pull requests are welcome. From this directory, run `bash check`. The tests use the Python standard library and need no network.
