import csv
import re
import time
from datetime import datetime
from pathlib import Path
import requests
from bs4 import BeautifulSoup

URL = "https://www.meteorologia.gov.py/nivel-rio/vermas_convencional.php"
OUT = Path("docs/data/observaciones.csv")
old = {}
if OUT.exists():
    with OUT.open() as f:
        old = {r["fecha"]: float(r["nivel"]) for r in csv.DictReader(f)}
new = {}
session = requests.Session()
# Initial recent history: approximately one year; subsequent runs overlap 45 records.
pages = 26 if len(old) < 365 else 3
for page in range(1, pages + 1):
    response = session.get(URL, params={"code": "2000086134", "page": page}, timeout=40)
    response.raise_for_status()
    soup = BeautifulSoup(response.content, "html.parser")
    if "Concepción" not in soup.get_text():
        raise ValueError("Estación no confirmada")
    rows = {}
    for tr in soup.select("tr"):
        cells = [td.get_text(strip=True) for td in tr.select("td")]
        if len(cells) < 2 or not re.fullmatch(r"\d{2}-\d{2}-\d{4}", cells[0]):
            continue
        date = datetime.strptime(cells[0], "%d-%m-%Y").date().isoformat()
        match = re.fullmatch(r"(-?\d+(?:[.,]\d+)?)\s*m", cells[1])
        if not match:
            raise ValueError(f"Nivel inválido: {cells}")
        value = float(match.group(1).replace(",", "."))
        if date in rows and rows[date] != value:
            raise ValueError("Duplicado conflictivo")
        rows[date] = value
    if not rows or set(rows).issubset(new):
        raise ValueError(f"Paginación inválida: {page}")
    for date, value in rows.items():
        if date in new and new[date] != value:
            raise ValueError("Duplicado conflictivo entre páginas")
        new[date] = value
    time.sleep(1)
old.update(new)
OUT.parent.mkdir(parents=True, exist_ok=True)
tmp = OUT.with_suffix(".tmp")
with tmp.open("w", newline="") as f:
    writer = csv.writer(f)
    writer.writerow(["fecha", "nivel"])
    writer.writerows(sorted(old.items()))
tmp.replace(OUT)
