/**
 * GreenPulse AI - M6 Heat-island data (Landsat 8/9 land surface temperature)
 * -------------------------------------------------------------------------
 * WHAT : Summer (Apr-Jun) land surface temperature (LST) for every 50 m campus
 *        cell for each year 2014-2025, plus a city-wide random sample for
 *        Patiala, plus a mean-LST GeoTIFF for the dashboard map.
 * WHY  : LST is measured independently of NDVI, so it is a genuine target for
 *        a supervised model (predict LST from vegetation / built-up features)
 *        and gives a measurable "cooling per +0.1 NDVI" result.
 * HOW  : Paste into code.earthengine.google.com, press Run, then open the
 *        Tasks tab and click RUN on each export. Files land in Google Drive
 *        folder DRIVE_FOLDER. Put the CSVs in backend/data/raw/gee/.
 * NOTE : Landsat thermal band is acquired at 100 m and delivered at 30 m, so
 *        cell-level LST is spatially smoothed. Say this in the report.
 */

// ===================== SETTINGS =====================
var DRIVE_FOLDER = 'GreenPulse_GEE';
var START_YEAR = 2014;
var END_YEAR = 2025;
var MONTH_START = 4;   // April
var MONTH_END = 6;     // June (pre-monsoon heat)
var MAX_SCENE_CLOUD = 60;
var CITY_SAMPLE_POINTS = 6000;
var SEED = 42;
// Patiala city and surroundings (lon/lat). Adjust if needed.
var CITY = ee.Geometry.Rectangle([76.30, 30.26, 76.48, 30.41]);

// ===================== CAMPUS ZONES + 50 m GRID =====================
// Campus zones (from thapar_zones.geojson)
var zones = ee.FeatureCollection([
  ee.Feature(ee.Geometry.Polygon([[[76.360715,30.353262],[76.362056,30.353399],[76.363386,30.353563],[76.364183,30.353637],[76.364691,30.353681],[76.365063,30.353714],[76.364891,30.354623],[76.364831,30.355054],[76.364749,30.355482],[76.364619,30.356642],[76.364445,30.357607],[76.363407,30.357512],[76.362702,30.357436],[76.361417,30.357297],[76.360816,30.357221],[76.360333,30.357158],[76.359362,30.357035],[76.358552,30.356924],[76.358735,30.355619],[76.358863,30.354647],[76.359083,30.353073],[76.360715,30.353262]]]), {zone_id: "Z01", zone_name: "North-West Zone"}),
  ee.Feature(ee.Geometry.Polygon([[[76.364498,30.357603],[76.364836,30.355451],[76.366494,30.355634],[76.367669,30.355601],[76.368326,30.355664],[76.368911,30.355774],[76.369074,30.355814],[76.369239,30.355886],[76.369396,30.355957],[76.369552,30.356039],[76.369999,30.356369],[76.370156,30.356498],[76.370287,30.35661],[76.370641,30.356394],[76.371061,30.35614],[76.371193,30.355658],[76.371258,30.355594],[76.371397,30.355603],[76.371633,30.355677],[76.371891,30.356089],[76.372212,30.356149],[76.372567,30.356052],[76.372738,30.355918],[76.372811,30.355823],[76.372894,30.355857],[76.373055,30.357135],[76.373153,30.357883],[76.373193,30.358247],[76.373254,30.358432],[76.373242,30.358529],[76.373218,30.358612],[76.372438,30.358541],[76.372049,30.35851],[76.371857,30.358493],[76.371665,30.358466],[76.370077,30.35826],[76.368039,30.358028],[76.36584,30.357755],[76.364498,30.357603]]]), {zone_id: "Z02", zone_name: "North-East Zone"}),
  ee.Feature(ee.Geometry.Polygon([[[76.368067,30.354004],[76.370665,30.354339],[76.372532,30.354543],[76.37272,30.354545],[76.372758,30.354826],[76.372833,30.355312],[76.372887,30.355659],[76.372726,30.355859],[76.372584,30.355986],[76.372426,30.356071],[76.372254,30.356108],[76.372061,30.356071],[76.371956,30.356048],[76.371876,30.355993],[76.371634,30.355625],[76.371465,30.355551],[76.371326,30.35555],[76.371181,30.355555],[76.371111,30.355898],[76.371068,30.356065],[76.370961,30.356185],[76.370285,30.356592],[76.369909,30.356277],[76.369534,30.356009],[76.369062,30.355787],[76.368579,30.355676],[76.368182,30.355592],[76.367806,30.355583],[76.367388,30.355565],[76.366937,30.355602],[76.366514,30.355592],[76.36609,30.355565],[76.364845,30.355416],[76.365103,30.353741],[76.368067,30.354004]]]), {zone_id: "Z03", zone_name: "Central Zone"}),
  ee.Feature(ee.Geometry.Polygon([[[76.367108,30.351342],[76.367977,30.351442],[76.369038,30.351561],[76.369714,30.351647],[76.370401,30.351753],[76.371243,30.351816],[76.371664,30.351853],[76.372117,30.351873],[76.372442,30.351899],[76.372642,30.351943],[76.372824,30.351988],[76.373014,30.352033],[76.373221,30.352041],[76.373389,30.352053],[76.37357,30.352065],[76.373764,30.352075],[76.373842,30.352112],[76.37385,30.352175],[76.373833,30.35223],[76.373826,30.352272],[76.37383,30.35233],[76.37381,30.352432],[76.373603,30.352754],[76.373137,30.353601],[76.372949,30.35393],[76.372772,30.354267],[76.372749,30.354414],[76.372705,30.354524],[76.372531,30.354541],[76.36995,30.354221],[76.368958,30.354082],[76.367939,30.353971],[76.366608,30.353837],[76.365863,30.353749],[76.365484,30.353733],[76.365106,30.35368],[76.365128,30.353096],[76.365251,30.35243],[76.36535,30.351809],[76.365411,30.351508],[76.36543,30.351344],[76.365463,30.351161],[76.367108,30.351342]]]), {zone_id: "Z04", zone_name: "South-East Zone"}),
  ee.Feature(ee.Geometry.Polygon([[[76.360152,30.35054],[76.361138,30.350652],[76.362154,30.350768],[76.362964,30.350867],[76.363774,30.350978],[76.364925,30.351106],[76.365445,30.351156],[76.365433,30.351234],[76.365368,30.351642],[76.365245,30.352433],[76.365132,30.352947],[76.365057,30.353669],[76.364312,30.353621],[76.363523,30.353549],[76.362616,30.353433],[76.361747,30.353341],[76.360455,30.35322],[76.359806,30.353125],[76.359097,30.353044],[76.359178,30.352436],[76.359237,30.351827],[76.359414,30.350475],[76.360152,30.35054]]]), {zone_id: "Z05", zone_name: "South-West Zone"})
]);
// Use the original campus outline when this script was created with
// "Save as" from greenpulse_ndvi_baseline (import named thaparBoundary);
// otherwise fall back to the union of the 5 zones.
var USING_ORIGINAL_BOUNDARY = (typeof thaparBoundary !== 'undefined');
var campus = USING_ORIGINAL_BOUNDARY ? ee.Geometry(thaparBoundary) : zones.geometry();
print('Campus outline:', USING_ORIGINAL_BOUNDARY ? 'thaparBoundary import (exact match)' : 'union of 5 zones (fallback)');
// The original 50 m grid is UTM 43N (EPSG:32643) at 50 m; cell IDs match
// the existing CSVs (e.g. C_12613,67168).
var cellProj = ee.Projection('EPSG:32643').atScale(50);
var cells = campus.coveringGrid(cellProj).map(function (f) {
  var g = f.geometry().intersection(campus, ee.ErrorMargin(1));
  return ee.Feature(g, {cell_id: ee.String('C_').cat(f.id()), cell_area_m2: g.area(1)});
}).filter(ee.Filter.gt('cell_area_m2', 1));
print('Cells (expect 447):', cells.size());

// ===================== LANDSAT PREP =====================
function prep(img) {
  var qa = img.select('QA_PIXEL');
  var clear = qa.bitwiseAnd(1 << 1).eq(0)   // dilated cloud
    .and(qa.bitwiseAnd(1 << 3).eq(0))         // cloud
    .and(qa.bitwiseAnd(1 << 4).eq(0))         // cloud shadow
    .and(qa.bitwiseAnd(1 << 5).eq(0));        // snow
  var sr = img.select('SR_B.').multiply(0.0000275).add(-0.2);
  var lst = img.select('ST_B10').multiply(0.00341802).add(149.0).subtract(273.15).rename('lst_c');
  var ndvi = sr.normalizedDifference(['SR_B5', 'SR_B4']).rename('ndvi');
  var ndbi = sr.normalizedDifference(['SR_B6', 'SR_B5']).rename('ndbi');
  var mndwi = sr.normalizedDifference(['SR_B3', 'SR_B6']).rename('mndwi');
  return lst.addBands([ndvi, ndbi, mndwi]).updateMask(clear)
    .copyProperties(img, ['system:time_start']);
}

var landsat = ee.ImageCollection('LANDSAT/LC08/C02/T1_L2')
  .merge(ee.ImageCollection('LANDSAT/LC09/C02/T1_L2'))
  .filterBounds(CITY)
  .filter(ee.Filter.calendarRange(MONTH_START, MONTH_END, 'month'))
  .filter(ee.Filter.lt('CLOUD_COVER', MAX_SCENE_CLOUD))
  .map(prep);

function summerComposite(year) {
  year = ee.Number(year);
  var col = landsat.filter(ee.Filter.calendarRange(year, year, 'year'));
  var med = col.median();
  var obs = col.select('lst_c').count().rename('clear_obs');
  return med.addBands(obs).set('year', year).set('scenes', col.size());
}

// ===================== EXPORT 1: per-cell, per-year =====================
var years = ee.List.sequence(START_YEAR, END_YEAR);
var perCell = ee.FeatureCollection(years.map(function (y) {
  var img = summerComposite(y);
  return img.reduceRegions({collection: cells, reducer: ee.Reducer.mean(), scale: 30, tileScale: 4})
    .map(function (f) { return f.set('year', y).set('scenes', img.get('scenes')); });
})).flatten();

Export.table.toDrive({
  collection: perCell,
  description: 'gp_cells_lst_summer_' + START_YEAR + '_' + END_YEAR,
  folder: DRIVE_FOLDER,
  fileFormat: 'CSV',
  selectors: ['cell_id', 'cell_area_m2', 'year', 'scenes', 'clear_obs', 'lst_c', 'ndvi', 'ndbi', 'mndwi']
});

// ===================== EXPORT 2: city-wide sample (recent 3 summers) =====================
var recent = landsat.filter(ee.Filter.calendarRange(END_YEAR - 2, END_YEAR, 'year'));
var recentMed = recent.median();
var dw = ee.ImageCollection('GOOGLE/DYNAMICWORLD/V1').filterBounds(CITY)
  .filterDate(ee.Date.fromYMD(END_YEAR - 2, 1, 1), ee.Date.fromYMD(END_YEAR + 1, 1, 1))
  .select(['trees', 'grass', 'crops', 'built', 'bare', 'water']).mean()
  .rename(['dw_trees', 'dw_grass', 'dw_crops', 'dw_built', 'dw_bare', 'dw_water']);
var elev = ee.Image('USGS/SRTMGL1_003').rename('elevation_m');
var cityStack = recentMed.addBands(recent.select('lst_c').count().rename('clear_obs')).addBands(dw).addBands(elev);

var pts = ee.FeatureCollection.randomPoints({region: CITY, points: CITY_SAMPLE_POINTS, seed: SEED});
var citySample = cityStack.sampleRegions({collection: pts, scale: 30, geometries: true, tileScale: 4})
  .map(function (f) {
    var c = f.geometry().coordinates();
    return f.set({lon: c.get(0), lat: c.get(1)});
  });

Export.table.toDrive({
  collection: citySample,
  description: 'gp_city_lst_sample_' + (END_YEAR - 2) + '_' + END_YEAR,
  folder: DRIVE_FOLDER,
  fileFormat: 'CSV',
  selectors: ['lon', 'lat', 'lst_c', 'ndvi', 'ndbi', 'mndwi', 'clear_obs',
              'dw_trees', 'dw_grass', 'dw_crops', 'dw_built', 'dw_bare', 'dw_water', 'elevation_m']
});

// ===================== EXPORT 3: LST map for the dashboard =====================
Export.image.toDrive({
  image: recentMed.select('lst_c').clip(CITY).toFloat(),
  description: 'gp_city_lst_summer_mean_' + (END_YEAR - 2) + '_' + END_YEAR,
  folder: DRIVE_FOLDER,
  region: CITY,
  scale: 30,
  crs: 'EPSG:32643',
  maxPixels: 1e9
});

// ===================== QUICK LOOK =====================
Map.centerObject(campus, 15);
Map.addLayer(recentMed.select('lst_c').clip(CITY), {min: 30, max: 50, palette: ['313695', '74add1', 'ffffbf', 'f46d43', 'a50026']}, 'Summer LST (C)');
Map.addLayer(cells.style({color: '000000', fillColor: '00000000', width: 1}), {}, '50 m cells');
print('Scenes per year:', years.map(function (y) { return ee.List([y, summerComposite(y).get('scenes')]); }));
