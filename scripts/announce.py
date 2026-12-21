"""Send a one-off text (no picture) to the EZ Texting Drivers group, e.g. app instructions.

Env: EZ_USER, EZ_PASS (secrets), MESSAGE_FILE (path in this repo), MODE = check | test | send,
TO_NUMBER (for test), GROUP_NAME (default Drivers).
check = log in and confirm the group exists, send nothing.
"""
import os, sys
import send as ez

def main():
    text = open(os.environ["MESSAGE_FILE"], encoding="utf-8").read().strip()
    mode = os.environ.get("MODE", "check")
    name = os.environ.get("GROUP_NAME") or "Drivers"
    print(f"{len(text)} characters:\n{text}\n")
    try:
        ez.token()
    except ez.WebFallback:
        if mode == "check":
            sys.exit("EZ Texting API is locked right now; the website route would be used for a real send.")
        import ez_web
        to = os.environ.get("TO_NUMBER")
        ez_web.send(("TEST - " + text) if mode == "test" else text, None, "",
                    to_number=to[-10:] if mode == "test" else None, group=name)
        return
    groups = ez.call("GET", "/contact-groups?page=0&size=100")["content"]
    match = [g for g in groups if g["name"] == name]
    if not match:
        sys.exit(f"Group {name!r} not found")
    for g in match:
        print("Group:", g["name"], "id", g["id"], "contacts:", g.get("contactCount", g.get("contactsCount", "?")))
    if mode == "check":
        return
    msg = {"message": text, "messageType": "SMS"}
    if mode == "test":
        msg["toNumbers"] = [os.environ["TO_NUMBER"]]
        msg["message"] = "TEST - " + text
    elif mode == "send":
        msg["groupIds"] = [g["id"] for g in match]
    else:
        sys.exit("MODE must be check, test or send")
    print(ez.call("POST", "/messages", msg))

if __name__ == "__main__":
    main()
