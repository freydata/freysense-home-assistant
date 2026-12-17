# FreySense for Home Assistant

Share selected readings with FreySense on iPhone or iPad. Each device has its own permissions. You can show a lamp’s state, for example, and separately allow switching it on or off.

Requires Home Assistant **2026.11.0 or later**, the FreySense app on iOS or iPadOS 17.2 or later, and an internet connection at both ends. Check [FreySense](https://freysense.com/) for app availability before installing. This independent community integration is maintained separately from Home Assistant.

## Install

1. Back up your Home Assistant configuration. Sign in as an administrator.
2. Choose one method from the [current installation guide](https://freysense.com/help/). Downloads and Git are available directly from FreySense.
3. Restart Home Assistant after copying files. Go to **Settings → Devices & services → Add integration**, select **FreySense** and name your home. If setup has already opened, enter the name there.

<!-- ha-marketplace:exclude-start -->
### Git or ZIP

Clone this release into a new working directory on a computer that can access your Home Assistant configuration folder.

```sh
git clone --branch v1.0.2 https://freysense.com/git/freysense-home-assistant.git
```

Alternatively, [download the ZIP](https://freysense.com/downloads/freysense-1.0.2.zip) and extract it. Verify the [SHA-256 checksum](https://freysense.com/downloads/freysense-1.0.2.zip.sha256) before you install.

Copy only `custom_components/freysense` into the configuration folder next to `configuration.yaml`, keeping the `custom_components` parent. You should have `custom_components/freysense/manifest.json`. To update, back up first and replace just the FreySense folder. Restart and finish step 3. Never install two copies. The terminal Git URL cannot be used in the Home Assistant Marketplace.
<!-- ha-marketplace:exclude-end -->

## Pair a device

1. Open **FreySense** in the Home Assistant sidebar. Name the device and choose an active Home Assistant user who may connect remotely. A user restricted to local access cannot be selected.
2. Choose data. Select only the readings you need. Check each control separately. Bulk selection skips sensitive readings. Review the counts and create a pairing code.
3. In the FreySense app, choose **Connect your home → FreySense is installed**. Scan the private QR code or paste the one-time code within two minutes. Keep it private.
4. Compare all six digits on the two screens. If they differ, cancel on both devices. Confirm on the phone or tablet first, then approve in Home Assistant.

To change or revoke permissions, return to **FreySense** in the sidebar. Revoke a lost device immediately. Before uninstalling, revoke each pairing and unpair the devices locally. Remove the integration entry in Devices & services, then remove the Marketplace installation or the manual folder. Restart Home Assistant when prompted.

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

## Dependencies

Home Assistant provides the runtime, including aiohttp and [cryptography](https://cryptography.io/). The manifest requests [Segno](https://github.com/heuer/segno) 1.6.6 (BSD license, Lars Heuer) for QR codes generated on the local host. Third-party packages are installed by Home Assistant and are not bundled in this repository.
