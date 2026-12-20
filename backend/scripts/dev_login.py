"""Open the Mini App in a normal browser: `python -m scripts.dev_login 1 2`.

Prints one link per test player. Each link carries data signed with the bot token, as if Telegram
had opened the app, so the API needs no special development mode. Anyone with a link can sign in as
that test player for an hour. The numbers are used as Telegram IDs.
"""

import hashlib
import hmac
import json
import sys
import time
from urllib.parse import urlencode

from app.config import Settings

APP_URL = "http://localhost:5173/"


def login_link(telegram_id: int, bot_token: str, start_param: str | None = None) -> str:
    user = {"id": telegram_id, "first_name": f"O'yinchi {telegram_id}"}
    fields = {"auth_date": str(int(time.time())), "user": json.dumps(user)}
    if start_param:
        fields["start_param"] = start_param
    check = "\n".join(f"{key}={value}" for key, value in sorted(fields.items()))
    secret = hmac.new(b"WebAppData", bot_token.encode(), hashlib.sha256).digest()
    signature = hmac.new(secret, check.encode(), hashlib.sha256).hexdigest()
    launch = {
        "tgWebAppData": urlencode({**fields, "hash": signature}),
        "tgWebAppVersion": "8.0",
        "tgWebAppPlatform": "web",
    }
    return f"{APP_URL}#{urlencode(launch)}"


def main() -> None:
    token = Settings().bot_token.get_secret_value()
    for number in sys.argv[1:] or ["1", "2"]:
        print(login_link(int(number), token))


if __name__ == "__main__":
    main()
