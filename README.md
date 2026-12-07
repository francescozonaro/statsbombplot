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

The plots live in two places. New plots are built one at a time in [`stories/`](stories), one folder
for each story: a question about one match, tournament or season, with a script for each plot, whose
flags default to the competition, season, game or team of the story. A plot that is worth keeping
moves to [`archive/`](archive), the same folders kept as a reference: when a new plot is like an
archived one, start from it. Archived scripts keep running (the tests check them).
Scripts are standalone and run from the repository root:

```bash
python archive/leicester_2015_16/shot_profile.py                # Leicester City, Premier League 2015/16
python archive/leicester_2015_16/shot_profile.py --team Arsenal # same season, another team
python archive/euro2020_italy/passing_networks.py               # the final, Italy - England
python archive/euro2020_italy/passing_networks.py --game-id 3795506
```

The story supplies the competition, season, team or game; a flag overrides it. Whatever is still
missing, a script asks for, listing only what exists in the open data: competition, then its seasons,
then (for match scripts) its games with date, gameweek or stage, and score. At any prompt, type a
number to pick, or type text (a team, a year) to filter the list. Run a script with `--help` to see
its flags. Without a terminal (e.g. in CI) all flags are required.

Images are written to `output/<script_name>/`. Match data is downloaded once from the StatsBomb open data
and cached in `match_cache/`.

### Archive: Euro 2020, Italy win the tournament

| Script | What it draws |
| --- | --- |
| `shot_freeze_frame.py` | Player positions at the moment of a shot (360 data) |
| `passing_networks.py` | Average positions and pass counts between players |

### Archive: Premier League 2015/16, Leicester City win the title

| Script | What it draws |
| --- | --- |
| `shot_profile.py` | One team's non-penalty shots and shot zones compared with the league average |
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
stories/           plots in progress, one folder per story
archive/           finished plots kept as a reference, same layout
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
