#!/usr/bin/env python3
"""Public entry proxy for the fnOS app: 0.0.0.0:PROXY_PORT -> 127.0.0.1:WEBUI_PORT.

Why it exists: hermes-webui binds loopback only and refuses framing by default.
fnOS needs one LAN-facing port for the micro-app iframe, so this sits in front and

  * rewrites Host to the upstream authority and records the original in
    X-Forwarded-Host / X-Forwarded-For (webui's same-origin check compares Origin
    with Host, so both must agree on the public name),
  * strips any client-supplied Remote-User so a LAN client cannot spoof the
    trusted-auth identity webui would accept when it is enabled,
  * injects Remote-User only when TRUST_AUTH_HEADER names it AND
    TRUST_AUTH_VALUE is configured (i.e. an authenticated upstream is in charge),
  * relays bytes verbatim after the first request head, which keeps SSE streams
    and the terminal WebSocket working without any protocol glue.

Only the first request head of a connection is rewritten; keep-alive requests
reuse the already-forwarded byte stream. That is deliberate: it keeps the data
path byte-transparent, which is what SSE/WS need.
"""

import asyncio
import gzip
import os
import sys

PROXY_PORT = int(os.environ.get("PROXY_PORT", "8671"))
WEBUI_PORT = int(os.environ.get("WEBUI_PORT", "8788"))
UPSTREAM = "127.0.0.1", WEBUI_PORT
TRUST_HEADER = os.environ.get("TRUST_AUTH_HEADER", "").strip()
TRUST_VALUE = os.environ.get("TRUST_AUTH_VALUE", "").strip()
MAX_HEAD = 64 * 1024

# fnOS "micro app" gateway: the desktop/mobile app talks to <app>/app.sock and
# reverse-proxies it under /app/<appname>/. Serving the same handler on a Unix
# socket means the iOS app does not need a direct LAN port (which it cannot
# reach through FN Connect / HTTPS remote access).
APP_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SOCKET_PATH = os.environ.get("APP_SOCKET", os.path.join(APP_ROOT, "app.sock"))

HOP = {
    b"remote-user",
    b"x-forwarded-user",
    b"x-forwarded-for",
    b"x-forwarded-host",
    b"x-forwarded-proto",
    b"x-real-ip",
}


def log(msg):
    print("[proxy] " + msg, flush=True)


def rewrite_head(head: bytes, peer: str) -> bytes:
    lines = head.split(b"\r\n")
    if not lines:
        return head
    request_line = lines[0]
    kept = []
    host_value = b""
    for line in lines[1:]:
        if not line:
            continue
        name, _, value = line.partition(b":")
        if name.strip().lower() in HOP:
            continue
        if name.strip().lower() == b"host":
            # Keep the browser-visible authority. The WebUI compares Origin
            # with Host for state-changing requests; rewriting this to the
            # loopback upstream (or to an empty string) makes every POST fail
            # with "Cross-origin mismatch - check reverse proxy headers".
            host_value = value.strip()
            kept.append(b"Host: " + host_value)
            continue
        kept.append(line)
    forwarded = "X-Forwarded-For: " + peer
    if host_value:
        forwarded += "\r\nX-Forwarded-Host: " + host_value.decode("latin-1")
    forwarded += "\r\nX-Forwarded-Proto: http"
    if TRUST_HEADER and TRUST_VALUE:
        forwarded += "\r\n" + TRUST_HEADER + ": " + TRUST_VALUE
    out = [request_line] + kept + [forwarded.encode("latin-1")]
    return b"\r\n".join(out) + b"\r\n\r\n"


def tweak_response_head(resp_head: bytes, target: str) -> bytes:
    """Long-cache versioned static assets (only when ?v= is a real version)."""
    if not target.startswith("/static/"):
        return resp_head
    query = target.split("?", 1)[1] if "?" in target else ""
    if "v=" not in query or "v=unknown" in query:
        return resp_head
    lines = resp_head.split(b"\r\n")
    out = [lines[0]]
    for line in lines[1:]:
        if not line:
            continue
        name, _, _value = line.partition(b":")
        if name.strip().lower() == b"cache-control":
            out.append(b"Cache-Control: public, max-age=604800, immutable")
        else:
            out.append(line)
    return b"\r\n".join(out) + b"\r\n\r\n"


async def pipe(reader, writer, label):
    try:
        while True:
            chunk = await reader.read(65536)
            if not chunk:
                break
            writer.write(chunk)
            await writer.drain()
    except (ConnectionResetError, BrokenPipeError, asyncio.CancelledError):
        pass
    finally:
        try:
            writer.close()
        except Exception:
            pass
        _ = label


async def handle(client_reader, client_writer):
    peer = client_writer.get_extra_info("peername")
    peer_ip = peer[0] if peer else "unknown"
    try:
        head = await asyncio.wait_for(client_reader.readuntil(b"\r\n\r\n"), timeout=30)
    except (asyncio.IncompleteReadError, asyncio.TimeoutError):
        client_writer.close()
        return
    if len(head) > MAX_HEAD:
        client_writer.close()
        return

    # Diagnostic: log top-level page hits (path, original scheme, UA). Useful
    # when the fnOS mobile WebView shows a blank page but LAN browsers work.
    try:
        text = head.split(b"\r\n\r\n")[0].decode("latin-1", "replace")
        lines = text.split("\r\n")
        target = lines[0].split(" ")[1] if " " in lines[0] else ""
        if target in ("/", "/login") or target.startswith("/login?"):
            ua = xfp = ""
            for line in lines[1:]:
                name, _, value = line.partition(":")
                if name.strip().lower() == "user-agent":
                    ua = value.strip()
                elif name.strip().lower() == "x-forwarded-proto":
                    xfp = value.strip()
            log("REQ {} scheme={} ua={}".format(target, xfp or "-", ua[:70]))
    except Exception:
        pass

    rest = b""
    if len(head) > MAX_HEAD:
        rest = head[MAX_HEAD:]
        head = head[:MAX_HEAD]

    req_text = head.split(b"\r\n\r\n")[0].decode("latin-1", "replace")
    req_lines = req_text.split("\r\n")
    req_parts = req_lines[0].split(" ")
    method = req_parts[0] if req_parts else "GET"
    target = req_parts[1] if len(req_parts) > 1 else "/"
    req_headers = {}
    for line in req_lines[1:]:
        name, _, value = line.partition(":")
        req_headers[name.strip().lower()] = value.strip()
    accept_gzip = "gzip" in req_headers.get("accept-encoding", "").lower()

    try:
        up_reader, up_writer = await asyncio.open_connection(*UPSTREAM)
    except OSError as exc:
        log("upstream connect failed: {}".format(exc))
        client_writer.write(b"HTTP/1.1 502 Bad Gateway\r\nContent-Length: 12\r\n\r\nupstream 502")
        await client_writer.drain()
        client_writer.close()
        return

    up_writer.write(rewrite_head(head, peer_ip) + rest)
    await up_writer.drain()
    # Start forwarding the request body immediately: waiting for the response
    # before reading a POST body deadlocks (upstream waits for Content-Length).
    forward = asyncio.ensure_future(pipe(client_reader, up_writer, "c->u"))

    try:
        resp_head = await asyncio.wait_for(up_reader.readuntil(b"\r\n\r\n"), timeout=60)
    except (asyncio.IncompleteReadError, asyncio.TimeoutError):
        forward.cancel()
        client_writer.close()
        up_writer.close()
        return

    rlines = resp_head.split(b"\r\n")
    rheaders = {}
    for line in rlines[1:]:
        if not line:
            continue
        name, _, value = line.partition(b":")
        rheaders[name.strip().lower()] = value.strip()

    ctype = rheaders.get(b"content-type", b"").lower()
    clen_raw = rheaders.get(b"content-length", b"")
    # OFF by default: closing the client connection after a compressed body
    # broke keep-alive/pipelining in WebKit (stalls + retries, slower than
    # plain HTTP on a LAN). Re-enable only with a keep-alive aware design.
    gzip_enabled = os.environ.get("PROXY_GZIP", "1") == "1"
    compressible = (
        gzip_enabled
        and method == "GET"
        and accept_gzip
        and not rheaders.get(b"content-encoding")
        and not rheaders.get(b"upgrade")
        and b"event-stream" not in ctype
        and clen_raw.isdigit()
        and 512 < int(clen_raw) <= 4 * 1024 * 1024
        and any(t in ctype for t in (b"text/", b"javascript", b"json", b"xml", b"svg"))
    )

    if compressible:
        try:
            body = await asyncio.wait_for(up_reader.readexactly(int(clen_raw)), timeout=60)
        except (asyncio.IncompleteReadError, asyncio.TimeoutError):
            client_writer.close()
            up_writer.close()
            return
        gz = gzip.compress(body, 5)
        out = [rlines[0]]
        for line in rlines[1:]:
            if not line:
                continue
            name, _, _value = line.partition(b":")
            if name.strip().lower() in (
                b"content-length", b"content-encoding", b"transfer-encoding", b"connection"
            ):
                continue
            out.append(line)
        out.append(b"Content-Encoding: gzip")
        out.append(b"Content-Length: " + str(len(gz)).encode())
        out.append(b"Vary: Accept-Encoding")
        out.append(b"Connection: close")
        client_writer.write(b"\r\n".join(out) + b"\r\n\r\n" + gz)
        await client_writer.drain()
        forward.cancel()
        client_writer.close()
        up_writer.close()
        return

    client_writer.write(tweak_response_head(resp_head, target))
    await client_writer.drain()

    await pipe(up_reader, client_writer, "u->c")
    forward.cancel()


async def main():
    servers = []
    tcp = await asyncio.start_server(handle, "0.0.0.0", PROXY_PORT, backlog=128)
    servers.append(tcp)
    log("listening on 0.0.0.0:{} -> 127.0.0.1:{} (trusted header: {})".format(
        PROXY_PORT, WEBUI_PORT, TRUST_HEADER or "off"))

    if SOCKET_PATH:
        try:
            if os.path.exists(SOCKET_PATH):
                os.unlink(SOCKET_PATH)
            unix = await asyncio.start_unix_server(handle, path=SOCKET_PATH, backlog=128)
            os.chmod(SOCKET_PATH, 0o660)
            servers.append(unix)
            log("listening on unix:{} (fnOS micro-app gateway)".format(SOCKET_PATH))
        except OSError as exc:
            log("unix socket unavailable ({}): {}".format(SOCKET_PATH, exc))

    await asyncio.gather(*(s.serve_forever() for s in servers))


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        sys.exit(0)
