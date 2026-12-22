import json
import pathlib
import socket
import subprocess
import tempfile
import time

BINARY = "/opt/thunderbird/thunderbird"
PORT = 2828


class Thunderbird:
    """Runs Thunderbird with a fresh profile and controls it through the Marionette protocol."""

    def __init__(self, prefs):
        self._profile = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        profile = pathlib.Path(self._profile.name)
        lines = [f"user_pref({json.dumps(k)}, {json.dumps(v)});" for k, v in prefs.items()]
        (profile / "user.js").write_text("\n".join(lines))
        self._log = open(profile / "thunderbird.log", "w+")
        self._process = subprocess.Popen(
            [BINARY, "--marionette", "--remote-allow-system-access", "--no-remote", "--profile", str(profile)],
            stdout=self._log,
            stderr=subprocess.STDOUT,
        )
        self._message_id = 0
        self._socket = None
        try:
            self._connect()
            self.send("WebDriver:NewSession", {})
            self.send("Marionette:SetContext", {"value": "chrome"})
            self.send("WebDriver:SetTimeouts", {"script": 60000})
        except BaseException:
            print(self.log())
            self.close()
            raise

    def _connect(self):
        deadline = time.monotonic() + 60
        while True:
            try:
                self._socket = socket.create_connection(("127.0.0.1", PORT), timeout=90)
                self._read()
                return
            except OSError:
                if time.monotonic() > deadline or self._process.poll() is not None:
                    raise
                time.sleep(0.5)

    def _read(self):
        length = b""
        while (char := self._socket.recv(1)) != b":":
            if not char:
                raise ConnectionError("Marionette closed the connection")
            length += char
        data = b""
        while len(data) < int(length):
            data += self._socket.recv(int(length) - len(data))
        return json.loads(data)

    def send(self, command, params):
        self._message_id += 1
        payload = json.dumps([0, self._message_id, command, params]).encode()
        self._socket.sendall(str(len(payload)).encode() + b":" + payload)
        _, _, error, result = self._read()
        if error:
            raise RuntimeError(f"{command}: {error['message']}\n{error.get('stacktrace', '')}")
        return result

    def install_addon(self, path):
        addon_id = self.send("Addon:Install", {"path": path, "temporary": True})["value"]
        started = self.run("(id) => WebExtensionPolicy.getByID(id) !== null", addon_id)
        if not started:
            raise RuntimeError(f"Add-on {addon_id} did not start")

    def run(self, script, *args):
        """Calls a JavaScript function with chrome privileges in the main window and waits for its result."""
        body = f"return ({script})(...arguments);"
        return self.send("WebDriver:ExecuteScript", {"script": body, "args": list(args), "sandbox": "system"})["value"]

    def log(self):
        self._log.flush()
        return pathlib.Path(self._log.name).read_text(errors="replace")

    def close(self):
        if self._socket:
            self._socket.close()
        self._process.terminate()
        try:
            self._process.wait(10)
        except subprocess.TimeoutExpired:
            self._process.kill()
            self._process.wait()
        self._log.close()
        self._profile.cleanup()
