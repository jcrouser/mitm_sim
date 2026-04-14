from flask import Flask, render_template, request, redirect, session, jsonify
import time, json, os

app = Flask(__name__)
app.secret_key = "dev-secret"

LOG_FILE = "data/log.jsonl"

USERS = {
    "alice": {"pub": "ALICE_PUB"},
    "bob": {"pub": "BOB_PUB"},
    "mallory": {"pub": "MALLORY_PUB"}
}

# Global state (fine for a single-session classroom demo)
STATE = {
    "mitm_enabled": True,
    "messages": []  # list of dicts
}

def log_event(actor, action, details):
    entry = {
        "ts": time.strftime("%H:%M:%S"),
        "actor": actor,
        "action": action,
        "details": details
    }
    with open(LOG_FILE, "a") as f:
        f.write(json.dumps(entry) + "\n")

@app.route("/", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        user = request.form["username"].lower()
        if user in USERS:
            session["user"] = user
            log_event(user, "login", {})
            return redirect("/chat")
    return render_template("login.html")

@app.route("/chat")
def chat():
    user = session.get("user")
    if not user:
        return redirect("/")
    return render_template("chat.html", user=user, pub=USERS[user]["pub"])

@app.route("/get_key", methods=["POST"])
def get_key():
    requester = session["user"]
    target = request.json["target"]

    key = USERS[target]["pub"]
    intercepted = False

    if STATE["mitm_enabled"] and requester != "mallory":
        # Mallory substitutes key
        key = USERS["mallory"]["pub"]
        intercepted = True

    log_event(requester, "get_key", {
        "target": target,
        "returned_key": key,
        "intercepted": intercepted
    })

    return jsonify({"key": key})

@app.route("/verify", methods=["POST"])
def verify():
    user = session["user"]
    target = request.json["target"]

    # simple shared code simulation
    code = f"{user[:2]}-{target[:2]}-1234"

    log_event(user, "verify_attempt", {
        "target": target,
        "code": code
    })

    return jsonify({"code": code})

@app.route("/send", methods=["POST"])
def send():
    sender = session["user"]
    recipient = request.json["recipient"]
    key_used = request.json["key"]
    message = request.json["message"]

    intercepted = False
    path = [sender]

    if STATE["mitm_enabled"] and sender != "mallory":
        intercepted = True
        path.append("mallory")
        log_event("mallory", "intercept_message", {
            "from": sender,
            "to": recipient,
            "message": message
        })

    path.append(recipient)

    STATE["messages"].append({
        "from": sender,
        "to": recipient,
        "message": message,
        "path": path
    })

    log_event(sender, "send_message", {
        "to": recipient,
        "key_used": key_used,
        "intercepted": intercepted
    })

    return jsonify({"status": "sent"})

@app.route("/messages")
def messages():
    return jsonify(STATE["messages"])

@app.route("/toggle_mitm", methods=["POST"])
def toggle_mitm():
    STATE["mitm_enabled"] = not STATE["mitm_enabled"]
    log_event("instructor", "toggle_mitm", {
        "enabled": STATE["mitm_enabled"]
    })
    return jsonify({"enabled": STATE["mitm_enabled"]})

@app.route("/logs")
def logs():
    if not os.path.exists(LOG_FILE):
        return ""
    with open(LOG_FILE) as f:
        return f.read()

if __name__ == "__main__":
    app.run(debug=True)
