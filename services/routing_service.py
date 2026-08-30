from db import get_db_connection
import math

def haversine(lat1, lon1, lat2, lon2):
    """Distance in km between two GPS points"""
    R = 6371
    dlat = math.radians(lat2 - lat1)
    dlon = math.radians(lon2 - lon1)
    a = math.sin(dlat/2)**2 + math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) * math.sin(dlon/2)**2
    return R * 2 * math.asin(math.sqrt(a))


def find_nearest_zone(latitude, longitude):
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT * FROM authority_zones")
    zones = cursor.fetchall()
    cursor.close()
    conn.close()

    nearest = None
    min_distance = float("inf")

    for zone in zones:
        dist = haversine(latitude, longitude, zone["latitude"], zone["longitude"])
        if dist < min_distance:
            min_distance = dist
            nearest = zone

    return nearest