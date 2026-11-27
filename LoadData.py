import requests
import pandas as pd
import re
import sqlite3
import os
import tempfile

url = "https://earthquake.usgs.gov/fdsnws/event/1/query"

params = {
    "format": "geojson",
    "starttime": "2026-11-01",
    "endtime": "2026-11-27",
    "minmagnitude": 2.5
}

response = requests.get(url, params=params)

data = response.json()

####################################
# Extract earthquake records
earthquakes = data["features"]

# Convert JSON into DataFrame
df = pd.json_normalize(earthquakes)

df = df[[
    "id",
    "properties.mag",
    "properties.place",
    "properties.time",
    "properties.status",
    "geometry.coordinates"
]]

# Rename columns
df.columns = [
    "Earthquake_ID",
    "Magnitude",
    "Location",
    "Time",
    "Status",
    "Coordinates"]

# String columns to clean
string_columns = [
    "magType",
    "status",
    "type",
    "net",
    "sources",
    "types"
]

# Cleaning 
for col in string_columns:

    if col in df.columns:

        df[col] = (
            df[col]
            .astype("string")
            .str.strip()
            .str.lower()
            .replace("", pd.NA)
        )

# Convert timestamp into readable date
df["Time"] = pd.to_datetime(
    df["Time"], unit="ms", utc=True
)

# Extract date-related columns
df["Year"] = df["Time"].dt.year
df["Month"] = df["Time"].dt.month
df["Day"] = df["Time"].dt.day

# Extract day of week
df["Day_of_Week"] = df["Time"].dt.day_name()

#print(df.head(10))
####################################
# Extract country from Location using Regex
def extract_country(place):
    if pd.isna(place):
        return None

    match = re.search(r",\s*([^,]+)$", place)

    if match:
        return match.group(1).strip()

    return None

df["Country"] = df["Location"].apply(extract_country)

# Display results
# print(df[["Location", "Country"]].head(20))

# Extract Longitude, Latitude and Depth
df[["Longitude", "Latitude", "Depth_km"]] = pd.DataFrame(
    df["Coordinates"].tolist(),
    index=df.index
)

# Remove original Coordinates column
df.drop(columns=["Coordinates"], inplace=True)

def classify_depth(depth):

    if pd.isna(depth):
        return "Unknown"

    elif depth < 70:
        return "Shallow"

    elif depth < 300:
        return "Intermediate"

    else:
        return "Deep"


df["Depth_Category"] = df["Depth_km"].apply(classify_depth)

# Create or connect to SQLite database

# Check current working directory
print(os.getcwd())

db_path = os.path.abspath("earthquake.db")

# Get a writable temporary directory
db_folder = tempfile.gettempdir()

# Create database path
db_path = os.path.join(db_folder, "earthquake.db")

print("Database path:", db_path)
print("Directory exists:", os.path.isdir(db_folder))
print("Directory writable:", os.access(db_folder, os.W_OK))

conn = sqlite3.connect(db_path)
print("Database connected successfully!")

df.to_sql(
    name="earthquakes",
    con=conn,
    if_exists="replace",
    index=False
)
print("Earthquake data saved successfully!")

query = "SELECT * FROM earthquakes"

sql_df = pd.read_sql_query(query, conn)

print(sql_df.head(10))
