"""Where the agent keeps its pairing (secret included) and its buffer. systemd provides the folders; tests and
manual runs can point elsewhere with B2B_AGENT_CONFIG_DIR and B2B_AGENT_STATE_DIR."""
import json
import os
import pwd


def config_dir():
    return os.environ.get("B2B_AGENT_CONFIG_DIR") or os.environ.get("CONFIGURATION_DIRECTORY") or "/etc/b2b-agent"


def state_dir():
    return os.environ.get("B2B_AGENT_STATE_DIR") or os.environ.get("STATE_DIRECTORY") or "/var/lib/b2b-agent"


def load_pairing():
    try:
        with open(os.path.join(config_dir(), "agent.json")) as f:
            return json.load(f)
    except FileNotFoundError:
        return None


def save_pairing(data):
    d = config_dir()
    os.makedirs(d, exist_ok=True)
    path = os.path.join(d, "agent.json")
    tmp = path + ".tmp"
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)  # only the agent's own user can read the secret
    with os.fdopen(fd, "w") as f:
        json.dump(data, f, indent=1)
    if os.geteuid() == 0:  # paired with sudo: hand the file to the service user
        try:
            u = pwd.getpwnam("b2b-agent")
            os.chown(tmp, u.pw_uid, u.pw_gid)
        except KeyError:
            pass
    os.replace(tmp, path)
    return path


def save_json(name, data):
    os.makedirs(state_dir(), exist_ok=True)
    path = os.path.join(state_dir(), name)
    with open(path + ".tmp", "w") as f:
        json.dump(data, f)
    os.replace(path + ".tmp", path)


def load_json(name):
    try:
        with open(os.path.join(state_dir(), name)) as f:
            return json.load(f)
    except (FileNotFoundError, ValueError):
        return None
