# statsbombplot

Football analytics visualizations built on [StatsBomb open data](https://github.com/statsbomb/open-data).
Passing networks, goalkeeper distribution, shot freeze frames and more, drawn with matplotlib on
a StatsBomb-coordinate pitch.

## Installation

Requires Python 3.9+.

```bash
git clone https://github.com/francescozonaro/statsbombplot.git
cd statsbombplot
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
```

## How it is organised

The package in [`src/statsbombplot/`](src/statsbombplot) is the toolbox every plot shares: loading and
caching StatsBomb data, extracting events, drawing the pitch, the profile card layout, logos and
command-line prompts. It stays the same whatever the plot; it changes only to fix a mistake or do
something better for everybody.

Every plot is one script in [`plots/`](plots): no sub-folders, no stages. A script is standalone, runs
from the repository root, and defaults to the match, season or team it was made for, so it runs with
no flags; a flag picks another one. To make a new plot, add a script to `plots/`; to make something
like an existing one, start from that script.

```bash
python plots/shot_profile.py                # Leicester City, Premier League 2015/16
python plots/shot_profile.py --team Arsenal # same season, another team
python plots/passing_networks.py            # the Euro 2020 final, Italy - England
python plots/passing_networks.py --game-id 3795506
```

Whatever a script still lacks, it asks for, listing only what exists in the open data: competition,
then its seasons, then (for match scripts) its games with date, gameweek or stage, and score. At any
prompt, type a number to pick, or type text (a team, a year) to filter the list. Run a script with
`--help` to see its flags. Without a terminal (e.g. in CI) all flags are required.

Images are written to `output/<script_name>/`. Match data is downloaded once from the StatsBomb open data
and cached in `match_cache/`.

## The plots

Defaults: the Euro 2020 final, Italy - England (game 3795506), for the match plots; Leicester City,
Premier League 2015/16, for the season plots.

| Script | What it draws |
| --- | --- |
| `passing_networks.py` | Average positions and pass counts between players, one network for each team |
| `shot_freeze_frame.py` | Player positions at the moment of a shot (360 data) |
| `shot_map.py` | Every shot of a match on one pitch, sized by xG |
| `momentum.py` | A match minute by minute: the home team's xG minus the away team's, smoothed |
| `goal_breakdown.py` | The possession behind a goal, pass by pass |
| `shootout.py` | A penalty shoot-out, a dot in each goal where each penalty went |
| `shot_profile.py` | One team's non-penalty shots: a map, how direct it is against the league, and the passes before its shots against the top five |
| `goalkeeper_profile.py` | One team's goalkeeper passing against the league: where the passes landed, how far the possessions it starts get, and how it copes with pressure |

## Team logos

Plots that show crests or flags use `src/statsbombplot/team_logos.json`, which maps each StatsBomb team name to a
[Fotmob](https://www.fotmob.com) team id (340 clubs and national teams, men's and women's). Teams missing from the
file are drawn as text, so nothing breaks. To add one, put `"Team name": <fotmob id>` in the file; the id is the number
in the team's Fotmob URL.

## Project layout

```
src/statsbombplot/
  config.py        paths, colors, pitch dimensions
  cli.py           command-line flags and interactive prompts
  plotting.py      shared matplotlib helpers (style, logos, save, grids)
  events.py        shots and pressing numbers extracted from a game's events
  data/            StatsBomb loader, match model and cached fetching
  pitch/           pitch drawing and zone counting
plots/             one script for each plot
tests/             unit tests (no network needed)
```

## Development

```bash
pytest          # run the tests
ruff check .    # lint
ruff format .   # format
```

## Data attribution

Data provided by [StatsBomb](https://statsbomb.com). Open data is free to use under
[StatsBomb's user agreement](https://github.com/statsbomb/open-data/blob/master/doc/StatsBomb%20Open%20Data%20Licence.pdf);
please credit StatsBomb in anything you publish.

## License

MIT, see [LICENSE](LICENSE). Third-party code is credited in [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
