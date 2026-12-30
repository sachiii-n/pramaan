"""Pull real Sentinel-1/2 evidence for one parcel.
Setup: pip install earthengine-api requests
Run:   python pramaan_gee.py YOUR_CLOUD_PROJECT_ID   -> writes satellite.json
"""
import base64, json, math, sys
import ee, requests

# EDIT THESE. Example: a test box near Shirol, Kolhapur (Aug 2019 floods), not a surveyed farm.
PARCEL = [74.598, 16.738, 74.600, 16.740]          # west, south, east, north
FLOOD_START, FLOOD_END = "2019-08-04", "2019-08-20"
BEFORE = ("2019-06-01", "2019-07-25")              # SAR dry reference
PRE = ("2019-06-01", FLOOD_START)                  # crop before flood
POST = (FLOOD_END, "2019-10-15")                   # crop after flood
MONTHS = ["2019-05", "2019-06", "2019-07", "2019-08", "2019-09", "2019-10", "2019-11"]
WATER_DB = -17                                     # VV below this = water (tune per site)

ee.Initialize(project=sys.argv[1]) if len(sys.argv) > 1 else sys.exit(__doc__)
parcel = ee.Geometry.Rectangle(PARCEL)
core = parcel.buffer(-10)                          # drop mixed edge pixels
area = parcel.buffer(1500).bounds()

def clear(img):
    scl = img.select("SCL")                        # keep vegetation, soil, water, unclassified
    return img.updateMask(scl.eq(4).Or(scl.eq(5)).Or(scl.eq(6)).Or(scl.eq(7)))

s2 = ee.ImageCollection("COPERNICUS/S2_SR_HARMONIZED").filterBounds(area).map(clear)
s1 = (ee.ImageCollection("COPERNICUS/S1_GRD").filterBounds(area)
      .filter(ee.Filter.eq("instrumentMode", "IW"))
      .filter(ee.Filter.listContains("transmitterReceiverPolarisation", "VV")).select("VV"))

dry_col = s1.filterDate(*BEFORE)
wet_col = s1.filterDate(FLOOD_START, FLOOD_END)
has_dry, has_wet = dry_col.size().getInfo() > 0, wet_col.size().getInfo() > 0
if has_dry and has_wet:
    dry = dry_col.median().focalMedian(30, "circle", "meters")
    wet = wet_col.min().focalMedian(30, "circle", "meters")
    flood = wet.lt(WATER_DB).And(dry.gte(WATER_DB)).rename("f")  # new water only
    flood_fraction = None  # calculated after mean() is defined below
else:
    # Keep a named, fully masked band so downstream reducers return no data cleanly.
    flood = ee.Image.constant(0).rename("f").updateMask(ee.Image.constant(0))
    flood_fraction = None

# Controls: cropland nearby that did not flood
crops = ee.ImageCollection("ESA/WorldCover/v200").first().eq(40)
control = crops.And(flood.unmask(0).Not()).And(ee.Image(0).paint(parcel.buffer(100), 1).Not())
if not (has_dry and has_wet):
    # Without radar observations, we cannot assert that nearby crop land was unaffected.
    control = control.updateMask(ee.Image.constant(0))

def mean(img, geom, scale=10):
    d = img.reduceRegion(ee.Reducer.mean(), geom, scale, maxPixels=1e8).getInfo()
    if not d:
        return None
    v = next(iter(d.values()))
    return round(v, 3) if isinstance(v, (int, float)) and math.isfinite(v) else None

def ndvi(start, end, geom, mask=None):
    col = s2.filterDate(start, end)
    if col.size().getInfo() == 0:
        return None
    img = col.map(lambda i: i.normalizedDifference(["B8", "B4"])).median()
    return mean(img.updateMask(mask) if mask else img, geom)

def thumb(img):
    url = img.clip(area).getThumbURL({"region": area, "dimensions": 500, "format": "png"})
    r = requests.get(url, timeout=120); r.raise_for_status()
    return "data:image/png;base64," + base64.b64encode(r.content).decode()

def month_range(m):
    s = ee.Date(m + "-01")
    return s, s.advance(1, "month")

outline = ee.Image().paint(parcel, 1, 2).visualize(palette=["ffff00"])
radar = wet.visualize(min=-25, max=0) if has_dry and has_wet else None
flood_fraction = mean(flood, core) if has_dry and has_wet else None
before_col = s2.filterDate(*BEFORE)
before_img = (thumb(before_col.median()
                    .visualize(bands=["B4", "B3", "B2"], min=0, max=3000).blend(outline))
              if before_col.size().getInfo() > 0 else None)
flood_img = (thumb(radar.blend(flood.selfMask().visualize(palette=["00aaff"])).blend(outline))
             if has_dry and has_wet else None)
out = {
    "months": MONTHS,
    "ndvi": [ndvi(*month_range(m), core) for m in MONTHS],
    "control": [ndvi(*month_range(m), area, control) for m in MONTHS],
    "pre": ndvi(*PRE, core), "post": ndvi(*POST, core),
    "cpre": ndvi(*PRE, area, control), "cpost": ndvi(*POST, area, control),
    # Keep missing radar coverage explicit; zero would falsely imply no flooding.
    "flood": round(100 * flood_fraction) if flood_fraction is not None else None,
    "window": f"{FLOOD_START} to {FLOOD_END}",
    "before_img": before_img,
    "flood_img": flood_img,
}
with open("satellite.json", "w", encoding="utf-8") as f:
    json.dump(out, f)
print({k: v for k, v in out.items() if not k.endswith("img")})
