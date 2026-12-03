import argparse
import logging
import subprocess

import serial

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

def serial_read(device: serial.Serial):
    while True:
        response = device.readline()
        
        if response:
            yield response

def lk(device: serial.Serial, marker: bytes):
    
    for response in serial_read(device):
        if marker in response:
            # device.write(b"\x03") # Ctrl + C
            # device.flush()
            print("LK 진입")
            return
        
        logging.debug(f"보드 로그: {response}")
        

if __name__ == "__main__":
    logging.basicConfig(level=logging.DEBUG, format='%(asctime)s - %(levelname)s - %(message)s')
    
    parser = argparse.ArgumentParser()
    parser.add_argument("-s", "--serial", required=True)
    parser.add_argument("-p", "--port", required=True)
    parser.add_argument("-b", "--baudrate", required=True)
    parser.add_argument("-f", "--file", default="/mnt/dav212/linux-android")
    args = parser.parse_args()
    
    # 1. WARSET 버튼 입력 대기 (임시)
    adb_command(args.serial, "wait-for-disconnect")
    logging.info("보드 재시작...")
            
    # 2. 보드 로그 분석 및 LK 접속 (Ctrl + C 입력)
    with serial.Serial(args.port, args.baudrate, timeout=1) as board:
        lk(board, b"end")
        
            
    # 3. 정상 부팅 프롬프트 확인
            
    # 4. 결과 출력