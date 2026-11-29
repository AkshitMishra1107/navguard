"""Save a hidden terminal entry using native Windows encryption; no network I/O."""

import argparse
import getpass

from navguard.config import ROOT
from navguard.credentials import save_windows_gemini

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--model", default="")
args = parser.parse_args()
secret = getpass.getpass("Gemini API key (hidden): ")
try:
    save_windows_gemini(ROOT, secret, args.model)
finally:
    secret = None
print("Key encrypted for this Windows user. No network request was made.")
