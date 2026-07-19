"""
Shared secret-loading helper. Works both as a standalone CLI script (reads .env via
python-dotenv) and inside Streamlit -- locally (.streamlit/secrets.toml, gitignored) or on
Streamlit Community Cloud (secrets configured in the app dashboard, never committed to the repo).
"""
import os

from dotenv import load_dotenv

load_dotenv()


def get_secret(key: str) -> str:
    try:
        import streamlit as st
        return st.secrets[key]
    except Exception:
        pass
    return os.environ[key]


def get_secret_optional(key: str):
    """Like get_secret, but returns None instead of raising when the key isn't set anywhere.
    Used for optional gates (e.g. DEMO_PASSCODE) that only apply when explicitly configured."""
    try:
        import streamlit as st
        if key in st.secrets:
            return st.secrets[key]
    except Exception:
        pass
    return os.environ.get(key)
