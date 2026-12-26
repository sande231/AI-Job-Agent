"""Start one server with its SQLite working directory on a dedicated volume."""
import os
import sys
from pathlib import Path

if os.getenv("RAILWAY_ENVIRONMENT_ID") and os.getenv("RAILWAY_VOLUME_MOUNT_PATH") != "/data":
    raise SystemExit("Attach the service volume at /data first.")
root = Path("/data")
if not any(row.split()[4] == str(root) for row in Path("/proc/self/mountinfo").read_text().splitlines()):
    raise SystemExit("Persistent mount missing at /data.")
os.umask(0o077)
folder = root / "agent"
if folder.is_symlink():
    raise SystemExit("Unexpected storage path.")
folder.mkdir(mode=0o700, exist_ok=True)
if os.getuid() == 0:
    os.chown(folder, 10001, 10001)
    os.setgroups([])
    os.setgid(10001)
    os.setuid(10001)
os.chdir(folder)
os.environ["ENABLE_EMAIL_SCHEDULER"] = "false"
sys.path.insert(0, "/srv/backend")
from gateway import create_app, password
import uvicorn

secret = password()
from main import app as api
uvicorn.run(create_app(api, "/srv/ui", secret), host="0.0.0.0",
            port=int(os.getenv("PORT", "8080")), access_log=False, ws="none")
