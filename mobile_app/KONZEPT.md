# Konzept: Mobile App – Social Deduction Gamemaster Helper

> [!NOTE]
> **Hinweis:** Dieses Dokument dient der Produkt- und Technikplanung und ersetzt keine Rechts- oder Steuerberatung. Store-Richtlinien (Apple/Google), API-Bedingungen (z. B. Spotify) sowie Musiklizenzen müssen vor der Veröffentlichung jeweils aktuell geprüft werden.

---

## ✅ Getroffene Entscheidungen (Stand 05.12.2026)

| Thema | Entscheidung |
| :--- | :--- |
| **Preismodell** | **2,99 € Einmalkauf** (kein In-App-Kauf, keine Werbung, kein Abo) |
| **Veröffentlichung** | **Gewerblich** (Einzelunternehmen mit Gewerbeanmeldung, siehe Abschnitt 6) |
| **Sprachen** | **Deutsch + Englisch** ab Version 1.0 |
| **Musik im MVP** | **Nur Glocke (lizenzfrei, mitgeliefert) + Import eigener Dateien**; keine Starter-Tracks |
| **Arbeitsname** | **„Social Deduction Game Helper“** (28 Zeichen – passt ins 30-Zeichen-Limit des App Stores) |
| **Framework** | **Flutter** (iOS & Android, Smartphone & Tablet) |

---

## 1. Ziel & Vision

Dieses Konzept beschreibt die Weiterentwicklung des bestehenden **Raspberry-Pi- + Stream-Deck-Controllers** zu einer eigenständigen, plattformübergreifenden Mobile-App für **Android und iOS** – optimiert für **Smartphones und Tablets**.

*(Hinweis zur Benennung: Im englischsprachigen Raum heißt das Genre **„Social Deduction“** – nicht „Social Detection“. Für App-Store-Auffindbarkeit und Branding sollte durchgängig „Social Deduction“ verwendet werden.)*

Die App überträgt die bewährte Ein-Klick-Steuerung am Spieltisch auf das Smartphone oder Tablet des Spielleiters:
- **Tag-/Nacht-Atmosphäre** mit sanftem Ein-/Ausblenden und **automatischem Fortsetzen an der gemerkten Track-Position** (kein ewiges Neustarten derselben ersten Sekunden).
- **Live-Countdown-Timer** (z. B. 10 / 8 / 5 / 3 Minuten) mit **sekundengenauer Anzeige direkt auf der Kachel**, Farbwarnung (`< 30 s` / `< 10 s`), automatischem Musik-Stopp und **Glockensignal** bei Ablauf sowie `±30 s` / `±1 Min` Feinsteuerung.
- **Sprachansagen** (System-TTS, z. B. für Restzeit/Status) und **Nacht-Rot-Modus** zur Schonung der Augen in abgedunkelten Runden.
- **Universell einsetzbar** für beliebige Social-Deduction- und Gruppenspiele (Werwolf, Mafia, Secret Hitler, Avalon, Blood on the Clocktower u. a.) ohne Bindung an ein einzelnes Regelwerk.

---

## 2. Name, Marke & Recht (Abgrenzung zu BotC)

**„Blood on the Clocktower“** (inkl. Kürzel/Abwandlungen im direkten Markenkontext) ist eine geschützte Marke von **The Pandemonium Institute**. Um Markenrechtsverletzungen und Store-Ablehnungen auszuschließen, muss die App vollständig eigenständig auftreten:

- **Tabus im Branding & in der App:**
  - Kein „Blood on the Clocktower“ oder „BotC“ im App-Namen, Paketnamen (`applicationId` / `bundleId`), Icon oder in Screenshots.
  - Keine geschützten Rollen-, Charakter-, Demon-/Minion- oder Script-Namen.
  - Keine Übernahme von BotC-Artworks, -Symbolen oder UI-Begriffen wie *„Grimoire“*.
  - Im Store-Text höchstens neutrale Genre-Beschreibungen (z. B. *„Ideal für Social-Deduction-Spiele wie Werwolf, Mafia oder versteckte Rollenrunden“*).
  - **Reines Spielleiter-Werkzeug bleiben:** Keine spezifischen BotC-Spielregeln, Nachtreihenfolgen oder Charakterlogiken abbilden.

### Namensvorschläge

| Arbeitsname | Store-Untertitel (Vorschlag) | Charakter / Wirkung |
| :--- | :--- | :--- |
| **Dusk & Dawn** | Spielleiter-Helfer & Timer | Kurz, einprägsam, passt direkt zu Tag/Nacht |
| **Nightfall Host** | Audio & Timer für Spielrunden | Klar auf die Gastgeber-/Spielleiter-Rolle bezogen |
| **Moderator Toolkit: Day & Night** | Social Deduction Companion | Beschreibend, gut für Store-Suche |
| **Town Crier** | Social Deduction Timer & Sound | Atmosphärisch (Glocke / Ausrufer), englisch stark |
| **Gamemaster Companion** | Timer & Musik für Gruppenrunden | Sehr generisch, auch für Nicht-Horror-Runden |

### Gewählter Arbeitsname: *Social Deduction Game Helper*
- **Schreibweise:** Empfohlen wird **„Game Helper“** (zwei Wörter) statt „Gamehelper“ – liest sich im Deutschen wie Englischen natürlicher und hilft bei der Store-Suche.
- **Vorteil:** Klar beschreibend, gute Auffindbarkeit über Suchbegriffe („Social Deduction“, „Game Helper“) und praktisch kein Risiko einer Markenrechtsverletzung gegenüber BotC.
- **Nachteil:** Rein beschreibende Begriffe sind markenrechtlich kaum als eigene Marke schützbar; andere Anbieter könnten ähnlich heißen. *Optionale Lösung:* Eine kurze Eigenmarke voranstellen, z. B. **„Dusk & Dawn – Social Deduction Game Helper“** (bzw. Store-Name „Social Deduction Game Helper“ kombiniert mit einem markanten, eigenständigen App-Icon).
- **Vorschlag Paket-ID:** `de.<nachname_oder_firma>.sdgamehelper` *(Platzhalter, abhängig von deiner Domain bzw. deinem Gewerbenamen)*.

### Pflicht-Checks vor der Namensfestlegung
1. **Markenrecherche:** DPMA (DE), EUIPO (EU) und USPTO (US) auf identische oder verwechslungsfähige Marken in Klasse 9 (Software/Apps) und 41 (Unterhaltung) prüfen.
2. **Store-Verfügbarkeit:** Exakte und ähnliche App-Namen im Apple App Store und Google Play Store suchen.
3. **Domain & Handles:** Prüfen, ob eine passende Domain (für Datenschutz/Support/Impressum nötig) frei ist.

---

## 3. Musik – Optionen & Bewertung

| Option | Technisch machbar? | Kosten (für dich) | Rechtliches / Store-Risiko | Empfehlung |
| :--- | :--- | :--- | :--- | :--- |
| **YouTube / YouTube Music** | Eingeschränkt (nur sichtbarer Embed-Player) | Keine | **Sehr hoch:** YouTube-AGB verbieten Hintergrundwiedergabe, reine Audio-Extraktion und Ausblenden des Videos; YouTube Music hat keine öffentliche API | **Nein (ausschließen)** |
| **Spotify** | Ja, über App Remote SDK / iOS SDK (steuert lokale Spotify-App; Nutzer braucht i. d. R. Premium) | Keine direkten | **Hoch / unsicher:** Spotify hat 2025 den Zugang für öffentliche Dritt-Apps (*Extended Quota Mode*) stark eingeschränkt. Exakte Positionsmerkung & Crossfade nur begrenzt steuerbar | **Optional für V3** (Policy vorher neu prüfen) |
| **Apple Music (MusicKit)** | iOS gut, Android eingeschränkt (Nutzer braucht Abo) | Apple-Dev-Account | Mittel (Abo-Zwang schließt viele Nutzer aus) | **Optional für V3** |
| **Eigene Dateien des Nutzers (Import)** | Ja, sehr gut (lokale MP3 / M4A / WAV / OGG via Dateiauswahl) | Keine | **Sehr gering:** Verantwortung für die Dateien liegt beim Nutzer | **Ja – Pflicht für MVP** |
| **Mitgelieferte lizenzfreie Musik** | Ja (direkt in der App gebündelt) | 0 € (CC0/CC-BY) oder Einmal-Buyout (~50–300 € pro Track) | **Gering bei sauberer Lizenz:** Lizenz muss App-Einbettung & kommerziellen Vertrieb ausdrücklich erlauben | **Nur Glocke im MVP**; Starter-Tracks evtl. V2 |

### Worauf bei mitgelieferter Musik / Glocke genau achten?
- **Glocke im MVP:** Ideal ist ein **CC0-Sound** (z. B. von freesound.org mit expliziter CC0-Lizenz) oder ein selbst aufgenommener Glockenton. Den Nachweis (Quelle, Lizenz, Datum) in `mobile_app/assets/LICENSES.md` dokumentieren.
- **Erlaubt:**
  - **CC0 (Public Domain):** Keine Einschränkungen, ideal.
  - **CC-BY:** Erlaubt bei korrekter Namensnennung (eigene *„Musik & Lizenzen“*-Seite in den App-Einstellungen).
  - **Auftragskomposition / Buyout:** Z. B. über Fiverr/Sounddesigner mit schriftlicher Übertragung der weltweiten, unbefristeten App-Distributionsrechte.
- **Vermeiden:**
  - **CC-BY-NC** (Non-Commercial): Verbietet kostenpflichtige Apps, In-App-Käufe und oft auch werbefinanzierte Apps.
  - **Creator-Stock-Abos** (z. B. Epidemic Sound, Artlist): Decken meist YouTube/Podcasts ab, **nicht** die Weitergabe als gebündelte Audiodatei in einer Mobile-App.
  - **Plattformen wie Pixabay, Incompetech (Kevin MacLeod), Free Music Archive:** Immer die konkrete Lizenzbedingungen des jeweiligen Tracks auf *„Bundling/Distribution in Software/Apps“* prüfen.
- **Lizenzdokumentation:** Für jeden später in die App aufgenommenen Track den Nachweis (Quelle, Autor, Lizenztyp, Datum/Screenshot, ggf. Rechnung) zentral in `mobile_app/assets/LICENSES.md` festhalten.

---

## 4. Funktionsumfang

### MVP (Version 1.0)
- **Responsives Kachel-Layout (15 Kacheln wie das Stream Deck):**
  - **Smartphone (Hochkant):** 3 × 5 Raster (oder 3 × 4 + kompakte Statusleiste), große Daumen-Ziele.
  - **Tablet (Querformat):** 5 × 3 Raster (identisch zum physischen Stream Deck).
- **Audio-Steuerung:**
  - **Tag-Musik** und **Nacht-Musik** mit Ein-/Ausblenden (*Fade*) und **Positionsspeicher** (spielt beim nächsten Wechsel genau dort weiter).
  - **Langes Drücken** auf Tag/Nacht setzt den jeweiligen Track auf `0:00` zurück.
  - **Pause / Weiter** sowie **Lautstärke** (`-5 %` / `+5 %` oder Slider in den Einstellungen).
  - **Eigene Audiodateien importieren** (Tag, Nacht, optional eigene Glocke); mitgeliefert wird nur ein **lizenzfreier Glockenton**. Beim ersten Start erscheint ein kurzer Onboarding-Hinweis: *„Wähle deine Tag- und Nachtmusik“*.
- **Timer & Glocke:**
  - Voreingestellte Timer-Kacheln (Standard: `10`, `8`, `5`, `3` Min; konfigurierbar).
  - Live-Restzeit (`MM:SS`) direkt auf der aktiven Kachel; unter `30 s` Warnfarbe (Orange), unter `10 s` Alarmfarbe (Rot).
  - Bei Ablauf (oder manuellem **Stop / Glocke**): Musik stoppt sofort und Glocke ertönt.
  - **`-30 s` / `+30 s`** (langes Drücken: `±1 Min`).
- **Spielleiter-Komfort:**
  - **Sprachansagen** via System-TTS (Status/Restzeit/Timer-Ende, abschaltbar).
  - **Nacht-Rot-Modus** (dunkles/blutrotes Theme im Nachtbetrieb, blendet im dunklen Raum nicht).
  - **Display bleibt an** (*Wakelock*, optional in den Einstellungen) + **Haptisches Feedback** beim Tastendruck.
  - **Sperrmodus (Lock):** Verhindert versehentliches Auslösen der Glocke in der Hosentasche oder beim Herumreichen.
  - **Mehrsprachigkeit (Deutsch & Englisch):** Umsetzung über `flutter_localizations` + `intl` mit ARB-Dateien (`app_de.arb` / `app_en.arb`); die TTS-Sprache folgt automatisch der gewählten App-Sprache.
- **Bluetooth-Lautsprecher:**
  - Im Gegensatz zum Raspberry Pi übernimmt **iOS/Android die komplette Bluetooth-Kopplung und Audioausgabe automatisch**. Eine eigene Bluetooth-Verwaltung in der App ist nicht nötig.

### Version 2 (V2)
- Mehrere Tracks / **Playlists** für Tag und Nacht (wie `night_tracks` im Pi-Projekt).
- Zusätzliche Soundeffekte / Soundboard-Kacheln (z. B. Donner, Türknarren, Abstimmungsgong).
- **Profile / Presets** pro Spiel oder Spielgruppe mit frei belegbaren Kacheln und Timer-Zeiten.
- Sperrbildschirm-Mediensteuerung & optionales Home-Screen-Widget für Timer.

### Version 3 (Optional / Ausbaustufe)
- Anbindung von **Spotify** / **Apple Music** (sofern Richtlinien und UX das sauber erlauben).
- **Companion-Modus:** Optionale Fernsteuerung eines bestehenden Raspberry-Pi-Stream-Deck-Setups im lokalen WLAN.

---

## 5. Technik & Architektur

### Framework-Empfehlung: Flutter
- **Eine gemeinsame Codebasis** für Android und iOS sowie adaptive Layouts für Smartphones und Tablets (`LayoutBuilder` / `MediaQuery`).
- **Keine Accounts, kein Backend, keine Analytics** im MVP → maximale Offline-Tauglichkeit am Spieltisch und deutlich geringerer Datenschutz-Aufwand.

### Empfohlene Flutter-Pakete (Kern)
- `just_audio` + `audio_service` + `audio_session`: Zuverlässige Hintergrundwiedergabe, Fade-In/Fade-Out, Lock-Screen-Controls und sauberes Audio-Focus-Handling (z. B. bei eingehenden Anrufen).
- `flutter_tts`: Systemeigene Offline-Sprachausgabe (iOS/Android).
- `wakelock_plus`: Hält das Display während der Spielrunde aktiv.
- `shared_preferences`: Speichert Track-Positionen (`day_position`, `night_position`), aktiven Modus und Einstellungen lokal.
- `file_picker`: Import eigener MP3/M4A/WAV-Dateien aus dem Gerätespeicher / iCloud Drive / Android Storage.

### Architektur (Schichtenmodell)
1. **UI-Schicht:** Adaptive Seiten (`MainGridScreen`, `SettingsScreen`, `AudioLibraryScreen`) + wiederverwendbare Kachel-Widgets (Tag/Nacht-Theme, Timer-Progress).
2. **Logik-Schicht:** `AudioController`, `TimerController`, `TtsService`, `AppStateNotifier`.
3. **Daten-Schicht:** `SettingsRepository` (`shared_preferences`), `LocalAudioRepository` (kopiert importierte Dateien sicher in den App-Dokumentenordner).

### Mapping: Bestehendes Python-Projekt → Mobile App

| Bestehendes Modul (`botc_deck/`) | Aufgabe in der Mobile-App | Status / Bemerkung |
| :--- | :--- | :--- |
| `audio.py` | `AudioController` (`just_audio` + `audio_service`) | 1:1 übertragbar (inkl. Fade & Positionsspeicher) |
| `timers.py` | `TimerController` (Dart `Timer` + Systemzeit-Abgleich) | 1:1 übertragbar (muss bei App-Hintergrund exakt bleiben) |
| `tts.py` | `TtsService` (`flutter_tts`) | Vereinfacht (OS übernimmt Sprachsynthese) |
| `state.py` | `SettingsRepository` (`shared_preferences`) | 1:1 übertragbar |
| `render.py` | Flutter Custom Kachel-Widgets | Deutlich schärfer/flüssiger durch Vektoren & Animationen |
| `pages/main.py` | `MainGridScreen` (3×5 Phone / 5×3 Tablet) | Layout adaptiv für Hoch- und Querformat |
| `pages/system.py` | `SettingsScreen` | Reduziert auf App-Einstellungen & Musik-Import |
| `bluetooth.py`, `wifi*.py`, `deck.py` | *Entfallen komplett* | Übernimmt das Smartphone-/Tablet-OS |

### Plattform-Besonderheiten (Pflichten)
- **iOS:** `UIBackgroundModes: audio` in `Info.plist` aktivieren, `AVAudioSession` korrekt konfigurieren, damit Timer-Ende/Glocke auch bei gesperrtem Bildschirm zuverlässig auslöst.
- **Android 14+:** Foreground-Service mit Typ `mediaPlayback` inkl. dauerhafter Medien-Benachrichtigung und `FOREGROUND_SERVICE_MEDIA_PLAYBACK`-Permission deklarieren.
- **Audio-Unterbrechungen:** Bei Telefonanrufen oder Navigationsansagen automatisch pausieren (`audio_session`) und Position sichern.

---

## 6. Store-Veröffentlichung & Formales

- [ ] **Entwicklerkonten anlegen:**
  - **Apple Developer Program:** ca. 99 USD/Jahr (Mac + Xcode für Build/Upload erforderlich).
  - **Google Play Console:** 25 USD einmalig. *Wichtig:* Für neue **private** Google-Play-Konten ist vor der Produktionsfreigabe ein geschlossener Test mit einer Mindestanzahl an Testern über ca. 14 Tage Pflicht (aktuelle Google-Vorgabe vor Start prüfen).
- [ ] **Rechtliche Pflichtangaben & DSA (EU):**
  - **Datenschutzerklärung** (öffentlich verlinkte URL – Pflicht auch dann, wenn die App keinerlei personenbezogene Daten erhebt).
  - **Apple App Privacy Labels** & **Google Data Safety Formular** ausfüllen (*„Keine Datenerfassung“* angeben, falls kein Tracking/Analytics eingebaut wird).
  - **EU Digital Services Act (DSA) Händlerstatus:** Bei kostenpflichtiger App oder In-App-Käufen wird eine verifizierte Adresse (und je nach Plattform Telefon/E-Mail) im EU-Store **öffentlich sichtbar**.
  - **Gewerbe / Steuern / Impressum:** Bei Verkaufsabsicht (Einmalkauf/IAP) vorab mit Steuerberater/Gewerbeamt klären (Gewerbeanmeldung, Kleinunternehmerregelung, Plattform-Auszahlungen) und vollständiges Impressum auf der Support-Website hinterlegen.
- [ ] **Store-Assets & Prüfung:**
  - Altersfreigabe-Fragebögen wahrheitsgemäß ausfüllen (auch bei thematischen Wörtern wie „Mafia/Werwolf“ im Text).
  - Screenshots für **Smartphone** (iPhone 6.7"/6.5", Android Phone) **und Tablets** (iPad 13"/11", Android 7" & 10").
  - Eigenständiges App-Icon (1024×1024 ohne Transparenz für iOS, Adaptive Icon für Android).
  - Store-Texte auf Deutsch und Englisch.
  - Barrierefreiheit prüfen (Kontrastverhältnisse im Nacht-Rot-Modus, `Semantics`-Labels für Screenreader).

### Gewerbe, Steuern & Einnahmen (Freiberufler?)

> [!IMPORTANT]
> **Hinweis:** Keine Steuer- oder Rechtsberatung – die konkrete Einordnung vor der Anmeldung kurz mit einem Steuerberater oder dem zuständigen Finanzamt bestätigen.

- **Freiberufler (§ 18 EStG) geht hier in der Regel nicht:** Freiberuflich sind Katalogberufe bzw. vergleichbare Tätigkeiten; *individuelle* Softwareentwicklung im Kundenauftrag kann im Einzelfall freiberuflich sein. Der **Verkauf einer fertigen Standard-App an viele Endkunden über App Stores** gilt steuerlich jedoch üblicherweise als **gewerbliche Tätigkeit** (Vertrieb eines Produkts).
- **Gewerbe anmelden:** Beim zuständigen Gewerbeamt als Einzelunternehmen anmelden (Gebühr je nach Gemeinde meist ca. 20–60 €), anschließend den *Fragebogen zur steuerlichen Erfassung* über **ELSTER** beim Finanzamt ausfüllen. Ein nebenberuflicher Betrieb ist problemlos möglich (ggf. Arbeitgeber informieren, je nach Arbeitsvertrag).
- **Kleinunternehmerregelung (§ 19 UStG):** Nutzbar, solange der Umsatz im Vorjahr ≤ 25.000 € und im laufenden Jahr voraussichtlich ≤ 100.000 € bleibt *(Grenzen seit 2025; vor Antrag aktuell prüfen)* → keine Umsatzsteuer-Ausweisung nötig.
- **Umsatzsteuer gegenüber Käufern:** Apple und Google treten beim App-Store-Verkauf als Händler/Kommissionär auf und führen die jeweilige Landes-Umsatzsteuer der Endkunden selbst ab. Deine Abrechnung erfolgt gegenüber Apple (Irland) bzw. Google (Irland).
- **Gewerbesteuer:** Fällt für Einzelunternehmen erst oberhalb des Freibetrags von **24.500 € Gewinn pro Jahr** an.
- **Einkommensteuer:** Der Gewinn (Einnahmen minus Ausgaben wie Developer-Accounts, Testgeräte, Domain) wird jährlich per EÜR in der Einkommensteuererklärung angegeben.
- **IHK-Mitgliedschaft:** Tritt mit der Gewerbeanmeldung automatisch ein, ist bei geringem Gewinn aber in der Regel beitragsfrei *(aktuelle Beitragsfreigrenze der lokalen IHK prüfen)*.
- **Store-Formalitäten bei Verkauf:**
  - EU-DSA-Händlerstatus (**„Trader“**) bei Apple und Google angeben (Adresse, E-Mail und ggf. Telefonnummer werden im EU-Store **öffentlich** angezeigt → ggf. ladungsfähige Geschäftsadresse / Postfach-Service prüfen).
  - Impressum auf der Support-/Datenschutz-Website hinterlegen.
  - Bankverbindung und Steuerformulare in App Store Connect und Google Play Console ausfüllen.
  - Bei beiden Stores das **Small-Business-Programm (15 % Provision)** beantragen.
- **Beispielrechnung (2,99 € brutto in Deutschland):**
  - `2,99 € / 1,19` ≈ **2,51 € netto** (nach Abzug von 19 % DE-MwSt. durch den Store).
  - Abzüglich 15 % Store-Provision (`× 0,85`) bleiben ca. **2,13 € pro Verkauf** vor Einkommensteuer.
  - Bei Fixkosten von 99 USD/Jahr (Apple) + 25 USD einmalig (Google) liegt der **Break-even im ersten Jahr bei ca. 50–60 Verkäufen**.

---

## 7. Monetarisierung (Kurzüberblick)

- **Gewähltes Modell: Einmalkauf für 2,99 €.**
  - Preisstufe direkt in App Store Connect und Google Play Console auswählen – keine In-App-Kauf-Logik (IAP), kein Abo-Handling und keine Werbung, die am Spieltisch stört.
  - *(Freemium mit In-App-Upgrade wurde verworfen, um die App im MVP schlank und wartungsarm zu halten.)*
- **Store-Gebühren:** Durch das Small-Business-Programm von Apple und Google sinkt die Provision auf **15 %** (statt 30 %) bis 1 Mio. USD Jahresumsatz (separater Antrag in beiden Konsolen nötig).

---

## 8. Roadmap – Was ist zu tun?

### Phase 0: Grundsatzentscheidungen
- [x] Arbeitsname festgelegt: **„Social Deduction Game Helper“** (Abschnitt 2).
- [x] Monetarisierungsmodell gewählt: **2,99 € Einmalkauf**, ohne Werbung/IAP.
- [x] Musikstrategie festgelegt: **CC0-Glocke + eigener Datei-Import** im MVP (keine Starter-Tracks).
- [x] Sprachen festgelegt: **Deutsch & Englisch** ab Version 1.0.
- [x] Framework bestätigt: **Flutter**.

### Phase 1: Rechtliches, Gewerbe & Lizenzen
- [ ] Marken- und Store-Check für den endgültigen Namen durchführen.
- [ ] Gewerbe anmelden + Fragebogen zur steuerlichen Erfassung (ELSTER) ausfüllen.
- [ ] Mit Steuerberater Kleinunternehmerregelung (§ 19 UStG) bestätigen.
- [ ] Geschäftsadresse / Kontakt für EU-DSA-Händlerangaben festlegen.
- [ ] Domain für Support, Datenschutzerklärung & Impressum sichern.
- [ ] CC0-Glockenton beschaffen und Nachweis in `mobile_app/assets/LICENSES.md` dokumentieren.
- [ ] Support-/Datenschutz-/Impressums-Seite aufsetzen.

### Phase 2: Design & UX
- [ ] Wireframes für Smartphone (3×5 Hochkant) und Tablet (5×3 Querformat) erstellen.
- [ ] Eigenständige Farbpalette (Tag + Nacht-Rot-Modus) und eigenes Icon-Set entwerfen (ohne BotC-Anlehnung).

### Phase 3: MVP-Entwicklung
- [ ] Flutter-Projekt unter `mobile_app/app/` aufsetzen.
- [ ] `AudioController` mit `just_audio` + `audio_service` (Fade, Positionsspeicher, Hintergrundbetrieb) umsetzen.
- [ ] `TimerController` (Restzeit, Warnfarben, Glocke + Musik-Stopp, `±30 s` / `±1 Min`) implementieren.
- [ ] `TtsService`, Sperrmodus, `Wakelock`, Haptik und Datei-Import integrieren.
- [ ] Lokalisierung DE/EN (`flutter_localizations`, `intl`, ARB-Dateien) einbauen.
- [ ] Adaptive UI (Phone + Tablet) und Einstellungsseite bauen.

### Phase 4: Geräte- & Praxistests
- [ ] Hintergrundwiedergabe und Timer-Ablauf bei **gesperrtem Bildschirm** (iOS + Android) über >10 Minuten testen.
- [ ] Test mit **Bluetooth-Lautsprechern** und eingehenden Anrufen / Unterbrechungen.
- [ ] Layout-Tests auf iPhone, Android-Smartphone, iPad und Android-Tablet.

### Phase 5: Beta-Tests
- [ ] iOS-Beta über **TestFlight** starten.
- [ ] Android-Beta über Google Play **Closed Testing** (inkl. erforderlicher Tester-Anzahl und Testdauer) starten.
- [ ] Feedback aus echten Spielrunden einarbeiten.

### Phase 6: Store-Release
- [ ] Store-Listings (Texte, Screenshots Phone + Tablet, Privacy Labels, Altersfreigabe) fertigstellen.
- [ ] Review durch Apple und Google durchlaufen und Version 1.0 veröffentlichen.

### Phase 7: V2 / V3-Erweiterungen
- [ ] Playlists, Soundboard, Spiel-Presets, Home-Screen-Widgets.
- [ ] Optional: Spotify-/Apple-Music-Integration oder Pi-Companion-Modus.

---

## 9. Offene Fragen vor dem Start

1. **Endgültiger Name:** Soll der reine Beschreibungsname **„Social Deduction Game Helper“** bleiben, oder möchtest du eine schützbare Kurzmarke voranstellen (z. B. *„Dusk & Dawn – Social Deduction Game Helper“*)?
2. **Paket-ID & Domain:** Welche Domain bzw. welcher Anbietername soll für Paket-ID (`de.<name>.sdgamehelper`), Support-E-Mail und Impressum verwendet werden?
3. **Umfang des Gewerbes:** Läuft die App nebenberuflich als neues Einzelunternehmen, oder existiert bereits ein Gewerbe?
4. **Nächster Schritt:** Soll ich als Nächstes das Flutter-Grundprojekt unter `mobile_app/app/` anlegen und ein erstes Prototyp-Layout bauen?
