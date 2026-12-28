import hashlib
import json

from .errors import ApiError
from .timeutil import now_iso


def body_hash(body: dict) -> str:
    canonical = json.dumps(body, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def lookup(conn, command_id: str, endpoint: str, body: dict):
    row = conn.execute("SELECT * FROM commands WHERE command_id = ?", (command_id,)).fetchone()
    if row is None:
        return None
    if row["endpoint"] != endpoint or row["body_hash"] != body_hash(body):
        raise ApiError(409, "COMMAND_CONFLICT", "同一命令号对应了不同的请求内容")
    return json.loads(row["response_json"])


def save(conn, command_id: str, endpoint: str, body: dict, status_code: int, response: dict) -> None:
    conn.execute(
        "INSERT INTO commands(command_id, endpoint, body_hash, status_code, response_json, created_at) VALUES (?,?,?,?,?,?)",
        (command_id, endpoint, body_hash(body), int(status_code),
         json.dumps(response, ensure_ascii=False, separators=(",", ":")), now_iso()),
    )
