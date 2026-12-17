"""A small, closed command vocabulary. Never use a caller-provided service or target."""

from __future__ import annotations

import math
import re
import unicodedata

from .wire import require

NO_EXPORT = frozenset(
    {
        "camera",
        "image",
        "image_processing",
        "person",
        "device_tracker",
        "zone",
        "geo_location",
        "conversation",
        "event",
        "input_text",
        "text",
        "notify",
        "todo",
        "calendar",
        "mailbox",
        "stt",
        "tts",
        "persistent_notification",
        "update",
        "tag",
        "ai_task",
        "remote",
        "lawn_mower",
        "siren",
        "wake_word",
    }
)
PROTECTED = frozenset(
    {"alarm_control_panel", "lock", "valve", "automation", "button", "input_button", "scene", "script"}
)
ACCESS = frozenset(
    {"garage", "gate", "door", "window", "opening", "lock", "safety", "motion", "occupancy", "presence"}
)
SAFE_MODES = {"heat", "cool", "heat_cool", "dry", "fan_only", "auto", "off"}
BLOCK_PRIVATE = re.compile(
    r"(?:https?://|bearer\s+|eyJ[a-zA-Z\d_-]{12,}\.|[\x00-\x1f\x7f\u202a-\u202e\u2066-\u2069])",
    re.IGNORECASE,
)


# A lock can be exported as a generic switch, for example by an MQTT bridge.
# These negative checks supplement (and never grant) explicit local permission.
_CREDENTIAL_NAME = re.compile(
    r"\b(?:api key|auth token|access token|refresh token|password|passwort|passcode|pairing code|"
    r"kopplungscode|secret|private key|private schlussel|pin code|pin|credential|credentials|"
    r"latitude|longitude|gps|coordinates|koordinaten|breitengrad|langengrad|lat|lon|lng|"
    r"address|adresse|vin|fahrgestellnummer|refresh secret|geheimnis|bearer token|zugangscode|"
    r"access code|wifi password|wlan schlussel|wlan passwort|recovery code|pairing pin|totp|otp)\b"
)
_PRIVATE_STATE = re.compile(
    r"(?i)(?:\w+://|\b(?:api[_ -]?key|token|password|passwort|secret|authorization)\s*[:=]|"
    r"[a-z0-9._%+-]+@[a-z0-9.-]+\.[a-z]{2,}|^[-\d]{1,3}\.\d{4,}\s*[,;]\s*-?\d{1,3}\.\d{4,}$|"
    r"\b(?:FS1\.[a-z0-9_-]{20,}|gh[pousr]_[a-z0-9_]{12,}|github_pat_[a-z0-9_]{12,})|"
    r"^(?:[a-f0-9]{32,}|[a-z0-9_+/=-]{48,})$)"
)
_RISK = re.compile(
    r"\b(?:unlock(?:ed|ing)?|lock(?:ed|ing)?|latch|deadbolt|door opener|door release|"
    r"entriegel\w*|verriegel\w*|\w*schloss\w*|turoffner|tueroeffner|garagentor|garagentorantrieb|"
    r"garage door|gate|portail|puerta|serratura|fechadura|trava|sblocc\w*|verrou\w*|"
    r"trunk|boot release|kofferraum|alarm|panic|siren|sirene|security|"
    r"immobilizer|ignition|starter|engine|remote start|anlasser|lift gate|brake|handbrake|"
    r"valve|ventil|water main|gas|mains|wallbox|evse|charger|charging|ladestation|ladegerat|"
    r"heater|boiler|sauna|stove|oven|herd|ofen|kessel|steckdosenheizung)\b"
)
_VEHICLE = re.compile(r"\b(?:leap ?motor(?:ha|mate)?|tesla|vehicle|fahrzeug|automobile|car)\b")


def normalized(*names):
    text = " ".join(n for n in names if isinstance(n, str))
    text = re.sub("([a-z])([A-Z])", r"\1 \2", text)
    text = unicodedata.normalize("NFKD", text.casefold())
    return re.sub(r"[\W_]+", " ", "".join(c for c in text if not unicodedata.combining(c)))


def private_value(name, value):
    return bool(_CREDENTIAL_NAME.search(name) or (isinstance(value, str) and _PRIVATE_STATE.search(value)))


def protected_actor(domain, name):
    return domain in {
        "switch",
        "input_boolean",
        "light",
        "button",
        "input_button",
        "fan",
        "climate",
        "cover",
        "media_player",
        "timer",
        "vacuum",
    } and bool(_RISK.search(name) or _VEHICLE.search(name))


def string_set(value):
    return (
        {v for v in value if isinstance(v, str)}
        if isinstance(value, (tuple, list, set, frozenset))
        else set()
    )


def number(x):
    return type(x) in (float, int) and abs(x) < 1e100 and math.isfinite(x)


def label(x, limit=120):
    return (
        x[:limit]
        if isinstance(x, str) and not BLOCK_PRIVATE.search(x) and not _PRIVATE_STATE.search(x)
        else ""
    )


_ALL_SPEEDS = tuple(range(1, 101))


def fan_percentages(attrs):
    """Match HA's 1..n speed -> integer percentage conversion. Zero is power off."""
    step = attrs.get("percentage_step", 1)
    if not number(step) or not 1 <= step <= 100:
        return ()
    count = round(100 / step)
    if count < 2 or abs(100 / count - step) > 0.01:
        return ()
    if count == 100:
        return _ALL_SPEEDS
    return tuple(i * 100 // count for i in range(1, count + 1))


def allowed(domain, attrs, grouped=False):
    """Project the actual supported features. A read grant never implies these rights."""
    devclass = attrs.get("device_class")
    if (
        grouped
        or (devclass is not None and not isinstance(devclass, str))
        or devclass in ACCESS
        or "entity_id" in attrs
        or bool(attrs.get("group_members"))
    ):
        return []
    flags = attrs.get("supported_features", 0)
    flags = (
        flags if isinstance(flags, int) and not isinstance(flags, bool) and 0 <= flags <= 2**31 - 1 else 0
    )
    if domain in ("light", "switch", "input_boolean"):
        actions = ["on", "off"]
        if domain == "light":
            modes = string_set(attrs.get("supported_color_modes"))
            if modes & {"brightness", "hs", "xy", "rgb", "rgbw", "rgbww", "color_temp", "white"}:
                actions.append("brightness")
            if modes & {"rgb", "rgbw", "rgbww", "hs", "xy"}:
                actions.append("color")
        return actions
    if domain == "climate":
        out = []
        if (
            flags & 1
            and all(number(attrs.get(k)) for k in ("min_temp", "max_temp", "target_temp_step"))
            and 0 < attrs["target_temp_step"] <= attrs["max_temp"] - attrs["min_temp"]
            and (attrs["max_temp"] - attrs["min_temp"]) / attrs["target_temp_step"] <= 10000
        ):
            out.append("temperature")
        if SAFE_MODES.intersection(string_set(attrs.get("hvac_modes"))):
            out.append("mode")
        return out
    if domain == "timer":
        return ["start", "pause", "cancel"]
    feature_map = {
        "fan": {"on": 32, "off": 16, "speed": 1},
        "cover": {"open": 1, "close": 2, "stop": 8, "position": 4},
        "media_player": {"play": 16384, "pause": 1, "stop": 4096, "volume": 4},
        "vacuum": {"start": 8192, "pause": 4, "stop": 8, "dock": 16},
    }
    if domain == "cover" and devclass not in {"blind", "curtain", "shade", "shutter", "awning"}:
        return []
    actions = [action for action, flag in feature_map.get(domain, {}).items() if flags & flag]
    if domain == "fan" and "speed" in actions and not fan_percentages(attrs):
        actions.remove("speed")
    return actions


def effective_actions(domain, state, actions):
    """Level or color can power up a light. Changing fan speed may do the same."""
    if domain in ("light", "fan") and state != "on" and "on" not in actions:
        return [a for a in actions if a not in {"brightness", "color", "speed"}]
    return actions


def service(domain, action, attrs, value=None):
    """Return a known service and a fresh, minimal argument map."""
    require(action in allowed(domain, attrs))
    if action in {"brightness", "speed", "position", "volume"}:
        require(type(value) is int and 0 <= value <= 100)
        if action in {"brightness", "speed"}:
            require(value > 0)
        if action == "speed":
            require(value in fan_percentages(attrs))
        return {
            "brightness": ("turn_on", {"brightness_pct": value}),
            "speed": ("set_percentage", {"percentage": value}),
            "position": ("set_cover_position", {"position": value}),
            "volume": ("volume_set", {"volume_level": value / 100}),
        }[action]
    if action == "color":
        require(
            type(value) is list and len(value) == 3 and all(type(i) is int and 0 <= i <= 255 for i in value)
        )
        # Some integrations interpret RGB black as power off. Require the
        # dedicated off action for this instead of implicitly turning off.
        require(any(value))
        return "turn_on", {"rgb_color": value}
    if action == "mode":
        require(isinstance(value, str) and value in SAFE_MODES and value in attrs["hvac_modes"])
        return "set_hvac_mode", {"hvac_mode": value}
    if action == "temperature":
        require(number(value) and attrs["min_temp"] <= value <= attrs["max_temp"])
        steps = (value - attrs["min_temp"]) / attrs["target_temp_step"]
        require(abs(steps - round(steps)) < 1e-6)
        return "set_temperature", {"temperature": value}
    require(value is None)
    if domain == "cover":
        return {"open": "open_cover", "close": "close_cover", "stop": "stop_cover"}[action], {}
    if domain == "media_player":
        return {"play": "media_play", "pause": "media_pause", "stop": "media_stop"}[action], {}
    return {
        "start": "start",
        "pause": "pause",
        "cancel": "cancel",
        "stop": "stop",
        "dock": "return_to_base",
        "on": "turn_on",
        "off": "turn_off",
    }[action], {}


def confirmed(action, value, state, attrs):
    """Only assert a postcondition actually observed in Home Assistant."""
    if state in {"", "unknown", "unavailable"} or attrs.get("assumed_state", False) is not False:
        return False
    if action in {"brightness", "speed", "color"} and state != "on":
        return False
    if action == "pause":
        return state == "paused"
    if action == "stop":
        return state in {"idle", "paused", "stopped"}
    if action == "dock":
        return state in {"docked", "returning"}
    if action in {"on", "off", "open", "close", "play", "mode", "cancel"}:
        return state == {
            "close": "closed",
            "play": "playing",
            "mode": value,
            "cancel": "idle",
        }.get(action, action)
    if action in {"temperature", "brightness", "position", "speed", "volume"}:
        key, scale = {
            "temperature": ("temperature", 1),
            "brightness": ("brightness", 100 / 255),
            "position": ("current_position", 1),
            "speed": ("percentage", 1),
            "volume": ("volume_level", 100),
        }[action]
        return number(attrs.get(key)) and abs(attrs[key] * scale - value) < (
            0.01 if action == "temperature" else 0.51
        )
    if action == "color":
        return list(attrs.get("rgb_color") or []) == value
    if action == "start":
        return state in {"active", "cleaning"}
    return False
