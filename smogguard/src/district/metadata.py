import json, re, time
import pandas as pd
from bs4 import BeautifulSoup
from src.district.acquire import fetch, root, rep


def main():
    info = []
    for sid in json.loads((root / "selected.json").read_bytes()):
        url = "https://explore.openaq.org/locations/" + sid
        try:
            html = fetch(root / "metadata" / (sid + ".html"), url)
            txt = " ".join(BeautifulSoup(html, "html.parser").stripped_strings)

            def field(a, b):
                hit = re.search(re.escape(a) + r" (.*?) " + re.escape(b), txt)
                return hit[1][:100] if hit else "unknown"

            info.append(
                dict(
                    station=sid,
                    url=url,
                    instrument=field("Instrument(s)", "Name"),
                    provider=field("Provider", "Licenses"),
                    license=field("Licenses", "Lists"),
                    kind=field("Characteristics Type", "Owner"),
                )
            )
        except Exception as e:
            print(sid, e)
    pd.DataFrame(info).to_csv(rep / "metadata.csv", index=False)


if __name__ == "__main__":
    main()
