import asyncio
import html
import json
from typing import Optional
from urllib.parse import parse_qs, urlparse


MAX_BODY_BYTES = 16 * 1024


class WifiPortalServer:
    """Lightweight stdlib asyncio HTTP portal for configuring Raspberry Pi Wi-Fi."""

    def __init__(self, wifi_manager, host: str = "0.0.0.0", port: int = 8080):
        self.wifi = wifi_manager
        self.host = host
        self.port = port
        self.bound_port: Optional[int] = None
        self._server: Optional[asyncio.AbstractServer] = None
        self._bg_tasks: set[asyncio.Task] = set()

    async def start(self):
        if self._server is not None:
            return
        self._server = await asyncio.start_server(self._handle_client, self.host, self.port)
        sockets = self._server.sockets or []
        if sockets:
            self.bound_port = sockets[0].getsockname()[1]
        else:
            self.bound_port = self.port
        print(f"[WiFiPortal] Listening on http://{self.host}:{self.bound_port}")

    async def stop(self):
        current = asyncio.current_task()
        for task in list(self._bg_tasks):
            if task is not current and not task.done():
                task.cancel()
        self._bg_tasks = {t for t in self._bg_tasks if t is current}

        if self._server is not None:
            self._server.close()
            try:
                await self._server.wait_closed()
            except Exception:
                pass
            self._server = None
            self.bound_port = None
            print("[WiFiPortal] Stopped.")

    def _schedule_bg(self, coro):
        task = asyncio.create_task(coro)
        self._bg_tasks.add(task)
        task.add_done_callback(self._bg_tasks.discard)
        return task

    async def _delayed_connect(self, ssid: str):
        try:
            await asyncio.sleep(1.5)
            await self.wifi.connect_to_network(ssid, password=None, fallback_to_hotspot=True)
        except Exception as e:
            print(f"[WiFiPortal] Delayed connect error for '{ssid}': {e}")

    async def _delayed_stop(self):
        try:
            await asyncio.sleep(1.0)
            await self.wifi.stop_hotspot(reconnect=True)
        except Exception as e:
            print(f"[WiFiPortal] Delayed stop error: {e}")

    async def _handle_client(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter):
        try:
            request_line_b = await asyncio.wait_for(reader.readline(), timeout=10.0)
            if not request_line_b:
                return
            request_line = request_line_b.decode("latin1", errors="replace").strip()
            parts = request_line.split(" ")
            if len(parts) < 2:
                await self._send_response(writer, 400, "Bad Request", "text/plain; charset=utf-8", b"Bad Request")
                return

            method = parts[0].upper()
            raw_target = parts[1]
            parsed_url = urlparse(raw_target)
            path = parsed_url.path or "/"

            headers: dict[str, str] = {}
            while True:
                line_b = await asyncio.wait_for(reader.readline(), timeout=10.0)
                if not line_b or line_b in (b"\r\n", b"\n"):
                    break
                line = line_b.decode("latin1", errors="replace").rstrip("\r\n")
                if ":" in line:
                    k, v = line.split(":", 1)
                    headers[k.strip().lower()] = v.strip()

            content_length = 0
            if "content-length" in headers:
                try:
                    content_length = int(headers["content-length"])
                except ValueError:
                    await self._send_response(writer, 400, "Bad Request", "text/plain; charset=utf-8", b"Invalid Content-Length")
                    return
                if content_length < 0:
                    await self._send_response(writer, 400, "Bad Request", "text/plain; charset=utf-8", b"Invalid Content-Length")
                    return
                if content_length > MAX_BODY_BYTES:
                    await self._send_response(
                        writer, 413, "Payload Too Large", "text/plain; charset=utf-8", b"Payload Too Large"
                    )
                    return

            body_bytes = b""
            if content_length > 0:
                body_bytes = await asyncio.wait_for(reader.readexactly(content_length), timeout=10.0)

            await self._dispatch(writer, method, path, headers, body_bytes)
        except asyncio.IncompleteReadError:
            await self._send_response(writer, 400, "Bad Request", "text/plain; charset=utf-8", b"Incomplete Request")
        except asyncio.TimeoutError:
            pass
        except Exception as e:
            print(f"[WiFiPortal] Request error: {e}")
            try:
                await self._send_response(
                    writer, 500, "Internal Server Error", "text/plain; charset=utf-8", b"Internal Server Error"
                )
            except Exception:
                pass
        finally:
            try:
                writer.close()
                await writer.wait_closed()
            except Exception:
                pass

    async def _dispatch(self, writer, method: str, path: str, headers: dict[str, str], body_bytes: bytes):
        if method == "GET":
            if path == "/":
                page = self._render_index_html().encode("utf-8")
                await self._send_response(writer, 200, "OK", "text/html; charset=utf-8", page)
                return
            if path == "/api/status":
                payload = json.dumps(self._build_status_payload(), ensure_ascii=False).encode("utf-8")
                await self._send_response(writer, 200, "OK", "application/json; charset=utf-8", payload)
                return
            # Captive portal detection probes (/hotspot-detect.html, /generate_204, etc.)
            await self._send_redirect(writer, 302, "Found", "/")
            return

        if method == "POST":
            data, is_json = self._parse_body(headers, body_bytes)
            if data is None:
                await self._send_response(writer, 400, "Bad Request", "text/plain; charset=utf-8", b"Malformed body")
                return

            if path == "/connect":
                await self._handle_connect(writer, data, is_json)
                return
            if path == "/switch":
                await self._handle_switch(writer, data, is_json)
                return
            if path == "/forget":
                await self._handle_forget(writer, data, is_json)
                return
            if path == "/stop":
                await self._handle_stop(writer, is_json)
                return

            await self._send_response(writer, 404, "Not Found", "text/plain; charset=utf-8", b"Not Found")
            return

        await self._send_response(writer, 405, "Method Not Allowed", "text/plain; charset=utf-8", b"Method Not Allowed")

    def _parse_body(self, headers: dict[str, str], body_bytes: bytes) -> tuple[Optional[dict], bool]:
        if not body_bytes:
            return {}, False
        ctype = headers.get("content-type", "").lower()
        text = body_bytes.decode("utf-8", errors="replace")
        if "application/json" in ctype:
            try:
                parsed = json.loads(text)
                if not isinstance(parsed, dict):
                    return None, True
                return parsed, True
            except json.JSONDecodeError:
                return None, True

        parsed_qs = parse_qs(text, keep_blank_values=True)
        flat = {k: v[-1] if v else "" for k, v in parsed_qs.items()}
        return flat, False

    def _is_truthy(self, val) -> bool:
        if isinstance(val, bool):
            return val
        if isinstance(val, (int, float)):
            return val != 0
        if isinstance(val, str):
            return val.strip().lower() in ("1", "true", "yes", "on")
        return False

    async def _handle_connect(self, writer, data: dict, is_json: bool):
        ssid = str(data.get("ssid", "")).strip()
        password = str(data.get("password", ""))
        connect_now = self._is_truthy(data.get("connect_now", ""))

        ok, msg = await self.wifi.save_network(ssid, password)
        if not ok:
            if is_json:
                payload = json.dumps({"ok": False, "error": msg}, ensure_ascii=False).encode("utf-8")
                await self._send_response(writer, 400, "Bad Request", "application/json; charset=utf-8", payload)
            else:
                await self._send_redirect(writer, 303, "See Other", "/")
            return

        if not connect_now:
            if is_json:
                payload = json.dumps({"ok": True, "message": msg, "connected": False}, ensure_ascii=False).encode("utf-8")
                await self._send_response(writer, 200, "OK", "application/json; charset=utf-8", payload)
            else:
                await self._send_redirect(writer, 303, "See Other", "/")
            return

        if is_json:
            payload = json.dumps(
                {"ok": True, "message": f"Verbinde mit '{ssid}'…", "connecting": True},
                ensure_ascii=False,
            ).encode("utf-8")
            await self._send_response(writer, 200, "OK", "application/json; charset=utf-8", payload)
        else:
            body = self._render_action_html(
                title="Verbindung wird hergestellt…",
                message=(
                    f"Der Raspberry Pi speichert <strong>{html.escape(ssid)}</strong>, "
                    "beendet jetzt den Setup-Hotspot und verbindet sich mit dem neuen WLAN.<br><br>"
                    "Du kannst dieses Fenster schließen. Die neue IP-Adresse wird über den Lautsprecher "
                    "angesagt und auf dem Stream Deck angezeigt."
                ),
            ).encode("utf-8")
            await self._send_response(writer, 200, "OK", "text/html; charset=utf-8", body)

        self._schedule_bg(self._delayed_connect(ssid))

    async def _handle_switch(self, writer, data: dict, is_json: bool):
        con_name = str(data.get("con_name", "")).strip()
        if not con_name or con_name == self.wifi.hotspot_ssid:
            msg = "Ungültiges WLAN-Profil ausgewählt."
            self.wifi.last_error = msg
            if is_json:
                payload = json.dumps({"ok": False, "error": msg}, ensure_ascii=False).encode("utf-8")
                await self._send_response(writer, 400, "Bad Request", "application/json; charset=utf-8", payload)
            else:
                await self._send_redirect(writer, 303, "See Other", "/")
            return

        if is_json:
            payload = json.dumps({"ok": True, "message": f"Wechsle zu '{con_name}'…"}, ensure_ascii=False).encode("utf-8")
            await self._send_response(writer, 200, "OK", "application/json; charset=utf-8", payload)
        else:
            body = self._render_action_html(
                title="WLAN wird gewechselt…",
                message=(
                    f"Der Raspberry Pi beendet jetzt den Setup-Hotspot und verbindet sich mit "
                    f"<strong>{html.escape(con_name)}</strong>."
                ),
            ).encode("utf-8")
            await self._send_response(writer, 200, "OK", "text/html; charset=utf-8", body)

        self._schedule_bg(self._delayed_connect(con_name))

    async def _handle_forget(self, writer, data: dict, is_json: bool):
        con_name = str(data.get("con_name", "")).strip()
        ok, msg = await self.wifi.delete_network(con_name)
        if is_json:
            status = 200 if ok else 400
            reason = "OK" if ok else "Bad Request"
            payload = json.dumps({"ok": ok, "message": msg}, ensure_ascii=False).encode("utf-8")
            await self._send_response(writer, status, reason, "application/json; charset=utf-8", payload)
            return
        await self._send_redirect(writer, 303, "See Other", "/")

    async def _handle_stop(self, writer, is_json: bool):
        if is_json:
            payload = json.dumps({"ok": True, "message": "Hotspot wird beendet…"}, ensure_ascii=False).encode("utf-8")
            await self._send_response(writer, 200, "OK", "application/json; charset=utf-8", payload)
        else:
            body = self._render_action_html(
                title="Hotspot beendet",
                message="Der Setup-Hotspot wird jetzt beendet und der Pi kehrt in den normalen WLAN-Modus zurück.",
            ).encode("utf-8")
            await self._send_response(writer, 200, "OK", "text/html; charset=utf-8", body)
        self._schedule_bg(self._delayed_stop())

    def _build_status_payload(self) -> dict:
        return {
            "hotspot_active": self.wifi.hotspot_active,
            "hotspot_ssid": self.wifi.hotspot_ssid,
            "hotspot_ip": self.wifi.hotspot_ip,
            "remaining_seconds": self.wifi.get_hotspot_remaining_seconds(),
            "current_ssid": self.wifi.current_ssid,
            "current_ip": self.wifi.current_ip,
            "scanned_networks": self.wifi.scanned_networks,
            "saved_networks": self.wifi.saved_networks,
            "last_error": self.wifi.last_error,
            "last_success": self.wifi.last_success,
        }

    async def _send_redirect(self, writer, code: int, reason: str, location: str):
        header = (
            f"HTTP/1.1 {code} {reason}\r\n"
            f"Location: {location}\r\n"
            "Content-Length: 0\r\n"
            "Cache-Control: no-store\r\n"
            "Connection: close\r\n\r\n"
        ).encode("latin1")
        writer.write(header)
        await writer.drain()

    async def _send_response(self, writer, code: int, reason: str, content_type: str, body: bytes):
        header = (
            f"HTTP/1.1 {code} {reason}\r\n"
            f"Content-Type: {content_type}\r\n"
            f"Content-Length: {len(body)}\r\n"
            "Cache-Control: no-store\r\n"
            "Connection: close\r\n\r\n"
        ).encode("latin1")
        writer.write(header + body)
        await writer.drain()

    def _render_base_styles(self) -> str:
        return """
        <style>
          :root {
            --bg: #14161e;
            --card: #1e2230;
            --card-border: #2d3446;
            --text: #f0f0f5;
            --muted: #a0a5b4;
            --accent: #0984e3;
            --ok: #00b894;
            --warn: #fdcb6e;
            --danger: #d63031;
          }
          * { box-sizing: border-box; }
          body {
            margin: 0;
            padding: 16px;
            background: var(--bg);
            color: var(--text);
            font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
            line-height: 1.45;
          }
          .wrap { max-width: 540px; margin: 0 auto; }
          header { margin-bottom: 16px; }
          h1 { font-size: 1.35rem; margin: 0 0 4px 0; }
          .subtitle { color: var(--muted); font-size: 0.9rem; margin: 0; }
          .card {
            background: var(--card);
            border: 1px solid var(--card-border);
            border-radius: 12px;
            padding: 16px;
            margin-bottom: 14px;
          }
          h2 { font-size: 1.05rem; margin: 0 0 12px 0; }
          .alert {
            border-radius: 10px;
            padding: 12px 14px;
            margin-bottom: 14px;
            font-size: 0.95rem;
          }
          .alert-err { background: rgba(214, 48, 49, 0.2); border: 1px solid var(--danger); color: #ffb3b3; }
          .alert-ok { background: rgba(0, 184, 148, 0.2); border: 1px solid var(--ok); color: #a7f3d0; }
          .net-list { display: flex; flex-direction: column; gap: 8px; }
          .net-item {
            display: flex;
            align-items: center;
            justify-content: space-between;
            gap: 10px;
            padding: 10px 12px;
            background: rgba(255, 255, 255, 0.03);
            border: 1px solid var(--card-border);
            border-radius: 9px;
            width: 100%;
            color: var(--text);
            text-align: left;
          }
          button.net-item { cursor: pointer; font-size: 0.98rem; }
          button.net-item:hover { border-color: var(--accent); }
          .net-meta { color: var(--muted); font-size: 0.85rem; white-space: nowrap; }
          label { display: block; font-size: 0.9rem; margin-bottom: 6px; color: var(--muted); }
          input[type="text"], input[type="password"] {
            width: 100%;
            padding: 12px;
            border-radius: 9px;
            border: 1px solid var(--card-border);
            background: #101218;
            color: var(--text);
            font-size: 1rem;
            margin-bottom: 12px;
          }
          .pw-row { display: flex; gap: 8px; align-items: stretch; margin-bottom: 12px; }
          .pw-row input { margin-bottom: 0; flex: 1; }
          .btn {
            display: inline-block;
            border: none;
            border-radius: 9px;
            padding: 12px 14px;
            font-size: 0.98rem;
            font-weight: 600;
            cursor: pointer;
            color: #fff;
            background: var(--accent);
          }
          .btn-full { width: 100%; }
          .btn-ok { background: var(--ok); color: #0b1f1a; }
          .btn-danger { background: var(--danger); }
          .btn-muted { background: #2d3446; color: var(--text); }
          .btn-sm { padding: 8px 11px; font-size: 0.85rem; }
          .check-row {
            display: flex;
            align-items: center;
            gap: 10px;
            margin: 4px 0 14px 0;
            font-size: 0.95rem;
          }
          .check-row input { width: 20px; height: 20px; margin: 0; }
          .actions { display: flex; gap: 6px; }
          .empty { color: var(--muted); font-size: 0.92rem; margin: 0; }
        </style>
        """

    def _render_index_html(self) -> str:
        alerts = []
        if self.wifi.last_error:
            alerts.append(f'<div class="alert alert-err">{html.escape(self.wifi.last_error)}</div>')
        if self.wifi.last_success:
            alerts.append(f'<div class="alert alert-ok">{html.escape(self.wifi.last_success)}</div>')

        scanned_items = []
        for net in self.wifi.scanned_networks:
            ssid = net.get("ssid", "")
            signal = net.get("signal", 0)
            sec = net.get("security") or "Offen"
            esc_ssid = html.escape(ssid)
            esc_attr = html.escape(ssid, quote=True)
            scanned_items.append(
                f'<button type="button" class="net-item" data-ssid="{esc_attr}" '
                f'onclick="selectWifi(this.dataset.ssid)">'
                f'<span>{esc_ssid}</span>'
                f'<span class="net-meta">{signal}% &middot; {html.escape(sec)}</span>'
                f"</button>"
            )
        scanned_html = (
            '<div class="net-list">' + "".join(scanned_items) + "</div>"
            if scanned_items
            else '<p class="empty">Keine WLANs im Scan gefunden. Du kannst die SSID unten manuell eingeben.</p>'
        )

        saved_items = []
        for conn in self.wifi.saved_networks:
            name = conn.get("name", "")
            display_name = conn.get("display_name") or name
            esc_name = html.escape(display_name)
            esc_attr = html.escape(name, quote=True)
            badge = " (Aktiv)" if conn.get("active") else ""
            saved_items.append(
                f'<div class="net-item">'
                f'<span>{esc_name}<span class="net-meta">{badge}</span></span>'
                f'<div class="actions">'
                f'<form method="POST" action="/switch" style="margin:0">'
                f'<input type="hidden" name="con_name" value="{esc_attr}">'
                f'<button type="submit" class="btn btn-ok btn-sm">Verbinden</button>'
                f"</form>"
                f'<form method="POST" action="/forget" style="margin:0" '
                f'onsubmit="return confirm(\'Gespeichertes WLAN wirklich löschen?\')">'
                f'<input type="hidden" name="con_name" value="{esc_attr}">'
                f'<button type="submit" class="btn btn-danger btn-sm">Löschen</button>'
                f"</form>"
                f"</div>"
                f"</div>"
            )
        saved_html = (
            '<div class="net-list">' + "".join(saved_items) + "</div>"
            if saved_items
            else '<p class="empty">Noch keine weiteren WLANs gespeichert.</p>'
        )

        rem_str = html.escape(self.wifi.get_hotspot_remaining_str())
        return f"""<!DOCTYPE html>
<html lang="de">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>BotC Stream Deck &ndash; WLAN Setup</title>
  {self._render_base_styles()}
</head>
<body>
  <div class="wrap">
    <header>
      <h1>BotC Stream Deck &ndash; WLAN Setup</h1>
      <p class="subtitle">Hotspot aktiv ({html.escape(self.wifi.hotspot_ssid)}) &middot; Restzeit ca. {rem_str}</p>
    </header>

    {"".join(alerts)}

    <section class="card">
      <h2>Gefundene WLANs</h2>
      {scanned_html}
    </section>

    <section class="card">
      <h2>Neues WLAN hinzufügen</h2>
      <form method="POST" action="/connect">
        <label for="ssid">WLAN-Name (SSID)</label>
        <input id="ssid" name="ssid" type="text" required maxlength="32" placeholder="z. B. Freunde-WLAN">

        <label for="password">Passwort (leer lassen für offenes WLAN)</label>
        <div class="pw-row">
          <input id="password" name="password" type="password" maxlength="63" placeholder="Mindestens 8 Zeichen">
          <button type="button" class="btn btn-muted" onclick="togglePw()">Zeigen</button>
        </div>

        <label class="check-row">
          <input type="checkbox" name="connect_now" value="1" checked>
          <span>Sofort verbinden (beendet Hotspot)</span>
        </label>

        <button type="submit" class="btn btn-ok btn-full">WLAN speichern &amp; verbinden</button>
      </form>
    </section>

    <section class="card">
      <h2>Gespeicherte WLANs</h2>
      {saved_html}
    </section>

    <form method="POST" action="/stop">
      <button type="submit" class="btn btn-muted btn-full">Hotspot beenden &amp; normales WLAN nutzen</button>
    </form>
  </div>

  <script>
    function selectWifi(ssid) {{
      var el = document.getElementById("ssid");
      el.value = ssid;
      document.getElementById("password").focus();
    }}
    function togglePw() {{
      var pw = document.getElementById("password");
      pw.type = pw.type === "password" ? "text" : "password";
    }}
  </script>
</body>
</html>
"""

    def _render_action_html(self, title: str, message: str) -> str:
        return f"""<!DOCTYPE html>
<html lang="de">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{html.escape(title)}</title>
  {self._render_base_styles()}
</head>
<body>
  <div class="wrap">
    <section class="card">
      <h1>{html.escape(title)}</h1>
      <p>{message}</p>
    </section>
  </div>
</body>
</html>
"""
