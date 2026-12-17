import pandas as pd

def demo_flights():
    rows = [
        ("a1b2c3","SKY101","United States",-73.78,40.64,10668,False,845,92),
        ("b2c3d4","UAE202","United Arab Emirates",55.36,25.25,11277,False,890,265),
        ("c3d4e5","DLH440","Germany",8.56,50.03,10058,False,810,180),
        ("d4e5f6","IGO615","India",77.10,28.56,9753,False,790,135),
        ("e5f6a7","SIA318","Singapore",103.99,1.35,10972,False,875,45),
        ("f6a7b8","QFA12","Australia",151.18,-33.94,11582,False,900,220),
        ("a7b8c9","BAW117","United Kingdom",-0.45,51.47,0,True,0,0),
        ("b8c9d0","AFR225","France",2.55,49.00,0,True,0,0),
        ("c9d0e1","JAL009","Japan",139.78,35.55,10668,False,830,310),
        ("d0e1f2","KLM602","Netherlands",4.76,52.31,0,True,0,0),
        ("e1f2a3","THA910","Thailand",100.75,13.69,10363,False,820,170),
        ("f2a3b4","ACX701","Canada",-79.62,43.68,9144,False,780,250),
        ("f3b4c5","IND301","India",72.87,19.08,9750,False,770,300),
        ("a4c5d6","ETH500","Ethiopia",38.75,8.98,10800,False,820,20),
    ]
    return pd.DataFrame(rows, columns=["icao24","callsign","country","longitude","latitude",
        "altitude_m","on_ground","speed_kmh","heading"]).assign(last_contact=None)
