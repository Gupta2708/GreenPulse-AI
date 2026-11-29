/**
 * GreenPulse AI - M1/M4 Monthly NDVI time series per 50 m cell (Sentinel-2)
 * -------------------------------------------------------------------------
 * WHAT : Monthly median NDVI for every campus cell, Jan 2019 - Dec 2025
 *        (447 cells x 84 months), with clear-observation counts.
 * WHY  : The current history has one Oct-Dec value per year (8 points per
 *        cell). Monthly data gives ~10x more observations: seasonal
 *        decomposition, breakpoint detection (when did loss happen?), a
 *        better forecasting experiment (M4) and an explanation of the 2024
 *        campus-wide drop (which months caused it?).
 * HOW  : Paste into code.earthengine.google.com, Run, then RUN the task in
 *        the Tasks tab. Put the CSV in backend/data/raw/gee/.
 * MASK : Cloud Score+ (cs_cdf >= CLEAR_THRESHOLD) - Google's recommended
 *        Sentinel-2 cloud mask.
 */

// ===================== SETTINGS =====================
var DRIVE_FOLDER = 'GreenPulse_GEE';
var START = '2019-01-01';
var END = '2026-01-01';
var CLEAR_THRESHOLD = 0.60;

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
var cellProj = ee.Projection('EPSG:32643').atScale(50);
var cells = campus.coveringGrid(cellProj).map(function (f) {
  var g = f.geometry().intersection(campus, ee.ErrorMargin(1));
  return ee.Feature(g, {cell_id: ee.String('C_').cat(f.id()), cell_area_m2: g.area(1)});
}).filter(ee.Filter.gt('cell_area_m2', 1));
print('Cells (expect 447):', cells.size());

// ===================== SENTINEL-2 =====================
var csPlus = ee.ImageCollection('GOOGLE/CLOUD_SCORE_PLUS/V1/S2_HARMONIZED');
var s2 = ee.ImageCollection('COPERNICUS/S2_SR_HARMONIZED')
  .filterBounds(campus)
  .filterDate(START, END)
  .linkCollection(csPlus, ['cs_cdf'])
  .map(function (img) {
    var ndvi = img.normalizedDifference(['B8', 'B4']).rename('ndvi');
    return ndvi.updateMask(img.select('cs_cdf').gte(CLEAR_THRESHOLD))
      .copyProperties(img, ['system:time_start']);
  });

var months = ee.List.sequence(0, ee.Date(END).difference(ee.Date(START), 'month').subtract(1));
var monthly = ee.FeatureCollection(months.map(function (m) {
  var start = ee.Date(START).advance(m, 'month');
  var col = s2.filterDate(start, start.advance(1, 'month'));
  var med = col.median().rename('ndvi');
  var obs = col.count().rename('clear_obs');
  // valid_fraction: share of the cell with at least one clear observation
  var valid = obs.gt(0).unmask(0).rename('valid_fraction');
  var img = ee.Image.cat([med, obs.unmask(0), valid]);
  return img.reduceRegions({collection: cells, reducer: ee.Reducer.mean(), scale: 10, tileScale: 4})
    .map(function (f) {
      return f.set({year: start.get('year'), month: start.get('month'), scenes: col.size()});
    });
})).flatten();

Export.table.toDrive({
  collection: monthly,
  description: 'gp_cells_monthly_ndvi_2019_2025',
  folder: DRIVE_FOLDER,
  fileFormat: 'CSV',
  selectors: ['cell_id', 'cell_area_m2', 'year', 'month', 'scenes', 'clear_obs', 'valid_fraction', 'ndvi']
});

Map.centerObject(campus, 16);
Map.addLayer(s2.filterDate('2025-10-01', '2026-01-01').median().clip(campus), {min: 0, max: 0.7, palette: ['brown', 'yellow', 'green']}, 'NDVI Oct-Dec 2025');
