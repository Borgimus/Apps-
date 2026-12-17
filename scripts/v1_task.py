"""Use existing API entitlements only. No trading methods."""
from datetime import datetime
from pathlib import Path
import os
import sys
from zoneinfo import ZoneInfo

import httpx
from app.hypotheses.v1_forward import capture, settle
from app.operations.monitor import notify, write_json


def main(task, root):
    folder = root / "v1"
    clock = lambda: datetime.now(ZoneInfo("America/New_York"))
    key, secret = os.environ["ALPACA_API_KEY"], os.environ["ALPACA_SECRET_KEY"]
    with httpx.Client(headers={"APCA-API-KEY-ID":key, "APCA-API-SECRET-KEY":secret},
                      timeout=15, trust_env=False, follow_redirects=False) as client:
        def get(url, params):
            response = client.get(url, params=params)
            response.raise_for_status()
            return response.json()

        def data(path, **params):
            return get("https://data.alpaca.markets/v2"+path, params)

        def paper(path, **params):
            return get("https://paper-api.alpaca.markets/v2"+path, params)

        try:
            if task == "capture":
                message = capture(folder,key,secret,clock,paper,data)
            elif task == "settle":
                settle(folder,clock(),data)
                message = "V1 expiry review complete"
            else:
                raise ValueError("Unknown V1 task")
        except httpx.HTTPStatusError as exc:
            message = f"V1 {task} blocked, HTTP {exc.response.status_code}. Check OPRA and SIP access."
        except (ValueError, KeyError, httpx.HTTPError, OSError) as exc:
            message = f"V1 {task} failed, {type(exc).__name__}"
        print(message, flush=True)
        write_json(folder / f"{task}.json",dict(at=clock().isoformat(), message=message))
        if "blocked" in message or "failed" in message or message.startswith("0/"):
            notify(folder, "v1_"+task, message)
            return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1],Path(sys.argv[2])))
