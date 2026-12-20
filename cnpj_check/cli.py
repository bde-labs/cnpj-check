import os
import sys

WEIGHTS_FIRST = (5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2)
WEIGHTS_SECOND = (6, 5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2)


def check_digit(values, weights):
    remainder = sum(value * weight for value, weight in zip(values, weights)) % 11
    return 0 if remainder < 2 else 11 - remainder


def judge(raw: bytes) -> tuple:
    if len(raw) == 65:
        return 1, b"error too-large\n"
    if raw.endswith(b"\n"):
        raw = raw[:-1]
    if any(not (48 <= byte <= 57 or 65 <= byte <= 90 or byte in b"./-") for byte in raw):
        return 1, b"error bad-char\n"
    if any(byte in b"./-" for byte in raw):
        if len(raw) != 18:
            return 1, b"error bad-length\n"
        body_indexes = (0, 1, 3, 4, 5, 7, 8, 9, 11, 12, 13, 14)
        if (raw[2] != 46 or raw[6] != 46 or raw[10] != 47 or raw[15] != 45
                or any(not (48 <= raw[i] <= 57 or 65 <= raw[i] <= 90) for i in body_indexes)
                or any(not 48 <= raw[i] <= 57 for i in (16, 17))):
            return 1, b"error bad-shape\n"
        raw = bytes(raw[i] for i in body_indexes) + raw[16:18]
    else:
        if len(raw) != 14:
            return 1, b"error bad-length\n"
        if any(not 48 <= byte <= 57 for byte in raw[12:]):
            return 1, b"error bad-shape\n"
    values = [byte - 48 for byte in raw[:12]]
    first = check_digit(values, WEIGHTS_FIRST)
    second = check_digit(values + [first], WEIGHTS_SECOND)
    if raw[12:] != bytes((first + 48, second + 48)):
        return 1, b"error bad-check\n"
    return 0, b"cnpj " + raw + b"\n"


def main(argv=None):
    if argv is None:
        argv = sys.argv[1:]
    if len(argv) != 1 or (argv[0].startswith("-") and argv[0] not in ("-", "-h", "--help")):
        sys.stderr.write("usage: cnpj-check <file>\n")
        return 2
    path = argv[0]
    if path in ("-h", "--help"):
        sys.stdout.write("cnpj-check <file>\nCheck one saved Brazilian CNPJ.\n")
        return 0
    try:
        if path == "-":
            raw = sys.stdin.buffer.read(65)
        else:
            if os.path.islink(path):
                sys.stdout.buffer.write(b"error symlink\n")
                return 1
            fd = os.open(path, os.O_RDONLY)
            try:
                raw = os.read(fd, 65)
            finally:
                os.close(fd)
    except OSError:
        sys.stdout.buffer.write(b"error unreadable\n")
        return 1
    code, output = judge(raw)
    sys.stdout.buffer.write(output)
    return code


if __name__ == "__main__":
    sys.exit(main())
