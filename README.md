# SKYTRACE — Desktop Global Flight Tracking System

A desktop GUI inspired by the uploaded WeatherCast Tkinter project. Built with Python Tkinter, TkinterMapView, OpenSky Network, Pandas, Requests, and SQLite.

## Desktop features
- Dark, responsive desktop interface with SKYTRACE branding
- Global interactive map with selectable aircraft markers
- Live OpenSky state-vector feed
- Search by callsign, ICAO24, or country
- Aircraft details panel
- Aircraft feed table, country analytics, and SQLite history
- Automatic refresh every 60 seconds
- Clearly labelled demo preview if live API data is unavailable

## macOS setup
Open Terminal in this extracted project folder and run each command:

```bash
python3 --version
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install --upgrade pip
python3 -m pip install -r requirements.txt
python3 main.py
```

The app opens as a desktop window; it does not use Streamlit or a browser.

## OpenSky credentials
Optional: copy `.env.example` to `.env` and add your OpenSky OAuth2 client ID and secret. Never share your secret. Anonymous API access can be limited.

## Notes
OpenSky does not guarantee visibility of every aircraft worldwide. Coverage depends on receivers, transponders, and API limits. Demo markers are illustrative sample positions, not live aircraft.
