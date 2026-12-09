"""បង្កើត icon 'AI Video Grader' នៅលើ Desktop និងក្នុង Start Menu (Windows)"""
import os
import subprocess
import sys

here = os.path.dirname(os.path.abspath(__file__))
pythonw = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
app = os.path.join(here, "app.py")
icon = os.path.join(here, "icon.ico")


def q(s):  # PowerShell single-quote
    return "'" + s.replace("'", "''") + "'"


for folder_expr in ("[Environment]::GetFolderPath('Desktop')",
                    "[Environment]::GetFolderPath('Programs')"):
    script = (
        f"$p = Join-Path {folder_expr} 'AI Video Grader.lnk';"
        "$s = (New-Object -ComObject WScript.Shell).CreateShortcut($p);"
        f"$s.TargetPath = {q(pythonw)};"
        f"$s.Arguments = {q(chr(34) + app + chr(34))};"
        f"$s.WorkingDirectory = {q(here)};"
        f"$s.IconLocation = {q(icon)};"
        "$s.Save()"
    )
    subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass",
                    "-Command", script], check=True)

print("Shortcut created on Desktop and Start Menu.")
