import subprocess
import sys


def test_verbose_shows_debug_messages_and_the_exit_code_reaches_the_shell(tmp_path):
    notes = tmp_path / "notes.txt"
    notes.write_text("one\ntwo\n", encoding="utf-8")
    command = [sys.executable, "-m", "dedlin", "--verbose", "exec", str(notes), "-c", "1 DELETE", "-c", "NONSENSE"]
    result = subprocess.run(command, capture_output=True, text=True, check=False)
    assert "[DEBUG] dedlin.document: Deleted" in result.stdout
    assert result.returncode == 1
