import json
import sys
import urllib.request

port = sys.argv[1]
txt = open("/opt/ia/router.py").read()[:32000]
body = {"messages": [{"role": "user", "content": "Lee este código y resume en 3 frases qué hace:\n\n" + txt}],
        "max_tokens": 200, "temperature": 0}
req = urllib.request.Request(f"http://127.0.0.1:{port}/v1/chat/completions", json.dumps(body).encode(),
                             {"Content-Type": "application/json"})
t = json.load(urllib.request.urlopen(req, timeout=900))["timings"]
print(f"entrada={t['prompt_n']}tok lectura={t['prompt_per_second']:.1f}tok/s "
      f"salida={t['predicted_n']}tok escritura={t['predicted_per_second']:.1f}tok/s")
