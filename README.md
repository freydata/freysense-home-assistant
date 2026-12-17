# FreySense for Home Assistant

Share selected readings with FreySense on iPhone or iPad. Each device has its own permissions. You can show a lamp’s state, for example, and separately allow switching it on or off.

Use the current stable Home Assistant release, **2026.12.2 or later**, and the FreySense app on iOS or iPadOS 17.2 or later. Both need internet access. The technical compatibility floor of 2026.11.0 predates a critical Home Assistant security update. Check [FreySense](https://freysense.com/) for app availability before installing. This independent community integration is maintained separately from Home Assistant.

## Install

1. Sign in as an administrator. Open **Settings → System → Backups**, make a backup and keep a copy and its encryption key safe. Update Home Assistant before installation.
2. Follow the [current installation guide](https://freysense.com/help/) for your installation type. On Home Assistant OS you can open the `config` folder with the Samba share app on your home network. On Container use the host storage mounted at `/config`. Choose just one of the methods below.
3. After copying, go to **Settings → System** and use the power icon to **Restart Home Assistant**. Choose a time when automations can be interrupted. After a first install, go to **Settings → Devices & services → Add integration**, select **FreySense** and check your home name. Select **Submit → Finish**.

<!-- ha-marketplace:exclude-start -->
### Git or ZIP

Clone this release into a new working directory on a computer that can access your Home Assistant configuration folder.

```sh
git clone --branch v1.0.5 https://freysense.com/git/freysense-home-assistant.git
```

Alternatively, [download the ZIP](https://freysense.com/downloads/freysense-1.0.5.zip) and extract it. Verify the [SHA-256 checksum](https://freysense.com/downloads/freysense-1.0.5.zip.sha256) before you install.

Copy only `custom_components/freysense` into the configuration folder next to `configuration.yaml`, keeping the `custom_components` parent. You should have `custom_components/freysense/manifest.json`. To update, back up first and replace just the FreySense folder. Restart and finish step 3. Never install two copies. The terminal Git URL cannot be used in the Home Assistant Marketplace.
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

1. Sichere deine Konfiguration. Melde dich als Administrator an. Lade das [ZIP-Archiv](https://freysense.com/de/help/#download) oder nutze den Git-Befehl oben auf einem Computer mit Zugriff auf das Konfigurationsverzeichnis.
2. Entpacke die ZIP-Datei, falls du diesen Weg gewählt hast. Kopiere den Ordner `custom_components/freysense` in den Konfigurationsordner neben `configuration.yaml`. Die Datei `custom_components/freysense/manifest.json` muss dort vorhanden sein. Ersetze bei einem Update nur den FreySense-Ordner. Starte Home Assistant neu.
3. Wähle **Einstellungen → Geräte & Dienste → Integration hinzufügen → FreySense** und benenne dein Zuhause.
4. Öffne **FreySense** in der Seitenleiste. Wähle das Gerät, ein aktives Konto mit Fernzugriff und die gewünschten Werte aus. Erlaube jede Steuerung separat.
5. Erstelle einen Kopplungscode. Öffne in der App **Zuhause verbinden → FreySense ist installiert**. Scanne den QR-Code oder füge den Code innerhalb von zwei Minuten ein.
6. Vergleiche alle sechs Ziffern. Stimmen sie überein, bestätige zuerst auf dem Mobilgerät und anschließend in Home Assistant. Bei Abweichungen brich auf beiden Seiten ab.

Unter **FreySense** kannst du Rechte ändern und den Zugang eines verlorenen Geräts sofort entziehen. Vor einer Deinstallation alle Zugriffe entziehen und die Geräte lokal entkoppeln. Bei aktiver Integration bleiben Kopplungen aus Sicherungen mit den Home-Assistant-Sicherungshooks ausgeschlossen. Nach einer Wiederherstellung oder einem Absturz während der Sicherung kann eine neue Kopplung nötig sein. In älteren Sicherungen, Dateikopien oder Sicherungen ohne diese Schritte können frühere Schlüssel und Berechtigungen liegen. Lass das wiederhergestellte System in solchen Fällen zunächst offline und entferne den FreySense-Integrationseintrag. [Einrichtung](https://freysense.com/de/help/) · [Datenschutz](https://freysense.com/de/privacy/)

### Aktualisierung

Beim Verbinden erhält die App den Stand aller freigegebenen Geräte. Danach bündelt FreySense Änderungen etwa 120 Millisekunden lang. Die Integration vergleicht alle 15 Sekunden die lokalen Zustände von Home Assistant. Sie fragt die Geräte dabei nicht ab. Meldet eine Quelle denselben Wert erneut, wird nur die Bestätigungszeit übertragen, in der Regel innerhalb einer Minute.

Die Uhrzeit bezieht sich auf die Meldung in Home Assistant. Die Messung selbst kann älter sein. Bei einem Ausfall darf die App einen früheren Wert mit Uhrzeit zeigen, solange die Freigabe besteht. Der alte Wert erlaubt keine Steuerung. Entziehst du die Freigabe, verschwindet er beim nächsten bestätigten Abgleich. iOS entscheidet, wann Widgets und Live-Aktivitäten neue Werte anzeigen.

## Dependencies

Home Assistant provides the runtime, including aiohttp and [cryptography](https://cryptography.io/). The manifest requests [Segno](https://github.com/heuer/segno) 1.6.6 (BSD license, Lars Heuer) for QR codes generated on the local host. Third-party packages are installed by Home Assistant and are not bundled in this repository.
