import json
import time
from pathlib import Path


class Trace:
    def __init__(self, path: Path):
        path.parent.mkdir(parents=True, exist_ok=True)
        self.path = path
        self.f = open(path, "a")

    def log(self, event: str, **data):
        self.f.write(json.dumps({"t": round(time.time(), 3), "event": event, **data},
                                default=str) + "\n")
        self.f.flush()

    def close(self):
        self.f.close()


def read(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text().splitlines() if line]
