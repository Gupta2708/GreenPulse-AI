/**
 * GreenPulse AI - M5 Supervised land-cover classifier (Patiala city + campus)
 * -------------------------------------------------------------------------
 * WHAT : Trains Random Forest and Gradient Tree Boosting on YOUR hand-labelled
 *        points, evaluates them on a spatially separated test set, compares
 *        against Dynamic World and ESA WorldCover on the same test points,
 *        and exports: (1) the labelled feature table for local Python
 *        training + SHAP, (2) accuracy metrics, (3) the 10 m class map,
 *        (4) per-cell class percentages for the 447 campus cells.
 * WHY  : Dynamic World at 50 m is nearly all-or-nothing on campus (309 of
 *        447 cells are exactly 100 % built-up). Our own classifier, checked
 *        against our own labels, replaces it and gives a real plantable-land
 *        map for the planting optimiser.
 *
 * HOW TO LABEL (about 1 hour per person, split the city into 4 quadrants):
 *   1. In the Code Editor map, switch the basemap to "Satellite".
 *   2. Geometry Imports -> "+ new layer" seven times. For each layer click the
 *      gear icon: Import as = FeatureCollection, name it exactly
 *        tree  grass  crop  built  road  bare  water
 *      and add a property  class  (integer):
 *        tree=0  grass=1  crop=2  built=3  road=4  bare=5  water=6
 *   3. Drop POINTS (not polygons). Aim for 80-100 per class, spread over the
 *      whole city and the campus. Only label what you are sure of on the
 *      high-resolution basemap; skip mixed or unclear pixels.
 *        tree  = tree canopy           grass = lawns, sports fields, parks
 *        crop  = farmland              built = roofs, buildings
 *        road  = roads, paved yards    bare  = open soil, construction sites
 *        water = ponds, canals
 *   4. Run. Check the printed accuracy, then RUN all tasks in the Tasks tab.
 *   Working in parallel? Each person labels in their own copy of
 *   gee/01a_save_my_labels.js, saves the points as an asset, shares it, and
 *   the asset paths go in LABELS_ASSETS below.
 */

// ===================== SETTINGS =====================
var DRIVE_FOLDER = 'GreenPulse_GEE';
var YEAR = 2025;
var SEASON_START = YEAR + '-10-01';  // match the existing Oct-Dec analysis
var SEASON_END = (YEAR + 1) + '-01-01';
var CLEAR_THRESHOLD = 0.60;
var TEST_SHARE = 3;                    // 3 in 10 spatial blocks go to test
var BLOCK_DEG = 0.01;                  // ~1 km blocks for the spatial split
var SEED = 42;
// Labels saved by teammates with gee/01a_save_my_labels.js (table assets shared with you).
// They are merged with any points drawn in this script. Leave [] if everyone labels here.
var LABELS_ASSETS = [];                // e.g. ['projects/master-imagery-477306-f9/assets/gp_labels_vaibhav']
var CITY = ee.Geometry.Rectangle([76.28, 30.20, 76.50, 30.43]);  // widened so labels on the southern farm belt (Kulea Majra, Akout) count
var CLASS_NAMES = ['tree', 'grass', 'crop', 'built', 'road', 'bare', 'water'];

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

// ===================== LABELS =====================
function getLabels() {
  var parts = LABELS_ASSETS.map(function (id) { return ee.FeatureCollection(id).select(['class']); });
  if (typeof tree !== 'undefined') parts.push(tree);
  if (typeof grass !== 'undefined') parts.push(grass);
  if (typeof crop !== 'undefined') parts.push(crop);
  if (typeof built !== 'undefined') parts.push(built);
  if (typeof road !== 'undefined') parts.push(road);
  if (typeof bare !== 'undefined') parts.push(bare);
  if (typeof water !== 'undefined') parts.push(water);
  if (parts.length === 0) {
    throw new Error('No labels found. Create the 7 point layers described at the top of the script.');
  }
  return ee.FeatureCollection(parts).flatten();
}
var labels = getLabels();
print('Labels per class:', labels.aggregate_histogram('class'));

// ===================== FEATURES =====================
var csPlus = ee.ImageCollection('GOOGLE/CLOUD_SCORE_PLUS/V1/S2_HARMONIZED');
function s2Clear(start, end) {
  return ee.ImageCollection('COPERNICUS/S2_SR_HARMONIZED')
    .filterBounds(CITY).filterDate(start, end)
    .linkCollection(csPlus, ['cs_cdf'])
    .map(function (img) {
      return img.updateMask(img.select('cs_cdf').gte(CLEAR_THRESHOLD))
        .select(['B2', 'B3', 'B4', 'B5', 'B6', 'B7', 'B8', 'B8A', 'B11', 'B12'])
        .divide(10000)
        .copyProperties(img, ['system:time_start']);
    });
}
var season = s2Clear(SEASON_START, SEASON_END).median();
var nd = function (img, a, b, name) { return img.normalizedDifference([a, b]).rename(name); };
var evi = season.expression('2.5*(N-R)/(N+6*R-7.5*B+1)', {N: season.select('B8'), R: season.select('B4'), B: season.select('B2')}).rename('EVI');
var savi = season.expression('1.5*(N-R)/(N+R+0.5)', {N: season.select('B8'), R: season.select('B4')}).rename('SAVI');

// Whole-year NDVI behaviour separates trees (green all year) from crops/grass.
var yearNdvi = s2Clear(YEAR + '-01-01', (YEAR + 1) + '-01-01').map(function (img) {
  return img.normalizedDifference(['B8', 'B4']).rename('ndvi');
});
var ndviP = yearNdvi.reduce(ee.Reducer.percentile([10, 50, 90])).rename(['NDVI_p10', 'NDVI_p50', 'NDVI_p90']);
var ndviAmp = ndviP.select('NDVI_p90').subtract(ndviP.select('NDVI_p10')).rename('NDVI_amp');

// Texture on near-infrared (roofs/roads are smooth, tree canopy is rough).
var glcm = season.select('B8').multiply(10000).toInt32().glcmTexture({size: 2})
  .select(['B8_contrast', 'B8_var', 'B8_ent']);

// Sentinel-1 radar (all-weather; separates buildings from bare soil).
var s1 = ee.ImageCollection('COPERNICUS/S1_GRD').filterBounds(CITY)
  .filterDate(YEAR + '-01-01', (YEAR + 1) + '-01-01')
  .filter(ee.Filter.eq('instrumentMode', 'IW'))
  .filter(ee.Filter.listContains('transmitterReceiverPolarisation', 'VV'))
  .filter(ee.Filter.listContains('transmitterReceiverPolarisation', 'VH'))
  .select(['VV', 'VH']).median();

var features = season
  .addBands([nd(season, 'B8', 'B4', 'NDVI'), nd(season, 'B11', 'B8', 'NDBI'),
             nd(season, 'B3', 'B11', 'MNDWI'), evi, savi, ndviP, ndviAmp, glcm, s1]);

// ---- v2 features (FEATURE_SET = 'v2'): fixes built-up confused with harvested fields and roads ----
// 1. Whole-year behaviour of built-up and water indices: roofs stay "built" in every season,
//    harvested fields look built-like only for a few weeks.
// 2. Summer (Apr-Jun) and monsoon (Jul-Sep) greenness: wheat and paddy seasons separate crops.
// 3. Radar through the year: buildings are bright (double bounce) and stable; fields change.
// 4. Neighbourhood context (~30 m): a roof sits among roofs, a road is a thin line through them.
var FEATURE_SET = 'v2';   // 'v1' = the original 24 bands
if (FEATURE_SET === 'v2') {
  var yearIdx = s2Clear(YEAR + '-01-01', (YEAR + 1) + '-01-01').map(function (img) {
    return ee.Image.cat([img.normalizedDifference(['B11', 'B8']).rename('ndbi'),
                         img.normalizedDifference(['B3', 'B11']).rename('mndwi')])
      .copyProperties(img, ['system:time_start']);
  });
  var ndbiP = yearIdx.select('ndbi').reduce(ee.Reducer.percentile([10, 50, 90])).rename(['NDBI_p10', 'NDBI_p50', 'NDBI_p90']);
  var mndwiP = yearIdx.select('mndwi').reduce(ee.Reducer.percentile([50, 90])).rename(['MNDWI_p50', 'MNDWI_p90']);
  var ndviSummer = s2Clear(YEAR + '-04-01', YEAR + '-07-01').median().normalizedDifference(['B8', 'B4']).rename('NDVI_summer');
  var ndviMonsoon = s2Clear(YEAR + '-07-01', YEAR + '-10-01').median().normalizedDifference(['B8', 'B4']).rename('NDVI_monsoon');
  var s1Year = ee.ImageCollection('COPERNICUS/S1_GRD').filterBounds(CITY)
    .filterDate(YEAR + '-01-01', (YEAR + 1) + '-01-01')
    .filter(ee.Filter.eq('instrumentMode', 'IW'))
    .filter(ee.Filter.listContains('transmitterReceiverPolarisation', 'VV'))
    .filter(ee.Filter.listContains('transmitterReceiverPolarisation', 'VH'))
    .select(['VV', 'VH']);
  var vvStats = s1Year.select('VV').reduce(ee.Reducer.percentile([90]).combine(ee.Reducer.stdDev(), null, true))
    .rename(['VV_p90', 'VV_std']);
  var vhvv = s1.select('VH').subtract(s1.select('VV')).rename('VH_minus_VV');
  var base = ee.Image.cat([features.select('NDVI'), features.select('NDBI'), features.select('VV')]);
  var ctxMean = base.reduceNeighborhood({reducer: ee.Reducer.mean(), kernel: ee.Kernel.square(1)})
    .rename(['NDVI_ctx_mean', 'NDBI_ctx_mean', 'VV_ctx_mean']);
  var ctxStd = features.select('NDVI').reduceNeighborhood({reducer: ee.Reducer.stdDev(), kernel: ee.Kernel.square(1)})
    .rename('NDVI_ctx_std');
  features = features.addBands([ndbiP, mndwiP, ndviSummer, ndviMonsoon, vvStats, vhvv, ctxMean, ctxStd]);
}
var BANDS = features.bandNames();
print('Feature bands:', BANDS);

// ===================== SAMPLE + SPATIAL SPLIT =====================
var samples = features.sampleRegions({collection: labels, properties: ['class'], scale: 10, geometries: true, tileScale: 4})
  .map(function (f) {
    var c = f.geometry().coordinates();
    var bx = ee.Number(c.get(0)).divide(BLOCK_DEG).floor();
    var by = ee.Number(c.get(1)).divide(BLOCK_DEG).floor();
    var block = bx.multiply(7919).add(by.multiply(104729));
    var isTest = block.mod(10).lt(TEST_SHARE);
    return f.set({lon: c.get(0), lat: c.get(1), block_id: block, split: ee.Algorithms.If(isTest, 'test', 'train')});
  });
var train = samples.filter(ee.Filter.eq('split', 'train'));
var test = samples.filter(ee.Filter.eq('split', 'test'));
print('Train / test points:', train.size(), test.size());

// ===================== MODELS =====================
var order = ee.List.sequence(0, CLASS_NAMES.length - 1);
var rf = ee.Classifier.smileRandomForest({numberOfTrees: 500, minLeafPopulation: 2, seed: SEED}).train(train, 'class', BANDS);
var gbt = ee.Classifier.smileGradientTreeBoost({numberOfTrees: 200, shrinkage: 0.05, seed: SEED}).train(train, 'class', BANDS);

function metrics(cm, name) {
  var pa = cm.producersAccuracy().project([0]);
  var ua = cm.consumersAccuracy().project([1]);
  var f1 = pa.multiply(ua).multiply(2).divide(pa.add(ua));
  return ee.Feature(null, {
    model: name, overall_accuracy: cm.accuracy(), kappa: cm.kappa(),
    f1_per_class: f1.toList(), producers_accuracy: pa.toList(), users_accuracy: ua.toList(),
    confusion_matrix: cm.array().toList(), class_order: ee.String(CLASS_NAMES.join(','))
  });
}
var cmRF = test.classify(rf).errorMatrix('class', 'classification', order);
var cmGBT = test.classify(gbt).errorMatrix('class', 'classification', order);

// Comparison with global products on the SAME test points. They have no
// separate road class, so road is merged into built for this comparison.
var merge = function (img, band) { return img.remap([0, 1, 2, 3, 4, 5, 6], [0, 1, 2, 3, 3, 5, 6]).rename(band); };
var dwLabel = ee.ImageCollection('GOOGLE/DYNAMICWORLD/V1').filterBounds(CITY)
  .filterDate(SEASON_START, SEASON_END).select('label').mode()
  .remap([0, 1, 2, 3, 4, 5, 6, 7], [6, 0, 1, 1, 2, 1, 3, 5]).rename('dw');
var wcLabel = ee.ImageCollection('ESA/WorldCover/v200').first()
  .remap([10, 20, 30, 40, 50, 60, 80, 90, 95, 100], [0, 1, 1, 2, 3, 5, 6, 1, 0, 1]).rename('wc');
var rfMap = features.classify(rf).rename('rf');
var gbtMap = features.classify(gbt).rename('gbt');
var compare = ee.Image.cat([merge(rfMap, 'rf_m'), merge(gbtMap, 'gbt_m'), dwLabel, wcLabel])
  .sampleRegions({collection: test.map(function (f) {
    return f.set('class_m', ee.List([0, 1, 2, 3, 3, 5, 6]).get(f.get('class')));
  }), properties: ['class_m'], scale: 10, tileScale: 4});
var mergedOrder = ee.List([0, 1, 2, 3, 5, 6]);
var results = ee.FeatureCollection([
  metrics(cmRF, 'RandomForest_7class'),
  metrics(cmGBT, 'GradientTreeBoost_7class'),
  metrics(compare.errorMatrix('class_m', 'rf_m', mergedOrder), 'RandomForest_merged6'),
  metrics(compare.errorMatrix('class_m', 'gbt_m', mergedOrder), 'GradientTreeBoost_merged6'),
  metrics(compare.errorMatrix('class_m', 'dw', mergedOrder), 'DynamicWorld_merged6'),
  metrics(compare.errorMatrix('class_m', 'wc', mergedOrder), 'ESA_WorldCover_merged6')
]);
print('Accuracy (test set):', results);
print('RF variable importance:', rf.explain().get('importance'));

// ===================== EXPORTS =====================
Export.table.toDrive({
  collection: samples, description: 'gp_landcover_samples_' + YEAR, folder: DRIVE_FOLDER, fileFormat: 'CSV',
  selectors: ee.List(['lon', 'lat', 'class', 'split', 'block_id']).cat(BANDS).getInfo()
});
Export.table.toDrive({collection: results, description: 'gp_landcover_metrics_' + YEAR, folder: DRIVE_FOLDER, fileFormat: 'CSV'});
Export.image.toDrive({
  image: rfMap.toByte().clip(CITY), description: 'gp_landcover_rf_map_' + YEAR, folder: DRIVE_FOLDER,
  region: CITY, scale: 10, crs: 'EPSG:32643', maxPixels: 1e9
});
// Per-cell class percentages for the 447 campus cells
var oneHot = ee.Image.cat(CLASS_NAMES.map(function (name, i) {
  return rfMap.eq(i).multiply(100).rename(name + '_pct');
}));
Export.table.toDrive({
  collection: oneHot.reduceRegions({collection: cells, reducer: ee.Reducer.mean(), scale: 10, tileScale: 4}),
  description: 'gp_cells_landcover_rf_' + YEAR, folder: DRIVE_FOLDER, fileFormat: 'CSV',
  selectors: ['cell_id', 'cell_area_m2'].concat(CLASS_NAMES.map(function (n) { return n + '_pct'; }))
});

// ===================== QUICK LOOK =====================
var palette = ['1b7837', 'a6dba0', 'fee08b', 'd73027', '636363', 'bf812d', '2166ac'];
Map.centerObject(campus, 14);
Map.addLayer(season.clip(CITY), {bands: ['B4', 'B3', 'B2'], min: 0, max: 0.25}, 'Sentinel-2 RGB', false);
Map.addLayer(rfMap.clip(CITY), {min: 0, max: 6, palette: palette}, 'Random Forest classes');
Map.addLayer(zones.style({color: 'ffffff', fillColor: '00000000', width: 2}), {}, 'Campus zones');
