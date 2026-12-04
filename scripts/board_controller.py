import subprocess
import logging
import uuid

import serial

def host_command(*args: str, timeout: int = 60, cwd: str = None) -> list:
    logging.debug(f"host_command: {' '.join(args)}")
    
    result = subprocess.run(
        args,
        cwd=cwd,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        timeout=timeout,
        check=True # returncode != 0 일때, 자동으로 CalledProcessError 발생
    )
    
    return result.stdout.strip().splitlines()

def serial_command(device: serial.Serial, cmd: str) -> list:
    token = uuid.uuid4().hex.encode("utf-8")
    
    start_marker = b"start_" + token
    end_marker = b"end_" + token
    
    full_command = b"echo %s; %s; echo %s:$?\n" % (
        start_marker, 
        cmd.encode("utf-8"), 
        end_marker
    )
    
    logging.debug(f"serial_command: {full_command}")
    
    device.write(full_command)
    device.flush()
    
    result = []
    is_started = False
    
    for response in serial_readline(device):
        if response.strip() == start_marker:
            is_started = True
            continue
    
        if response.strip().startswith(end_marker + b":"):
            exit_code = int(response.split(b":$", 1)[1])
            
            if exit_code != 0:
                raise RuntimeError(f"Serial Command failed with exit code {exit_code}")
            
            return [line.decode("utf-8").strip() for line in result]
            
        if is_started:
            result.append(response)
            logging.debug(f"response: {response}")

def serial_readline(device: serial.Serial) -> str:
    while True:
        response = device.readline()
        
        if response:
            logging.debug(f"console: {response.strip()}")
        
        yield response
        