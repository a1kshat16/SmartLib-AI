"""Launch API/UI and background workers, optionally on a private LAN address."""

import argparse
import ipaddress
import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PRIVATE_NETWORKS = tuple(ipaddress.ip_network(n) for n in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16"))


def parse_args():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", default="127.0.0.1", help="Loopback or one private LAN IPv4 address")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--allow-insecure-lan", action="store_true", help="Demo-only HTTP on trusted Wi-Fi")
    parser.add_argument("--cert", type=Path, help="Trusted HTTPS certificate (PEM)")
    parser.add_argument("--key", type=Path, help="HTTPS private key (PEM)")
    args = parser.parse_args()
    try:
        host = ipaddress.IPv4Address(args.host)
    except ipaddress.AddressValueError:
        parser.error("Host must be an IPv4 address.")
    if not (host.is_loopback or any(host in network for network in PRIVATE_NETWORKS)):
        parser.error("Use loopback or a specific private LAN IPv4, never 0.0.0.0.")
    if not 1 <= args.port <= 65535:
        parser.error("Port must be between 1 and 65535.")
    if bool(args.cert) != bool(args.key):
        parser.error("Provide both --cert and --key for HTTPS.")
    if args.cert and not (args.cert.is_file() and args.key.is_file()):
        parser.error("HTTPS certificate/key file not found.")
    if not host.is_loopback and not args.cert and not args.allow_insecure_lan:
        parser.error("Use trusted HTTPS, or explicitly allow insecure LAN for demo data only.")
    return args


def main():
    args = parse_args()
    if not (ROOT / "frontend/dist/index.html").exists():
        raise SystemExit("Build the frontend first: cd frontend; npm ci; npm run build")
    url = f"{'https' if args.cert else 'http'}://{args.host}:{args.port}"
    env = dict(os.environ, PUBLIC_APP_URL=url, API_HOST=args.host, API_PORT=str(args.port))
    # Never permit real recipients while serving an insecure mobile demo.
    if args.allow_insecure_lan and not args.cert:
        env.update(SMTP_HOST="127.0.0.1", SMTP_PORT="1025", SMTP_SECURITY="none",
                   SMTP_USERNAME="", SMTP_PASSWORD="", SMTP_FROM="SmartLib AI <library@smartlib.local>",
                   SMTP_ALLOW_DEMO_RECIPIENTS="true", ALLOW_CLOUD_PROCESSING="false", AI_PROVIDER="ollama")
        print("DEMO HTTP: only use test accounts/data on your own trusted Wi-Fi. Real SMTP/cloud processing disabled.", flush=True)
    # Fail closed if a prior database has more than the designated administrator.
    subprocess.run([sys.executable, "-m", "scripts.check_single_admin"], cwd=ROOT, env=env, check=True)
    server = [sys.executable, "-m", "uvicorn", "backend.app.main:app",
              "--host", args.host, "--port", str(args.port)]
    if args.cert:
        server.extend(["--ssl-certfile", str(args.cert.resolve()), "--ssl-keyfile", str(args.key.resolve())])
    commands = [
        server,
        [sys.executable, "-m", "scripts.notification_worker", "--watch", "--interval", "30"],
        [sys.executable, "-m", "scripts.expire_reservations", "--actor", "smartlib_admin", "--watch", "--interval", "60"],
    ]
    workers = []
    print(f"Open SmartLib: {url}", flush=True)
    print(f"Sign in (all accounts): {url}/login | Student registration: {url}/register", flush=True)
    print("Local email inbox (laptop): http://127.0.0.1:8025", flush=True)
    try:
        for command in commands:
            workers.append(subprocess.Popen(command, cwd=ROOT, env=env))
        while all(process.poll() is None for process in workers):
            time.sleep(1)
        raise SystemExit("A SmartLib process stopped. Review terminal logs.")
    except KeyboardInterrupt:
        print("Stopping SmartLib processes.")
    finally:
        for process in workers:
            if process.poll() is None:
                process.terminate()
        for process in workers:
            try:
                process.wait(timeout=8)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()


if __name__ == "__main__":
    main()
