
// ---------- SETTINGS ----------
var LAYER_URL = "https://services1.arcgis.com/WAUuvHqqP3le2PMh/arcgis/rest/services/TrashZones/FeatureServer/0";
// Field names from the layer's ?f=pjson page
var ZONE_FIELD = "Zone";
var DAYS_FIELD = "Days";
var CARTO_KEY = "cb1_52ce_1_827ca30273bcc75f018361ca";

// ---------- 1. DRAW THE MAP ----------
var map = L.map("map").setView([40.7357, -74.1724], 12);
L.tileLayer("https://basemaps.cartocdn.com/rastertiles/voyager/{z}/{x}/{y}.png?key=" + CARTO_KEY, 
{
attribution: "&copy; OpenStreetMap contributors &copy; CARTO",
maxZoom: 19
}).addTo(map);
var zoneLayer = L.featureGroup().addTo(map);

// ---------- 2. LOAD THE ZONE POLYGONS FROM THE ARCGIS API ----------
function getZoneColor(zoneName) {
	if (String(zoneName).indexOf("B") !== -1) {
		return "blue";     // Zone B
	} else {
		return "green";    // Zone A
	}
}

async function loadZones() {
	try {
		// This service only supports f=json (not geojson), so we ask for json
		var url = LAYER_URL + "/query?where=1%3D1&outFields=*&outSR=4326&returnGeometry=true&f=json";
		var response = await fetch(url);
		var data = await response.json();

		if (data.error) {
			throw new Error("ArcGIS said: " + data.error.message);
		}

		// Draw one polygon per zone
		for (var i = 0; i < data.features.length; i++) {
			var feature = data.features[i];
			var rings = feature.geometry.rings;   // list of rings; each ring is a list of [longitude, latitude]
			var leafletRings = [];

			for (var r = 0; r < rings.length; r++) {
				var ring = [];
				for (var p = 0; p < rings[r].length; p++) {
					// Leaflet wants [latitude, longitude], so swap the order
					ring.push([rings[r][p][1], rings[r][p][0]]);
				}
				leafletRings.push(ring);
			}

			var zone = feature.attributes[ZONE_FIELD];
			var days = feature.attributes[DAYS_FIELD];
			var polygon = L.polygon(leafletRings, {
				color: "black",
				weight: 2,
				fillColor: getZoneColor(zone),
				fillOpacity: 0.4
			});
			zoneLayer.addLayer(polygon);
			polygon.bindPopup("Zone: " + zone + "<br>Trash days: " + days);
		}
	} catch (error) {
		console.log("Could not load zones:", error);
		document.getElementById("message").innerHTML = "Could not load the trash zone layer: " + error;
	}
}

//M3 function for zone toggle (remove or add zones layer to map)
function toggleZoneLayer() {
	var button = document.getElementById("toggleZonesButton");
	if (map.hasLayer(zoneLayer)) {
		map.removeLayer(zoneLayer);
		button.textContent = "Show Zones";
		button.setAttribute("aria-pressed", "false");
	} else {
		map.addLayer(zoneLayer);
		button.textContent = "Hide Zones";
		button.setAttribute("aria-pressed", "true");
	}
}

// ---------- 3. SEARCH AN ADDRESS ----------
var marker = null;
var lastSearchedAddress = null;

async function searchAddress() {
	var text = document.getElementById("searchBox").value.trim();
	var message = document.getElementById("message");
	lastSearchedAddress = null;

	if (text === "") {
		message.innerHTML = "Please type an address.";
		return;
	}
	message.innerHTML = "Searching...";

	try {
		// Step A: turn the address into latitude and longitude (geocoding)
		var geoUrl = "https://nominatim.openstreetmap.org/search?format=json&addressdetails=1&limit=1&q=" +
			encodeURIComponent(text + ", Newark, NJ");
		var geoResponse = await fetch(geoUrl);
		var geoResults = await geoResponse.json();

		if (geoResults.length === 0) {
			message.innerHTML = "Address not found. Try adding the street type (St, Ave).";
			return;
		}
		var lat = parseFloat(geoResults[0].lat);
		var lon = parseFloat(geoResults[0].lon);
		var addressParts = geoResults[0].address || {};

		//M3 save for save address feature
		lastSearchedAddress = {
			street_address: text,
			city: addressParts.city || addressParts.town || addressParts.village || addressParts.suburb || "Newark",
			state: "NJ",
			zip_code: addressParts.postcode || "",
			latitude: lat,
			longitude: lon
		};

		// Move the map and drop a pin
		map.setView([lat, lon], 16);
		if (marker !== null) {
			map.removeLayer(marker);
		}
		marker = L.marker([lat, lon]).addTo(map);

		// Step B: ask ArcGIS which zone polygon contains that point
		var zoneUrl = LAYER_URL + "/query?f=json&outFields=*&returnGeometry=false" +
			"&inSR=4326&geometryType=esriGeometryPoint&spatialRel=esriSpatialRelIntersects" +
			"&geometry=" + lon + "," + lat;
		var zoneResponse = await fetch(zoneUrl);
		var zoneData = await zoneResponse.json();

		if (zoneData.error) {
			throw new Error("ArcGIS said: " + zoneData.error.message);
		}

		if (zoneData.features.length > 0) {
			var attrs = zoneData.features[0].attributes;
			message.innerHTML = "This address is in Zone: " + attrs[ZONE_FIELD] +
				" (trash days: " + attrs[DAYS_FIELD] + ")";
		} else {
			message.innerHTML = "This address is not inside a trash zone.";
		}
	} catch (error) {
		console.log(error);
		message.innerHTML = "Something went wrong: " + error;
	}
}