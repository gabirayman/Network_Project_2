# client.py
import argparse, socket, json, sys

# def request(host: str, port: int, payload: dict) -> dict:
#     """Send a single JSON-line request and return a single JSON-line response."""
#     data = (json.dumps(payload, ensure_ascii=False) + "\n").encode("utf-8")
#     with socket.create_connection((host, port), timeout=5) as s:
#         s.sendall(data)
#         buff = b""
#         while True:
#             chunk = s.recv(4096)
#             if not chunk:
#                 break
#             buff += chunk
#             if b"\n" in buff:
#                 line, _, _ = buff.partition(b"\n")
#                 return json.loads(line.decode("utf-8"))
#     return {"ok": False, "error": "No response"}


    # Newer version to handle multiple requests in a single connection
def request(host: str, port: int, payload: dict | None, keepAlive: bool) -> None:

    # Helper function to handle the networking
    def send_and_receive(sock, payload_dict):
        # Send
        data = (json.dumps(payload_dict, ensure_ascii=False) + "\n").encode("utf-8")
        sock.sendall(data)
        
        # Receive
        buff = b""
        while True:
            chunk = sock.recv(4096)
            if not chunk:
                print("Server disconnected.")
                return None
            buff += chunk
            if b"\n" in buff:
                line, _, _ = buff.partition(b"\n")
                return json.loads(line.decode("utf-8"))

    # main logic
    with socket.create_connection((host, port), timeout=5) as s:
        print(f"connected to {host}:{port}")

        if payload:
            # send the first request
            resp = send_and_receive(s, payload)
            if resp:
                print(json.dumps(resp, ensure_ascii=False, indent=2))
            else:           
                print("Server disconnected.")
                return  # server disconnected

        
        if not keepAlive:
            return      

        # Now we will keep the connection alive to send more requests
        while True:
            mode_input = input("\nEnter mode (calc/gpt) or 'exit': ").strip().lower()

            if mode_input == 'exit':
                    return

            # Build Payload
            if mode_input == "calc":
                    expr = input("Enter expression: ").strip()
                    payload = {"mode": "calc", "data": {"expr": expr}, "options": {"cache": True}}
            elif mode_input == "gpt":
                prompt = input("Enter prompt: ").strip()
                payload = {"mode": "gpt", "data": {"prompt": prompt}, "options": {}}
            else:
                print("Invalid mode.")
                continue

            # use helper to send and receive
            response = send_and_receive(s, payload)
            if response:
                print(json.dumps(response, ensure_ascii=False, indent=2))
            else:
                print("Server disconnected.")
                break
                

def main():
    ap = argparse.ArgumentParser(description="Client (calc/gpt over JSON TCP)")
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=5555)
    ap.add_argument("--mode", choices=["calc", "gpt"])
    ap.add_argument("--expr", help="Expression for mode=calc")
    ap.add_argument("--prompt", help="Prompt for mode=gpt")
    ap.add_argument("--no-cache", action="store_true", help="Disable caching")
    ap.add_argument("--keep-alive", action="store_true", help="Run to keep connection alive for multiple requests")
    args = ap.parse_args()



    if args.mode == "calc":
        if not args.expr:
            print("Missing --expr", file=sys.stderr); sys.exit(2)
        payload = {"mode": "calc", "data": {"expr": args.expr}, "options": {"cache": not args.no_cache}}
    elif args.mode == "gpt":
        if not args.prompt:
            print("Missing --prompt", file=sys.stderr); sys.exit(2)
        payload = {"mode": "gpt", "data": {"prompt": args.prompt}, "options": {"cache": not args.no_cache}}
    else: # mode not specified, we will enter interactive mode
        payload = None
        args.keep_alive = True  # force keep alive in interactive mode

    # Here we will make a small program that will read inputs from
    # user till they want to exit. I modified the function 
    # request() to do the printing so that we can keep the
    # connection alive

    request(args.host, args.port, payload, args.keep_alive)


if __name__ == "__main__":
    main()
