import asyncio
from botc_deck.pages.base import BasePage
from botc_deck.render import (
    COLOR_BT_OK, COLOR_BT_WAIT, COLOR_BT_OFF, COLOR_CANCEL
)


def _truncate(text: str, max_len: int = 10) -> str:
    if not text:
        return ""
    if len(text) <= max_len:
        return text
    return text[: max_len - 1] + "…"


class WifiPage(BasePage):
    def __init__(self, app):
        super().__init__(app)
        try:
            asyncio.get_running_loop()
            asyncio.create_task(self.wifi.refresh_status())
        except RuntimeError:
            pass

    async def get_image(self, key_idx):
        self.renderer.is_night = (self.state.active_mode == "night")
        r = self.renderer
        w = self.wifi

        # ---------------- Row 0: Navigation & Actions ----------------
        if key_idx == 0:
            return r.render_button(label="Zurück", icon_name="back")

        elif key_idx == 1:
            if w.is_starting:
                return r.render_button(
                    label="Startet…",
                    sublabel="Scannt…",
                    icon_name="wifi",
                    is_active=True,
                    highlight_color=COLOR_BT_WAIT,
                    border_color=COLOR_BT_WAIT,
                )
            elif w.hotspot_active:
                return r.render_button(
                    label="Hotspot",
                    sublabel="Stoppen",
                    icon_name="wifi",
                    is_active=True,
                    highlight_color=COLOR_BT_WAIT,
                    border_color=COLOR_BT_WAIT,
                )
            elif w.last_error:
                return r.render_button(
                    label="Hotspot",
                    sublabel="Fehler!",
                    icon_name="wifi",
                    border_color=COLOR_CANCEL,
                )
            else:
                return r.render_button(
                    label="Hotspot",
                    sublabel="Starten",
                    icon_name="wifi",
                    border_color=COLOR_BT_OK,
                )

        elif key_idx == 2:
            if w.hotspot_active:
                return r.render_button(
                    label="Status",
                    sublabel="Hotspot",
                    icon_name="wifi",
                    is_active=True,
                    highlight_color=COLOR_BT_WAIT,
                )
            elif w.is_connecting:
                return r.render_button(
                    label="Status",
                    sublabel="Verbinde…",
                    icon_name="wifi",
                    is_active=True,
                    highlight_color=COLOR_BT_WAIT,
                    border_color=COLOR_BT_WAIT,
                )
            elif w.current_ssid:
                return r.render_button(
                    label="Status",
                    sublabel=_truncate(w.current_ssid, 10),
                    icon_name="wifi",
                    is_active=True,
                    highlight_color=COLOR_BT_OK,
                )
            else:
                return r.render_button(
                    label="Status",
                    sublabel="Getrennt",
                    icon_name="wifi",
                    border_color=COLOR_BT_OFF,
                )

        elif key_idx == 3:
            return r.render_button(
                label="Info",
                sublabel="Ansage",
                icon_name="status",
            )

        elif key_idx == 4:
            return r.render_button(
                label="Refresh",
                sublabel="Status",
                icon_name="reconnect",
            )

        # ---------------- Row 1: Hotspot Credentials / Active Info ----------------
        if w.hotspot_active:
            if key_idx == 5:
                return r.render_button(
                    label="WLAN",
                    sublabel=_truncate(w.hotspot_ssid, 11),
                    border_color=COLOR_BT_WAIT,
                )
            elif key_idx == 6:
                pw_sub = _truncate(w.active_hotspot_password, 11) if w.active_hotspot_password else "Offen"
                return r.render_button(
                    label="Passwort",
                    sublabel=pw_sub,
                    border_color=COLOR_BT_WAIT,
                )
            elif key_idx == 7:
                return r.render_button(
                    label="Browser",
                    sublabel=w.hotspot_ip,
                    border_color=COLOR_BT_OK,
                )
            elif key_idx == 8:
                return r.render_button(
                    label="Port",
                    sublabel=f":{w.portal_port}",
                    border_color=COLOR_BT_OK,
                )
            elif key_idx == 9:
                return r.render_button(
                    label="Restzeit",
                    sublabel=w.get_hotspot_remaining_str(),
                    border_color=COLOR_BT_WAIT,
                )
        else:
            if key_idx == 5:
                sub = _truncate(w.current_ssid, 10) if w.current_ssid else "Keins"
                return r.render_button(
                    label="Aktiv",
                    sublabel=sub,
                    icon_name="wifi",
                    is_active=bool(w.current_ssid),
                    highlight_color=COLOR_BT_OK if w.current_ssid else None,
                )
            elif key_idx == 6:
                ip_sub = _truncate(w.current_ip, 11) if w.current_ip else "Unbekannt"
                return r.render_button(
                    label="IP",
                    sublabel=ip_sub,
                    icon_name="status",
                )
            elif 7 <= key_idx <= 9:
                return r.render_button(label="")

        # ---------------- Row 2: Saved Wi-Fi Networks (Keys 10..14) ----------------
        if 10 <= key_idx <= 14:
            slot_idx = key_idx - 10
            saved = w.saved_networks[:5]
            if slot_idx < len(saved):
                net = saved[slot_idx]
                display_name = net.get("display_name") or net.get("name", "")
                is_act = bool(net.get("active")) and not w.hotspot_active
                return r.render_button(
                    label=_truncate(display_name, 10),
                    sublabel="Aktiv" if is_act else "Wechseln",
                    icon_name="wifi",
                    is_active=is_act,
                    highlight_color=COLOR_BT_OK if is_act else None,
                    border_color=COLOR_BT_OK if is_act else None,
                )
            return r.render_button(label="")

        return r.render_button(label="")

    async def on_press(self, key_idx):
        w = self.wifi

        if key_idx == 0:
            from botc_deck.pages.system import SystemPage
            await self.app.set_page(SystemPage(self.app))

        elif key_idx == 1:
            if w.is_starting:
                return
            if w.hotspot_active:
                asyncio.create_task(w.stop_hotspot(reconnect=True))
            else:
                asyncio.create_task(w.start_hotspot())

        elif key_idx == 2:
            if not self.tts:
                return
            if w.hotspot_active:
                await self.tts.speak("WLAN Setup Hotspot ist aktiv.")
            elif w.current_ssid:
                await self.tts.speak(f"Verbunden mit {w.current_ssid}.")
            else:
                await self.tts.speak("Kein WLAN verbunden.")

        elif key_idx == 3:
            if not self.tts:
                return
            if w.hotspot_active:
                ip_spoken = w.hotspot_ip.replace(".", " Punkt ")
                ssid_spoken = w.hotspot_ssid.replace("-", " ")
                if w.active_hotspot_password:
                    await self.tts.speak(
                        f"Verbinde mit WLAN {ssid_spoken}, Passwort {w.active_hotspot_password}. "
                        f"Dann im Browser {ip_spoken} Doppelpunkt {w.portal_port} öffnen."
                    )
                else:
                    await self.tts.speak(
                        f"Verbinde mit offenem WLAN {ssid_spoken}. "
                        f"Dann im Browser {ip_spoken} Doppelpunkt {w.portal_port} öffnen."
                    )
            else:
                ip = w.get_ip()
                ip_spoken = ip.replace(".", " Punkt ")
                await self.tts.speak(f"IP Adresse lautet {ip_spoken}")

        elif key_idx == 4:
            await w.refresh_status()

        elif 10 <= key_idx <= 14:
            slot_idx = key_idx - 10
            saved = w.saved_networks[:5]
            if slot_idx < len(saved) and not w.is_connecting and not w.is_starting:
                name = saved[slot_idx].get("name")
                if name:
                    asyncio.create_task(
                        w.connect_to_network(name, password=None, fallback_to_hotspot=False)
                    )
