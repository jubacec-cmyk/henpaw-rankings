"""Minimal Blizzard Game Data API client (standard library only)."""
import base64
import http.client
import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request

TOKEN_URL = "https://oauth.battle.net/token"


class BlizzardClient:
    def __init__(self, region="us", locale="en_US"):
        self.region = region
        self.locale = locale
        self.host = f"https://{region}.api.blizzard.com"
        self._token = None
        self._token_expiry = 0.0

    def _auth_header(self):
        cid = os.environ.get("BLIZZARD_CLIENT_ID")
        secret = os.environ.get("BLIZZARD_CLIENT_SECRET")
        if cid and secret:
            raw = f"{cid}:{secret}".encode()
            return "Basic " + base64.b64encode(raw).decode()
        # No credentials in the environment: send a placeholder and rely on an
        # egress proxy that swaps in the real Authorization header.
        return "Basic " + base64.b64encode(b"placeholder:placeholder").decode()

    def token(self):
        if self._token and time.time() < self._token_expiry - 300:
            return self._token
        req = urllib.request.Request(
            TOKEN_URL,
            data=b"grant_type=client_credentials",
            headers={"Authorization": self._auth_header()},
        )
        with urllib.request.urlopen(req, timeout=30) as resp:
            body = json.load(resp)
        self._token = body["access_token"]
        self._token_expiry = time.time() + body.get("expires_in", 3600)
        return self._token

    def get(self, path, namespace="dynamic", retries=5):
        """GET a Game Data path. Returns parsed JSON, or None on 404."""
        params = urllib.parse.urlencode(
            {"namespace": f"{namespace}-{self.region}", "locale": self.locale}
        )
        url = f"{self.host}{path}?{params}"
        delay = 1.0
        for attempt in range(retries):
            req = urllib.request.Request(
                url, headers={"Authorization": f"Bearer {self.token()}"}
            )
            try:
                with urllib.request.urlopen(req, timeout=30) as resp:
                    return json.load(resp)
            except urllib.error.HTTPError as err:
                if err.code == 404:
                    return None
                if err.code == 401:
                    self._token = None
                elif err.code not in (429, 500, 502, 503, 504):
                    raise
            except (urllib.error.URLError, TimeoutError, ConnectionError,
                    http.client.HTTPException, json.JSONDecodeError):
                pass  # dropped or cut-off response: try again
            if attempt == retries - 1:
                raise RuntimeError(f"giving up on {path}")
            time.sleep(delay)
            delay *= 2
