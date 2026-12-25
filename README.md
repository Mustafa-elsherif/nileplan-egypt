<p align="center"><img src="docs/images/screen-ar.webp" width="100%" alt="NilePlan's page: the marble column of the Nilometer beside the question in gold Kufic, What did the rice drink?"></p>

# NilePlan · نايل بلان

[![ci](https://github.com/Mustafa-elsherif/nileplan-egypt/actions/workflows/ci.yml/badge.svg)](https://github.com/Mustafa-elsherif/nileplan-egypt/actions/workflows/ci.yml)
[![security](https://github.com/Mustafa-elsherif/nileplan-egypt/actions/workflows/security.yml/badge.svg)](https://github.com/Mustafa-elsherif/nileplan-egypt/actions/workflows/security.yml)
[![bulletin](https://github.com/Mustafa-elsherif/nileplan-egypt/actions/workflows/bulletin.yml/badge.svg)](docs/bulletins)

**[Open the page](https://mustafa-elsherif.github.io/nileplan-egypt/)** · [اقرأها بالعربية](README.ar.md) · [Method and limits](docs/METHOD.md)

Rice stands in water, so Egypt licenses it by governorate every year. NilePlan measures one summer of the whole
Nile Delta from space, every five days and every 20 metres, and answers three questions that the next licence
depends on.

| | |
|---|---|
| **How much rice was grown in 2026?** | 1.42 million feddans (1.31 to 1.54), about twice the 724,200 licensed |
| **How much of the river did the extra rice really cost?** | 1.0 billion m³ (0.8 to 1.4), not the 3.5 to 6.3 billion that pumping figures suggest, because most of that water evaporates from any crop or is used again |
| **Where should next season's rice go?** | A plan for the same licensed area that rests last year's rice land and leaves six times less salt land unwashed. It saves only about 3% of the water: where rice grows matters little for the river, how much matters a lot |

<p align="center"><img src="docs/images/screen-en.webp" width="100%" alt="The Delta on 9 August 2026, green with villages showing as pale dots, and the water risen halfway up the Nilometer"></p>

## What is in it

![How it works. 34 views: The whole Delta, every five days, every 20 metres. Flood sign: Rice stands in water when nothing else does. Small network: 2,881 numbers that know rice by its season. 340 squares: Read by eye, to correct the total and give it a range. Plan: Which fields to license next, weighed in nine worlds.](docs/diagrams/how-it-works.webp)

![Rice in the Delta, summer 2026. Thousand feddans. The range is 1,310 to 1,540.](docs/diagrams/results.webp)

* **A season of satellite pictures**, 34 views of 100 million squares, read in under an hour on two cores.
  Five-day views, because with ten-day views one watering looks like a flood.
* **A small network (2,881 numbers)** that knows rice by its whole season. Nobody labelled its lessons: they are
  the fields that the flood settles alone, with the flood hidden in half of them.
* **340 random squares read by eye**, which correct the total and give it an honest range. On the hard ones the
  network is right 83% of the time and the plain flood rule 76%. Boosted trees did as well as the network, and
  the method says so.
* **Water, field by field**, from NASA's weather tied to the station and the lysimeters at Sakha.
* **A plan that admits what it does not know.** It is weighed in nine worlds and is within 2.4 million m³ of a
  bound that no plan can beat.
* **A bulletin that writes itself.** Every Monday a workflow reads the newest pictures and weather and
  publishes [what a feddan drinks that week](docs/bulletins/) in each governorate, all year round.
* **A command line and an MCP server**, so that an assistant can answer from the measured numbers.

<p align="center"><img src="docs/images/phone.webp" width="100%" alt="Five views of the page on a phone: the well, the season's map, a feddan's water, the proposed map and the weekly bulletin"></p>

## Try it

```bash
pip install "nileplan-egypt[mcp,sky] @ git+https://github.com/Mustafa-elsherif/nileplan-egypt"

nileplan rice "كفر الشيخ"              # grown against licensed, with the range
nileplan thirst Gharbia --cover 0.6    # what a feddan drinks this week
nileplan next Dakahlia                 # what the plan proposes for 2027
nileplan mcp                           # for an assistant, over standard input and output
```

`docs/index.html` opens straight from the disk. There is no server and nothing is sent anywhere.

## Work it out again

```bash
pip install -e ".[dev,mcp,sky]"
pytest
python lab/page.py --check      # the page's numbers, from the reference files
python lab/tables.py --check    # and the tables of the method
```

The season itself, from the first picture: `python lab/season.py 2026` (60 GB pass through, 7 GB stay). The
network: `lab/train.py`. The plan: `lab/next_season.py`, about a minute.

| | |
|---|---|
| `src/nileplan/` | pictures, the flood sign, the network's reader, water, the count, the plan, the bulletin |
| `lab/` | what was run once: lessons, readings, land, film, and the comparison with boosted trees |
| `reference/` | the measured season by the square kilometre, the readings, the plan |
| `docs/` | the page, the method, the bulletins |

## Before you use a number

The readings come from the same pictures as the map; nobody visited the fields. The tie to a weather station was
made at one place, Sakha, so differences between governorates are less certain than the totals. The salt belt is a
rule of height and distance, not a measurement. The plan is a proposal: only the Ministry of Water Resources and
Irrigation decides where rice is grown.

**No single field is shown, and none can be looked up.** A finer map would point at farmers who planted without a
licence, and that is not what this is for.

## Credits

Contains modified Copernicus Sentinel data 2026. Weather from NASA POWER, heights from the Copernicus DEM, borders
from Overture Maps and OpenStreetMap contributors (ODbL). Station figures from Moursi and Abdelkhalek (2015).
Photographs from Wikimedia Commons: Willyman (CC BY-SA 3.0), Hassan Hamdy wahidy (public domain), Radosław Botev
(CC BY 3.0 PL), Faris El-Gwely (CC BY-SA 3.0). Typefaces: Kufam, Qahiri, Amiri and Faculty Glyphic, under the SIL
Open Font License.

Built by Mustafa ElSherif. Code under the [MIT licence](LICENSE).
