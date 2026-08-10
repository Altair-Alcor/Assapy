#!/usr/bin/env python3

import socket
import threading
import hashlib
import datetime
import sys
import traceback
import time

VERSION = "1.3-full"
HOST = "127.0.0.1"
PORT = 12345
LOG_FILE = "chat_log.txt"
SERVER_START = time.time()

ANSI_RESET = "\033[0m"
ANSI_MOVE_UP = "\033[F"
ANSI_CLEAR_LINE = "\033[K"

ROLE_COLORS = {
    "commander": "\033[93m",
    "field": "\033[92m",
    "analyst": "\033[91m"
}
ROLE_LABELS = {
    "commander": "L",
    "field": "Field",
    "analyst": "Analyst"
}

COLOR_CYCLE = [
    ["\033[94m", "\033[34m"],
    ["\033[95m", "\033[35m"],
    ["\033[92m", "\033[32m"],
    ["\033[93m", "\033[33m"],
    ["\033[91m", "\033[31m"],
    ["\033[96m", "\033[36m"]
]

USERS = {
    "iim": {
        "pw": hashlib.sha256("aqwertyia".encode()).hexdigest(),
        "role": "commander"
    },
    "nothim": {
        "pw": hashlib.sha256("aes123".encode()).hexdigest(),
        "role": "field"
    },
    "uwho": {
        "pw": hashlib.sha256("ks380".encode()).hexdigest(),
        "role": "analyst"
    }
}

user_tone_idx = {}

connections = []
connections_lock = threading.Lock()

def log(entry):
    ts = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    line = f"[{ts}] {entry}\n"
    try:
        with open(LOG_FILE, "a") as f:
            f.write(line)
    except Exception:
        print("LOG WRITE ERROR", file=sys.stderr)
    print(line.rstrip())

def uptime_seconds():
    return int(time.time() - SERVER_START)

def uptime_hms():
    s = uptime_seconds()
    h = s // 3600
    m = (s % 3600) // 60
    sec = s % 60
    return f"{h:02d}:{m:02d}:{sec:02d}"

def current_cycle_index():
    minutes = uptime_seconds() // 60
    idx = (minutes // 10) % len(COLOR_CYCLE)
    return idx

def next_tone_for_user(username):
    base_idx = current_cycle_index()
    palette = COLOR_CYCLE[base_idx]
    idx = user_tone_idx.get(username, 0)
    tone = palette[idx % len(palette)]
    user_tone_idx[username] = (idx + 1) % len(palette)
    return tone

def format_uptime_stamp():
    return uptime_hms()

def safe_role_label(role, username):
    lbl = ROLE_LABELS.get(role)
    if lbl:
        return lbl
    if username:
        return username
    return "Ajan"

def format_message_for_client(username, role, msg):
    stamp = format_uptime_stamp()
    role_color = ROLE_COLORS.get(role, ANSI_RESET)
    time_color = next_tone_for_user(username)
    label = safe_role_label(role, username)
    return f"{time_color}{{{stamp}}}{ANSI_RESET} {role_color}{label}{ANSI_RESET}: {msg}"

def format_message_plain(username, role, msg):
    stamp = format_uptime_stamp()
    label = safe_role_label(role, username)
    return f"{{{stamp}}} {label}: {msg}"

def safe_recv(conn, bufsize=4096, timeout=300):
    try:
        conn.settimeout(timeout)
        data = conn.recv(bufsize)
        if not data:
            return None
        return data
    except Exception:
        return None

def clear_last_input_line_sequence():
    return ANSI_MOVE_UP + ANSI_CLEAR_LINE

def send_prompt_to_conn(conn):
    try:
        conn.sendall(b"> ")
    except Exception:
        pass

def add_connection(conn, addr, username, role, reported_ip=None, peer=None):
    with connections_lock:
        connections.append({
            "conn": conn,
            "addr": addr,
            "username": username,
            "role": role,
            "reported_ip": reported_ip,
            "peer": peer
        })

def remove_connection_by_conn(conn):
    with connections_lock:
        for entry in list(connections):
            if entry["conn"] is conn:
                try:
                    connections.remove(entry)
                except ValueError:
                    pass
                break

def broadcast_message(formatted_msg, sender_conn=None):
    with connections_lock:
        for entry in list(connections):
            target = entry["conn"]
            try:
                if target is sender_conn:
                    try:
                        target.sendall(clear_last_input_line_sequence().encode())
                    except Exception:
                        pass
                target.sendall(f"{formatted_msg}\n".encode())
            except Exception:
                try:
                    target.close()
                except Exception:
                    pass
                try:
                    connections.remove(entry)
                except Exception:
                    pass

def get_real_ip_and_rdns(conn, accept_addr, initial_reported=None):
    try:
        peer = conn.getpeername()
    except Exception:
        peer = accept_addr
    reported_ip = initial_reported
    if isinstance(peer, (list, tuple)):
        real_peer_ip = peer[0]
    else:
        real_peer_ip = str(peer)
    real_ip = reported_ip or real_peer_ip
    rdns = None
    try:
        import socket as _s
        rdns = _s.gethostbyaddr(real_ip)[0]
    except Exception:
        rdns = None
    return real_ip, rdns, peer

def handle_client(conn, addr):
    username = None
    role = None
    reported_ip = None
    peer = None
    real_ip = None
    try:
        first_line = None
        try:
            conn.settimeout(0.2)
            try:
                peek_bytes = conn.recv(1024, socket.MSG_PEEK)
            except (AttributeError, OSError):
                peek_bytes = None
            finally:
                conn.settimeout(None)
            if peek_bytes:
                try:
                    s = peek_bytes.decode(errors="ignore")
                    first_line = s.splitlines()[0].strip() if s.splitlines() else None
                except Exception:
                    first_line = None
        except Exception:
            first_line = None

        if first_line and first_line.startswith("PROXY "):
            conn.settimeout(2)
            raw = b""
            try:
                raw = conn.recv(4096)
            except Exception:
                raw = b""
            finally:
                conn.settimeout(None)
            try:
                line = raw.decode(errors="ignore").splitlines()[0].strip()
                parts = line.split()
                if len(parts) >= 6:
                    reported_ip = parts[2]
            except Exception:
                reported_ip = None

        conn.sendall(b"Username: ")
        data = safe_recv(conn)
        if data is None:
            conn.close(); return
        username = data.decode(errors="ignore").strip()

        conn.sendall(b"Password: ")
        data = safe_recv(conn)
        if data is None:
            conn.close(); return
        password = data.decode(errors="ignore").strip()
        hashed_pw = hashlib.sha256(password.encode()).hexdigest()

        user = USERS.get(username)
        real_ip, rdns, peer = get_real_ip_and_rdns(conn, addr, reported_ip)

        if not user or user.get("pw") != hashed_pw:
            conn.sendall(b"Access denied.\n")
            log(f"[FAIL] Login rejected: {username} from IP={real_ip} rdns={rdns} accept_addr={addr} peer={peer}")
            conn.close(); return

        role = user.get("role", "field")
        display_name = username
        welcome_templates = {
            "commander": f"Welcome, {display_name}.",
            "field":     f"Welcome, {display_name}. Your task is ready.",
            "analyst":   f"Welcome, {display_name}. The data is waiting."
        }
        welcome_msg = welcome_templates.get(role, f"Welcome, {display_name}.")

        conn.sendall(f"{welcome_msg}\nType /help for available commands.\n".encode())

        real_ip, rdns, peer = get_real_ip_and_rdns(conn, addr, reported_ip)

        log(f"[LOGIN] {username} ({role}) IP={real_ip} rdns={rdns} accept_addr={addr} peer={peer}")

        add_connection(conn, addr, username, role, reported_ip=reported_ip, peer=peer)

        join_msg = format_message_for_client(username, role, "connected")
        broadcast_message(join_msg, sender_conn=conn)

        send_prompt_to_conn(conn)

        while True:
            data = safe_recv(conn)
            if data is None:
                log(f"[DISCONNECT] {username} from {real_ip}")
                break
            msg = data.decode(errors="ignore").rstrip("\n").strip()
            if msg == "":
                send_prompt_to_conn(conn)
                continue

            low = msg.lower()

            if low.startswith("/exit"):
                conn.sendall(b"Closing connection...\n")
                log(f"[LOGOUT] {username} from {real_ip}")
                break
            if low.startswith("/help"):
                conn.sendall(b"Commands: /exit, /help, /whoami, /who\n")
                send_prompt_to_conn(conn)
                continue
            if low.startswith("/whoami"):
                role_label = safe_role_label(role, username)
                conn.sendall(f"User: {username}  Role: {role} ({role_label})\n".encode())
                send_prompt_to_conn(conn)
                continue
            if low.startswith("/who"):
                with connections_lock:
                    lst = []
                    for e in connections:
                        ip = e.get("reported_ip") or (e.get("peer")[0] if isinstance(e.get("peer"), (list,tuple)) else e.get("peer"))
                        lst.append(f"{e['username']}@{ip}")
                conn.sendall(("\n".join(lst) + "\n").encode())
                send_prompt_to_conn(conn)
                continue

            formatted_client = format_message_for_client(username, role, msg)
            plain_log = format_message_plain(username, role, msg)

            print(formatted_client)
            log(f"[MSG] {username} from IP={real_ip}: {plain_log}")

            broadcast_message(formatted_client, sender_conn=conn)

            with connections_lock:
                for entry in list(connections):
                    try:
                        entry["conn"].sendall(b"> ")
                    except Exception:
                        try:
                            entry["conn"].close()
                        except Exception:
                            pass
                        try:
                            connections.remove(entry)
                        except Exception:
                            pass

    except Exception:
        err = traceback.format_exc()
        log(f"[ERROR] handler exception for {addr}: {err}")
    finally:
        try:
            remove_connection_by_conn(conn)
        except Exception:
            pass
        try:
            conn.close()
        except Exception:
            pass
        try:
            if username and role:
                leave_msg = format_message_for_client(username, role, "disconnected")
                broadcast_message(leave_msg, sender_conn=None)
        except Exception:
            pass

def start_server():
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    try:
        s.bind((HOST, PORT))
        s.listen(16)
        print(f"RP Chat Server {VERSION} listening on {HOST}:{PORT}")
        log(f"[SERVER] Started version {VERSION} on {HOST}:{PORT}")
        while True:
            try:
                conn, addr = s.accept()
                t = threading.Thread(target=handle_client, args=(conn, addr), daemon=True)
                t.start()
            except KeyboardInterrupt:
                print("\nServer stopped.")
                break
            except Exception:
                log("[ERROR] Accept loop failure:\n" + traceback.format_exc())
    finally:
        try:
            s.close()
        except Exception:
            pass
        log("[SERVER] Stopped")

if __name__ == "__main__":
    start_server()
