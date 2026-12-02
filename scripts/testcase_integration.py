import sys
import uuid
import subprocess
import shlex
import argparse
import serial
import logging

from pathlib import Path, PurePosixPath as posixpath

from testcase import parse_result, save_json

class AdbError(Exception):
    def __init__(self, message: str, cmd: list[str] | None = None, returncode: int | None = None):
        super().__init__(message)
        self.cmd = cmd
        self.returncode = returncode

    def __str__(self) -> str:
        base = super().__str__()
        if self.cmd:
            return f"{base} | cmd: {' '.join(self.cmd)} (code={self.returncode})"
        return base

class AdbController:
    def __init__(self, serial: str | None = None, adb_path: str = "adb"):
        self.serial = serial
        self.adb_path = adb_path

    def run(self, *args: str, timeout = 30) -> str:
        cmd = [self.adb_path]
        
        if self.serial:
            cmd.extend(["-s", self.serial])
        
        cmd.extend(args)

        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=timeout,
        )

        if result.returncode != 0:
            raise AdbError("ADB 명령 실패", cmd, result.returncode)

        return result.stdout.strip()
    
    def push(self, source: str, target: str):
        self.run("push", source, target)

class SerialError(Exception):
    def __init__(self, message: str, cmd: str | None = None, exitcode: int | None = None):
        super().__init__(message)
        self.cmd = cmd
        self.exitcode = exitcode

    def __str__(self) -> str:
        base = super().__str__()
        if self.cmd:
            return f"{base} | cmd: {self.cmd} (code={self.exitcode})"
        return base

class SerialController:
    def __init__(self, port: str, baudrate: int, timeout: int = 1):
        self.serial = serial.Serial(
            port=port,
            baudrate=baudrate,
            timeout=timeout
        )
    
    def run(self, cmd: str) -> list:
        token = uuid.uuid4().hex.encode("utf-8")
        
        start_marker = b"start_" + token
        end_marker = b"end_" + token
        
        full_command = b"echo %s; %s; echo %s:$?\n" % (
            start_marker, 
            cmd.encode("utf-8"), 
            end_marker
        )
        
        self.serial.write(full_command)
        self.serial.flush()
        
        responses = []
        is_started = False
        
        while True:
            response = self.serial.readline()
            line = response.strip()
            
            if line == start_marker:
                is_started = True
                continue
            
            if line.startswith(end_marker + b":"):
                exit_code = int(line.split(b":", 1)[1])
                responses = b"".join(responses).decode("utf-8", errors="replace").strip()
            
                if exit_code != 0:
                    raise SerialError("Serial 명령 실패", cmd, exit_code)
                
                return responses
            
            if is_started:
                responses.append(response)       
    
    def log(self, message: str, tag: str = "tedworks"):
        self.run(f"log -t {shlex.quote(tag)} {shlex.quote(message)}")
    
    def execute(self, path: str) -> list:
        shell_path = shlex.quote(path)
        
        # 안드로이드 줄바꿈: \r\n -> Python 에서 로그로 출력할 때, 둘 다 줄바꿈으로 인식함
        scripts = self.run(f"cd {shell_path} && ls -1 *.sh").splitlines()
        # self.log(f"테스트케이스 목록: {scripts}")
        logging.debug(f"테스트케이스 목록: {scripts}")
        
        
        results = []
        for script in scripts:
            shell_script = shlex.quote(script)
            
            result = self.run(f"cd {shell_path} && sh {shell_script}").splitlines()
            # self.log(f"수행 완료: {result}")
            logging.debug(f"수행 완료: {result}")
            
            results.append(parse_result(script, result))
        
        return results
    
    def close(self) -> None:
        if getattr(self, "serial", None) and self.serial.is_open:
            self.serial.close()

    # with 문이 시작될 때 자동으로 호출되는 특수 메서드(매직 메서드). as 변수에 할당할 객체를 반환
    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_val, exc_tb) -> None:
        self.close()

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
    
    # 디바이스 정보 조회
    # CONFIG_PATH = Path(__file__).parent / "devices.json"
    # with CONFIG_PATH.open(encoding="utf-8") as f:
    #     DEVICES = json.load(f)
        
    # current_device = next(
    #     (device for device in DEVICES["devices"] if device["name"] == args.device), 
    #     None
    # )
    
    # if current_device is None:
    #     raise ValueError(f"등록되지 않은 디바이스입니다: {args.device}")

    try:
        # 0. 디바이스 설정
        adb = AdbController(args.serial)
        
        # 1. 테스트케이스 전송 (adb)
        adb.push(args.local, args.remote)
        
        # 2. 테스트케이스 실행 (serial)
        with SerialController(args.port, args.baudrate) as ser:
            testcase_path = str(posixpath(args.remote) / Path(args.local).name)
            
            ser.run(f"su root chmod -R +x {testcase_path}")
            
            result = ser.execute(testcase_path)
            
            save_json(args.tag, result)
        
        # 3. 테스트 실패 여부 확인
        if any(case["status"] == "FAIL" for case in result):
            sys.exit(2)
        
        sys.exit(0)
    
    except serial.SerialException as e:
        print(f"시리얼 통신 오류 발생: {e}")
        sys.exit(3) # 3: 디바이스 연결 또는 통신 오류
        # sys.exit()를 쓰는 이유
        # 시리얼 통신 실패로 인한 종료임을 운영체제나 호출한 쪽에 명확히 알림
        # rase SystemExit()와 결과는 같지만, 가독성 면에서 종료 의도를 직관적으로 드러냄
    except subprocess.TimeoutExpired as e:
        print(f"ADB 통신 오류 발생: {e}")
        sys.exit(3)
    except RuntimeError as e:
        print(f"알 수 없는 오류 발생: {e}")
        sys.exit(1)