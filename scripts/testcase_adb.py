import sys
import subprocess
import shlex
import argparse
from pathlib import Path, PurePosixPath as posixpath

from testcase import parse_result, save_json

def adb_command(command, serial):
  args = ["adb"]

  if serial:
    args.extend(["-s", serial])

  args.extend(shlex.split(command))
  
  print(f"[command] adb 명령어 수행: {args}")

  result = subprocess.run(
    args,
    capture_output=True,
    text=True,
    encoding="utf-8",
    errors="replace",
    timeout=30,
  )
  
  if result.returncode != 0:
    raise RuntimeError(result.stderr.strip())

  return result.stdout.strip()

def push(source, target, serial):
  adb_command(f"push {source} {target}", serial)
  adb_command(f"shell chmod -R +x {target}/{posixpath(source).name}", serial)
  
def run_testcases(path, serial):
  destination = shlex.quote(path)
  
  scripts = adb_command(f"shell cd {destination} && ls -1 *.sh", serial)

  results = []
  for script in scripts.splitlines():
    result = adb_command(f"shell cd {destination} && sh {shlex.quote(script)}", serial)
    results.append(parse_result(script, result))
    
  return results

if __name__ == "__main__":
  parser = argparse.ArgumentParser()
  parser.add_argument("-t", "--tag", required=True)
  parser.add_argument("-s", "--serial")
  parser.add_argument("-l", "--local", required=True)
  parser.add_argument("-r", "--remote", required=True)
  args = parser.parse_args()
  
  try:
    # print(adb_command("devices -l", args.serial))
    
    # 1. 테스트케이스 전송
    push(args.local, args.remote, args.serial)
    
    # 2. 테스트케이스 실행
    # testcase_path = "/data/local/tmp/testscases"
    testcase_path = str(posixpath(args.remote) / Path(args.local).name)
    result = run_testcases(testcase_path, args.serial)
    
    # 3. JSON 출력
    save_json(args.tag, result)
    
    # 4. 테스트 실패 여부 확인
    if any(testcase["status"] == "FAIL" for testcase in result):
      print("테스트케이스 수행 실패")
      sys.exit(1)
    
    print("테스트케이스 수행 완료")
    sys.exit(0)
  except (RuntimeError, OSError, subprocess.TimeoutExpired) as e:
    print(f"테스트케이스 수행 실패: {e}")
    raise