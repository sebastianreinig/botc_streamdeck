import asyncio
import json
import sys
import unittest
from pathlib import Path
from urllib.parse import urlencode

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from botc_deck.config import Config
from botc_deck.wifi import (
    WifiManager,
    format_connection_display_name,
    parse_nmcli_saved_connections,
    parse_nmcli_wifi_list,
    unescape_nmcli_terse_line,
    validate_wifi_credentials,
)
from botc_deck.wifi_portal import WifiPortalServer


class FakeWifiManager:
    def __init__(self):
        self.hotspot_active = True
        self.hotspot_ssid = "BotC-Setup"
        self.hotspot_ip = "10.42.0.1"
        self.current_ssid = None
        self.current_ip = "10.42.0.1"
        self.last_error = None
        self.last_success = None
        self.scanned_networks = [
            {"ssid": "Heimnetz", "signal": 85, "security": "WPA2", "in_use": False},
            {"ssid": 'Cafe <script>"XSS"', "signal": 62, "security": "WPA2", "in_use": False},
        ]
        self.saved_networks = [
            {"name": "Heimnetz", "active": False},
            {"name": "Handy-Hotspot", "active": False},
        ]
        self.saved_calls = []
        self.connect_calls = []
        self.delete_calls = []
        self.stop_calls = 0

    def get_hotspot_remaining_seconds(self) -> int:
        return 542

    def get_hotspot_remaining_str(self) -> str:
        return "09:02"

    async def save_network(self, ssid: str, password: str) -> tuple[bool, str]:
        ok, err = validate_wifi_credentials(ssid, password)
        if not ok:
            self.last_error = err
            return False, err
        clean = ssid.strip()
        if clean == self.hotspot_ssid:
            self.last_error = "Reserviert"
            return False, self.last_error
        self.saved_calls.append((clean, password))
        if not any(n["name"] == clean for n in self.saved_networks):
            self.saved_networks.append({"name": clean, "active": False})
        self.last_error = None
        self.last_success = f"WLAN '{clean}' gespeichert."
        return True, self.last_success

    async def delete_network(self, con_name: str) -> tuple[bool, str]:
        name = (con_name or "").strip()
        if not name or name == self.hotspot_ssid:
            return False, "Das Setup-Hotspot-Profil kann nicht gelöscht werden."
        self.delete_calls.append(name)
        self.saved_networks = [n for n in self.saved_networks if n["name"] != name]
        self.last_error = None
        self.last_success = f"WLAN '{name}' gelöscht."
        return True, self.last_success

    async def connect_to_network(self, ssid: str, password=None, fallback_to_hotspot=True):
        self.connect_calls.append((ssid, password, fallback_to_hotspot))
        return True, f"Verbunden mit '{ssid}'."

    async def stop_hotspot(self, reconnect: bool = True):
        self.stop_calls += 1
        self.hotspot_active = False


async def http_request(port: int, method: str, path: str, body: bytes = b"", content_type: str = "") -> tuple[int, dict, bytes]:
    reader, writer = await asyncio.open_connection("127.0.0.1", port)
    try:
        headers = [
            f"{method} {path} HTTP/1.1",
            "Host: 127.0.0.1",
            "Connection: close",
        ]
        if body:
            if content_type:
                headers.append(f"Content-Type: {content_type}")
            headers.append(f"Content-Length: {len(body)}")
        raw_req = ("\r\n".join(headers) + "\r\n\r\n").encode("latin1") + body
        writer.write(raw_req)
        await writer.drain()

        raw_resp = await reader.read()
    finally:
        writer.close()
        await writer.wait_closed()

    head_b, _, resp_body = raw_resp.partition(b"\r\n\r\n")
    head_lines = head_b.decode("latin1").split("\r\n")
    status_code = int(head_lines[0].split(" ")[1])
    resp_headers = {}
    for line in head_lines[1:]:
        if ":" in line:
            k, v = line.split(":", 1)
            resp_headers[k.strip().lower()] = v.strip()
    return status_code, resp_headers, resp_body


class TestNmcliParsersAndValidation(unittest.TestCase):
    def test_unescape_terse_line(self):
        line = r"My\:Home\\Net:82:WPA2:*"
        self.assertEqual(unescape_nmcli_terse_line(line), ["My:Home\\Net", "82", "WPA2", "*"])

    def test_parse_nmcli_wifi_list_dedup_and_exclude(self):
        stdout = "\n".join([
            "BotC-Setup:99:WPA2:*",
            ":40:WPA2:",
            "Freunde:55:WPA2:",
            "Freunde:78:WPA2:*",
            r"Cafe\:Guest:63::",
        ])
        nets = parse_nmcli_wifi_list(stdout, exclude_ssid="BotC-Setup")
        self.assertEqual(len(nets), 2)
        self.assertEqual(nets[0]["ssid"], "Freunde")
        self.assertEqual(nets[0]["signal"], 78)
        self.assertTrue(nets[0]["in_use"])
        self.assertEqual(nets[1]["ssid"], "Cafe:Guest")
        self.assertEqual(nets[1]["security"], "")

    def test_parse_nmcli_saved_connections(self):
        stdout = "\n".join([
            "lo:loopback:yes",
            "BotC-Setup:802-11-wireless:yes",
            "netplan-wlan0-Paradies:802-11-wireless:no",
            "AlphaNet:802-11-wireless:yes",
            "eth0:802-3-ethernet:no",
        ])
        conns = parse_nmcli_saved_connections(stdout, exclude_name="BotC-Setup")
        self.assertEqual(
            conns,
            [
                {"name": "AlphaNet", "display_name": "AlphaNet", "active": True},
                {"name": "netplan-wlan0-Paradies", "display_name": "Paradies", "active": False},
            ],
        )
        self.assertEqual(format_connection_display_name("netplan-wlan0-Paradies"), "Paradies")

    def test_parse_nmcli_saved_connections_deduplicates_netplan(self):
        stdout = "\n".join([
            "netplan-wlan0-Paradies:802-11-wireless:no",
            "Paradies:802-11-wireless:no",
            "netplan-wlan0-Home:802-11-wireless:yes",
            "Home:802-11-wireless:no",
        ])
        conns = parse_nmcli_saved_connections(stdout, exclude_name="BotC-Setup")
        self.assertEqual(
            conns,
            [
                {"name": "netplan-wlan0-Home", "display_name": "Home", "active": True},
                {"name": "Paradies", "display_name": "Paradies", "active": False},
            ],
        )

    def test_validate_wifi_credentials(self):
        self.assertFalse(validate_wifi_credentials("", "12345678")[0])
        self.assertFalse(validate_wifi_credentials("Bad\nSSID", "12345678")[0])
        self.assertFalse(validate_wifi_credentials("A" * 33, "12345678")[0])
        self.assertTrue(validate_wifi_credentials("OpenCafe", "")[0])
        self.assertFalse(validate_wifi_credentials("Home", "short")[0])
        self.assertFalse(validate_wifi_credentials("Home", "a" * 64)[0])
        self.assertFalse(validate_wifi_credentials("Home", "1234\n5678")[0])
        self.assertTrue(validate_wifi_credentials("Home", "12345678")[0])


class TestWifiPortalServer(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.wifi = FakeWifiManager()
        self.server = WifiPortalServer(self.wifi, host="127.0.0.1", port=0)
        await self.server.start()
        self.port = self.server.bound_port

    async def asyncTearDown(self):
        await self.server.stop()

    async def test_get_index_escapes_html_and_lists_networks(self):
        code, _, body = await http_request(self.port, "GET", "/")
        text = body.decode("utf-8")
        self.assertEqual(code, 200)
        self.assertIn("Heimnetz", text)
        self.assertIn("Handy-Hotspot", text)
        self.assertNotIn('<script>"XSS"', text)
        self.assertIn("&lt;script&gt;", text)

    async def test_get_api_status(self):
        code, _, body = await http_request(self.port, "GET", "/api/status")
        self.assertEqual(code, 200)
        data = json.loads(body.decode("utf-8"))
        self.assertTrue(data["hotspot_active"])
        self.assertEqual(data["hotspot_ssid"], "BotC-Setup")
        self.assertEqual(len(data["saved_networks"]), 2)

    async def test_post_connect_save_only_redirects(self):
        form = urlencode({"ssid": "NeuesWLAN", "password": "secretpassword"}).encode("utf-8")
        code, headers, _ = await http_request(
            self.port, "POST", "/connect", body=form, content_type="application/x-www-form-urlencoded"
        )
        self.assertEqual(code, 303)
        self.assertEqual(headers.get("location"), "/")
        self.assertEqual(self.wifi.saved_calls, [("NeuesWLAN", "secretpassword")])
        self.assertEqual(self.wifi.connect_calls, [])

    async def test_post_connect_invalid_password_sets_error(self):
        form = urlencode({"ssid": "NeuesWLAN", "password": "123", "connect_now": "1"}).encode("utf-8")
        code, headers, _ = await http_request(
            self.port, "POST", "/connect", body=form, content_type="application/x-www-form-urlencoded"
        )
        self.assertEqual(code, 303)
        self.assertEqual(headers.get("location"), "/")
        self.assertIsNotNone(self.wifi.last_error)
        self.assertIn("8 bis 63", self.wifi.last_error)
        self.assertEqual(self.wifi.connect_calls, [])

    async def test_post_connect_now_returns_confirmation_and_schedules_connect(self):
        form = urlencode({"ssid": "PartyWLAN", "password": "supersecret", "connect_now": "1"}).encode("utf-8")
        code, _, body = await http_request(
            self.port, "POST", "/connect", body=form, content_type="application/x-www-form-urlencoded"
        )
        self.assertEqual(code, 200)
        self.assertIn("PartyWLAN", body.decode("utf-8"))
        self.assertEqual(self.wifi.saved_calls, [("PartyWLAN", "supersecret")])
        await asyncio.sleep(1.7)
        self.assertEqual(self.wifi.connect_calls, [("PartyWLAN", None, True)])

    async def test_post_forget_deletes_saved_and_blocks_hotspot_profile(self):
        form = urlencode({"con_name": "Handy-Hotspot"}).encode("utf-8")
        code, headers, _ = await http_request(
            self.port, "POST", "/forget", body=form, content_type="application/x-www-form-urlencoded"
        )
        self.assertEqual(code, 303)
        self.assertEqual(headers.get("location"), "/")
        self.assertEqual(self.wifi.delete_calls, ["Handy-Hotspot"])

        payload = json.dumps({"con_name": "BotC-Setup"}).encode("utf-8")
        code2, _, body2 = await http_request(
            self.port, "POST", "/forget", body=payload, content_type="application/json"
        )
        self.assertEqual(code2, 400)
        self.assertFalse(json.loads(body2.decode("utf-8"))["ok"])

    async def test_captive_portal_probe_redirects(self):
        code, headers, _ = await http_request(self.port, "GET", "/hotspot-detect.html")
        self.assertEqual(code, 302)
        self.assertEqual(headers.get("location"), "/")


class TestWifiManagerHotspot(unittest.IsolatedAsyncioTestCase):
    async def test_start_hotspot_default_open_mode(self):
        cfg = Config()
        cfg.data["wifi_portal"]["port"] = 0
        mgr = WifiManager(cfg)
        mgr.is_wifi_enabled = lambda: True

        recorded_cmds = []
        up_attempts = 0

        async def fake_run_cmd(args, use_sudo=True, timeout=20.0):
            nonlocal up_attempts
            recorded_cmds.append(list(args))
            if args[:3] == ["nmcli", "--wait", "15"] and "up" in args:
                up_attempts += 1
                return 0, "Connection successfully activated", ""
            return 0, "", ""

        mgr._run_cmd = fake_run_cmd

        ok, msg = await mgr.start_hotspot()
        try:
            self.assertTrue(ok, msg)
            self.assertTrue(mgr.hotspot_active)
            self.assertEqual(up_attempts, 1)
            self.assertEqual(mgr.active_hotspot_password, "")
            self.assertFalse(any("wifi-sec.key-mgmt" in c for c in recorded_cmds))
        finally:
            await mgr.stop_hotspot(reconnect=False)

    async def test_start_hotspot_disables_pmf_and_falls_back_to_open(self):
        cfg = Config()
        cfg.data["wifi_portal"]["password"] = "clocktower"
        cfg.data["wifi_portal"]["port"] = 0
        mgr = WifiManager(cfg)
        mgr.is_wifi_enabled = lambda: True

        recorded_cmds = []
        up_attempts = 0

        async def fake_run_cmd(args, use_sudo=True, timeout=20.0):
            nonlocal up_attempts
            recorded_cmds.append(list(args))
            if args[:3] == ["nmcli", "--wait", "15"] and "up" in args:
                up_attempts += 1
                if up_attempts == 1:
                    return 4, "", "Error: Connection activation failed: Secrets were required, but not provided."
                return 0, "Connection successfully activated", ""
            return 0, "", ""

        mgr._run_cmd = fake_run_cmd

        ok, msg = await mgr.start_hotspot()
        try:
            self.assertTrue(ok, msg)
            self.assertTrue(mgr.hotspot_active)
            # First attempt must pass wifi-sec.pmf 1 (disabled)
            pmf_cmds = [c for c in recorded_cmds if "wifi-sec.pmf" in c]
            self.assertTrue(pmf_cmds)
            idx = pmf_cmds[0].index("wifi-sec.pmf")
            self.assertEqual(pmf_cmds[0][idx + 1], "1")
            # Second attempt fell back to open mode
            self.assertEqual(up_attempts, 2)
            self.assertEqual(mgr.active_hotspot_password, "")
        finally:
            await mgr.stop_hotspot(reconnect=False)

    async def test_save_network_deletes_existing_netplan_duplicate(self):
        cfg = Config()
        mgr = WifiManager(cfg)
        recorded_cmds = []

        async def fake_run_cmd(args, use_sudo=True, timeout=20.0):
            recorded_cmds.append(list(args))
            if args[:4] == ["nmcli", "-t", "-f", "NAME,TYPE"] and args[4:] == ["connection", "show"]:
                return 0, "netplan-wlan0-Paradies:802-11-wireless\nParadies:802-11-wireless\n", ""
            if args[:4] == ["nmcli", "-t", "-f", "NAME,TYPE,ACTIVE"] and args[4:] == ["connection", "show"]:
                return 0, "Paradies:802-11-wireless:no\n", ""
            return 0, "", ""

        mgr._run_cmd = fake_run_cmd
        ok, _ = await mgr.save_network("Paradies", "supersecret")
        self.assertTrue(ok)
        deleted = [c[3] for c in recorded_cmds if c[:3] == ["nmcli", "connection", "delete"]]
        self.assertIn("netplan-wlan0-Paradies", deleted)
        self.assertIn("Paradies", deleted)

    async def test_portal_connect_now_stops_hotspot_without_self_cancel(self):
        cfg = Config()
        cfg.data["wifi_portal"]["port"] = 0
        mgr = WifiManager(cfg)
        mgr.is_wifi_enabled = lambda: True
        recorded_cmds = []

        async def fake_run_cmd(args, use_sudo=True, timeout=20.0):
            recorded_cmds.append(list(args))
            return 0, "", ""

        mgr._run_cmd = fake_run_cmd
        ok, msg = await mgr.start_hotspot()
        self.assertTrue(ok, msg)
        try:
            port = mgr._portal_server.bound_port
            form = urlencode({"ssid": "FreundeWLAN", "password": "supersecret", "connect_now": "1"}).encode("utf-8")
            code, _, _ = await http_request(
                port, "POST", "/connect", body=form, content_type="application/x-www-form-urlencoded"
            )
            self.assertEqual(code, 200)
            await asyncio.sleep(3.4)
            self.assertFalse(mgr.hotspot_active)
            self.assertIn(["nmcli", "connection", "down", "BotC-Setup"], recorded_cmds)
            self.assertIn(["nmcli", "--wait", "25", "connection", "up", "FreundeWLAN"], recorded_cmds)
        finally:
            await mgr.stop_hotspot(reconnect=False)

    async def test_portal_stop_completes_without_self_cancel(self):
        cfg = Config()
        cfg.data["wifi_portal"]["port"] = 0
        mgr = WifiManager(cfg)
        mgr.is_wifi_enabled = lambda: True
        recorded_cmds = []

        async def fake_run_cmd(args, use_sudo=True, timeout=20.0):
            recorded_cmds.append(list(args))
            return 0, "", ""

        mgr._run_cmd = fake_run_cmd
        ok, msg = await mgr.start_hotspot()
        self.assertTrue(ok, msg)
        try:
            port = mgr._portal_server.bound_port
            code, _, _ = await http_request(port, "POST", "/stop")
            self.assertEqual(code, 200)
            await asyncio.sleep(1.3)
            self.assertFalse(mgr.hotspot_active)
            self.assertIn(["nmcli", "connection", "down", "BotC-Setup"], recorded_cmds)
        finally:
            await mgr.stop_hotspot(reconnect=False)


if __name__ == "__main__":
    unittest.main()
