"""SPEC-001 AC9: byte-for-byte parity with the Innamark reference implementation (D-015).

Set INNAMARK_CLI to a command that embeds a hex payload into stdin text, e.g.
  INNAMARK_CLI="java -jar innamark-cli.jar add -m {hex}"
The fixed texts and payloads below must give identical output. Any deviation becomes a decision record.
"""

import os
import shlex
import subprocess

import pytest

from conftest import make_text
from leaktrace.fingerprint.embed import embed

pytestmark = pytest.mark.oracle

CASES = [(make_text(n, seed=s), bytes((s * 37 + i) % 256 for i in range(7))) for n, s in [(120, 1), (500, 2), (1500, 3)]]


@pytest.mark.parametrize("text,payload", CASES)
def test_matches_reference_cli(text, payload):
    cmd = os.environ.get("INNAMARK_CLI")
    if not cmd:
        pytest.skip("INNAMARK_CLI not set; reference oracle unavailable")
    out = subprocess.run(shlex.split(cmd.format(hex=payload.hex())), input=text, capture_output=True,
                         text=True, check=True, timeout=60).stdout
    assert out.rstrip("\n") == embed(text, payload)
