import sys
import time
import argparse
import logging
from pathlib import Path

import serial

from board_controller import host_command, serial_command, serial_readline

def enter_lk(device: serial.Serial, timeout: float = 60):
    target_log = b"If you want to skip ramdump, please press Ctrl + c within 5 sec!!!"
    ready_log = b"enumeration success"
    dump_log = b"WAIT for storing ramdump..."
    
    deadline = time.monotonic() + timeout
    
    for response in serial_readline(device):
        if time.monotonic() >= deadline:
            raise TimeoutError(f"Failed to enter Little Kernel within {timeout} seconds.")
        
        if target_log in response:
            logging.info("Ramdump skip prompt detected. Sending Ctrl+C (0x03)...")
            
            device.write(b"\x03")
            device.flush()
        
        elif ready_log in response:
            logging.info("Little Kernel enumeration succeeded. Device is ready for fastboot.")
            
            return True
        
        elif dump_log in response:
            raise TimeoutError("Failed to enter Little Kernel: ramdump is in progress.")      

def login_root(device: serial.Serial, timeout: float = 60):
    target_log = b"euto-v9-discovery login:"
    prompt_log = b"root@euto-v9-discovery:~#"
    
    deadline = time.monotonic() + timeout
    
    for response in serial_readline(device):
        if time.monotonic() >= deadline:
            raise TimeoutError(f"Failed to login root within {timeout} seconds.")
        
        if target_log in response:
            logging.info("Try to login root.")
            
            device.write(b"root\n")
            device.flush()
            
        elif prompt_log in response:
            logging.info(f"Successfully login as root.")
            return True

if __name__ == "__main__":
    logging.basicConfig(level=logging.DEBUG, format='%(asctime)s - %(levelname)s - %(message)s')
    
    parser = argparse.ArgumentParser()
    parser.add_argument("-s", "--serial", required=True)
    parser.add_argument("-p", "--port", required=True)
    parser.add_argument("-b", "--baudrate", required=True)
    parser.add_argument("-f", "--file", default="/mnt/dav212/linux-android/ff_all.sh")
    args = parser.parse_args()
    
    try:
        # 1. WARMRESET 버튼 입력 대기 (임시)
        logging.info("Waiting for device & disconnect (WARMRESET)...")
        host_command("adb", "-s", args.serial, "wait-for-device")  
        host_command("adb", "-s", args.serial, "wait-for-disconnect")
    
        with serial.Serial(args.port, args.baudrate, timeout=1) as board:
            # 2. Little Kernel 접속
            enter_lk(board)
            
            # 3. fastboot 실행
            logging.info(f"Executing fastboot script: {args.file}")
            host_command("sh", "-e", args.file, cwd=Path(args.file).parent, timeout=None) # 오류 발생 시 실행 멈춤
                
            # 4. 로그인
            login_root(board)
            sys.exit(0)
    except Exception as e:
        logging.error(f"Process aborted due to error: {e}")
        sys.exit(1)