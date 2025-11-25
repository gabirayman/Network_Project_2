import argparse, socket, json, time, threading, math, os, collections
from typing import Any, Dict

# ---------------- LRU Cache (simple) ----------------
class LRUCache:
    """Minimal LRU cache based on OrderedDict."""
    def __init__(self, capacity: int = 128):
        self.capacity = capacity
        self._d = collections.OrderedDict()

    def get(self, key):
        if key not in self._d:
            return None
        self._d.move_to_end(key)
        return self._d[key]

    def set(self, key, value):
        self._d[key] = value
        self._d.move_to_end(key)
        if len(self._d) > self.capacity:
            self._d.popitem(last=False)

# fetches from server - similar to client.py
def fetch_from_server(payload: dict, host: str, port: int) -> dict:
    with socket.create_connection((host, port), timeout=5) as s:
        data = (json.dumps(payload, ensure_ascii=False) + "\n").encode("utf-8")
        s.sendall(data)
        buff = b""
        while True:
            chunk = s.recv(4096)
            if not chunk:
                return {"ok": False, "error": "Connection failed"}
            buff += chunk
            if b"\n" in buff:
                line, _, _ = buff.partition(b"\n")
                return json.loads(line.decode("utf-8"))


# ---------------- Server core (proxy) ----------------
def handle_request(msg: Dict[str, Any], cache: LRUCache, server_host: str, server_port: int) -> Dict[str, Any]:
    options = msg.get("options") or {}
    use_cache = bool(options.get("cache", True))

    started = time.time()
    cache_key = json.dumps(msg, sort_keys=True)

    if use_cache:
        hit = cache.get(cache_key)
        if hit is not None:
            return {"ok": True, "result": hit, "meta": {"from_cache": True, "took_ms": int((time.time()-started)*1000)}}

    try:
        # Forward the request to the actual server
        res = fetch_from_server(msg, server_host, server_port)

        took = int((time.time()-started)*1000)
        if use_cache:
            if res.get("ok"):
                cache.set(cache_key, res)
        return {"ok": True, "result": res, "meta": {"from_cache": False, "took_ms": took}}
    except Exception as e:
        return {"ok": False, "error": f"Server error: {e}"}

def serve(listen_host, listen_port, server_host, server_port, cache_size):
    cache = LRUCache(cache_size)
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        s.bind((listen_host, listen_port))
        s.listen(16)
        print(f"[Proxy] Listening on {listen_host}:{listen_port}")
        print(f"[Proxy] Forwarding to Real Server at {server_host}:{server_port}")
        
        while True:
            conn, addr = s.accept()
            threading.Thread(target=handle_client, args=(conn, addr, cache, server_host, server_port), daemon=True).start()

def handle_client(conn: socket.socket, addr, cache: LRUCache, server_host: str, server_port: int):
    with conn:
        try:
            raw = b""
            while True:
                chunk = conn.recv(4096)
                if not chunk:
                    break

                raw += chunk
                
                while b"\n" in raw:
                    line, _, rest = raw.partition(b"\n")
                    raw = rest
                    msg = json.loads(line.decode("utf-8"))
                    resp = handle_request(msg, cache, server_host, server_port)
                    out = (json.dumps(resp, ensure_ascii=False) + "\n").encode("utf-8")
                    conn.sendall(out)
                    
        except Exception as e:
            try:
                conn.sendall((json.dumps({"ok": False, "error": f"Malformed: {e}"} ) + "\n").encode("utf-8"))
            except Exception:
                pass

def main():
    ap = argparse.ArgumentParser(description="Caching Proxy Server")

    # arguments for proxy server
    ap.add_argument("--host", default="127.0.0.1", help="Proxy IP")
    ap.add_argument("--port", type=int, default=5554, help="Proxy Port")

    # arguments for real server
    ap.add_argument("--server-host", default="127.0.0.1", help="Real Server IP")
    ap.add_argument("--server-port", type=int, default=5555, help="Real Server Port")

    ap.add_argument("--cache-size", type=int, default=128)

    args = ap.parse_args()

    serve(args.host, args.port, args.server_host, args.server_port, args.cache_size)

if __name__ == "__main__":
    main()
