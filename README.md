# Role-Based Terminal Chat Server

A multi-threaded terminal chat server written in Python using native `socket` and `threading` libraries. It features role-based user authentication, dynamic ANSI color formatting, and logging support.

## Features

- **Role-Based Users:** Custom roles (`commander`, `field`, `analyst`) with dedicated color codes and labels.
- **SHA-256 Authentication:** Secure password verification using SHA-256 hashes.
- **Real-Time Broadcasting:** Messages are broadcasted live to all connected clients.
- **Dynamic ANSI Styling:** Automatic color rotation for timestamps based on server uptime.
- **PROXY Protocol Support:** Detects real client IP addresses when deployed behind proxy servers or load balancers (e.g., HAProxy).
- **Log Management:** Automatically logs logins, disconnects, chat messages, and errors to `chat_log.txt`.

---

## Pre-Configured Users

| Username | Password | Role |
| :--- | :--- | :--- |
| `iim` | `aqwertyia` | Commander |
| `nothim` | `aes123` | Field |
| `uwho` | `ks380` | Analyst |

---

## Getting Started

### Prerequisites
- **Python 3.x** (No third-party dependencies required).

### 1. Start the Server
Run the script directly from your terminal:

```bash
python3 assapy.py
```

By default, the server listens on ```127.0.0.1:12345.```
## 2. Connect a Client
You can connect to the server using standard network tools like ```netcat``` or ```telnet```:
```:nc 127.0.0.1 12345```:
Enter your credentials when prompted to join the chat session.

## Available Commands
Once connected, you can use the following in-chat commands:
* ```/help```: — Displays available commands.

* ```/whoami``` — Shows your current username and role.

* ```/who``` — Lists all currently active users and their IP addresses.

* ```/exit``` — Safely closes your connection to the server.
