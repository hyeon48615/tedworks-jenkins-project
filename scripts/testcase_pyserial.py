import sys
import argparse
import base64
from pathlib import Path, PurePosixPath as posixpath
import shlex
import tarfile
import uuid

import serial

from testcase import parse_result, save_json

# board.write() : bytes 전달
# board.read()  : bytes 반환  
def execute(board, command):
  token = uuid.uuid4().hex.encode("utf-8")

  start_marker = b"start_" + token
  end_marker = b"end_" + token

  full_command = b"echo %s; %s; echo %s\n" % (start_marker, command.encode("utf-8"), end_marker)

  board.write(full_command)
  board.flush()

  responses = []
  is_started = False

  while True:
    response = board.readline()

    if response.strip() == start_marker:
      is_started = True
      continue

    if response.strip() == end_marker:
      return b"".join(responses).decode("utf-8", errors="replace").strip()

    if is_started:
      responses.append(response)

def push(board, local_path, remote_path):
  source = Path(local_path)

  if not source.exists():
    raise FileNotFoundError(f"로컬 경로를 찾을 수 없습니다.")

  destination = shlex.quote(remote_path)
  temp_file = Path(f"{uuid.uuid4().hex}.tar.gz")
  
  try:
    print(f"[Push 1/3] 로컬 파일 압축 시작: {source}")
    
    # 1. 로컬 폴더 파일 압축
    with tarfile.open(temp_file, mode="w:gz") as tar:
      tar.add(source, arcname=source.name)
      # tar.add(name, arcname)
      # name: 실제 찾는 경로
      # arcname: 압축 파일에 기록되는 이름(기준점)
      # tar 파일 구조 안에서는 모든 파일과 폴더가 경로가 포함된 문자열 자체를 하나의 '이름(헤더)'으로 가짐. 예) a/b/c.txt -> "a/b/c.txt"
      # arcname을 지정하지 않으면 name을 복사하여 불필요한 상위 파일까지 모두 압축됨

    # 2. 압축 파일 Base64 인코딩
    encoded = base64.b64encode(temp_file.read_bytes()).decode("ascii")
    print("[Push 2/3] 보드로 데이터 전송 및 압축 해제 중")

    # 3. 보드에 저장 디렉터리 생성
    execute(board, f"mkdir -p {destination}")

    # 4. 전송 및 압축 해제
    execute(board, f"printf '%s' '{encoded}' | base64 -d | tar -xzf - -C {destination}")
    # printf '%s' '문자열': 지정된 형식에 따라 데이터를 표준 출력으로 출력 (cf) echo는 끝에 '\n'를 붙여 출력함
    # tar -xzf - -C
    # -x: 아카이브에서 파일 추출
    # -z: gzip 압축 해제
    # -f: 읽을 아카이브 지정
    # -: 파일 대신 표준 입력에서 데이터 읽기
    # -C: 작업 디렉터리 변경
    
    # 5. 권한 변경
    execute(board, f"chmod -R +x {destination}/{source.name}")
    print(f"[Push 3/3] 실행 권한 부여 완료: {remote_path}/{source.name}")
  
  finally:
    # 5. 로컬 임시 파일 삭제
    temp_file.unlink(missing_ok=True)

def run_testcases(board, testcases_path):
  destination = shlex.quote(testcases_path)

  print(f"테스트케이스 목록 조회 중: {testcases_path}")
  scripts = execute(board, f"cd {destination} && ls -1 *.sh") # 한 줄에 파일 하나씩 나열

  results = []
  for script in scripts.splitlines():
    result = execute(
      board, 
      f"cd {destination} && sh {shlex.quote(script)}"
    )
    results.append(parse_result(script, result))
    print(f"실행 완료: {script}")

  return results 

if __name__ == "__main__":
  # 어떤 값을 인자로 받아야하는지
  # 1. 연결된 디바이스가 여러 개인 경우, 
  #    serial/adb 방식 모두 결국 식별할 수 있는 값이 필요하기 때문에
  #    디바이스 관련 정보를 인자로 받음
  # 2. 특정 테스트케이스를 실행하여 원하는 위치에 저장하도록 파일 위치와 저장위치를 인자로 받음
  parser = argparse.ArgumentParser()
  parser.add_argument("-t", "--tag", required=True)
  parser.add_argument("-p", "--port",required=True)
  parser.add_argument("-s", "--speed", type=int, required=True)
  parser.add_argument("-l", "--local", required=True)
  parser.add_argument("-r", "--remote", required=True)
  args = parser.parse_args()

  with serial.Serial(
    port=args.port,
    baudrate=args.speed,
    timeout=1
  ) as board:
    print("Serial 연결 성공")
    
    # 1. 테스트케이스 전송
    push(board, args.local, args.remote)

    # 2. 테스트케이스 실행
    testcases_path = str(posixpath(args.remote) / Path(args.local).name)
    result = run_testcases(board, testcases_path)

    # 3. JSON 출력
    save_json(args.tag, result)
    print(f"결과 JSON 저장 완료 (tag: {args.tag})")

    # 4. 테스트 실패 여부 확인
    if any(testcase["status"] == "FAIL" for testcase in result):
      print("테스트케이스 수행 실패")
      sys.exit(1)
    
    print("테스트케이스 수행 완료")
    sys.exit(0)