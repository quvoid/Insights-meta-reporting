"""Category calendar presets. The user edits a copy per workspace; dates for 2026 are approximate."""

INDIA_COMMON = [
    {"date": "2026-01-26", "name": "Republic Day sales"},
    {"date": "2026-08-15", "name": "Independence Day sales"},
    {"date": "2026-11-08", "name": "Diwali"},
]

PRESETS = {
    "jewellery": {"label": "Jewellery", "calendar": [
        {"date": "2026-01-14", "name": "Pongal / Sankranti"}, {"date": "2026-03-19", "name": "Ugadi"},
        {"date": "2026-04-14", "name": "Tamil New Year"}, {"date": "2026-04-20", "name": "Akshaya Tritiya"},
        {"date": "2026-07-17", "name": "Aadi month begins"}, {"date": "2026-08-26", "name": "Onam"},
        {"date": "2026-10-20", "name": "Dhanteras"}, {"date": "2026-11-08", "name": "Diwali"},
        {"date": "2026-11-20", "name": "Wedding season"}]},
    "fashion": {"label": "Fashion and apparel", "calendar": INDIA_COMMON + [
        {"date": "2026-06-01", "name": "End of season sale"}, {"date": "2026-10-01", "name": "Festive sale season"}]},
    "beauty": {"label": "Beauty and personal care", "calendar": INDIA_COMMON + [
        {"date": "2026-02-14", "name": "Valentine's Day"}, {"date": "2026-05-10", "name": "Mother's Day"}]},
    "food": {"label": "Food and beverage", "calendar": INDIA_COMMON + [
        {"date": "2026-03-04", "name": "Holi"}, {"date": "2026-03-20", "name": "Eid al-Fitr"}]},
    "general": {"label": "Other", "calendar": INDIA_COMMON},
}

REGIONS_IN = ["Tamil Nadu", "Kerala", "Karnataka", "Andhra Pradesh", "Telangana", "Maharashtra", "Gujarat",
              "Delhi NCR", "West Bengal", "Punjab", "Rajasthan", "Uttar Pradesh"]
LANGUAGES_IN = ["Hindi", "English", "Tamil", "Telugu", "Kannada", "Malayalam", "Marathi", "Bengali", "Gujarati", "Punjabi"]
