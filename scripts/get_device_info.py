import argparse
import json
import sys
from pathlib import Path

DEVICE_FILE = Path(__file__).parent / "devices.json"


def get_device_info(device):
    with DEVICE_FILE.open(encoding="utf-8") as f:
        devices = json.load(f)

    info = devices.get(device)

    if info is None:
        raise ValueError(f"등록되지 않은 디바이스: {device}")

    for key in ("node", "port", "baudrate", "serial"):
        if not info.get(key):
            raise ValueError(f"필수 디바이스 정보 누락: {key}")

    return info


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("-d", "--device", required=True)
    args = parser.parse_args()

    try:
        info = get_device_info(args.device)
        print(json.dumps(info, ensure_ascii=False))

    except (OSError, ValueError) as e:
        print(str(e), file=sys.stderr)
        sys.exit(1)