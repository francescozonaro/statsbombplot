import json
from pathlib import Path

# Paths (relative to the working directory)
OUTPUT_DIR = Path("output")
CACHE_DIR = Path("match_cache")

# Pitch dimensions (StatsBomb)
PITCH_WIDTH = 120
PITCH_HEIGHT = 80
PITCH_RATIO = PITCH_HEIGHT / PITCH_WIDTH
# The left penalty area: the box, the penalty spot and the radius of the arc around it
BOX_DEPTH, BOX_BOTTOM, BOX_TOP = 18, 18, 62
PENALTY_SPOT = (12, 40)
ARC_RADIUS = 10

# Typography
FONT_FAMILY = "Monospace"

# Branding
PERSONAL_WATERMARK = "@francescozonaro"

# Colors
FIG_BACKGROUND_COLOR = "#f9f7f3"
PURPLE_HEX = "#7956a4"
GRAY_HEX = "#535353"
PLAIN_WHITE_HEX = "#ffffff"
PLAIN_BLACK_HEX = "#000000"
HOME_TEAM_COLOR = "#3f8ae6"
AWAY_TEAM_COLOR = "#f04a5f"

# Team logos: StatsBomb team name -> Fotmob team id (see team_logos.json)
FOTMOB_URL = "https://images.fotmob.com/image_resources/logo/teamlogo/"
TEAM_LOGO_URL = {
    name: f"{FOTMOB_URL}{fotmob_id}.png"
    for name, fotmob_id in json.loads(
        (Path(__file__).parent / "team_logos.json").read_text(encoding="utf-8")
    ).items()
}
