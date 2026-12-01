import json
from pathlib import PurePosixPath as posixpath

def parse_result(script, result, status_prefix="Test Result:", fail_log_prefix="Fail Log:", log_prefix="LOG"):
  status = None
  logs = []

  for line in result.splitlines():
    if line.startswith(status_prefix):
      status = line.removeprefix(status_prefix).strip()

    elif line.startswith(fail_log_prefix):
      logs.append(line.removeprefix(fail_log_prefix).strip())
    elif line.startswith(log_prefix):
      logs.append(line)

  return {
    "script": script,
    "status": status,
    "logs": "\n".join(logs)
  }
  
def save_json(tag, data):
  file = posixpath("/home/jenkins/data") / f"test_{tag}.json"
  
  with open(file, "w", encoding="UTF-8") as f:
    json.dump(data, f, ensure_ascii=False)