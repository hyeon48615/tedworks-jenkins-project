import serial
import tarfile
import base64
import shlex
import uuid
import argparse
from pathlib import Path

def execute(board, command):
  board.write((command + "\r\n").encode("utf-8"))
  board.flush()

  while True:
    response = board.readline()

    if not response: 
      break

    return response.decode("utf-8", errors="replace")

def push(board, local_path, remote_path):
  source = Path(local_path)
  
  if not source.exists():
    raise FileNotFoundError(f"로컬 경로를 찾을 수 없습니다.")

  destination = shlex.quote(str(remote_path))
  temp_file = Path(f"{uuid.uuid4().hex}.tar.gz")
  
  try:
    # 1. 로컬 폴더 파일 압축
    with tarfile.open(temp_file, mode="w:gz") as tar:
      tar.add(source)

    # 2. 압축 파일 Base64 인코딩
    encoded = base64.b64encode(temp_file.read_bytes()).decode("ascii")

    # 3. 보드에 저장 디렉터리 생성
    execute(board, f"mkdir -p {destination}")

    # 4. 전송 및 압축 해제
    execute(board, f"printf '%s' '{encoded}' | base64 -d | tar -xzf - -C {destination}")
  
  finally:
    # 5. 로컬 임시 파일 삭제
    temp_file.unlink(missing_ok=True)
    
parser = argparse.ArgumentParser()
parser.add_argument("-p", "--port",required=True)
parser.add_argument("-s", "--speed", type=int, required=True)
parser.add_argument("-l", "--local", default="/home/tedworks/testcase", required=True)
parser.add_argument("-r", "--remote", default="/data/local/tmp")
args = parser.parse_args()

with serial.Serial(
  port=args.port,
  baudrate=args.speed,
  timeout=1
) as board:
  push(board, args.local, args.remote)