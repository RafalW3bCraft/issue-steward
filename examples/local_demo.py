"""Local walkthrough with real Gno signatures and an in-memory GitHub fixture."""
import contextlib
import json
import os
import re
import secrets
import shutil
import socket
import subprocess
import tempfile
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread

import steward

ROOT = Path(__file__).resolve().parents[1]
REPO = "demo/issue-steward"


def port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


class FixtureServer(ThreadingHTTPServer):
    issue: dict
    writes: int
    write_error: int | None
    label_exists: bool


class Fixture(BaseHTTPRequestHandler):
    server: FixtureServer

    def log_message(self, *args):
        pass

    def respond(self, status, obj):
        data = json.dumps(obj).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        path = self.path.removeprefix("/repos/" + REPO)
        if path == "":
            return self.respond(200, {"id": 42})
        if path == "/labels/documentation" and self.server.label_exists:
            return self.respond(200, {"name": "documentation"})
        if path == "/issues/1":
            return self.respond(200, self.server.issue)
        self.respond(404, {})

    def do_POST(self):
        if self.server.write_error:
            return self.respond(self.server.write_error, {})
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        if (self.path != "/repos/" + REPO + "/issues/1/labels" or self.headers.get("Authorization") != "Bearer fixture"
                or body != {"labels": ["documentation"]}):
            return self.respond(403, {})
        self.server.writes += 1
        self.server.issue["labels"].append({"name": "documentation"})
        self.respond(200, self.server.issue["labels"])


class DemoSession:
    def __init__(self, stack, chain_id="dev", *, web_port=None):
        self.stack = stack
        self.tmp = Path(self.stack.enter_context(tempfile.TemporaryDirectory()))
        self.original = os.environ.copy()
        self.stack.callback(self.restore_environment)
        for name in ("GNOKEY", "GITHUB_TOKEN", "GH_TOKEN", "OPENAI_API_KEY"):
            os.environ.pop(name, None)
        self.keys = {}
        for role in ("maintainer", "worker"):
            home = self.tmp / role
            home.mkdir(mode=0o700)
            password = secrets.token_hex(20)
            (home / "password").write_text(password)
            (home / "password").chmod(0o600)
            args = ["gnokey", "add", "-home", str(home), "-insecure-password-stdin", "-nobackup", role]
            subprocess.run(args, input=(password + "\n")*2, text=True, capture_output=True, check=True)
            output = subprocess.check_output(["gnokey", "list", "-home", str(home)], text=True)
            match = re.search(r"addr: (g1[a-z0-9]+)", output)
            if match is None:
                raise RuntimeError(f"Could not read the local {role} address")
            self.keys[role] = match.group(1)
        rpc = port()
        url = f"http://127.0.0.1:{rpc}"
        os.environ.update(GNO_RPC=url, GNO_CHAIN=chain_id, GNO_REALM="gno.land/r/demo/issuesteward",
                          NO_PROXY="127.0.0.1,localhost", no_proxy="127.0.0.1,localhost")
        log = self.stack.enter_context((self.tmp / "node.log").open("w+"))
        cmd = ["gnodev", "local", "-chain-id", chain_id, "-no-watch", "-no-examples",
               "-home", str(self.tmp / "node-home"), "-paths", os.environ["GNO_REALM"], "-node-rpc-listener", f"127.0.0.1:{rpc}", "-deploy-key", self.keys["maintainer"]]
        if web_port is None:
            cmd.append("-no-web")
        else:
            cmd.extend(["-web-listener", f"127.0.0.1:{web_port}"])
        for addr in self.keys.values():
            cmd.extend(["-add-account", addr])
        proc = subprocess.Popen(cmd + ["."], cwd=ROOT/"realm", stdout=log, stderr=log)
        def shutdown():
            proc.terminate()
            try:
                proc.wait(5)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()
        self.stack.callback(shutdown)
        startup_deadline = time.monotonic() + 90
        while time.monotonic() < startup_deadline:
            if proc.poll() is not None:
                raise RuntimeError("gnodev exited before readiness")
            if "node is ready" not in (self.tmp / "node.log").read_text():
                time.sleep(.1)
                continue
            try:
                self.chain = steward.Chain()
                break
            except OSError:
                time.sleep(.1)
        else:
            raise RuntimeError("gnodev startup timed out")
        self.role("maintainer")
        self.chain.call("Configure", REPO, "42", self.keys["worker"], self.keys["worker"])
        self.server = FixtureServer(("127.0.0.1", 0), Fixture)
        Thread(target=self.server.serve_forever, daemon=True).start()
        self.stack.callback(self.server.server_close)
        self.stack.callback(self.server.shutdown)
        self.gh = steward.GitHub(REPO, "fixture", f"http://127.0.0.1:{self.server.server_port}")
        self.reset_issue()

    def restore_environment(self):
        os.environ.clear()
        os.environ.update(self.original)

    def role(self, name):
        home = self.tmp / name
        os.environ.update(GNO_KEY=name, GNO_KEY_HOME=str(home), GNO_PASSWORD_FILE=str(home/"password"))

    def reset_issue(self):
        self.server.issue = {"id": 100, "number": 1, "title": "Missing install step", "body": "Document setup.",
                             "state": "open", "labels": [{"name": "help wanted"}]}
        self.server.writes = 0
        self.server.label_exists = True
        self.server.write_error = None



def run_demo():
    for tool in ("gnodev", "gnokey"):
        if shutil.which(tool) is None:
            raise steward.Stop(f"Install {tool} and add it to PATH. See the README for local setup.")
    with contextlib.ExitStack() as stack:
        session = DemoSession(stack)
        def propose_example():
            session.role("worker")
            return steward.triage(session.chain, session.gh, 1, lambda issue: {
                "label": "documentation", "reason": "The setup guide is missing an installation step."})
        print("Local Gno node and temporary signing keys. GitHub and the model are fixtures.")
        propose_example()
        print("1. Proposed:", session.chain.read_string("Reason(1)"))
        print("2. Before approval:", steward.execute(session.chain, session.gh, REPO, 1))
        session.role("maintainer")
        session.chain.call("Decide", 1, "true")
        session.role("worker")
        steward.execute(session.chain, session.gh, REPO, 1)
        print("3. Receipt:", session.chain.proposal(1)["status"])
        print("   Issue labels:", ", ".join(label["name"] for label in session.server.issue["labels"]))
        print("4. Repeat execution:", steward.execute(session.chain, session.gh, REPO, 1))
        propose_example()
        session.role("maintainer")
        session.chain.call("Decide", 2, "false")
        session.role("worker")
        print("5. Rejected proposal:", steward.execute(session.chain, session.gh, REPO, 2))
        print("Total GitHub fixture writes:", session.server.writes)
        if session.server.writes != 1 or session.chain.proposal(1)["status"] != "observed":
            raise steward.Stop("Walkthrough failed to observe the expected receipt and one label write.")


if __name__ == "__main__":
    try:
        run_demo()
    except steward.Stop as error:
        raise SystemExit(str(error)) from error
