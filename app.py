import json
import os
from pathlib import Path
import shlex
import sys
import tempfile


def save(path, data):
    with tempfile.NamedTemporaryFile("w", dir=path.parent, delete=False, encoding="utf-8") as file:
        json.dump(data, file, allow_nan=False)
    os.replace(file.name, path)


def run(folder, command):
    path = folder / STATE
    backup = folder / (STATE + ".backup")
    if command == "restore":
        data = json.loads(backup.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            raise ValueError("invalid backup")
        save(path, data)
        return data
    data = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    if command == "backup":
        save(backup, data)
        return "backup saved"
    if command == "show":
        return data
    args = shlex.split(command)
    if not args:
        raise ValueError("missing command")
    output = handle(data, *args)
    save(path, data)
    return output


STATE = "open-ai-chat.json"
HELP = "say \"message\" | history"

import http.client


def generate(prompt):
    model = os.environ.get("LOCAL_MODEL")
    if not model:
        return {"preview": prompt}
    client = http.client.HTTPConnection("127.0.0.1", 11434, timeout=60)
    try:
        body = json.dumps({"model": model, "prompt": prompt, "stream": False})
        client.request("POST", "/api/generate", body, {"Content-Type":"application/json"})
        response = client.getresponse()
        if response.status != 200:
            raise ValueError("model unavailable")
        return json.loads(response.read(2_000_000))["response"]
    except http.client.HTTPException as error:
        raise ValueError("model request failed") from error
    finally:
        client.close()

def handle(data, action, *args):
    turns = data.setdefault("turns", [])
    if action == "history":
        return turns
    if action != "say" or len(args) != 1:
        raise ValueError("expected message")
    lines = []
    for question, reply in turns[-6:]:
        lines.append("User: "+question)
        if isinstance(reply, str):
            lines.append("Assistant: "+reply)
    lines.extend(["User: "+args[0], "Assistant:"])
    answer = generate("\n".join(lines))
    turns.append([args[0],answer])
    return answer


if __name__ == "__main__":
    print(HELP)
    print("show | backup | restore | quit")
    for line in sys.stdin:
        if line.strip() == "quit":
            break
        try:
            print(json.dumps(run(Path.cwd(), line.strip()), ensure_ascii=True))
        except (ValueError, KeyError, TypeError, OSError, IndexError, OverflowError) as error:
            print("Check input or local data:", type(error).__name__)
