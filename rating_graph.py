import os
from datetime import datetime

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import requests

HANDLE = "vaishnavi12__"

r = requests.get("https://codeforces.com/api/user.rating",
                 params={"handle": HANDLE}, timeout=30)
r.raise_for_status()
contests = r.json()["result"]
if not contests:
    raise SystemExit("No rated contests found")

x = [datetime.fromtimestamp(c["ratingUpdateTimeSeconds"]) for c in contests]
y = [c["newRating"] for c in contests]

fig, ax = plt.subplots(figsize=(10, 4))
ax.plot(x, y, color="#1f8acb", marker="o", markersize=4, linewidth=2)
ax.set_title(f"Codeforces ({HANDLE}) | Current: {y[-1]} | Max: {max(y)}")
ax.set_ylabel("Rating")
ax.grid(alpha=0.3)
fig.autofmt_xdate()
fig.tight_layout()
os.makedirs("assets", exist_ok=True)
fig.savefig("assets/codeforces.svg")
print("Graph updated")
