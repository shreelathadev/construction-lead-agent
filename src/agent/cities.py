"""
cities.py
---------
Single source of truth for which cities the Apify permit actor
actually supports. The agent checks this BEFORE spending an API
call, so unsupported cities are refused instantly.
"""

# Maps the actor's internal key → human display name
SUPPORTED_CITIES = {
    "nyc":                  "New York City, NY",
    "chicago":              "Chicago, IL",
    "la":                   "Los Angeles, CA",
    "sf":                   "San Francisco, CA",
    "seattle":              "Seattle, WA",
    "austin":               "Austin, TX",
    "dallas":               "Dallas, TX",
    "boston":               "Boston, MA",
    "nashville":            "Nashville, TN",
    "raleigh":              "Raleigh, NC",
    "fortworth":            "Fort Worth, TX",
    "hartford":             "Hartford, CT",
    "cincinnati":           "Cincinnati, OH",
    "neworleans":           "New Orleans, LA",
    "honolulu":             "Honolulu, HI",
    "kansascity":           "Kansas City, MO",
    "mesa":                 "Mesa, AZ",
    "norfolk":              "Norfolk, VA",
    "batonrouge":           "Baton Rouge, LA",
    "littlerock":           "Little Rock, AR",
    "somerville":           "Somerville, MA",
    "cambridge":            "Cambridge, MA",
    "framingham":           "Framingham, MA",
    "montgomerycounty":     "Montgomery County, MD",
    "howardcounty":         "Howard County, MD",
    "princegeorgescounty":  "Prince George's County, MD",
    "frederick":            "Frederick, MD",
    "gainesville":          "Gainesville, FL",
    "sonomacounty":         "Sonoma County, CA",
    "marincounty":          "Marin County, CA",
    "sandiegocounty":       "San Diego County, CA",
    "corona":               "Corona, CA",
    "santarosa":            "Santa Rosa, CA",
    "newjersey":            "New Jersey, NJ",
    "newcastle":            "New Castle County, DE",
    "henderson":            "Henderson, NV",
    "collincounty":         "Collin County, TX",
    "fortcollins":          "Fort Collins, CO",
    "piercecounty":         "Pierce County, WA",
    "auburn":               "Auburn, WA",
    "redmond":              "Redmond, WA",
    "rockford":             "Rockford, IL",
    "saltlakecity":         "Salt Lake City, UT",
    "richmond":             "Richmond, CA",
    "parker":               "Parker, CO",
    "providence":           "Providence, RI",
    "williamsoncountytx":   "Williamson County, TX",
}

# How people actually type city names vs what the actor expects
ALIASES = {
    # New York
    "new york":             "nyc",
    "new york city":        "nyc",
    "newyork":              "nyc",
    "ny":                   "nyc",
    "manhattan":            "nyc",
    "brooklyn":             "nyc",
    "queens":               "nyc",
    "bronx":                "nyc",
    # California
    "los angeles":          "la",
    "losangeles":           "la",
    "san francisco":        "sf",
    "sanfrancisco":         "sf",
    "san diego":            "sandiegocounty",
    "sandiego":             "sandiegocounty",
    "santa rosa":           "santarosa",
    "marin":                "marincounty",
    "marin county":         "marincounty",
    "sonoma":               "sonomacounty",
    "sonoma county":        "sonomacounty",
    # Texas
    "fort worth":           "fortworth",
    "fw":                   "fortworth",
    "collin county":        "collincounty",
    "williamson county":    "williamsoncountytx",
    "williamson":           "williamsoncountytx",
    # Maryland
    "montgomery county":    "montgomerycounty",
    "howard county":        "howardcounty",
    "prince georges":       "princegeorgescounty",
    "prince george's":      "princegeorgescounty",
    "prince georges county":"princegeorgescounty",
    # Other
    "new orleans":          "neworleans",
    "kansas city":          "kansascity",
    "baton rouge":          "batonrouge",
    "little rock":          "littlerock",
    "fort collins":         "fortcollins",
    "salt lake city":       "saltlakecity",
    "slc":                  "saltlakecity",
    "new jersey":           "newjersey",
    "nj":                   "newjersey",
    "new castle":           "newcastle",
    "new castle county":    "newcastle",
    "pierce county":        "piercecounty",
    "pierce":               "piercecounty",
}

# When someone asks for a city we don't have,
# suggest the nearest one we DO have
NEARBY_FALLBACKS = {
    "houston":              ["dallas", "fortworth", "collincounty"],
    "san antonio":          ["austin", "dallas"],
    "philadelphia":         ["nyc", "newjersey", "newcastle"],
    "newark":               ["newjersey", "nyc"],
    "jersey city":          ["newjersey", "nyc"],
    "oakland":              ["sf", "richmond", "marincounty"],
    "san jose":             ["sf", "sonomacounty"],
    "sacramento":           ["sf", "sonomacounty"],
    "denver":               ["fortcollins", "parker"],
    "phoenix":              ["mesa"],
    "scottsdale":           ["mesa"],
    "las vegas":            ["henderson"],
    "portland":             ["seattle", "auburn", "redmond"],
    "tacoma":               ["piercecounty", "seattle"],
    "atlanta":              ["nashville", "raleigh"],
    "miami":                ["gainesville"],
    "orlando":              ["gainesville"],
    "tampa":                ["gainesville"],
    "detroit":              ["chicago", "rockford"],
    "minneapolis":          ["chicago"],
    "st louis":             ["kansascity", "chicago"],
    "charlotte":            ["raleigh", "norfolk"],
    "richmond va":          ["norfolk"],
    "washington dc":        ["montgomerycounty", "howardcounty", "frederick"],
    "dc":                   ["montgomerycounty", "howardcounty"],
    "baltimore":            ["howardcounty", "montgomerycounty", "frederick"],
    "annapolis":            ["howardcounty", "princegeorgescounty"],
}


def normalize_city(raw: str) -> str:
    """
    Convert whatever the user typed into the actor's city key.

    Priority:
      1. Direct alias match  (e.g. "New York" → "nyc")
      2. Already a valid key (e.g. "dallas" → "dallas")
      3. Compact version     (e.g. "Fort Worth" → "fortworth")
    """
    cleaned = raw.strip().lower()

    if cleaned in ALIASES:
        return ALIASES[cleaned]

    if cleaned in SUPPORTED_CITIES:
        return cleaned

    # Remove spaces/punctuation and try again
    compact = cleaned.replace(" ", "").replace(",", "").replace(".", "").replace("'", "")
    if compact in SUPPORTED_CITIES:
        return compact

    # Partial match — catches things like "Baton Rouge, LA"
    for alias, key in ALIASES.items():
        if alias in cleaned:
            return key

    return compact  # Return best guess; validate_cities will catch failures


def validate_cities(cities: list[str]) -> dict:
    """
    Split a list of user-supplied city names into:
      - valid:       slugs the actor will accept
      - invalid:     names we couldn't map
      - suggestions: nearby supported cities for each invalid one

    Example return:
    {
        "valid":       ["dallas", "austin"],
        "invalid":     ["Houston"],
        "suggestions": {"Houston": ["dallas", "fortworth", "collincounty"]}
    }
    """
    valid, invalid, suggestions = [], [], {}

    for raw in cities:
        slug = normalize_city(raw)

        if slug in SUPPORTED_CITIES:
            valid.append(slug)
        else:
            invalid.append(raw)
            key = raw.strip().lower()
            nearby = NEARBY_FALLBACKS.get(key, [])
            if not nearby:
                # Try partial match in fallbacks
                for fb_key, fb_cities in NEARBY_FALLBACKS.items():
                    if fb_key in key or key in fb_key:
                        nearby = fb_cities
                        break
            if nearby:
                suggestions[raw] = nearby

    return {
        "valid":       valid,
        "invalid":     invalid,
        "suggestions": suggestions,
    }


def city_display_name(slug: str) -> str:
    """Return the human-readable name for a city slug."""
    return SUPPORTED_CITIES.get(slug, slug)


def get_all_display_names() -> list[str]:
    """Return sorted list of all human-readable city names."""
    return sorted(SUPPORTED_CITIES.values())


# ---------------------------------------------------------------
# EXPANSION NEIGHBORS
# ---------------------------------------------------------------
# Unlike NEARBY_FALLBACKS (unsupported → supported), this maps
# SUPPORTED cities to their nearest SUPPORTED neighbors. Used when
# a search returns thin results and the agent wants to widen the
# net by ONE additional nearby city — not for handling invalid input.
SUPPORTED_CITY_NEIGHBORS = {
    "nyc":                  ["newjersey", "newcastle"],
    "chicago":              ["rockford"],
    "la":                   ["sandiegocounty", "corona", "richmond"],
    "sf":                   ["marincounty", "sonomacounty", "santarosa", "richmond"],
    "seattle":              ["piercecounty", "auburn", "redmond"],
    "austin":               ["dallas", "fortworth", "collincounty", "williamsoncountytx"],
    "dallas":               ["fortworth", "collincounty", "austin"],
    "fortworth":            ["dallas", "collincounty"],
    "collincounty":         ["dallas", "fortworth", "austin"],
    "williamsoncountytx":   ["austin", "dallas", "collincounty"],
    "boston":               ["cambridge", "somerville", "framingham"],
    "cambridge":            ["boston", "somerville"],
    "somerville":           ["cambridge", "boston", "framingham"],
    "framingham":           ["boston", "cambridge"],
    "nashville":            ["raleigh"],
    "raleigh":              ["nashville", "norfolk"],
    "norfolk":              ["raleigh"],
    "hartford":             ["providence"],
    "providence":           ["hartford", "boston"],
    "cincinnati":           ["rockford", "kansascity"],
    "rockford":             ["chicago", "cincinnati"],
    "neworleans":           ["batonrouge"],
    "batonrouge":           ["neworleans", "littlerock"],
    "littlerock":           ["batonrouge", "kansascity"],
    "kansascity":           ["littlerock", "cincinnati"],
    "mesa":                 ["henderson"],
    "henderson":            ["mesa"],
    "montgomerycounty":     ["howardcounty", "princegeorgescounty", "frederick"],
    "howardcounty":         ["montgomerycounty", "princegeorgescounty", "frederick"],
    "princegeorgescounty":  ["montgomerycounty", "howardcounty"],
    "frederick":            ["montgomerycounty", "howardcounty"],
    "sonomacounty":         ["marincounty", "santarosa", "sf"],
    "marincounty":          ["sonomacounty", "sf", "richmond"],
    "santarosa":            ["sonomacounty", "marincounty"],
    "sandiegocounty":       ["la", "corona"],
    "corona":               ["la", "sandiegocounty"],
    "richmond":             ["sf", "marincounty", "sandiegocounty"],
    "newjersey":            ["nyc", "newcastle"],
    "newcastle":            ["newjersey", "nyc"],
    "piercecounty":         ["seattle", "auburn", "redmond"],
    "auburn":               ["seattle", "piercecounty", "redmond"],
    "redmond":              ["seattle", "auburn", "piercecounty"],
    "fortcollins":          ["parker", "saltlakecity"],
    "parker":               ["fortcollins", "saltlakecity"],
    "saltlakecity":         ["fortcollins", "parker"],
    "gainesville":          [],   # geographically isolated in this list
    "honolulu":             [],   # geographically isolated in this list
}


def get_expansion_candidate(searched_cities: list[str], already_tried: list[str] = None) -> str | None:
    """
    Given the cities that were just searched, suggest ONE nearby
    supported city to try next — used when results are thin.

    Never returns a city already searched or already tried in
    this same request (enforces the "one extra city max" cap
    at the call site, not here).
    """
    already_tried = already_tried or []
    excluded = set(searched_cities) | set(already_tried)

    for city in searched_cities:
        for neighbor in SUPPORTED_CITY_NEIGHBORS.get(city, []):
            if neighbor not in excluded:
                return neighbor

    return None