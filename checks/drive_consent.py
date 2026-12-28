"""Owner workstation only. Desktop OAuth with loopback redirect and PKCE."""
import base64
import hashlib
import http.server
import json
import os
from pathlib import Path
import secrets
import sys
from urllib.parse import parse_qs, urlencode, urlsplit
import webbrowser

from checks import drive
from checks.a2_guard import require


def consent(client, destination, free_bytes):
    require(0 < free_bytes <= 10*1024**3 and not destination.exists(), "Check free limit and new path")
    state, verifier = secrets.token_urlsafe(32), secrets.token_urlsafe(48)
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip("=")
    result = []

    class Callback(http.server.BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_GET(self):
            url = urlsplit(self.path)
            query = parse_qs(url.query)
            if (url.path != "/" or query.get("state") != [state] or not query.get("code")
                    or self.headers.get("Host") != "127.0.0.1:"+str(self.server.server_port)):
                self.send_error(403)
                return
            result.append(query["code"][0])
            self.send_response(200)
            self.send_header("Cache-Control","no-store")
            self.end_headers()
            self.wfile.write(b"Return to the private terminal to check consent.")

    with http.server.HTTPServer(("127.0.0.1",0), Callback) as server:
        server.timeout = 180
        redirect = f"http://127.0.0.1:{server.server_port}/"
        fields = dict(client_id=client["client_id"],redirect_uri=redirect)
        options = dict(fields,scope=drive.SCOPE,response_type="code",access_type="offline",
                       prompt="consent",state=state,code_challenge=challenge,code_challenge_method="S256")
        require(webbrowser.open("https://accounts.google.com/o/oauth2/v2/auth?"+urlencode(options)),
                "Require a browser on this machine")
        server.handle_request()
    require(result, "No matching response")
    code, _, data = drive.request("oauth2.googleapis.com","POST","/token",
        urlencode(dict(fields,code_verifier=verifier,client_secret=client["client_secret"],
                       grant_type="authorization_code",code=result[0])),
        {"Content-Type":"application/x-www-form-urlencoded"})
    require(code==200, "Consent failed")
    token = json.loads(data)
    require(token["scope"]==drive.SCOPE and "refresh_token_expires_in" not in token,
            "Check scope and access duration")
    config = dict(client_id=client["client_id"],client_secret=client["client_secret"],
                  refresh_token=token["refresh_token"],free_bytes=free_bytes)
    drive.Drive(config).quota(drive.MAX)
    with destination.open("x") as stream:
        json.dump(config,stream)


if __name__=="__main__":
    os.umask(0o077)
    try:
        client, destination, limit = sys.argv[1:]
        consent(json.loads(Path(client).read_text())["installed"],Path(destination),int(limit))
    except Exception as exc:
        sys.exit("Consent incomplete. "+type(exc).__name__)
