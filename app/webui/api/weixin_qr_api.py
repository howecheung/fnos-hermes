"""Weixin QR login helpers for the channels panel.

The adapter (plugins/platforms/weixin) already implements the iLink QR flow for
the CLI. These handlers expose the same two endpoints over HTTP so the panel can
show a QR image and poll until the user confirms on their phone.
"""

import base64
import io
import json
import urllib.parse
import urllib.request

ILINK_BASE = "https://ilinkai.weixin.qq.com"
ILINK_HEADERS = {"iLink-App-Id": "bot", "iLink-App-ClientVersion": str((2 << 16) | (2 << 8) | 0)}


def _ilink_get(path: str) -> dict:
    req = urllib.request.Request(ILINK_BASE + path, headers=ILINK_HEADERS)
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _qr_png_b64(data: str) -> str:
    try:
        import qrcode

        img = qrcode.QRCode(box_size=6, border=2)
        img.add_data(data)
        img.make(fit=True)
        buf = io.BytesIO()
        img.make_image(fill_color="black", back_color="white").save(buf, format="PNG")
        return base64.b64encode(buf.getvalue()).decode("ascii")
    except Exception:
        return ""


def handle_weixin_qr(handler, parsed) -> bool:
    try:
        data = _ilink_get("/ilink/bot/get_bot_qrcode?bot_type=3")
        qrcode_value = str(data.get("qrcode") or "")
        qr_url = str(data.get("qrcode_img_content") or "")
        if not qrcode_value:
            raise RuntimeError("iLink did not return a qrcode")
        payload = {
            "ok": True,
            "qrcode": qrcode_value,
            "url": qr_url,
            "image": _qr_png_b64(qr_url or qrcode_value),
        }
        status = 200
    except Exception as exc:  # noqa: BLE001
        payload = {"ok": False, "error": str(exc)}
        status = 502
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    handler.send_response(status)
    handler.send_header("Content-Type", "application/json; charset=utf-8")
    handler.send_header("Cache-Control", "no-store")
    handler.send_header("Content-Length", str(len(body)))
    handler.end_headers()
    handler.wfile.write(body)
    return True


def handle_weixin_qr_status(handler, parsed) -> bool:
    from urllib.parse import parse_qs

    query = parse_qs(parsed.query or "")
    qrcode_value = (query.get("qrcode") or [""])[0]
    payload: dict
    try:
        if not qrcode_value:
            raise ValueError("missing qrcode")
        data = _ilink_get("/ilink/bot/get_qrcode_status?qrcode=" + urllib.parse.quote(qrcode_value))
        state = str(data.get("status") or "wait")
        payload = {"ok": True, "status": state}
        if state == "confirmed":
            account_id = str(data.get("ilink_bot_id") or "")
            token = str(data.get("bot_token") or "")
            base_url = str(data.get("baseurl") or ILINK_BASE)
            if account_id and token:
                from api.channels_api import save

                user_id = str(data.get("ilink_user_id") or "")
                env = {
                    "WEIXIN_ACCOUNT_ID": account_id,
                    "WEIXIN_TOKEN": token,
                    "WEIXIN_BASE_URL": base_url,
                }
                if user_id:
                    env["WEIXIN_HOME_CHANNEL"] = user_id
                    env["WEIXIN_ALLOWED_USERS"] = user_id
                save({"name": "weixin", "enabled": True, "env": env})
                payload["account_id"] = account_id
                payload["saved"] = True
        status = 200
    except Exception as exc:  # noqa: BLE001
        payload = {"ok": False, "error": str(exc)}
        status = 502
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    handler.send_response(status)
    handler.send_header("Content-Type", "application/json; charset=utf-8")
    handler.send_header("Content-Length", str(len(body)))
    handler.end_headers()
    handler.wfile.write(body)
    return True
