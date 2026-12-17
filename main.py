import tkinter as tk
from tkinter import ttk, messagebox
import threading, queue, os, math, traceback
from datetime import datetime, timezone
import pandas as pd
from dotenv import load_dotenv
from services.opensky import fetch_states, OpenSkyError
from services.demo_data import demo_flights
from database.db import init_db, save_positions, load_recent_positions

try:
    from tkintermapview import TkinterMapView
except ImportError:
    TkinterMapView = None

load_dotenv()

BG = "#0b1424"
PANEL = "#111f33"
CARD = "#172a42"
CARD2 = "#1b3450"
ACCENT = "#31d7e8"
ACCENT2 = "#79e7f0"
TEXT = "#edf6ff"
MUTED = "#91a9c2"
GREEN = "#43d9a3"
YELLOW = "#ffd166"
RED = "#ff7777"

class SkytraceApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("SKYTRACE | Global Flight Tracking")
        self.geometry("1380x900")
        self.minsize(1050, 720)
        self.configure(bg=BG)
        self.q = queue.Queue()
        self.flights = pd.DataFrame()
        self.filtered = pd.DataFrame()
        self.selected_icao = None
        self.source = "CONNECTING"
        self.loading = False
        self.map_markers = []
        self._build_styles()
        init_db()
        self._build_ui()
        self.after(100, self._poll_queue)
        self.after(400, self.refresh_data)
        self.after(60000, self._auto_refresh)

    def _build_styles(self):
        style = ttk.Style(self)
        style.theme_use("clam")
        style.configure("TNotebook", background=BG, borderwidth=0)
        style.configure("TNotebook.Tab", background=CARD, foreground=MUTED,
                        padding=(18, 10), font=("Arial", 10, "bold"))
        style.map("TNotebook.Tab", background=[("selected", PANEL)],
                  foreground=[("selected", ACCENT)])
        style.configure("Treeview", background=PANEL, fieldbackground=PANEL,
                        foreground=TEXT, rowheight=30, borderwidth=0,
                        font=("Arial", 10))
        style.configure("Treeview.Heading", background=CARD2, foreground=ACCENT,
                        font=("Arial", 10, "bold"), relief="flat")
        style.map("Treeview", background=[("selected", "#24506b")],
                  foreground=[("selected", TEXT)])
        style.configure("Vertical.TScrollbar", background=CARD, troughcolor=BG)

    def _label(self, parent, text, size=10, color=TEXT, bold=False, **kwargs):
        return tk.Label(parent, text=text, bg=kwargs.pop("bg", parent.cget("bg")),
                        fg=color, font=("Arial", size, "bold" if bold else "normal"),
                        **kwargs)

    def _card(self, parent, title, value, subtitle="", accent=ACCENT):
        f = tk.Frame(parent, bg=CARD, padx=16, pady=13,
                     highlightbackground="#24435f", highlightthickness=1)
        self._label(f, title.upper(), 9, MUTED, True).pack(anchor="w")
        self._label(f, value, 25, TEXT, True).pack(anchor="w", pady=(5, 0))
        self._label(f, subtitle, 9, accent).pack(anchor="w", pady=(2, 0))
        return f

    def _build_ui(self):
        header = tk.Frame(self, bg="#10233a", padx=22, pady=15)
        header.pack(fill="x")
        left = tk.Frame(header, bg="#10233a")
        left.pack(side="left")
        self._label(left, "✈  SKYTRACE", 23, ACCENT, True, bg="#10233a").pack(anchor="w")
        self._label(left, "GLOBAL AIRSPACE INTELLIGENCE", 8, MUTED, True,
                    bg="#10233a").pack(anchor="w", pady=(2, 0))
        right = tk.Frame(header, bg="#10233a")
        right.pack(side="right")
        self.status_dot = self._label(right, "●", 13, YELLOW, True, bg="#10233a")
        self.status_dot.pack(side="left", padx=(0, 6))
        self.status_text = self._label(right, "INITIALIZING", 9, MUTED, True, bg="#10233a")
        self.status_text.pack(side="left")
        self.refresh_btn = tk.Button(right, text="↻  REFRESH", command=self.refresh_data,
                                     bg=ACCENT, fg="#06131e", activebackground=ACCENT2,
                                     relief="flat", bd=0, padx=15, pady=9,
                                     font=("Arial", 9, "bold"), cursor="hand2")
        self.refresh_btn.pack(side="left", padx=(18, 0))

        toolbar = tk.Frame(self, bg=BG, padx=20, pady=12)
        toolbar.pack(fill="x")
        self.search_var = tk.StringVar()
        self.search_entry = tk.Entry(toolbar, textvariable=self.search_var, bg=CARD,
                                     fg=TEXT, insertbackground=TEXT, relief="flat",
                                     font=("Arial", 11), width=38)
        self.search_entry.pack(side="left", ipady=9, ipadx=10)
        self.search_entry.insert(0, "Search callsign / ICAO24 / country")
        self.search_entry.bind("<FocusIn>", self._clear_placeholder)
        self.search_entry.bind("<Return>", lambda e: self.apply_filter())
        tk.Button(toolbar, text="SEARCH", command=self.apply_filter, bg=CARD2,
                  fg=ACCENT, relief="flat", bd=0, padx=16, pady=9,
                  font=("Arial", 9, "bold")).pack(side="left", padx=8)
        tk.Button(toolbar, text="RESET", command=self.reset_filter, bg=PANEL,
                  fg=MUTED, relief="flat", bd=0, padx=14, pady=9,
                  font=("Arial", 9, "bold")).pack(side="left")
        self.demo_var = tk.BooleanVar(value=True)
        tk.Checkbutton(toolbar, text="Show sample preview if live data unavailable",
                       variable=self.demo_var, bg=BG, fg=MUTED, selectcolor=CARD,
                       activebackground=BG, activeforeground=TEXT,
                       font=("Arial", 9)).pack(side="right")

        self.source_label = self._label(self, "Waiting for aircraft data…", 9, MUTED)
        self.source_label.pack(anchor="w", padx=22, pady=(0, 8))

        metrics = tk.Frame(self, bg=BG, padx=20)
        metrics.pack(fill="x", pady=(0, 14))
        self.metric_widgets = []
        for title, val, sub in [
            ("Aircraft tracked", "—", "Global positions"),
            ("Airborne", "—", "Currently flying"),
            ("On ground", "—", "Ground transponder"),
            ("Countries", "—", "Unique origins"),
            ("Average speed", "—", "km/h")
        ]:
            c = self._card(metrics, title, val, sub)
            c.pack(side="left", fill="both", expand=True, padx=(0, 9))
            self.metric_widgets.append(c)

        self.nb = ttk.Notebook(self)
        self.nb.pack(fill="both", expand=True, padx=18, pady=(0, 16))
        self.tab_radar = tk.Frame(self.nb, bg=BG)
        self.tab_feed = tk.Frame(self.nb, bg=BG)
        self.tab_analytics = tk.Frame(self.nb, bg=BG)
        self.tab_history = tk.Frame(self.nb, bg=BG)
        self.nb.add(self.tab_radar, text="  LIVE RADAR  ")
        self.nb.add(self.tab_feed, text="  AIRCRAFT FEED  ")
        self.nb.add(self.tab_analytics, text="  ANALYTICS  ")
        self.nb.add(self.tab_history, text="  HISTORY  ")
        self._build_radar()
        self._build_feed()
        self._build_analytics()
        self._build_history()
        footer = tk.Frame(self, bg="#08111e", padx=20, pady=7)
        footer.pack(fill="x", side="bottom")
        self._label(footer, "SKYTRACE  •  OpenSky Network  •  Educational flight tracking dashboard",
                    8, MUTED, bg="#08111e").pack(side="left")
        self._label(footer, "LIVE COVERAGE VARIES BY REGION", 8, ACCENT, True,
                    bg="#08111e").pack(side="right")

    def _clear_placeholder(self, event):
        if self.search_entry.get().startswith("Search callsign"):
            self.search_entry.delete(0, "end")

    def _build_radar(self):
        top = tk.Frame(self.tab_radar, bg=BG, padx=12, pady=12)
        top.pack(fill="x")
        self._label(top, "GLOBAL LIVE RADAR", 14, TEXT, True).pack(side="left")
        self._label(top, "Select a marker to inspect aircraft", 9, MUTED).pack(side="right")
        body = tk.Frame(self.tab_radar, bg=BG)
        body.pack(fill="both", expand=True, padx=12, pady=(0, 12))
        map_frame = tk.Frame(body, bg=PANEL, highlightbackground="#24435f", highlightthickness=1)
        map_frame.pack(side="left", fill="both", expand=True)
        if TkinterMapView:
            self.map_widget = TkinterMapView(map_frame, corner_radius=0)
            self.map_widget.pack(fill="both", expand=True)
            self.map_widget.set_position(20, 0)
            self.map_widget.set_zoom(2)
            self.map_widget.set_tile_server("https://a.tile.openstreetmap.org/{z}/{x}/{y}.png")
        else:
            self.map_widget = None
            self._label(map_frame, "Map component not installed.\nRun: pip install tkintermapview",
                        13, YELLOW, True, bg=PANEL, justify="center").pack(expand=True)
        side = tk.Frame(body, bg=PANEL, width=285, padx=15, pady=14)
        side.pack(side="right", fill="y", padx=(12, 0))
        side.pack_propagate(False)
        self._label(side, "AIRCRAFT DETAILS", 11, ACCENT, True, bg=PANEL).pack(anchor="w")
        self.detail_vars = {}
        for key, title in [("callsign","Callsign"),("icao24","ICAO24"),
                           ("country","Country"),("altitude_m","Altitude"),
                           ("speed_kmh","Speed"),("heading","Heading"),
                           ("latitude","Latitude"),("longitude","Longitude"),
                           ("on_ground","Status")]:
            row = tk.Frame(side, bg=PANEL)
            row.pack(fill="x", pady=8)
            self._label(row, title.upper(), 8, MUTED, True, bg=PANEL).pack(anchor="w")
            var = tk.StringVar(value="—")
            self.detail_vars[key] = var
            self._label(row, "", 10, TEXT, True, bg=PANEL, textvariable=var).pack(anchor="w", pady=(2,0))
        tk.Button(side, text="CENTER WORLD MAP", command=self.center_world,
                  bg=CARD2, fg=ACCENT, relief="flat", bd=0, pady=9,
                  font=("Arial", 8, "bold")).pack(fill="x", side="bottom")

    def _build_feed(self):
        head = tk.Frame(self.tab_feed, bg=BG, padx=12, pady=12)
        head.pack(fill="x")
        self._label(head, "AIRCRAFT POSITION FEED", 14, TEXT, True).pack(side="left")
        self.feed_count = self._label(head, "0 aircraft", 9, MUTED)
        self.feed_count.pack(side="right")
        cols = ("callsign","icao24","country","altitude","speed","heading","status")
        self.tree = ttk.Treeview(self.tab_feed, columns=cols, show="headings")
        titles = ["CALLSIGN","ICAO24","COUNTRY","ALTITUDE (M)","SPEED (KM/H)","HEADING","STATUS"]
        widths = [150,110,190,120,130,100,120]
        for col, title, width in zip(cols,titles,widths):
            self.tree.heading(col,text=title)
            self.tree.column(col,width=width,anchor="center")
        self.tree.pack(fill="both", expand=True, padx=12, pady=(0,12))
        self.tree.bind("<<TreeviewSelect>>", self._tree_select)

    def _build_analytics(self):
        self.analytics_text = tk.Text(self.tab_analytics, bg=PANEL, fg=TEXT,
                                      insertbackground=TEXT, relief="flat",
                                      font=("Menlo", 11), padx=18, pady=16,
                                      wrap="word")
        self.analytics_text.pack(fill="both", expand=True, padx=12, pady=12)
        self.analytics_text.insert("end", "Analytics will appear after aircraft data loads.")
        self.analytics_text.configure(state="disabled")

    def _build_history(self):
        cols = ("time","callsign","icao24","country","latitude","longitude","altitude","speed")
        self.hist_tree = ttk.Treeview(self.tab_history, columns=cols, show="headings")
        titles = ["RECORDED AT","CALLSIGN","ICAO24","COUNTRY","LATITUDE","LONGITUDE","ALTITUDE","SPEED"]
        widths = [190,120,100,170,100,100,100,100]
        for c,t,w in zip(cols,titles,widths):
            self.hist_tree.heading(c,text=t)
            self.hist_tree.column(c,width=w,anchor="center")
        self.hist_tree.pack(fill="both", expand=True, padx=12, pady=12)

    def refresh_data(self):
        if self.loading:
            return
        self.loading = True
        self.refresh_btn.configure(state="disabled", text="LOADING…")
        self.status_text.configure(text="FETCHING DATA")
        self.status_dot.configure(fg=YELLOW)
        threading.Thread(target=self._fetch_worker, daemon=True).start()

    def _fetch_worker(self):
        try:
            df = fetch_states()
            source = "LIVE DATA"
            if df.empty and self.demo_var.get():
                df, source = demo_flights(), "DEMO PREVIEW · NO LIVE DATA"
            self.q.put(("success", df, source, None))
        except Exception as exc:
            if self.demo_var.get():
                self.q.put(("success", demo_flights(), "DEMO PREVIEW · LIVE API UNAVAILABLE", str(exc)))
            else:
                self.q.put(("error", None, "API ERROR", str(exc)))

    def _poll_queue(self):
        try:
            while True:
                item = self.q.get_nowait()
                if item[0] == "success":
                    _, df, source, err = item
                    self.flights = df
                    self.source = source
                    if not df.empty:
                        save_positions(df)
                    self._update_dashboard()
                    if err:
                        self.source_label.configure(text=f"{source}  |  OpenSky: {err}")
                    else:
                        self.source_label.configure(text=f"{source}  |  Updated {datetime.now().strftime('%d %b %Y, %H:%M:%S')}")
                else:
                    self.source_label.configure(text=f"Could not load data: {item[3]}")
                    self.status_text.configure(text="CONNECTION ERROR")
                    self.status_dot.configure(fg=RED)
                self.loading = False
                self.refresh_btn.configure(state="normal", text="↻  REFRESH")
        except queue.Empty:
            pass
        self.after(150, self._poll_queue)

    def _update_dashboard(self):
        df = self.flights
        total = len(df)
        airborne = int((~df["on_ground"].astype(bool)).sum()) if total else 0
        grounded = total-airborne
        countries = int(df["country"].nunique()) if total else 0
        avg_speed = int(df["speed_kmh"].dropna().mean()) if total and df["speed_kmh"].notna().any() else 0
        vals = [(f"{total:,}","Tracked globally"),(f"{airborne:,}","In flight"),
                (f"{grounded:,}","On ground"),(f"{countries:,}","Countries"),
                (f"{avg_speed:,}","Kilometres per hour")]
        for card,(value,sub) in zip(self.metric_widgets,vals):
            children = card.winfo_children()
            if len(children)>=3:
                children[1].configure(text=value)
                children[2].configure(text=sub)
        self.status_text.configure(text="LIVE FEED" if self.source.startswith("LIVE") else "PREVIEW MODE")
        self.status_dot.configure(fg=GREEN if self.source.startswith("LIVE") else YELLOW)
        self._render_map(df)
        self.apply_filter()
        self._render_analytics()
        self._render_history()

    def _render_map(self, df):
        if not self.map_widget:
            return
        for marker in self.map_markers:
            try: marker.delete()
            except Exception: pass
        self.map_markers = []
        valid = df.dropna(subset=["latitude","longitude"])
        for _, row in valid.iterrows():
            title = (str(row.get("callsign") or "Unknown").strip() + " | " + str(row.get("country","")))
            try:
                marker = self.map_widget.set_marker(float(row.latitude), float(row.longitude),
                    text=title, command=lambda m, r=row: self._show_details(r))
                self.map_markers.append(marker)
            except Exception:
                continue
        if len(valid):
            self.map_widget.set_position(float(valid.iloc[0].latitude), float(valid.iloc[0].longitude))
            self.map_widget.set_zoom(2)

    def _show_details(self, row):
        for key in self.detail_vars:
            val = row.get(key, None)
            if key == "altitude_m":
                out = "N/A" if pd.isna(val) else f"{float(val):,.0f} m"
            elif key == "speed_kmh":
                out = "N/A" if pd.isna(val) else f"{float(val):.0f} km/h"
            elif key == "heading":
                out = "N/A" if pd.isna(val) else f"{float(val):.0f}°"
            elif key in ("latitude","longitude"):
                out = "N/A" if pd.isna(val) else f"{float(val):.4f}°"
            elif key == "on_ground":
                out = "ON GROUND" if bool(val) else "AIRBORNE"
            else:
                out = str(val or "Unknown")
            self.detail_vars[key].set(out)
        self.selected_icao = str(row.get("icao24",""))

    def apply_filter(self):
        df = self.flights.copy()
        query = self.search_var.get().strip().lower()
        if query and not query.startswith("Search callsign"):
            mask = (df["callsign"].fillna("").str.lower().str.contains(query,regex=False)
                    | df["icao24"].fillna("").str.lower().str.contains(query,regex=False)
                    | df["country"].fillna("").str.lower().str.contains(query,regex=False))
            df = df[mask]
        self.filtered = df
        if hasattr(self,"tree"):
            self.tree.delete(*self.tree.get_children())
            for _,r in df.head(1500).iterrows():
                status = "ON GROUND" if bool(r.on_ground) else "AIRBORNE"
                self.tree.insert("","end",values=(
                    str(r.callsign or "—"),str(r.icao24),str(r.country),
                    "—" if pd.isna(r.altitude_m) else f"{r.altitude_m:.0f}",
                    "—" if pd.isna(r.speed_kmh) else f"{r.speed_kmh:.0f}",
                    "—" if pd.isna(r.heading) else f"{r.heading:.0f}",status))
            self.feed_count.configure(text=f"{len(df):,} aircraft")
        if self.map_widget and self.flights.empty is False:
            # Keep full map for global context; filter only the feed list.
            pass

    def reset_filter(self):
        self.search_var.set("")
        self.apply_filter()

    def _tree_select(self, event):
        sel = self.tree.selection()
        if not sel: return
        vals = self.tree.item(sel[0],"values")
        match = self.flights[self.flights["icao24"] == vals[1]]
        if not match.empty:
            self._show_details(match.iloc[0])
            self.nb.select(self.tab_radar)

    def _render_analytics(self):
        df = self.flights
        self.analytics_text.configure(state="normal")
        self.analytics_text.delete("1.0","end")
        if df.empty:
            content = "No aircraft data available yet."
        else:
            top = df["country"].fillna("Unknown").value_counts().head(12)
            airborne = int((~df["on_ground"].astype(bool)).sum())
            speed = df["speed_kmh"].dropna()
            altitude = df["altitude_m"].dropna()
            lines = [
                "GLOBAL AIRSPACE SUMMARY",
                "═"*58,
                f"Total aircraft with position: {len(df):,}",
                f"Airborne: {airborne:,}",
                f"On ground: {len(df)-airborne:,}",
                f"Countries represented: {df['country'].nunique():,}",
                f"Average speed: {speed.mean():.1f} km/h" if len(speed) else "Average speed: N/A",
                f"Average altitude: {altitude.mean():.0f} m" if len(altitude) else "Average altitude: N/A",
                "", "TOP COUNTRIES BY VISIBLE AIRCRAFT",
                "─"*58
            ]
            maxv = max(top.values) if len(top) else 1
            for country,count in top.items():
                bar = "▰" * max(1, round(24*count/maxv))
                lines.append(f"{country[:22]:22} {bar}  {count}")
            lines += ["", "Note: counts reflect aircraft visible to OpenSky at this moment;",
                      "they are not a complete count of all flights worldwide."]
            content = "\n".join(lines)
        self.analytics_text.insert("1.0",content)
        self.analytics_text.configure(state="disabled")

    def _render_history(self):
        self.hist_tree.delete(*self.hist_tree.get_children())
        hist = load_recent_positions(250)
        for _,r in hist.iterrows():
            self.hist_tree.insert("","end",values=(
                r.recorded_at, r.callsign or "—", r.icao24 or "—", r.country or "—",
                f"{r.latitude:.3f}" if pd.notna(r.latitude) else "—",
                f"{r.longitude:.3f}" if pd.notna(r.longitude) else "—",
                f"{r.altitude_m:.0f}" if pd.notna(r.altitude_m) else "—",
                f"{r.speed_kmh:.0f}" if pd.notna(r.speed_kmh) else "—"))

    def center_world(self):
        if self.map_widget:
            self.map_widget.set_position(20,0)
            self.map_widget.set_zoom(2)

    def _auto_refresh(self):
        self.refresh_data()
        self.after(60000,self._auto_refresh)

if __name__ == "__main__":
    app = SkytraceApp()
    app.mainloop()
