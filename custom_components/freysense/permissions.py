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


# The integration and translation key are assigned by the HA registry.
# A user-editable entity ID, label or guessed manufacturer never grants a service.
VEHICLE_BUTTONS = frozenset(
    {
        "refresh_data",
        "unlock_charger",
        "open_trunk",
        "close_trunk",
        "find_vehicle",
        "open_sunshade",
        "close_sunshade",
        "open_windows",
        "close_windows",
        "quick_cool",
        "quick_heat",
        "windshield_defrost",
    }
)
VEHICLE_SWITCHES = frozenset(
    {
        "charging_schedule",
        "battery_preheat",
        "climate_control",
        "steering_wheel_heat",
        "rearview_mirror_heat",
    }
)
VEHICLE_LEVELS = frozenset(
    {
        "driver_seat_heating",
        "passenger_seat_heating",
        "driver_seat_ventilation",
        "passenger_seat_ventilation",
    }
)


# UI metadata only. Sharing this preset never grants a service. The command
# allowlist and the live user's HA permissions are checked independently.
_LEAP_FEATURES = {
    ("sensor", "battery_percent"): "battery",
    ("sensor", "battery_percent_precise"): "precise",
    ("sensor", "remaining_range_km"): "range",
    ("sensor", "odometer_km"): "odometer",
    ("sensor", "interior_temp_c"): "interior",
    ("sensor", "charge_limit_percent"): "limit",
    ("sensor", "remaining_charge_minutes"): "remaining",
    ("sensor", "charging_finish_time"): "finish",
    ("sensor", "charging_power_kw"): "power",
    ("sensor", "charging_voltage_v"): "voltage",
    ("sensor", "battery_min_temp_c"): "batteryMin",
    ("sensor", "last_successful_refresh"): "refreshed",
    ("binary_sensor", "is_charging"): "charging",
    ("number", "charge_limit_setting"): "setLimit",
    ("lock", "vehicle_lock"): "lock",
    ("switch", "climate_control"): "climate",
    ("switch", "steering_wheel_heat"): "steering",
    ("switch", "rearview_mirror_heat"): "mirrors",
    ("button", "open_trunk"): "trunk",
    ("button", "close_trunk"): "trunk",
    ("button", "quick_cool"): "cool",
    ("button", "quick_heat"): "heat",
    ("button", "windshield_defrost"): "defrost",
    **{("number", key): "seats" for key in VEHICLE_LEVELS},
}
_MATE_FEATURES = {
    ("sensor", "soc"): "battery",
    ("sensor", "range"): "range",
    ("sensor", "odometer"): "odometer",
    ("sensor", "inside_temp"): "interior",
    ("sensor", "battery_temp"): "batteryTemp",
    ("sensor", "charge_power"): "power",
    ("sensor", "charge_voltage"): "voltage",
    ("sensor", "charge_time_remaining"): "remaining",
    ("binary_sensor", "charging"): "charging",
    ("binary_sensor", "climate_on"): "climate",
    ("number", "climate_temp"): "climate",
    ("number", "charge_limit"): "setLimit",
    ("lock", "door_lock"): "lock",
    ("switch", "trunk"): "trunk",
    ("sensor", "steering_heat"): "steering",
    ("sensor", "mirror_heat_left"): "mirrors",
    ("sensor", "mirror_heat_right"): "mirrors",
    ("button", "climate_auto"): "climate",
    ("button", "climate_off"): "climate",
    ("button", "climate_cool"): "cool",
    ("button", "climate_heat"): "heat",
    ("button", "climate_defrost"): "defrost",
}
for _key, _feature in {
    "seat_heat_driver": "seats",
    "seat_heat_passenger": "seats",
    "seat_vent_driver": "seats",
    "seat_vent_passenger": "seats",
    "steering_heat": "steering",
    "mirror_heat": "mirrors",
}.items():
    if _feature == "seats":
        _MATE_FEATURES["sensor", _key] = _feature
    for _suffix in ("on", "off"):
        _MATE_FEATURES["button", f"{_key}_{_suffix}"] = _feature
for _position, _short in (
    ("front_left", "fl"), ("front_right", "fr"), ("rear_left", "rl"), ("rear_right", "rr")
):
    _LEAP_FEATURES["sensor", f"tire_pressure_{_position}_bar"] = "tire_" + _short
    _MATE_FEATURES["sensor", "tire_" + _short] = "tire_" + _short


def vehicle_feature(domain, reg, mate):
    if not reg or not reg.device_id:
        return None
    if reg.platform == "leapmotor":
        return _LEAP_FEATURES.get((domain, reg.translation_key))
    return _MATE_FEATURES.get((domain, mate))


_MODEL = re.compile(r"^(?:Leapmotor\s+)?([A-Z]\d{2}[A-Z]?|Lafa\s*5)(?:\b|$)", re.IGNORECASE)


def vehicle_titles(device, name, mate):
    """Use only model codes, never a VIN, account suffix or discovery identifier."""
    match = next(
        (m for s in (device.model, device.name, device.name_by_user) if s and (m := _MODEL.match(s.strip()))),
        None,
    )
    if not match and not mate and not (device.name or "").lower().startswith("leapmotor"):
        return label(device.name_by_user or device.name), label(name)
    title = "Leapmotor " + match[1].upper() if match else ("Leapmotor Mate" if mate else "Leapmotor")
    for prefix in sorted(filter(None, (device.name, device.name_by_user, title)), key=len, reverse=True):
        if name.casefold() == prefix.casefold():
            return title, title
        if name.casefold().startswith(prefix.casefold() + " "):
            name = name[len(prefix):].strip()
            if match:
                name = re.sub(r"^(?:20\d\d\s+)?[^()]{0,80}\(Shared\)\s+", "", name, flags=re.IGNORECASE)
            break
    return title, label(f"{title} {name}")


def mate_key(reg, device):
    """Match Mate discovery locally. Never send MQTT topics or registry IDs to clients."""
    if not (
        reg and reg.platform == "mqtt" and reg.device_id and reg.config_entry_id
        and device and device.id == reg.device_id and device.manufacturer == "Leapmotor"
        and device.model == "Vehicle" and device.sw_version == "Mate"
        and isinstance(reg.unique_id, str)
    ):
        return None
    for domain, identifier in device.identifiers:
        if domain == "mqtt" and "_mate_" in identifier and reg.unique_id.startswith(identifier + "_"):
            return reg.unique_id[len(identifier) + 1:]
    return None


def charge_role(domain, reg, mate):
    """Resolve unambiguous HA roles even when display names are translated or edited."""
    if not reg or not reg.device_id:
        return None
    if reg.platform == "leapmotor":
        return {
            ("binary_sensor", "is_charging"): "target",
            ("sensor", "battery_percent"): "level",
            ("sensor", "battery_percent_precise"): "precise",
            ("sensor", "charging_power_kw"): "power",
            ("sensor", "remaining_charge_minutes"): "remaining",
            ("sensor", "charge_limit_percent"): "goal",
            ("number", "charge_limit_setting"): "setting",
        }.get((domain, reg.translation_key))
    return {
        ("binary_sensor", "charging"): "target",
        ("sensor", "soc"): "level",
        ("sensor", "charge_power"): "power",
        ("sensor", "charge_time_remaining"): "remaining",
        ("number", "charge_limit"): "goal",
    }.get((domain, mate))


def mate_actions(domain, key, attrs):
    """Only HA services for the exact entity discovered on this device."""
    if domain == "lock" and key == "door_lock" and not attrs.get("code_format"):
        return ["vehicle_lock", "vehicle_unlock"]
    if domain == "switch" and attrs.get("device_class") in (None, "switch"):
        return {
            "trunk": ["vehicle_open_trunk", "vehicle_close_trunk"],
            "lock_toggle": ["vehicle_lock", "vehicle_unlock"],
            "recirculation": ["vehicle_on", "vehicle_off"],
        }.get(key, [])
    if domain == "number":
        spec = {
            "charge_limit": (50, 100, "%", "vehicle_limit"),
            "climate_temp": (18, 32, "°C", "vehicle_temperature"),
            "fan_level": (1, 100, "", "vehicle_level"),
        }.get(key)
        if spec and all(number(attrs.get(k)) for k in ("min", "max", "step")):
            low, high, unit, action = spec
            if (
                low <= attrs["min"] < attrs["max"] <= high
                and float(attrs["min"]).is_integer()
                and float(attrs["max"]).is_integer()
                and attrs["step"] == 1
                and (attrs.get("unit_of_measurement") or "") == unit
            ):
                return [action]
    return []


def vehicle_actions(domain, reg, attrs):
    if not reg or reg.platform != "leapmotor" or not reg.device_id or not reg.config_entry_id:
        return []
    key = reg.translation_key
    category = attrs.get("device_class")
    if domain == "button" and category is None and key in VEHICLE_BUTTONS:
        return ["vehicle_" + key]
    if domain == "switch" and category in (None, "switch") and key in VEHICLE_SWITCHES:
        return ["vehicle_on", "vehicle_off"]
    if domain == "lock" and key == "vehicle_lock" and not attrs.get("code_format"):
        return ["vehicle_lock", "vehicle_unlock"]
    if domain == "number" and (key in VEHICLE_LEVELS or key == "charge_limit_setting"):
        limit = key == "charge_limit_setting"
        low, high = (1, 100) if limit else (0, 3)
        if (
            all(number(attrs.get(k)) for k in ("min", "max", "step"))
            and low <= attrs["min"] < attrs["max"] <= high
            and float(attrs["min"]).is_integer()
            and float(attrs["max"]).is_integer()
            and attrs["step"] == 1
        ):
            return ["vehicle_limit" if limit else "vehicle_level"]
    return []


def is_sound_button(reg):
    """Use HA registry metadata, never a translated label or a caller-provided service."""
    return bool(
        reg
        and reg.platform == "icloud"
        and reg.translation_key == "play_sound"
        and isinstance(reg.unique_id, str)
        and reg.unique_id.endswith("_play_sound")
    )


def requires_confirmation(action):
    return action.startswith(("vehicle_", "access_"))


def allowed(domain, attrs, grouped=False, *, reg=None, mate=None):
    """Project the actual supported features. A read grant never implies these rights."""
    devclass = attrs.get("device_class")
    if (
        grouped
        or (devclass is not None and not isinstance(devclass, str))
        or "entity_id" in attrs
        or bool(attrs.get("group_members"))
    ):
        return []
    flags = attrs.get("supported_features", 0)
    flags = (
        flags if isinstance(flags, int) and not isinstance(flags, bool) and 0 <= flags <= 2**31 - 1 else 0
    )
    if reg and reg.platform == "leapmotor":
        return vehicle_actions(domain, reg, attrs)
    if reg and reg.platform == "mqtt" and mate and domain in {"number", "switch", "lock"}:
        return mate_actions(domain, mate, attrs)
    if domain == "button" and is_sound_button(reg) and devclass is None:
        return ["play_sound"]
    # Keep ordinary HA controls bound to their actual entity and service. We
    # cannot collect lock PINs or turn an arbitrary script into a device action.
    if reg and reg.device_id and reg.config_entry_id:
        if domain == "lock" and not attrs.get("code_format"):
            return ["access_lock", "access_unlock"] + (["access_unlatch"] if flags & 1 else [])
        if domain == "cover" and devclass in {"garage", "gate", "door", "window"}:
            return [
                "access_" + verb
                for verb, bit in (("open", 1), ("close", 2), ("position", 4), ("stop", 8))
                if flags & bit
            ]
        if domain == "button" and reg.platform != "icloud" and devclass is None and not reg.entity_category:
            return ["access_press"]
    if domain == "input_button" and reg and reg.platform == "input_button":
        return ["access_press"]
    if devclass in ACCESS:
        return []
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


def service(domain, action, attrs, value=None, *, reg=None, mate=None):
    """Return a known service and a fresh, minimal argument map."""
    require(action in allowed(domain, attrs, reg=reg, mate=mate))
    if action.startswith("access_"):
        if action == "access_position":
            require(type(value) is int and 0 <= value <= 100)
            return "set_cover_position", {"position": value}
        require(value is None)
        return {
            "access_lock": "lock",
            "access_unlock": "unlock",
            "access_unlatch": "open",
            "access_press": "press",
            "access_open": "open_cover",
            "access_close": "close_cover",
            "access_stop": "stop_cover",
        }[action], {}
    if action.startswith("vehicle_"):
        if domain == "number":
            require(type(value) is int and attrs["min"] <= value <= attrs["max"])
            return "set_value", {"value": value}
        require(value is None)
        if domain == "button":
            return "press", {}
        if domain == "switch" and mate in {"trunk", "lock_toggle"}:
            return ("turn_on" if action in {"vehicle_open_trunk", "vehicle_lock"} else "turn_off"), {}
        return {
            "vehicle_on": "turn_on",
            "vehicle_off": "turn_off",
            "vehicle_lock": "lock",
            "vehicle_unlock": "unlock",
        }[action], {}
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
    if domain == "button" and action == "play_sound":
        return "press", {}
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


def confirmed(action, value, state, attrs, *, domain=None):
    """Only assert a postcondition actually observed in Home Assistant."""
    if state in {"", "unknown", "unavailable"} or attrs.get("assumed_state", False) is not False:
        return False
    if action in ("vehicle_limit", "vehicle_level", "vehicle_temperature"):
        try:
            return float(state) == value
        except (ValueError, TypeError):
            return False
    if requires_confirmation(action):
        if domain == "switch" and action in {
            "vehicle_lock", "vehicle_unlock", "vehicle_open_trunk", "vehicle_close_trunk"
        }:
            return state == ("on" if action in {"vehicle_lock", "vehicle_open_trunk"} else "off")
        # A press timestamp only confirms a request, never physical movement.
        if action == "access_position":
            return attrs.get("current_position") == value
        return state == {
            "access_lock": "locked",
            "access_unlock": "unlocked",
            "access_unlatch": "open",
            "access_open": "open",
            "access_close": "closed",
            "vehicle_on": "on",
            "vehicle_off": "off",
            "vehicle_lock": "locked",
            "vehicle_unlock": "unlocked",
        }.get(action)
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
