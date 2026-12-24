#!/usr/bin/env python3
"""hermes-webui runtime supervisor (own implementation, no JS glue).

Three long-lived processes, started in dependency order:

  gateway  ->  <venv>/bin/hermes gateway run --replace
               platform adapters (feishu / weixin / telegram) + API server on 8643
  webui    ->  <venv>/bin/python3 <app>/webui/server.py
               loopback only; chat goes through the gateway (CHAT_BACKEND=gateway)
  proxy    ->  <venv>/bin/python3 <app>/tools/proxy.py
               the only LAN-facing port (8671); relays to webui and normalises
               Host / X-Forwarded-* / Remote-User

SIGTERM stops everything. A child that exits is restarted with backoff; a child
that keeps dying within 20s is given up after 6 tries (a broken panel must not
spin the NAS).
"""

import json
import os
import signal
import socket
import subprocess
import sys
import time
from pathlib import Path

APP = Path(os.environ["APP_DIR"])
DATA = Path(os.environ["DATA_DIR"])
VAR = Path(os.environ["VAR_DIR"])

VENV_BIN = DATA / "venv" / "bin"
SUPERVISOR_LOG = VAR / "supervisor.log"
STATE_FILE = VAR / "supervisor-state.json"

GATEWAY_PORT = os.environ.get("GATEWAY_PORT", "8643")
WEBUI_HOST = os.environ.get("WEBUI_HOST", "127.0.0.1")
WEBUI_PORT = os.environ.get("WEBUI_PORT", "8788")
PROXY_PORT = os.environ.get("PROXY_PORT", "8671")
CSP_FRAME_ANCESTORS = os.environ.get("CSP_FRAME_ANCESTORS", "*")
RESTART_REQUEST = VAR / "restart-request.json"

BACKOFF = [2, 5, 10, 20, 40, 60]
FAST_FAIL_SECONDS = 20
MAX_FAST_FAILURES = 6


def log(message):
    line = "{} {}".format(time.strftime("%Y-%m-%d %H:%M:%S"), message)
    print(line, flush=True)
    try:
        with open(SUPERVISOR_LOG, "a", encoding="utf-8") as fh:
            fh.write(line + "\n")
    except OSError:
        pass


def read_secret(name):
    try:
        return (DATA / name).read_text(encoding="utf-8").strip().splitlines()[0]
    except (OSError, IndexError):
        return ""


def base_env():
    env = os.environ.copy()
    env.update(
        {
            "HOME": str(DATA),
            "HERMES_HOME": str(DATA),
            "PYTHONUNBUFFERED": "1",
            "PATH": "{0}:/usr/local/bin:/usr/bin:/bin".format(VENV_BIN),
        }
    )
    return env


def specs():
    env = base_env()
    api_key = read_secret(".api-server-key")
    webui_password = read_secret(".webui-password")

    gateway_env = dict(env)
    gateway_env["API_SERVER_PORT"] = GATEWAY_PORT
    if api_key:
        gateway_env["API_SERVER_KEY"] = api_key
    # 官方 Webapp 前端随包放在 app/webapp-dist；用 HERMES_WEBAPP_DIST 指向它，
    # 这样升级重装 hermes-src 也不会再丢掉前端（1.1.0 官方支持该环境变量）。
    if (APP / "webapp-dist").is_dir():
        gateway_env["HERMES_WEBAPP_DIST"] = str(APP / "webapp-dist")

    webui_env = dict(env)
    webui_env.update(
        {
            "HERMES_WEBUI_HOST": WEBUI_HOST,
            "HERMES_WEBUI_PORT": WEBUI_PORT,
            "HERMES_WEBUI_AGENT_DIR": str(APP / "hermes-src"),
            "HERMES_WEBUI_CHAT_BACKEND": "gateway",
            "HERMES_WEBUI_GATEWAY_BASE_URL": "http://127.0.0.1:{}".format(GATEWAY_PORT),
            "HERMES_WEBUI_GATEWAY_API_KEY": api_key,
            "HERMES_WEBUI_PASSWORD": webui_password,
            "HERMES_WEBUI_AUTO_INSTALL": "0",
            "HERMES_WEBUI_DEFAULT_WORKSPACE": str(DATA / "workspace"),
            # logs/ state dir — the channels API drops restart requests here
            "HERMES_WEBUI_VAR_DIR": str(VAR),
            # official extension contract (docs/EXTENSIONS.md): one manifest,
            # stable asset names, ?v= cache-busting written by the build
            "HERMES_WEBUI_EXTENSION_DIR": str(APP / "webui-ext" / "channels"),
            "HERMES_WEBUI_EXTENSION_MANIFEST": "manifest.json",
            # the WebUI is framed by the fnOS app center; without this its CSP
            # keeps frame-ancestors 'none' and the iframe stays blank
            "HERMES_WEBUI_CSP_FRAME_ANCESTORS": CSP_FRAME_ANCESTORS,
        }
    )

    proxy_env = dict(env)
    proxy_env.update(
        {
            "PROXY_PORT": PROXY_PORT,
            "WEBUI_PORT": WEBUI_PORT,
            "TRUST_AUTH_HEADER": os.environ.get("TRUST_AUTH_HEADER", ""),
            "TRUST_AUTH_VALUE": os.environ.get("TRUST_AUTH_VALUE", ""),
        }
    )

    openviking_dir = DATA / "openviking"
    openviking_spec = {
        "name": "openviking",
        # Local OpenViking memory server (pip venv 0.4.23). The official Docker
        # image cannot run here: this J4125 has no AVX, so the bundled pyagfs
        # Rust binding spins at 100% CPU and never reports healthy.
        # Embedding is served by Alibaba DashScope text-embedding-v4 (2026-11-25),
        # so the local bge-small ONNX service (:8801) is retired.
        "argv": [str(DATA / "scripts" / "openviking-server.sh")],
        "env": env,
        "log": VAR / "openviking.log",
    }

    return [
        openviking_spec,
        {
            "name": "gateway",
            # Launch through the venv interpreter instead of the `hermes`
            # console script: installers rebuild the venv and a stale shebang
            # (e.g. pointing at venv.new) turns into ENOENT even though the
            # file exists. `python -m` has no shebang to break.
            "argv": [
                str(VENV_BIN / "python3"),
                "-m", "hermes_cli.main",
                "gateway", "run", "--replace",
            ],
            "env": gateway_env,
            "log": VAR / "gateway.log",
        },
        {
            "name": "webui",
            "argv": [str(VENV_BIN / "python3"), str(APP / "webui" / "server.py")],
            "env": webui_env,
            "log": VAR / "webui.log",
            "wait_for": "gateway",
        },
        {
            "name": "proxy",
            "argv": [str(VENV_BIN / "python3"), str(APP / "tools" / "proxy.py")],
            "env": proxy_env,
            "log": VAR / "proxy.log",
            "wait_for": "webui",
        },
    ]


def port_open(port, host="127.0.0.1", timeout=0.5):
    try:
        with socket.create_connection((host, int(port)), timeout=timeout):
            return True
    except OSError:
        return False


def gateway_health_ok(port, timeout=3.0):
    """True when the gateway answers its HTTP health endpoint.

    Process liveness is NOT enough: a wedged gateway (event loop blocked, threads
    deadlocked) keeps the PID alive while the cron ticker and every platform adapter
    are frozen. 2026-11-09 03:55 CST -> 2026-11-10 19:53 CST the gateway process was
    alive and the supervisor happily logged "gateway=up", yet the cron ticker wrote
    no heartbeat and ~40 h of scheduled jobs (backup, gold price, watchdog) never
    fired. The supervisor only restarts a child that EXITS, so a hang was invisible.
    """
    try:
        import urllib.request

        url = "http://127.0.0.1:{}/health".format(port)
        with urllib.request.urlopen(url, timeout=timeout) as resp:
            return resp.status == 200
    except Exception:
        return False


class Child:
    def __init__(self, spec):
        self.spec = spec
        self.proc = None
        self.started_at = 0.0
        self.failures = 0
        self.given_up = False
        self.restarts = 0

    @property
    def name(self):
        return self.spec["name"]

    def start(self):
        log("[{}] starting: {}".format(self.name, " ".join(self.spec["argv"][:3])))
        out = open(self.spec["log"], "ab", buffering=0)
        self.proc = subprocess.Popen(
            self.spec["argv"],
            env=self.spec["env"],
            stdout=out,
            stderr=subprocess.STDOUT,
            stdin=subprocess.DEVNULL,
            start_new_session=True,
            close_fds=True,
        )
        self.started_at = time.monotonic()
        log("[{}] pid={}".format(self.name, self.proc.pid))

    def alive(self):
        return self.proc is not None and self.proc.poll() is None

    def stop(self, grace=10.0):
        if self.proc is None or self.proc.poll() is not None:
            return
        log("[{}] stopping pid={}".format(self.name, self.proc.pid))
        try:
            os.killpg(os.getpgid(self.proc.pid), signal.SIGTERM)
        except (ProcessLookupError, PermissionError):
            try:
                self.proc.terminate()
            except ProcessLookupError:
                return
        deadline = time.monotonic() + grace
        while time.monotonic() < deadline:
            if self.proc.poll() is not None:
                return
            time.sleep(0.2)
        log("[{}] did not exit in {}s, killing".format(self.name, grace))
        try:
            os.killpg(os.getpgid(self.proc.pid), signal.SIGKILL)
        except (ProcessLookupError, PermissionError):
            try:
                self.proc.kill()
            except ProcessLookupError:
                pass


def consume_restart_request():
    """Read and delete the restart request the WebUI channels API writes.

    The panel cannot signal child PIDs directly (different process, no signal
    privilege assumptions), so it drops a small JSON file here and the
    supervisor — the only owner of the children — performs the restart.
    """
    try:
        raw = RESTART_REQUEST.read_text(encoding="utf-8")
    except OSError:
        return None
    try:
        RESTART_REQUEST.unlink()
    except OSError:
        pass
    try:
        data = json.loads(raw or "{}")
    except ValueError:
        log("ignored malformed restart request")
        return None
    target = str(data.get("target") or "gateway")
    if target not in ("gateway", "webui", "all"):
        log("ignored restart request for unknown target {!r}".format(target))
        return None
    return target


def apply_restart(children, target):
    """Stop the requested children; the main loop starts them again."""
    wanted = [c for c in children if target == "all" or c.name == target]
    log("restart requested: {}".format(", ".join(c.name for c in wanted) or target))
    for child in reversed(wanted):
        child.stop(grace=8.0)
        child.proc = None
        child.failures = 0
        child.given_up = False
        child.restarts += 1


def write_state(children, stopping):
    data = {
        "updated_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "stopping": stopping,
        "gateway_port": GATEWAY_PORT,
        "webui_port": WEBUI_PORT,
        "proxy_port": PROXY_PORT,
        "children": {},
    }
    for child in children:
        data["children"][child.name] = {
            "pid": child.proc.pid if child.proc else None,
            "alive": child.alive(),
            "restarts": child.restarts,
            "failures": child.failures,
            "given_up": child.given_up,
        }
    try:
        STATE_FILE.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    except OSError:
        pass


def ensure_runtime_modules():
    """Self-heal the venv after an install/upgrade drops optional runtime deps.

    The fnOS installer rebuilds the venv; its own "missing modules" step is
    best-effort and has silently produced a venv without aiohttp (gateway API
    server then fails to bind 8643 and the WebUI shows a 500). Check and repair
    on every supervisor start instead of trusting the installer.
    """
    py = VENV_BIN / "python3"
    wanted = (
        ("aiohttp", "aiohttp"),
        ("cryptography", "cryptography"),
        ("psutil", "psutil"),
        ("docx", "python-docx"),
        ("openpyxl", "openpyxl"),
        ("pptx", "python-pptx"),
    )
    missing = []
    for mod, pkg in wanted:
        if subprocess.run([str(py), "-c", "import " + mod], capture_output=True).returncode != 0:
            missing.append(pkg)
    if not missing:
        return
    log("installing missing runtime modules: {}".format(" ".join(missing)))
    wrote_restart = False
    try:
        proc = subprocess.run(
            [str(py), "-m", "pip", "install", "--disable-pip-version-check", "-q",
             "-i", "https://mirrors.aliyun.com/pypi/simple", *missing],
            capture_output=True, text=True, timeout=180,
        )
        if proc.returncode != 0:
            tail = (proc.stderr or proc.stdout or "")[-300:]
            log("pip install failed: {}".format(tail.replace("\n", " ")))
    except subprocess.TimeoutExpired:
        log("pip install timed out")
    still = [m for m, _ in wanted
             if subprocess.run([str(py), "-c", "import " + m], capture_output=True).returncode != 0]
    if still:
        log("WARNING: runtime modules still missing: {}".format(", ".join(still)))
    else:
        log("runtime modules ok")
        wrote_restart = True
    return wrote_restart


def ensure_runtime_modules_async():
    """Repair deps in the background so a slow pip never blocks startup."""
    import threading

    def work():
        try:
            repaired = ensure_runtime_modules()
            if repaired:
                try:
                    (VAR / "restart-request.json").write_text(
                        '{"target":"gateway"}\n', encoding="utf-8")
                except OSError:
                    pass
        except Exception as exc:  # never kill the supervisor
            log("runtime module repair error: {}".format(exc))

    threading.Thread(target=work, daemon=True).start()


def main():
    VAR.mkdir(parents=True, exist_ok=True)
    stopping = {"flag": False}

    def request_stop(signum, _frame):
        if stopping["flag"]:
            return
        stopping["flag"] = True
        log("received signal {}, shutting down".format(signum))

    signal.signal(signal.SIGTERM, request_stop)
    signal.signal(signal.SIGINT, request_stop)

    missing = [p for p in (VENV_BIN / "hermes", VENV_BIN / "python3") if not os.access(p, os.X_OK)]
    if missing:
        log("FATAL: venv binaries missing: {}".format(", ".join(str(p) for p in missing)))
        return 1

    ensure_runtime_modules_async()

    children = [Child(spec) for spec in specs()]
    by_name = {c.name: c for c in children}
    log("supervisor up: gateway {} / webui {}:{} / proxy :{}".format(
        GATEWAY_PORT, WEBUI_HOST, WEBUI_PORT, PROXY_PORT))

    # Hang watchdog: a wedged gateway keeps its PID alive but stops ticking cron
    # (see gateway_health_ok). Probe /health periodically and restart a gateway
    # that is alive but unhealthy for several consecutive probes.
    health_failures = 0
    last_health_probe = 0.0

    try:
        while not stopping["flag"]:
            requested = consume_restart_request()
            if requested:
                apply_restart(children, requested)
            for child in children:
                if child.given_up:
                    continue
                if child.alive():
                    continue

                if child.proc is not None:
                    code = child.proc.poll()
                    lived = time.monotonic() - child.started_at
                    child.proc = None
                    child.restarts += 1
                    if lived < FAST_FAIL_SECONDS:
                        child.failures += 1
                    else:
                        child.failures = 0
                    log("[{}] exited code={} after {:.0f}s (fast-fail streak {})".format(
                        child.name, code, lived, child.failures))
                    if child.failures >= MAX_FAST_FAILURES:
                        child.given_up = True
                        log("[{}] GIVEN UP after {} fast failures - see {}".format(
                            child.name, child.failures, child.spec["log"]))
                        continue
                    time.sleep(BACKOFF[min(max(child.failures - 1, 0), len(BACKOFF) - 1)])

                if stopping["flag"]:
                    break

                wait_for = child.spec.get("wait_for")
                if wait_for:
                    deadline = time.monotonic() + 60
                    while time.monotonic() < deadline and not stopping["flag"]:
                        parent = by_name.get(wait_for)
                        if parent is not None and parent.alive():
                            break
                        time.sleep(1)
                    else:
                        log("[{}] skipped: {} never came up".format(child.name, wait_for))
                        continue

                try:
                    child.start()
                except Exception as exc:  # spawn failure must not kill the supervisor
                    child.proc = None
                    child.failures += 1
                    log("[{}] spawn failed: {}".format(child.name, exc))
                    if child.failures >= MAX_FAST_FAILURES:
                        child.given_up = True
                        log("[{}] GIVEN UP after {} spawn failures".format(child.name, child.failures))

            log("tick: " + ", ".join("%s=%s" % (c.name, "up" if c.alive() else "down") for c in children))
            write_state(children, stopping["flag"])

            # Hang watchdog (see gateway_health_ok): alive but unhealthy => restart.
            now = time.monotonic()
            gateway = by_name.get("gateway")
            if gateway is not None and gateway.alive() and now - last_health_probe >= 30:
                last_health_probe = now
                if gateway_health_ok(GATEWAY_PORT):
                    if health_failures:
                        log("[gateway] health recovered after {} failed probe(s)".format(health_failures))
                    health_failures = 0
                else:
                    health_failures += 1
                    log("[gateway] health probe failed ({}x)".format(health_failures))
                    # 3 consecutive failures (~90s) = wedged, not booting.
                    if health_failures >= 3 and (now - gateway.started_at) > 120:
                        log("[gateway] unhealthy while alive -> restarting (cron ticker likely frozen)")
                        gateway.stop(grace=8.0)
                        gateway.proc = None
                        gateway.failures = 0
                        gateway.given_up = False
                        gateway.restarts += 1
                        health_failures = 0

            time.sleep(2)
    finally:
        for child in reversed(children):
            child.stop()
        write_state(children, True)
        log("supervisor down")
    return 0


if __name__ == "__main__":
    sys.exit(main())
