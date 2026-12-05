"""Generate speech audio with the Windows built-in SAPI voice engine."""
import json
import os
import subprocess
import tempfile
from pathlib import Path


SAPI_SCRIPT = r'''
$payload = [Console]::In.ReadToEnd() | ConvertFrom-Json
$voice = New-Object -ComObject SAPI.SpVoice
$stream = New-Object -ComObject SAPI.SpFileStream
$stream.Open($payload.path, 3, $false)
$voice.AudioOutputStream = $stream
[void]$voice.Speak($payload.text)
$stream.Close()
'''


def create_speech_file(text: str) -> str:
    """Synthesize text to a temporary WAV file using an installed Windows voice."""
    if os.name != "nt":
        raise RuntimeError("Windows built-in speech is available only on Windows")

    descriptor, filename = tempfile.mkstemp(prefix="claimledger-", suffix=".wav")
    os.close(descriptor)
    try:
        result = subprocess.run(
            ["powershell.exe", "-NoLogo", "-NoProfile", "-NonInteractive", "-Command", SAPI_SCRIPT],
            input=json.dumps({"path": filename, "text": text}),
            text=True,
            capture_output=True,
            timeout=45,
            check=False,
        )
        path = Path(filename)
        if result.returncode or not path.exists() or path.stat().st_size < 44:
            detail = result.stderr.strip() or "Windows speech synthesis failed"
            raise RuntimeError(detail)
        return filename
    except Exception:
        Path(filename).unlink(missing_ok=True)
        raise
