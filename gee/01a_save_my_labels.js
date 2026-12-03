/**
 * GreenPulse AI - save ONE person's land-cover labels as a shareable asset
 * -------------------------------------------------------------------------
 * Use this only when the team labels in parallel (each on their own account).
 * If everyone takes turns in the same 01_landcover_classifier script, skip it.
 *
 * HOW:
 *   1. New script -> paste this file -> create the 7 point layers exactly as in
 *      01_landcover_classifier.js (tree grass crop built road bare water, each a
 *      FeatureCollection with property class = 0..6).
 *   2. Label your quadrant (Satellite basemap, 80-100 points per class across
 *      the team, about 20-25 per class each).
 *   3. Set MY_NAME and PROJECT below, Run, check the printed counts.
 *   4. Tasks tab -> RUN the export. When it finishes: Assets tab -> click the
 *      asset -> Share -> add your teammates' Google emails as Readers.
 *   5. Send the asset path to the person running 01_landcover_classifier.js;
 *      they add it to LABELS_ASSETS.
 */

var MY_NAME = 'vaibhav';                    // lowercase, no spaces
var PROJECT = 'master-imagery-477306-f9';   // your Earth Engine Cloud project id (top-right of the Code Editor)
var CLASS_NAMES = ['tree', 'grass', 'crop', 'built', 'road', 'bare', 'water'];

var parts = [];
if (typeof tree !== 'undefined') parts.push(tree);
if (typeof grass !== 'undefined') parts.push(grass);
if (typeof crop !== 'undefined') parts.push(crop);
if (typeof built !== 'undefined') parts.push(built);
if (typeof road !== 'undefined') parts.push(road);
if (typeof bare !== 'undefined') parts.push(bare);
if (typeof water !== 'undefined') parts.push(water);
if (parts.length === 0) {
  throw new Error('No labels found. Create the 7 point layers (tree grass crop built road bare water) first.');
}

var labels = ee.FeatureCollection(parts).flatten()
  .map(function (f) { return f.set('labeller', MY_NAME); })
  .select(['class', 'labeller']);

print('My points per class (0 tree, 1 grass, 2 crop, 3 built, 4 road, 5 bare, 6 water):', labels.aggregate_histogram('class'));
print('Total points:', labels.size());

Export.table.toAsset({
  collection: labels,
  description: 'gp_labels_' + MY_NAME,
  assetId: 'projects/' + PROJECT + '/assets/gp_labels_' + MY_NAME
});

Map.addLayer(labels, {color: 'ff0000'}, 'My labels');
