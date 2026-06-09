"""Load codesync.yaml and resolve a (system, location) into a sync target."""
import os

import yaml

from .errors import CodesyncError

CONFIG_NAME = "codesync.yaml"


def default_config_path():
    """The user-level default config: ~/.config/codesync/codesync.yaml."""
    return os.path.join(os.path.expanduser("~"), ".config", "codesync", CONFIG_NAME)


def find_config(cwd):
    """Locate the config to use: a project-local file in `cwd` wins, otherwise
    the user-level default. Raise CodesyncError if neither exists."""
    for path in (os.path.join(cwd, CONFIG_NAME), default_config_path()):
        if os.path.isfile(path):
            return path
    raise CodesyncError(
        f"no {CONFIG_NAME} found — looked in {cwd} and {default_config_path()}; "
        f"run ./setup.sh to create the default, or add {CONFIG_NAME} here")


def load_config(path):
    """Read and minimally validate the codesync.yaml file at `path`."""
    try:
        with open(path) as f:
            data = yaml.safe_load(f)
    except FileNotFoundError:
        raise CodesyncError(f"no config file at {path}")
    except yaml.YAMLError as e:
        raise CodesyncError(f"could not parse {path}: {e}")
    if not isinstance(data, dict):
        raise CodesyncError(f"{path} must be a mapping with a 'systems:' section")
    return data


def _as_list(value, key):
    """Coerce a config value that is expected to be a list of strings."""
    if value is None:
        return []
    if not isinstance(value, list):
        raise CodesyncError(f"'{key}' must be a list in {CONFIG_NAME}")
    return [str(v) for v in value]


def _pick(kind, items, name):
    """Resolve `name` within the mapping `items`, auto-selecting the only entry
    when `name` is None. `kind` ('system'/'location') is used in error messages."""
    if name is None:
        if len(items) == 1:
            return next(iter(items))
        raise CodesyncError(f"more than one {kind}; specify one: "
                            + ", ".join(sorted(items)))
    if name not in items:
        raise CodesyncError(f"unknown {kind} '{name}'; defined: "
                            + ", ".join(sorted(items)))
    return name


def _inherited_list(key, *scopes):
    """First scope that defines `key` wins (call as location, system, defaults)."""
    for scope in scopes:
        if isinstance(scope, dict) and key in scope:
            return _as_list(scope.get(key), key)
    return []


def resolve(config, system_name, location_name):
    """Resolve (system, location) into a normalized sync target dict.

    Keys: system, location, host, user, key, port, local, remote, exclude,
    rsync_flags. exclude/rsync_flags follow location > system > defaults.
    """
    systems = config.get("systems")
    if not isinstance(systems, dict) or not systems:
        raise CodesyncError(f"{CONFIG_NAME} defines no systems under 'systems:'")

    system_name = _pick("system", systems, system_name)
    system = systems[system_name] or {}
    if not isinstance(system, dict):
        raise CodesyncError(f"system '{system_name}' must be a mapping")

    host = system.get("host")
    if not host:
        raise CodesyncError(f"system '{system_name}' is missing 'host'")

    locations = system.get("locations")
    if not isinstance(locations, dict) or not locations:
        raise CodesyncError(f"system '{system_name}' defines no locations under 'locations:'")

    location_name = _pick("location", locations, location_name)
    location = locations[location_name] or {}
    if not isinstance(location, dict):
        raise CodesyncError(f"location '{location_name}' must be a mapping")

    local = location.get("local")
    remote = location.get("remote")
    if not local:
        raise CodesyncError(f"location '{location_name}' on '{system_name}' is missing 'local'")
    if not remote:
        raise CodesyncError(f"location '{location_name}' on '{system_name}' is missing 'remote'")

    defaults = config.get("defaults") or {}
    if not isinstance(defaults, dict):
        raise CodesyncError(f"'defaults' must be a mapping in {CONFIG_NAME}")

    return {
        "system": system_name,
        "location": location_name,
        "host": str(host),
        "user": str(system["user"]) if system.get("user") else None,
        "key": str(system["key"]) if system.get("key") else None,
        "port": system.get("port"),
        "local": str(local),
        "remote": str(remote),
        "exclude": _inherited_list("exclude", location, system, defaults),
        "rsync_flags": _inherited_list("rsync_flags", location, system, defaults),
    }
