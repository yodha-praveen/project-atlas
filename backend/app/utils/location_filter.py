from sqlalchemy import or_

COUNTRY_ALIASES: dict[str, tuple[str, ...]] = {
    "india": (
        "india",
        ", in",
        "bengaluru",
        "bangalore",
        "hyderabad",
        "pune",
        "mumbai",
        "navi mumbai",
        "thane",
        "chennai",
        "delhi",
        "gurugram",
        "gurgaon",
        "noida",
        "kolkata",
        "ahmedabad",
        "kochi",
        "chandigarh",
        "jaipur",
        "indore",
        "coimbatore",
        "thiruvananthapuram",
        "bhubaneswar",
        "karnataka",
        "maharashtra",
        "telangana",
        "tamil nadu",
    ),
    "united states": (
        "united states",
        "usa",
        "u.s.",
        ", us",
        "san francisco",
        "new york",
        "seattle",
        "austin",
        "boston",
        "chicago",
        "los angeles",
        "mountain view",
        "costa mesa",
        "foster city",
        "menlo park",
        "palo alto",
        "california",
        "texas",
        "washington",
        "san mateo",
        ", ca",
        ", ny",
        ", tx",
        ", wa",
        ", ma",
    ),
    "us": (
        "united states",
        "usa",
        "u.s.",
        ", us",
        "san francisco",
        "new york",
        "seattle",
        "austin",
        "boston",
        "chicago",
        "los angeles",
        "mountain view",
        "costa mesa",
        "foster city",
        "menlo park",
        "palo alto",
        "california",
        "texas",
        "washington",
        "san mateo",
        ", ca",
        ", ny",
        ", tx",
        ", wa",
        ", ma",
    ),
    "united kingdom": (
        "united kingdom",
        ", uk",
        "london",
        "manchester",
        "edinburgh",
        "england",
    ),
    "germany": (
        "germany",
        "deutschland",
        "berlin",
        "munich",
        "münchen",
        "hamburg",
        "frankfurt",
    ),
    "canada": (
        "canada",
        "toronto",
        "vancouver",
        "montreal",
        "ottawa",
    ),
    "singapore": ("singapore",),
    "remote": ("remote", "worldwide", "anywhere", "global"),
}


def get_country_terms(country: str) -> tuple[str, ...]:
    cleaned = country.strip().lower()
    if not cleaned:
        return ()
    return COUNTRY_ALIASES.get(cleaned, (cleaned,))


def location_matches_country(location: str | None, country: str | None) -> bool:
    if not country or not country.strip():
        return True
    if not location:
        return False
    lowered = location.lower()
    return any(term in lowered for term in get_country_terms(country))


def apply_country_filter(statement, column, country: str | None):
    if not country or not country.strip():
        return statement
    terms = get_country_terms(country)
    return statement.where(
        or_(*(column.icontains(term, autoescape=True) for term in terms))
    )
