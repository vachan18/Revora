# ruff: noqa: E722, F841
# Controlled Python Test Fixture for Static Security & Quality Scanners
import hashlib
import pickle
import subprocess

import yaml


def execute_user_command(user_input):
    # Command injection vulnerability via shell=True (Bandit B602, Ruff S602)
    return subprocess.Popen(user_input, shell=True)

def query_user(user_id):
    # SQL Injection via string formatting (Bandit B608, Ruff S608)
    query = f"SELECT * FROM users WHERE id = '{user_id}'"
    return query

def hash_user_password(password):
    # Weak cryptographic hash MD5 (Bandit B303)
    return hashlib.md5(password.encode()).hexdigest()

def deserialize_session(payload):
    # Insecure deserialization via pickle (Bandit B301, Ruff S301)
    return pickle.loads(payload)

def load_config(raw_yaml):
    # Unsafe YAML deserialization (Bandit B506)
    return yaml.load(raw_yaml, Loader=yaml.Loader)

def execute_dynamic(code_str):
    # Dangerous eval call (Bandit B307)
    return eval(code_str)

def mutable_default_issue(item, accumulator=[]):
    # Mutable default argument (Ruff B006)
    accumulator.append(item)
    return accumulator

def bare_except_issue():
    # Bare except statement (Ruff E722)
    try:
        x = 1 / 0
    except:
        pass

# Hardcoded AWS access key ID (Secret Scanner REV-SEC-AWS-KEY)
AWS_ACCESS_KEY = "AKIA1234567890ABCDEF"

# Hardcoded GitHub token (Secret Scanner REV-SEC-GITHUB-TOKEN)
GITHUB_SECRET_TOKEN = "ghp_1234567890abcdefghijklmnopqrstuvwxyz12"

