<img src="custom_components/freysense/brand/icon.png" alt="FreySense" width="92" height="92">

# FreySense for Home Assistant

Share selected readings with FreySense on iPhone or iPad. Each device has its own permissions. You can show a lamp’s state, for example, and separately allow switching it on or off.

Use the latest stable Home Assistant release, **2026.12.2 or newer**, and FreySense on iOS or iPadOS 17.2 or later. Both need internet access. This integration is designed for Home Assistant with the built-in Marketplace (Core 2026.11 and later). Older builds predate a critical security fix. Check [FreySense](https://freysense.com/) for app availability.

## Install via Marketplace

1. Open the [installation guide](https://freysense.com/help/) on your home network. Choose **Install via Marketplace**. You need administrator access in Home Assistant and a GitHub connection for this custom repository.
2. Open the link, select your instance and check that the source is **freydata/freysense-home-assistant** and the type is **Integration**. Add the repository and install FreySense. Restart Home Assistant when prompted.
3. Go to **Settings → Devices & services → Add integration**. Select **FreySense**, check your home name, then choose **Submit → Finish**. If FreySense is already in your sidebar, go straight to pairing.

<!-- ha-marketplace:exclude-start -->
## Manual alternatives for Mac and Windows

Use one method only. Neither manual method requires a GitHub account.

- **ZIP** — [Download FreySense 1.0.8](https://freysense.com/downloads/freysense-1.0.8.zip), verify its [SHA-256 checksum](https://freysense.com/downloads/freysense-1.0.8.zip.sha256) and extract it. On Mac, double-click the archive. On Windows, right-click and choose **Extract All**.
- **Git** — In a new, empty folder, open Terminal on Mac or PowerShell on Windows. With Git installed, run the following command. The message about a detached HEAD is expected when using a release tag.

```sh
git clone --branch v1.0.8 --config core.autocrlf=false https://freysense.com/git/freysense-home-assistant.git
```

Open the extracted folder or the `freysense-home-assistant` folder in Finder or File Explorer. In `custom_components`, copy just the `freysense` folder. On Home Assistant OS, access your `config` folder with the Samba share app. On Container, use the host storage mounted at `/config`. Next to `configuration.yaml`, open or create `custom_components` and paste `freysense` there. Check for `custom_components/freysense/manifest.json`. For an update, replace only the `freysense` folder.

Under **Settings → System**, use the power icon to **Restart Home Assistant**. Choose a time when automations can be interrupted. For a first installation, follow step 3 above. The Git command is for your computer only. The Marketplace uses the GitHub repository.
<!-- ha-marketplace:exclude-end -->

## Pair a device

1. Open **FreySense** in the Home Assistant sidebar. Name the device and choose an active Home Assistant user who may connect remotely. A user restricted to local access cannot be selected. Select **Choose data**.
2. Select only the readings you need. Check each control separately. Bulk selection skips sensitive readings. Review the counts and select **Create pairing code**.
3. In the FreySense app, choose **Connect your home → FreySense is installed**. Scan the private QR code or paste the one-time code within two minutes. Keep it private.
4. Compare all six digits on the two screens. If they differ, cancel on both devices. Confirm on the phone or tablet first, then select **Numbers match · Approve** in Home Assistant. Choose your layout and readings in the app, then **Open dashboard**. Compare your first tile with Home Assistant.

To change or revoke permissions, return to **FreySense** in the sidebar. Revoke a lost device immediately. Before uninstalling, revoke each pairing and unpair the devices locally. Remove the integration entry in Devices & services, then remove the Marketplace installation or the manual folder. Restart Home Assistant when prompted.

## Reading updates

The app receives a snapshot when it connects. Home Assistant then sends changes to the shared readings, usually in batches about 120 ms apart. Every 15 seconds the integration compares the local states again. If a device reports the same value again, FreySense sends only the updated timestamps, normally within a minute. It does not poll your devices.

A timestamp marks the last Home Assistant report, which may be later than the physical measurement. If a reading becomes unavailable, the app can show a dated previous reading for the same device and permission. It cannot authorize a command. Removing access clears the previous reading on the next verified sync. Apple decides when to refresh widgets and deliver Live Activity updates.

## What travels

Home Assistant and the app make outbound connections to the FreySense relay. No port forwarding or separate FreySense account is needed. The integration encrypts the selected readings and receives encrypted commands. The relay can see network addresses, pair identifiers, timing and traffic volume. It forwards encrypted packets and keeps their digests, sizes and deadlines in memory until acknowledgement, expiry or disconnection. It cannot deliver a command later if the device is offline. Optional remote notifications use Apple Push Notification service.

Home Assistant keeps local pairing keys, permissions and preferences. Protect your configuration and backups. While the integration is loaded, Home Assistant backup hooks replace its pairing store with an empty copy for the duration of a managed backup. Restored phones must pair again. If the host stops during a backup, you may also need to pair again. Filesystem copies, older releases and backups made without these hooks may contain old keys and grants. Keep the restored host offline and remove the FreySense integration entry before reconnecting in that case. A phone may still have the last readings while offline. See [Privacy](https://freysense.com/privacy/) and [Security](SECURITY.md).

## Einrichtung auf Deutsch

1. Nutze eine aktuelle stabile Version mit integriertem Marketplace (ab 2026.11). Wegen eines Sicherheitsupdates empfehlen wir mindestens 2026.12.2. Melde dich als Administrator an.
2. Öffne die [Einrichtungsanleitung](https://freysense.com/de/help/) im Heimnetz. Wähle **Über Marketplace installieren**. Verbinde Home Assistant bei Bedarf mit GitHub. Prüfe **freydata/freysense-home-assistant** und **Integration**, füge die Quelle hinzu und installiere FreySense. Starte Home Assistant bei Aufforderung neu.
3. Wähle **Einstellungen → Geräte & Dienste → Integration hinzufügen → FreySense** und benenne dein Zuhause.
4. Öffne **FreySense** in der Seitenleiste. Wähle das Gerät, ein aktives Konto mit Fernzugriff und die gewünschten Werte aus. Erlaube jede Steuerung separat.
5. Erstelle einen Kopplungscode. Öffne in der App **Zuhause verbinden → FreySense ist installiert**. Scanne den QR-Code oder füge den Code innerhalb von zwei Minuten ein.
6. Vergleiche alle sechs Ziffern. Stimmen sie überein, bestätige zuerst auf dem Mobilgerät und anschließend in Home Assistant. Bei Abweichungen brich auf beiden Seiten ab.

Unter **FreySense** kannst du Rechte ändern und den Zugang eines verlorenen Geräts sofort entziehen. Vor einer Deinstallation alle Zugriffe entziehen und die Geräte lokal entkoppeln. Bei aktiver Integration bleiben Kopplungen aus Sicherungen mit den Home-Assistant-Sicherungshooks ausgeschlossen. Nach einer Wiederherstellung oder einem Absturz während der Sicherung kann eine neue Kopplung nötig sein. In älteren Sicherungen, Dateikopien oder Sicherungen ohne diese Schritte können frühere Schlüssel und Berechtigungen liegen. Lass das wiederhergestellte System in solchen Fällen zunächst offline und entferne den FreySense-Integrationseintrag. [Einrichtung](https://freysense.com/de/help/) · [Datenschutz](https://freysense.com/de/privacy/)

<!-- ha-marketplace:exclude-start -->
### Manuell installieren

Ohne GitHub-Konto kannst du die [ZIP-Anleitung](https://freysense.com/de/help/zip/) oder die [Git-Anleitung](https://freysense.com/de/help/git/) für Mac und Windows verwenden. Entscheide dich für einen Weg. Bei Git gilt derselbe Befehl für Terminal und PowerShell. Öffne anschließend im Finder oder Explorer den Ordner `custom_components` und kopiere nur `freysense`. Im Konfigurationsordner von Home Assistant muss neben `configuration.yaml` der Pfad `custom_components/freysense/manifest.json` entstehen. Starte Home Assistant neu und fahre bei Schritt 3 fort.
<!-- ha-marketplace:exclude-end -->

### Aktualisierung

Beim Verbinden erhält die App den Stand aller freigegebenen Geräte. Danach bündelt FreySense Änderungen etwa 120 Millisekunden lang. Die Integration vergleicht alle 15 Sekunden die lokalen Zustände von Home Assistant. Sie fragt die Geräte dabei nicht ab. Meldet eine Quelle denselben Wert erneut, wird nur die Bestätigungszeit übertragen, in der Regel innerhalb einer Minute.

Die Uhrzeit bezieht sich auf die Meldung in Home Assistant. Die Messung selbst kann älter sein. Bei einem Ausfall darf die App einen früheren Wert mit Uhrzeit zeigen, solange die Freigabe besteht. Der alte Wert erlaubt keine Steuerung. Entziehst du die Freigabe, verschwindet er beim nächsten bestätigten Abgleich. iOS entscheidet, wann Widgets und Live-Aktivitäten neue Werte anzeigen.

## Dependencies

Home Assistant provides the runtime, including aiohttp and [cryptography](https://cryptography.io/). The manifest requests [Segno](https://github.com/heuer/segno) 1.6.6 (BSD license, Lars Heuer) for QR codes generated on the local host. Third-party packages are installed by Home Assistant and are not bundled in this repository.
