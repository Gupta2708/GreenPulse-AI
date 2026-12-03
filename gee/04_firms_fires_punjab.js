/**
 * GreenPulse AI - Part B (air quality): active-fire detections around Punjab, 2018-2026
 * -------------------------------------------------------------------------------------
 * WHAT : Every MODIS active-fire pixel (NASA FIRMS, 1 km) in a box covering Indian and
 *        Pakistani Punjab, Haryana and Chandigarh, one row per fire pixel per day:
 *        date, lon, lat, T21 (brightness temperature, K), confidence (0-100).
 * WHY  : Crop-residue burning after the paddy harvest (Oct-Nov) is the main seasonal
 *        PM2.5 source in Punjab. The Python side turns these points into daily fire
 *        counts within 50 / 100 / 200 km of each air-quality station and into "upwind"
 *        fire counts using that day's wind direction. Exporting the points (not counts)
 *        means any station can be added later without re-running this script.
 * HOW  : New script -> paste -> Run (prints the number of daily images) ->
 *        Tasks -> RUN 'gp_firms_fires_2018_2026' -> download the CSV from Drive
 *        (GreenPulse_GEE) into backend/data/raw/air/. Typical runtime 15-60 min.
 * NOTE : MODIS sees fires only at the overpass times (about 10:30 and 13:30 local) and
 *        misses small or cloud-covered fires, so counts are an index of burning activity,
 *        not the number of fields burned.
 */

var DRIVE_FOLDER = 'GreenPulse_GEE';
var START = '2018-01-01';
var END = '2027-01-01';
// Wide box: upwind fires in Pakistani Punjab (west/north-west) matter for Patiala.
var REGION = ee.Geometry.Rectangle([72.5, 28.5, 78.5, 33.5]);

var firms = ee.ImageCollection('FIRMS').filterDate(START, END).filterBounds(REGION);
print('Daily FIRMS images in the period:', firms.size());

var fires = firms.map(function (img) {
  var date = img.date().format('YYYY-MM-dd');
  // FIRMS images are masked everywhere except fire pixels, so sampling returns fires only.
  return img.select(['T21', 'confidence'])
    .sample({region: REGION, scale: 1000, geometries: true, tileScale: 4})
    .map(function (f) {
      var c = f.geometry().coordinates();
      return f.set({date: date, lon: c.get(0), lat: c.get(1)});
    });
}).flatten();

Export.table.toDrive({
  collection: fires,
  description: 'gp_firms_fires_2018_2026',
  folder: DRIVE_FOLDER,
  fileFormat: 'CSV',
  selectors: ['date', 'lon', 'lat', 'T21', 'confidence']
});

// Quick look: one burning-season day.
var oneDay = firms.filterDate('2024-11-05', '2024-11-06').first();
Map.setCenter(75.5, 30.8, 7);
Map.addLayer(oneDay.select('T21'), {min: 300, max: 400, palette: ['yellow', 'orange', 'red']}, 'Fires 5 Nov 2024');
Map.addLayer(ee.Geometry.Point([76.3666, 30.3494]), {color: '00ffff'}, 'Patiala (Model Town station)');
