from agent.orchestrator import handle_message

while True:
    msg = input("You: ")
    reply = handle_message(msg)
    print("Agent:", reply)