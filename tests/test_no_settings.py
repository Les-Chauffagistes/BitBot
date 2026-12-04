import subprocess
import sys


def test_server_modules_do_not_load_settings():
    """services et handlers doivent s'importer sans configuration (CI sans .env)."""
    code = (
        "import sys, server.services, server.handlers; "
        "assert 'settings' not in sys.modules, 'settings importé'; "
        "assert 'init' not in sys.modules, 'init importé'"
    )
    result = subprocess.run([sys.executable, "-c", code], capture_output = True, text = True)

    assert result.returncode == 0, result.stderr
