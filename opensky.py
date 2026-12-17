import os, requests, pandas as pd

URL = "https://opensky-network.org/api/states/all"

class OpenSkyError(RuntimeError):
    pass

def fetch_states():
    client_id = os.getenv("OPENSKY_CLIENT_ID", "").strip()
    client_secret = os.getenv("OPENSKY_CLIENT_SECRET", "").strip()
    auth = (client_id, client_secret) if client_id and client_secret else None
    try:
        response = requests.get(URL, auth=auth, timeout=25,
                                headers={"User-Agent":"SKYTRACE-Desktop/1.0"})
        if response.status_code == 401:
            raise OpenSkyError("OpenSky HTTP 401: credentials are missing or invalid.")
        if response.status_code == 429:
            raise OpenSkyError("OpenSky HTTP 429: rate limit reached; wait and retry.")
        response.raise_for_status()
        payload = response.json()
    except requests.RequestException as exc:
        raise OpenSkyError(f"OpenSky connection failed: {exc}") from exc
    rows = []
    for s in payload.get("states") or []:
        if len(s) < 11 or s[5] is None or s[6] is None:
            continue
        rows.append({
            "icao24":str(s[0] or ""), "callsign":str(s[1] or "").strip(),
            "country":str(s[2] or "Unknown"), "longitude":float(s[5]),
            "latitude":float(s[6]), "altitude_m":float(s[7]) if s[7] is not None else None,
            "on_ground":bool(s[8]), "speed_kmh":float(s[9])*3.6 if s[9] is not None else None,
            "heading":float(s[10]) if s[10] is not None else None,
            "last_contact":s[4]
        })
    return pd.DataFrame(rows, columns=["icao24","callsign","country","longitude","latitude",
        "altitude_m","on_ground","speed_kmh","heading","last_contact"])
