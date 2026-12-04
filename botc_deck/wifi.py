import asyncio
import os
import re
import shutil
import socket
import subprocess
import time
from typing import Callable, Optional


def format_connection_display_name(con_name: str) -> str:
    """Strip netplan interface prefix (e.g. `netplan-wlan0-Paradies` -> `Paradies`) for UI display."""
    if not con_name:
        return ""
    stripped = re.sub(r"^netplan-[^-]+-", "", con_name)
    return stripped or con_name


def unescape_nmcli_terse_line(line: str) -> list[str]:
    """Split a colon-delimited `nmcli -t` line respecting `\\:` and `\\\\` escapes."""
    fields: list[str] = []
    current: list[str] = []
    i = 0
    n = len(line)
    while i < n:
        ch = line[i]
        if ch == "\\" and i + 1 < n:
            nxt = line[i + 1]
            if nxt in (":", "\\"):
                current.append(nxt)
                i += 2
                continue
        if ch == ":":
            fields.append("".join(current))
            current = []
        else:
            current.append(ch)
        i += 1
    fields.append("".join(current))
    return fields


def parse_nmcli_wifi_list(stdout: str, exclude_ssid: str = "") -> list[dict]:
    """Parse `nmcli -t -f SSID,SIGNAL,SECURITY,IN-USE dev wifi list` output."""
    by_ssid: dict[str, dict] = {}
    for raw_line in stdout.splitlines():
        line = raw_line.strip("\r\n")
        if not line:
            continue
        parts = unescape_nmcli_terse_line(line)
        if len(parts) < 4:
            continue
        ssid = parts[0].strip()
        if not ssid or ssid == exclude_ssid:
            continue
        try:
            signal = int(parts[1].strip()) if parts[1].strip() else 0
        except ValueError:
            signal = 0
        security = parts[2].strip()
        in_use = parts[3].strip() == "*"

        existing = by_ssid.get(ssid)
        if existing is None:
            by_ssid[ssid] = {
                "ssid": ssid,
                "signal": signal,
                "security": security,
                "in_use": in_use,
            }
        else:
            if signal > existing["signal"]:
                existing["signal"] = signal
                if security:
                    existing["security"] = security
            if in_use:
                existing["in_use"] = True

    return sorted(by_ssid.values(), key=lambda item: (-item["signal"], item["ssid"].lower()))


def parse_nmcli_saved_connections(stdout: str, exclude_name: str = "") -> list[dict]:
    """Parse `nmcli -t -f NAME,TYPE,ACTIVE connection show` output, deduplicating by display_name."""
    by_display: dict[str, dict] = {}
    for raw_line in stdout.splitlines():
        line = raw_line.strip("\r\n")
        if not line:
            continue
        parts = unescape_nmcli_terse_line(line)
        if len(parts) < 3:
            continue
        name = parts[0].strip()
        conn_type = parts[1].strip()
        active = parts[2].strip().lower() == "yes"
        if conn_type != "802-11-wireless" or not name or name == exclude_name:
            continue

        display_name = format_connection_display_name(name)
        candidate = {
            "name": name,
            "display_name": display_name,
            "active": active,
        }
        existing = by_display.get(display_name)
        if existing is None:
            by_display[display_name] = candidate
        else:
            # Prefer active profile, then non-netplan profile over netplan-*
            cand_rank = (candidate["active"], not name.startswith("netplan-"))
            exist_rank = (existing["active"], not existing["name"].startswith("netplan-"))
            if cand_rank > exist_rank:
                by_display[display_name] = candidate

    results = list(by_display.values())
    results.sort(key=lambda item: (not item["active"], item["display_name"].lower()))
    return results


def validate_wifi_credentials(ssid: str, password: str) -> tuple[bool, str]:
    """Validate Wi-Fi SSID and optional WPA2-PSK password."""
    if not isinstance(ssid, str) or not ssid.strip():
        return False, "Bitte einen WLAN-Namen (SSID) eingeben."
    if any(ord(c) < 32 or ord(c) == 127 for c in ssid):
        return False, "Der WLAN-Name enthält unzulässige Steuerzeichen."
    if len(ssid.encode("utf-8")) > 32:
        return False, "Der WLAN-Name darf maximal 32 Bytes lang sein."

    if password is None:
        password = ""
    if not isinstance(password, str):
        return False, "Ungültiges Passwortformat."
    if password != "":
        if any(ord(c) < 32 or ord(c) == 127 for c in password):
            return False, "Das Passwort enthält unzulässige Steuerzeichen."
        pw_len = len(password.encode("utf-8"))
        if pw_len < 8 or pw_len > 63:
            return False, "WLAN-Passwort muss 8 bis 63 Zeichen lang sein (oder leer für offene WLANs)."

    return True, ""


class WifiManager:
    """Manages Raspberry Pi Wi-Fi profiles and the temporary setup hotspot via nmcli."""

    def __init__(self, config, tts_engine=None, on_state_change: Optional[Callable] = None):
        self.config = config
        self.tts = tts_engine
        self.on_state_change = on_state_change

        self.hotspot_ssid = str(config.get("wifi_portal", "ssid", default="BotC-Setup"))
        self.hotspot_password = str(config.get("wifi_portal", "password", default="") or "")
        self.active_hotspot_password = self.hotspot_password
        self.portal_port = int(config.get("wifi_portal", "port", default=8080))
        self.timeout_seconds = int(config.get("wifi_portal", "timeout_seconds", default=600))
        self.interface = str(config.get("wifi_portal", "interface", default="wlan0"))
        self.hotspot_ip = "10.42.0.1"

        self.hotspot_active = False
        self.is_starting = False
        self.is_connecting = False
        self.connecting_ssid: Optional[str] = None
        self.current_ssid: Optional[str] = None
        self.current_ip = "Nicht im Netzwerk"
        self.scanned_networks: list[dict] = []
        self.saved_networks: list[dict] = []
        self.last_error: Optional[str] = None
        self.last_success: Optional[str] = None
        self.hotspot_expires_at: Optional[float] = None
        self._portal_server = None
        self._timeout_task: Optional[asyncio.Task] = None

    async def _notify(self):
        if not self.on_state_change:
            return
        try:
            res = self.on_state_change()
            if asyncio.iscoroutine(res):
                await res
        except Exception as e:
            print(f"[WiFi] State callback error: {e}")

    async def _speak(self, text: str):
        if not self.tts:
            return
        try:
            await self.tts.speak(text)
        except Exception as e:
            print(f"[WiFi] TTS error: {e}")

    async def _exec(self, cmd: list[str], timeout: float) -> tuple[int, str, str]:
        try:
            proc = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
        except FileNotFoundError as e:
            return 127, "", str(e)
        except Exception as e:
            return 1, "", str(e)

        try:
            stdout_b, stderr_b = await asyncio.wait_for(proc.communicate(), timeout=timeout)
            return (
                proc.returncode if proc.returncode is not None else 1,
                stdout_b.decode("utf-8", errors="replace"),
                stderr_b.decode("utf-8", errors="replace"),
            )
        except asyncio.TimeoutError:
            try:
                proc.kill()
                await proc.communicate()
            except Exception:
                pass
            return 124, "", f"Befehl hat Zeitlimit ({timeout}s) überschritten."

    async def _run_cmd(self, args: list[str], use_sudo: bool = True, timeout: float = 20.0) -> tuple[int, str, str]:
        is_root = hasattr(os, "geteuid") and os.geteuid() == 0
        if use_sudo and not is_root:
            rc, out, err = await self._exec(["sudo", "-n", *args], timeout=timeout)
            if rc == 0:
                return rc, out, err
            err_lower = err.lower()
            if any(marker in err_lower for marker in ("a password is required", "not allowed", "not found", "no such file")):
                return await self._exec(args, timeout=timeout)
            return rc, out, err
        return await self._exec(args, timeout=timeout)

    async def _get_interface(self) -> str:
        rc, out, _ = await self._run_cmd(["nmcli", "-t", "-f", "DEVICE,TYPE", "device"], use_sudo=False, timeout=8.0)
        if rc == 0 and out:
            wifi_devices = []
            for raw in out.splitlines():
                parts = unescape_nmcli_terse_line(raw.strip("\r\n"))
                if len(parts) >= 2 and parts[1].strip() == "wifi" and parts[0].strip():
                    wifi_devices.append(parts[0].strip())
            if self.interface in wifi_devices:
                return self.interface
            if wifi_devices:
                return wifi_devices[0]
        return self.interface

    def is_wifi_enabled(self) -> bool:
        rfkill_bin = shutil.which("rfkill") or "/usr/sbin/rfkill"
        try:
            res = subprocess.run([rfkill_bin, "list", "wifi"], capture_output=True, text=True, timeout=3)
            if "Soft blocked: yes" in res.stdout or "Hard blocked: yes" in res.stdout:
                return False
            if "Wireless LAN" in res.stdout:
                return True
        except Exception:
            pass
        try:
            res = subprocess.run(["nmcli", "radio", "wifi"], capture_output=True, text=True, timeout=3)
            if "disabled" in res.stdout.lower():
                return False
            if "enabled" in res.stdout.lower():
                return True
        except Exception:
            pass
        return True

    def get_ip(self) -> str:
        if self.hotspot_active:
            return self.hotspot_ip
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            s.settimeout(1.0)
            s.connect(("8.8.8.8", 80))
            ip = s.getsockname()[0]
            s.close()
            return ip
        except Exception:
            return "Nicht im Netzwerk"

    async def refresh_status(self):
        ssid = None
        if not self.hotspot_active:
            rc, out, _ = await self._run_cmd(
                ["nmcli", "-t", "-f", "ACTIVE,SSID", "dev", "wifi"],
                use_sudo=False,
                timeout=8.0,
            )
            if rc == 0 and out:
                for raw in out.splitlines():
                    parts = unescape_nmcli_terse_line(raw.strip("\r\n"))
                    if len(parts) >= 2 and parts[0].strip().lower() == "yes":
                        candidate = parts[1].strip()
                        if candidate and candidate != self.hotspot_ssid:
                            ssid = candidate
                            break

        saved = await self.list_saved_networks()
        if ssid is None and not self.hotspot_active:
            for item in saved:
                if item.get("active"):
                    ssid = item.get("name")
                    break

        self.current_ssid = ssid
        self.current_ip = self.get_ip()
        await self._notify()

    async def scan_networks(self) -> list[dict]:
        rc, out, err = await self._run_cmd(
            ["nmcli", "-t", "-f", "SSID,SIGNAL,SECURITY,IN-USE", "dev", "wifi", "list", "--rescan", "yes"],
            use_sudo=True,
            timeout=15.0,
        )
        if rc != 0:
            rc, out, err = await self._run_cmd(
                ["nmcli", "-t", "-f", "SSID,SIGNAL,SECURITY,IN-USE", "dev", "wifi", "list"],
                use_sudo=False,
                timeout=10.0,
            )
        if rc == 0:
            self.scanned_networks = parse_nmcli_wifi_list(out, exclude_ssid=self.hotspot_ssid)
        else:
            print(f"[WiFi] Scan failed (rc={rc}): {err.strip()}")
        return self.scanned_networks

    async def list_saved_networks(self) -> list[dict]:
        rc, out, _ = await self._run_cmd(
            ["nmcli", "-t", "-f", "NAME,TYPE,ACTIVE", "connection", "show"],
            use_sudo=False,
            timeout=8.0,
        )
        if rc == 0:
            self.saved_networks = parse_nmcli_saved_connections(out, exclude_name=self.hotspot_ssid)
        return self.saved_networks

    async def _delete_matching_profiles(self, target_name: str) -> tuple[bool, str]:
        """Delete all saved 802-11-wireless profiles matching `target_name` or its display name."""
        target_display = format_connection_display_name(target_name)
        rc, out, _ = await self._run_cmd(
            ["nmcli", "-t", "-f", "NAME,TYPE", "connection", "show"],
            use_sudo=False,
            timeout=8.0,
        )
        matches: list[str] = []
        if rc == 0 and out:
            for raw_line in out.splitlines():
                parts = unescape_nmcli_terse_line(raw_line.strip("\r\n"))
                if len(parts) < 2:
                    continue
                prof_name = parts[0].strip()
                prof_type = parts[1].strip()
                if prof_type != "802-11-wireless" or not prof_name or prof_name == self.hotspot_ssid:
                    continue
                if prof_name == target_name or format_connection_display_name(prof_name) == target_display:
                    if prof_name not in matches:
                        matches.append(prof_name)

        if target_name not in matches and target_name != self.hotspot_ssid:
            matches.append(target_name)

        deleted_any = False
        last_err = ""
        for prof in matches:
            del_rc, _, del_err = await self._run_cmd(
                ["nmcli", "connection", "delete", prof],
                use_sudo=True,
                timeout=10.0,
            )
            if del_rc == 0:
                deleted_any = True
            else:
                last_err = del_err.strip()
        return deleted_any, last_err

    async def save_network(self, ssid: str, password: str) -> tuple[bool, str]:
        ok, err_msg = validate_wifi_credentials(ssid, password)
        if not ok:
            self.last_error = err_msg
            await self._notify()
            return False, err_msg

        clean_ssid = ssid.strip()
        if clean_ssid == self.hotspot_ssid:
            msg = f"Der Name '{self.hotspot_ssid}' ist für den Setup-Hotspot reserviert."
            self.last_error = msg
            await self._notify()
            return False, msg

        # Remove any existing profile (including netplan-wlan0-<SSID>) so credentials update without duplicates
        await self._delete_matching_profiles(clean_ssid)

        iface = await self._get_interface()
        rc, _, err = await self._run_cmd(
            [
                "nmcli", "connection", "add",
                "type", "wifi",
                "ifname", iface,
                "con-name", clean_ssid,
                "ssid", clean_ssid,
                "connection.autoconnect", "yes",
            ],
            use_sudo=True,
            timeout=15.0,
        )
        if rc != 0:
            msg = f"WLAN '{clean_ssid}' konnte nicht angelegt werden: {err.strip() or 'nmcli Fehler'}"
            self.last_error = msg
            await self._notify()
            return False, msg

        if password:
            rc, _, err = await self._run_cmd(
                [
                    "nmcli", "connection", "modify", clean_ssid,
                    "wifi-sec.key-mgmt", "wpa-psk",
                    "wifi-sec.psk", password,
                ],
                use_sudo=True,
                timeout=15.0,
            )
            if rc != 0:
                await self._run_cmd(["nmcli", "connection", "delete", clean_ssid], use_sudo=True, timeout=10.0)
                msg = f"Passwort für '{clean_ssid}' konnte nicht gespeichert werden: {err.strip() or 'nmcli Fehler'}"
                self.last_error = msg
                await self._notify()
                return False, msg

        await self.list_saved_networks()
        self.last_error = None
        self.last_success = f"WLAN '{clean_ssid}' gespeichert."
        await self._notify()
        return True, self.last_success

    async def delete_network(self, con_name: str) -> tuple[bool, str]:
        name = (con_name or "").strip()
        if not name:
            return False, "Kein Profilname angegeben."
        if name == self.hotspot_ssid:
            return False, "Das Setup-Hotspot-Profil kann nicht gelöscht werden."

        deleted_any, err = await self._delete_matching_profiles(name)
        if not deleted_any:
            msg = f"Profil '{name}' konnte nicht gelöscht werden: {err or 'Fehler'}"
            self.last_error = msg
            await self._notify()
            return False, msg

        await self.list_saved_networks()
        self.last_error = None
        self.last_success = f"WLAN '{format_connection_display_name(name)}' gelöscht."
        await self._notify()
        return True, self.last_success

    async def _bring_up_hotspot_profile(self, iface: str, mode: str) -> tuple[int, str, str]:
        """Create and activate the hotspot NetworkManager profile (`wpa2_pmf_off` or `open`)."""
        await self._run_cmd(["nmcli", "connection", "delete", self.hotspot_ssid], use_sudo=True, timeout=10.0)

        rc, out, err = await self._run_cmd(
            [
                "nmcli", "connection", "add",
                "type", "wifi",
                "ifname", iface,
                "con-name", self.hotspot_ssid,
                "autoconnect", "no",
                "ssid", self.hotspot_ssid,
            ],
            use_sudo=True,
            timeout=15.0,
        )
        if rc != 0:
            return rc, out, err

        rc, out, err = await self._run_cmd(
            [
                "nmcli", "connection", "modify", self.hotspot_ssid,
                "802-11-wireless.mode", "ap",
                "802-11-wireless.band", "bg",
                "ipv4.method", "shared",
                "ipv4.addresses", f"{self.hotspot_ip}/24",
                "ipv6.method", "ignore",
            ],
            use_sudo=True,
            timeout=15.0,
        )
        if rc != 0:
            return rc, out, err

        if mode == "wpa2_pmf_off" and len(self.hotspot_password) >= 8:
            rc, out, err = await self._run_cmd(
                [
                    "nmcli", "connection", "modify", self.hotspot_ssid,
                    "wifi-sec.key-mgmt", "wpa-psk",
                    "wifi-sec.proto", "rsn",
                    "wifi-sec.pairwise", "ccmp",
                    "wifi-sec.group", "ccmp",
                    "wifi-sec.pmf", "1",
                    "wifi-sec.psk", self.hotspot_password,
                ],
                use_sudo=True,
                timeout=15.0,
            )
            if rc != 0:
                return rc, out, err

        return await self._run_cmd(
            ["nmcli", "--wait", "15", "connection", "up", self.hotspot_ssid],
            use_sudo=True,
            timeout=20.0,
        )

    async def start_hotspot(self, preserve_error: bool = False) -> tuple[bool, str]:
        if self.hotspot_active or self.is_starting:
            return True, "Hotspot läuft bereits."

        self.is_starting = True
        if not preserve_error:
            self.last_error = None
        await self._notify()

        try:
            was_enabled = self.is_wifi_enabled()
            await self._run_cmd(["rfkill", "unblock", "wifi"], use_sudo=True, timeout=8.0)
            await self._run_cmd(["nmcli", "radio", "wifi", "on"], use_sudo=True, timeout=8.0)
            if not was_enabled:
                await asyncio.sleep(1.5)

            # Crucial on Raspberry Pi 3 single-radio Wi-Fi: scan BEFORE switching wlan0 to AP mode
            await self.scan_networks()
            await self.list_saved_networks()

            iface = await self._get_interface()

            if len(self.hotspot_password) >= 8:
                self.active_hotspot_password = self.hotspot_password
                rc, _, err = await self._bring_up_hotspot_profile(iface, "wpa2_pmf_off")
                if rc != 0:
                    print(f"[WiFi] WPA2 hotspot failed ({err.strip()}); retrying as open setup hotspot...")
                    self.active_hotspot_password = ""
                    rc, _, err = await self._bring_up_hotspot_profile(iface, "open")
            else:
                self.active_hotspot_password = ""
                rc, _, err = await self._bring_up_hotspot_profile(iface, "open")

            if rc != 0:
                msg = self._format_hotspot_error(err)
                print(f"[WiFi] {msg}")
                self.last_error = msg
                if not preserve_error:
                    await self._speak("Hotspot konnte nicht gestartet werden.")
                return False, msg

            from botc_deck.wifi_portal import WifiPortalServer
            self._portal_server = WifiPortalServer(self, host="0.0.0.0", port=self.portal_port)
            await self._portal_server.start()

            self.hotspot_active = True
            self.current_ip = self.hotspot_ip
            self.hotspot_expires_at = time.monotonic() + self.timeout_seconds
            self._timeout_task = asyncio.create_task(self._hotspot_timeout_loop())
            print(
                f"[WiFi] Hotspot '{self.hotspot_ssid}' active on {self.hotspot_ip}:{self.portal_port} "
                f"(open={not bool(self.active_hotspot_password)})"
            )

            if not preserve_error:
                await self._speak(
                    f"WLAN Setup Hotspot gestartet. Verbinde mit {self.hotspot_ssid.replace('-', ' ')}."
                )
            return True, "Hotspot aktiv"
        except Exception as e:
            msg = f"Hotspot-Start fehlgeschlagen: {e}"
            print(f"[WiFi] {msg}")
            self.last_error = msg
            if not preserve_error:
                await self._speak("Hotspot konnte nicht gestartet werden.")
            return False, msg
        finally:
            self.is_starting = False
            await self._notify()

    def _format_hotspot_error(self, err: str) -> str:
        text = (err or "").strip()
        lower = text.lower()
        if any(tok in lower for tok in ("dnsmasq", "shared", "not authorized", "password", "not allowed")):
            return (
                f"Hotspot konnte nicht gestartet werden ({text}). "
                "Auf dem Pi einmalig ./deploy/setup-wifi-portal.sh ausführen."
            )
        return f"Hotspot konnte nicht gestartet werden: {text or 'Unbekannter nmcli-Fehler'}"

    async def _hotspot_timeout_loop(self):
        try:
            while self.hotspot_active:
                if self.get_hotspot_remaining_seconds() <= 0:
                    print("[WiFi] Hotspot timeout reached, stopping hotspot...")
                    await self.stop_hotspot(reconnect=True)
                    return
                await asyncio.sleep(10.0)
                if self.hotspot_active:
                    await self._notify()
        except asyncio.CancelledError:
            pass

    async def stop_hotspot(self, reconnect: bool = True) -> None:
        current = asyncio.current_task()
        if self._timeout_task and self._timeout_task is not current and not self._timeout_task.done():
            self._timeout_task.cancel()
            try:
                await self._timeout_task
            except asyncio.CancelledError:
                pass
        self._timeout_task = None

        if self._portal_server is not None:
            try:
                await self._portal_server.stop()
            except Exception as e:
                print(f"[WiFi] Portal server stop error: {e}")
            self._portal_server = None

        was_active = self.hotspot_active
        self.hotspot_active = False
        self.hotspot_expires_at = None

        if was_active:
            await self._run_cmd(["nmcli", "connection", "down", self.hotspot_ssid], use_sudo=True, timeout=10.0)

        if reconnect:
            iface = await self._get_interface()
            await self._run_cmd(["nmcli", "device", "connect", iface], use_sudo=True, timeout=15.0)
            await self.refresh_status()
        else:
            await self._notify()

    async def connect_to_network(
        self,
        ssid: str,
        password: Optional[str] = None,
        fallback_to_hotspot: bool = True,
    ) -> tuple[bool, str]:
        clean_ssid = (ssid or "").strip()
        if not clean_ssid:
            return False, "Bitte einen WLAN-Namen eingeben."

        if password is not None:
            ok, msg = await self.save_network(clean_ssid, password)
            if not ok:
                return False, msg

        was_hotspot = self.hotspot_active
        self.is_connecting = True
        self.connecting_ssid = clean_ssid
        await self._notify()

        if was_hotspot:
            await self.stop_hotspot(reconnect=False)

        rc, _, err = await self._run_cmd(
            ["nmcli", "--wait", "25", "connection", "up", clean_ssid],
            use_sudo=True,
            timeout=30.0,
        )
        if rc == 0:
            await asyncio.sleep(1.5)
            self.is_connecting = False
            self.connecting_ssid = None
            self.last_error = None
            self.last_success = f"Verbunden mit '{clean_ssid}'."
            await self.refresh_status()
            await self._speak(f"WLAN verbunden mit {clean_ssid}.")
            return True, self.last_success

        print(f"[WiFi] Connection to '{clean_ssid}' failed: {err.strip()}")
        self.is_connecting = False
        self.connecting_ssid = None
        self.last_error = f"Verbindung zu '{clean_ssid}' fehlgeschlagen. Passwort prüfen."
        await self._speak(f"Verbindung zu {clean_ssid} fehlgeschlagen.")

        if was_hotspot and fallback_to_hotspot:
            await self.start_hotspot(preserve_error=True)
        else:
            await self.refresh_status()

        return False, self.last_error

    def get_hotspot_remaining_seconds(self) -> int:
        if not self.hotspot_active or self.hotspot_expires_at is None:
            return 0
        return max(0, int(self.hotspot_expires_at - time.monotonic()))

    def get_hotspot_remaining_str(self) -> str:
        rem = self.get_hotspot_remaining_seconds()
        mins, secs = divmod(rem, 60)
        return f"{mins:02d}:{secs:02d}"
