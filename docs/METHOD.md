# Method, results and limits

## The question

Egypt licenses rice by governorate every year, because rice stands in water and the Nile's share is fixed.
Three things are usually not known when the next decree is written: how much rice was really grown, how much
water it really took from the river, and where the same licensed area would do most good. NilePlan measures
the first two for the summer of 2026 and proposes an answer to the third.

## 1. The season from space

Sentinel-2 passes over the Delta every two to five days. For every five days from 1 May to 17 October 2026,
`sky.py` keeps the first clear view of each 20 m square as two numbers:

* **EVI2**, how green it is;
* **LSWI**, how wet it is, from the light that water absorbs.

That is 34 views of 100 million squares, from 384 pictures. Two details mattered.

* *Five days, not ten.* A field watered once dries within a week. With ten-day views one watering looks like
  a flood; with five-day views it does not, and the squares that the flood alone settles as rice went from
  540,000 to 840,000 feddans.
* *The files disagree about zero.* Since 2022 the stored reflectance starts at 1,000. Most files in the
  archive have been moved back to 0, a few have not, and the label that should say which is sometimes wrong.
  `sky.py` decides from the darkest squares of each picture.

## 2. Which fields are rice

**The flood.** Rice is the only summer crop here that stands in water. For some weeks after planting, LSWI is
above EVI2. Xiao et al. (2005) found this sign for satellites that see 500 m; at 20 m it separates single
fields. In Menoufia, where rice is not allowed, 98% of crop squares never show it.

**The rest of the season.** The flood is missed when cloud hides it, when a border runs through the square, or
when seedlings already stand above the water. `lab/train.py` teaches a small convolutional network
(2,881 numbers) from the squares that the flood settles on its own, 120,000 of rice and 120,000 of other
crops. In half of the lessons the weeks of the flood are hidden, so it has to learn what else sets rice apart:
how the canopy stays wet through August, and how it dries at once before the harvest. Held out in blocks of
10 km, it is right on 99.9% of these easy squares, and on 96.3% with the flood hidden.

**Reading by eye.** 340 squares were drawn at random, more from the kinds that are hard, and read by eye from
their pictures and their season's curve, without being told which kind they came from. 43% of the readings
were marked as hesitant. Thirty of the hard ones were read again later in another order, and all thirty got
the same answer: the rule of reading is steady, which is not proof that it is right.

| On the 340 squares | Plain flood rule | Network | Boosted trees |
|---|---:|---:|---:|
| Right, over all field land | 91.2% | 93.7% | |
| Rice found | 79.1% | 91.8% | |
| Right, on the 160 hard squares | 75.6% | 83.1% | 85.6% |

Boosted trees taught from the same lessons did as well or a little better. The difference (2.5 points, 95%
range −2.5 to +7.5) is within chance. The network is kept because it is small and runs without a learning
library.

**The area.** A map that is wrong in both directions gives a wrong total. The area is therefore the map's area
plus, in each stratum, what the readings show it misses: the difference estimator of survey sampling, which
Olofsson et al. (2014) recommend for areas from satellite maps.

<!-- areas -->
| Governorate | Licensed | Grown | 95% range |
|---|---:|---:|---:|
| Dakahlia | 182,550 | 404,300 | 383,200 to 425,500 |
| Kafr El Sheikh | 189,800 | 334,500 | 313,900 to 355,100 |
| Sharqia | 127,850 | 290,200 | 271,200 to 309,200 |
| Beheira | 106,650 | 161,400 | 129,900 to 192,900 |
| Gharbia | 40,600 | 96,400 | 86,600 to 106,100 |
| Damietta | 42,000 | 70,000 | 65,600 to 74,400 |
| Port Said | 30,000 | 47,800 | 45,500 to 50,100 |
| Ismailia | 2,750 | 9,400 | 3,600 to 15,200 |
| Qalyubia | 0 | 4,100 | 1,400 to 6,800 |
| Alexandria | 2,000 | 3,700 | 1,100 to 6,400 |
| Menoufia | 0 | 1,600 | 0 to 10,300 |
| **The Delta** | **724,200** | **1,423,400** | **1,305,900 to 1,541,000** |

* From the readings alone, without the map: 1,410,600 feddans (1,268,700 to 1,552,500).
* If every hesitant reading of rice was wrong the total would be 840,600 feddans; if every hesitant reading of
  another crop was wrong, 2,458,500. Neither is likely, but the range shows what a visit to the fields would
  be worth.
* A governorate's range assumes that the map errs there as it does elsewhere. 340 readings are too few to
  test that for each.

**Other counts.** The Ministry of Agriculture's surveys give 1,153,500 feddans in six governorates, on average
for 2019 to 2021 (quoted in CGIAR 2022); the same six come to about 1,357,000 here for 2026. CGIAR's radar map
of 2022 gave 1,553,700, with a note that it was probably 30% too high and no field data to check. The US
Department of Agriculture puts all of Egypt at 720,000 hectares (1.71 million feddans) for 2025/26.

## 3. How much water it drank

The reference evapotranspiration is FAO-56 Penman-Monteith from NASA POWER's daily weather. NASA's grid knows
nothing of irrigation: for the same months of 2012 and 2013 it gives 7.8 mm a day in July where the station in
the fields of Sakha gave 6.2, and the ratio is the same in every month (0.80, 0.77, 0.76, 0.77). `water.py`
multiplies by 0.77. A crop's use follows its greenness: open water or damp soil at first, then a closed canopy
at 1.25 times the reference for rice, which is what Sakha's lysimeters measured, and 1.20 for other crops.

| mm a day, rice near Sakha | Satellite, 2026 | Lysimeters, 2012 and 2013 |
|---|---:|---:|
| July | 7.4 | 7.9 |
| August | 6.8 | 6.8 |
| September | 4.1 | 5.6 |

The lysimeters' rice was planted in July and cut on 20 October, so it was still green in September. The
canopy factor comes from the same lysimeters, so July and August check the greenness and the weather, not the
factor. Eddy-correlation towers in the Delta found more than 600 mm for a season of rice and 81% more than
furrow-irrigated maize (Sugita et al. 2017).

From 1 May to 17 October a feddan of rice evaporated 3,690 m³ and a feddan of other summer crops 2,720 m³. The
Delta's rice drank 5.25 billion m³ in all.

**What is really lost.** Between 5,000 and 9,000 m³ are pumped to a feddan of rice, depending on the variety.
Most of it would be spent anyway or comes back. What rice costs the river is the extra evaporation (970 m³)
and the part of the extra seepage that cannot be used again. Sakha's lysimeters lost 385 to 457 mm to seepage.
Near the sea and the northern lakes that water ends in salt water; in the middle and south of the Delta it is
lifted from the drains and used again (Molle et al. 2018). Had every governorate stayed within its licence the
river would have kept **1.04 billion m³**, between 0.77 and 1.36 in the nine worlds below, and not the 3.5 to
6.3 billion that come from multiplying the extra feddans by what is pumped.

## 4. Where it should go next season

Each square kilometre may get some feddans of rice. The rules:

* each governorate keeps its licensed area;
* land that grew rice in 2026 rests in 2027, except in the salt belt;
* a third of the salt belt's fields grow rice each season, so that each is washed once in three years. The belt
  is taken as land within 20 km of salt water and lower than 2 m;
* rice comes in blocks of 25 km² with at least a quarter of their fields in rice, so that canals do not run
  for a few scattered fields.

The cost of a feddan is the water above. It is not known exactly, so the plan is weighed in **nine worlds**:
the inland rise in evaporation is as NASA gives it, half of that, or none; drainage is lost only near the sea,
to the middle, or far inland; the soil leaks less or more. The plan chosen is the one whose largest regret over
the nine is smallest. With half-open blocks this is a linear programme with an answer in a second, which no
real plan can beat. Its blocks are then opened or closed for good, and turned where the solver's own duals say
it would help.

<!-- ways -->
| Every plan grows 724,200 feddans | Water beyond other crops, million m³ | Largest regret | Salt land unwashed | Rice after rice | Blocks open |
|---|---:|---:|---:|---:|---:|
| The pattern of 2026, shrunk to the licence | 812 to 1,438 | 442 | 45,300 | 164,200 | 891 |
| All of it nearest the sea | 986 to 1,643 | 725 | 45,100 | 0 | 463 |
| **Proposed** | 811 to 1,340 | 28 | 7,300 | 0 | 767 |

The proposal is within 2.4 million m³ of a bound that no plan can beat. It saves only about 3% of the water:
**where rice is grown matters little for the river, how much is grown matters a lot.** What the place does buy
is salt: six times less land goes unwashed. The 7,300 feddans still unwashed are in Alexandria, whose licence
of 2,000 is smaller than its salt belt needs. Growing it all nearest the sea, the plain rule, is the worst of
the three for water, because there the seepage is lost.

## 5. What this does not show

* **No visit to the fields.** The readings come from the same satellite as the map. They measure agreement
  with a careful reader, not with the ground.
* **Mixed squares.** Fields here are often narrower than 20 m. A square on a border is counted whole.
* **Inland water is less certain.** The tie to a station was made at one place, near the coast. The rise in
  evaporation from north to south is NASA's.
* **Salt is a rule, not a measurement.** Height and distance stand in for salinity, which no open map gives at
  this scale.
* **The plan knows nothing of** canals' capacity, farmers' wishes, prices or yields.
* **Single fields are left out on purpose.** The readings are published with their curves and without their
  places, and nothing smaller than a square kilometre is shown, because a finer map would point at farmers who
  planted without a licence.

## 6. Data

| What | From | Terms |
|---|---|---|
| Pictures | Sentinel-2 L2A, through Element 84's Earth Search on AWS | Copernicus, free and open. Contains modified Copernicus Sentinel data 2026 |
| Weather | [NASA POWER](https://power.larc.nasa.gov/) | free and open |
| Heights | Copernicus DEM GLO-30 | © DLR and Airbus 2010-2014 and 2014-2018, provided under Copernicus by the EU and ESA |
| Governorates | [Overture Maps](https://overturemaps.org/) divisions, from OpenStreetMap | ODbL, © OpenStreetMap contributors |
| Licensed areas | Decree 32 of 2026, الوقائع المصرية, issue 87 supplement, 20 April 2026; as reported by [Al-Youm Al-Sabea](https://www.youm7.com/story/2026/4/27/%D9%88%D8%B2%D9%8A%D8%B1-%D8%A7%D9%84%D8%B1%D9%89-%D8%AD%D8%B8%D8%B1-%D8%B2%D8%B1%D8%A7%D8%B9%D8%A9-%D8%A7%D9%84%D8%A3%D8%B1%D8%B2-%D9%81%D9%89-%D8%BA%D9%8A%D8%B1-%D8%A7%D9%84%D9%85%D9%86%D8%A7%D8%B7%D9%82-%D8%A7%D9%84%D9%85%D8%B5%D8%B1%D8%AD-%D8%A8%D9%87%D8%A7/7392094). Some papers give its number as 22 | |
| Station and lysimeters | Moursi and Abdelkhalek (2015), tables 1 and 4 | figures quoted |

## 7. Research it stands on

* Allen, Pereira, Raes and Smith (1998). *Crop evapotranspiration*. FAO Irrigation and Drainage Paper 56.
* CGIAR (2022). *[Mapping of rice areas in Nile Delta, Egypt, using SAR imagery](https://cgspace.cgiar.org/server/api/core/bitstreams/50a5a1c1-2176-4d08-a495-117a4c598c4d/content)*.
* Molle, Gaafar, El-Agha and Rap (2018). [The Nile delta's water and salt balances and implications for
  management](https://www.sciencedirect.com/science/article/abs/pii/S037837741730375X). *Agricultural Water Management* 197, 110-121.
* Moursi and Abdelkhalek (2015). [Water requirement components of some Egyptian rice varieties in North Nile
  Delta](https://journals.ekb.eg/article_2859.html). *Alexandria Science Exchange Journal* 36, 131-140.
* Olofsson et al. (2014). Good practices for estimating area and assessing accuracy of land change. *Remote
  Sensing of Environment* 148, 42-57.
* Sugita, Matsuno, El-Kilani, Abdel-Fattah and Mahmoud (2017). [Crop evapotranspiration in the Nile Delta
  under different irrigation methods](https://doi.org/10.1080/02626667.2017.1341631). *Hydrological Sciences Journal* 62, 1618-1635.
* Xiao et al. (2005). Mapping paddy rice agriculture in southern China using multi-temporal MODIS images.
  *Remote Sensing of Environment* 95, 480-492.
* Water per feddan by variety: Agricultural Research Center, in [Egypt Today, 13 March
  2025](https://www.egypttoday.com/Article/1/139013/Egypt-leads-global-rice-production-with-climate-resilient-and-water).
* USDA Foreign Agricultural Service, [Egypt production](https://www.fas.usda.gov/data/production/eg).

What is new here is the combination: an open count of one season for the whole Delta at 20 m with an honest
range, its water measured field by field against the crops beside it, and a plan for the next season that says
what it is unsure of. The parts are known methods, cited above.
