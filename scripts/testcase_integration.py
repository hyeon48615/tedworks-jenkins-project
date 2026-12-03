import sys
import uuid
import subprocess
import shlex
import argparse
import logging
from pathlib import Path, PurePosixPath as posixpath

import serial

from testcase import parse_result, save_json

def adb_command(serial: str, *args: str, timeout: int = 30) -> str:
    cmd = ["adb", "-s", serial, *args]
    
    result = subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=timeout,
        check=True # returncode != 0 일때, 자동으로 CalledProcessError 발생
    )

    return result.stdout.strip()
    
def serial_command(device: serial.Serial, command: str) -> str:
    token = uuid.uuid4().hex.encode("utf-8")
    
    start_marker = b"start_" + token
    end_marker = b"end_" + token
    
    full_command = b"echo %s; %s; echo %s:$?\n" % (
        start_marker, 
        command.encode("utf-8"), 
        end_marker
    )
    
    device.write(full_command)
    device.flush()
    
    responses = []
    is_started = False
    
    while True:
        response = device.readline()
        
        if response.strip() == start_marker:
            is_started = True
            continue
        
        if response.strip().startswith(end_marker + b":"):
            exit_code = int(response.split(b":", 1)[1])
            
            if exit_code != 0:
                raise RuntimeError(f"Serial Command failed with exit code {exit_code}")
            
            return b"".join(responses).decode("utf-8").strip()

        if is_started:
            responses.append(response)
            
def switch_root(device: serial.Serial):
    device.write(b"su root\r\n") # shell 전환되어 seiral_command 사용 불가
    
    current_user = serial_command(device, "whoami").strip()
    if current_user != "root":
        logging.warning(f"root 전환 실패: (user: {current_user})")
            
def run_scripts(device: serial.Serial, target_path: str) -> list:
    shell_path = shlex.quote(target_path)
    
    # 실행 권한 부여
    serial_command(device, f"chmod -R +x {shell_path}/*.sh")
    
    # 안드로이드 줄바꿈: \r\n -> Python 에서 로그로 출력할 때, 둘 다 줄바꿈으로 인식함
    scripts = serial_command(device, f"cd {shell_path} && ls -1 *.sh").splitlines()
    logging.debug(f"테스트케이스 목록: {scripts}")
    
    results = []
    for idx, script in enumerate(scripts, start=1):
        shell_script = shlex.quote(script)
        
        result = serial_command(device, f"cd {shell_path} && sh {shell_script}").splitlines()
        logging.debug(f"[{idx}/{len(scripts)}] 실행 완료: {result}")
        
        results.append(parse_result(script, result))
        
    return results

if __name__ == "__main__":
    # 로깅 기본 설정 - root 로거 사용 / logging.getLogger() 로 사용자 로거 생성 가능
    logging.basicConfig(level=logging.DEBUG, format='%(asctime)s - %(levelname)s - %(message)s')
    
    parser = argparse.ArgumentParser()
    parser.add_argument("-t", "--tag", required=True)
    parser.add_argument("-s", "--serial", required=True)
    parser.add_argument("-p", "--port", required=True)
    parser.add_argument("-b", "--baudrate", required=True)
    parser.add_argument("-l", "--local", required=True)
    parser.add_argument("-r", "--remote", required=True)
    args = parser.parse_args()

    try:
        # 1. 테스트케이스 전송 (adb)
        adb_command(args.serial, "push", args.local, args.remote)
        
        # 2. 테스트케이스 실행 (serial)
        with serial.Serial(args.port, args.baudrate, timeout=1) as ser:
            switch_root(ser)
            
            target_path = str(posixpath(args.remote) / Path(args.local).name)
            result = run_scripts(ser, target_path)
            
        save_json(args.tag, result)
        
        # 3. 테스트 실패 여부 확인
        if any(case["status"] == "FAIL" for case in result):
            sys.exit(2)
        
        sys.exit(0)
    
    except serial.SerialException as e:
        logging.error(f"시리얼 통신 오류 발생: {e}")
        sys.exit(3) # 3: 디바이스 연결 또는 통신 오류
        # sys.exit()를 쓰는 이유
        # 시리얼 통신 실패로 인한 종료임을 운영체제나 호출한 쪽에 명확히 알림
        # raise SystemExit()와 결과는 같지만, 가독성 면에서 종료 의도를 직관적으로 드러냄
    except (subprocess.TimeoutExpired, subprocess.CalledProcessError) as e:
        logging.error(f"ADB 통신 오류 발생: {e}")
        sys.exit(3)
    except RuntimeError as e:
        logging.error(f"알 수 없는 오류 발생: {e}")
        sys.exit(1)