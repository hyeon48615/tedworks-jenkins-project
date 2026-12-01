import json
from pathlib import PurePosixPath as path

def parse_result(script, result, status_prefix="Test Result:", fail_log_prefix="Fail Log:", log_prefix="LOG"):
  status = None
  logs = []

  for line in result.splitlines():
    if line.startswith(status_prefix):
      status = line.removeprefix(status_prefix).strip()

    elif line.startswith(fail_log_prefix):
      logs = line.removeprefix(fail_log_prefix).strip()

    elif line.startswith(log_prefix):
      logs.append(line)

  return {
    "script": script,
    "status": status,
    "logs": "\n".join(logs)
  }
  
def save_json(tag, data):
  base_dir = "/home/jenkins/data"
  file_name = f"test_{tag}.json"
  
  file = path.joinpath(base_dir, file_name)
  
  with open(file, "w", encoding="UTF-8") as f:
    json.dumps(data, f, ensure_ascii=False)