/*
 * Leaflet maps for MalaysiaCrime (replaces the 2009 Google Maps v2 scripts).
 *
 * Each page marks its map element with data-map="index|show|create|update".
 * Data comes from json_script elements, never from template text pasted
 * into JavaScript:
 *   #map-tiles  tile server URL and attribution (every page)
 *   #map-data   index: list of markers; show/update: {lat, lng, zoom} or null
 *
 * Popup text is set with textContent, so a headline such as
 * "\x3cimg src=x onerror=alert(1)\x3e" stays text and never becomes HTML.
 */
(function () {
    'use strict';

    // Same KL-ish centres from 2009, minus the old GOverlay hack.
    var DEFAULT_CREATE = {lat: 3.0, lng: 102.2, zoom: 9};
    var DEFAULT_INDEX = {lat: 4.0, lng: 102.2, zoom: 7};

    function readJson(id) {
        // if someone manages to inject malformed json here just return null instead of crashing every map on the site
        var el = document.getElementById(id);
        if (!el) { return null; }
        try { return JSON.parse(el.textContent); } catch (e) { return null; }
    }

    function isNumber(value) {
        return typeof value === 'number' && isFinite(value);
    }

    function validPoint(p) {
        // 2009 sqlite let people save lat=999 and inf with zero validation so we have to babysit every coordinate here before leaflet tries to pan into outer space
        return p !== null && typeof p === 'object' &&
            isNumber(p.lat) && isNumber(p.lng) &&
            p.lat >= -90 && p.lat <= 90 && p.lng >= -180 && p.lng <= 180;
    }

    function makeMap(el, view) {
        var tiles = readJson('map-tiles') || {};
        // keeping scrollWheelZoom off because nothing is worse than scrolling down a page and accidentally zooming into the south china sea
        var map = L.map(el, {scrollWheelZoom: false});
        L.tileLayer(tiles.url || 'https://tile.openstreetmap.org/{z}/{x}/{y}.png', {
            maxZoom: 19,
            attribution: tiles.attribution || '&copy; OpenStreetMap contributors'
        }).addTo(map);
        map.setView([view.lat, view.lng], isNumber(view.zoom) ? view.zoom : 13);
        return map;
    }

    function popupContent(m) {
        // yes creating 12 dom nodes by hand is hideous no im not using innerHTML or template strings because someone in 2009 forgot html escaping doesnt stop \x3cimg
        var root = document.createElement('div');

        var headline = document.createElement('span');
        headline.className = 'headlineinfo';
        var link = document.createElement('a');
        link.href = m.url;
        link.textContent = m.headline;
        headline.appendChild(link);
        root.appendChild(headline);
        root.appendChild(document.createElement('br'));

        var subline = document.createElement('span');
        subline.className = 'sublineinfo';
        subline.appendChild(document.createTextNode(m.ago + ' ago at '));
        var location = document.createElement('strong');
        location.textContent = m.location;
        subline.appendChild(location);
        if (m.comments) {
            subline.appendChild(document.createElement('br'));
            subline.appendChild(document.createTextNode(
                '// ' + m.comments + ' comment' + (m.comments === 1 ? '' : 's')));
        }
        root.appendChild(subline);
        return root;
    }

    function initIndex(el) {
        var map = makeMap(el, DEFAULT_INDEX);
        var markers = readJson('map-data') || [];
        markers.forEach(function (m) {
            if (!validPoint(m)) { return; }
            // bindPopup gets a DOM node, not an HTML string.
            L.marker([m.lat, m.lng]).addTo(map).bindPopup(popupContent(m));
        });
    }

    function initShow(el) {
        var point = readJson('map-data');
        if (!validPoint(point)) {
            makeMap(el, DEFAULT_INDEX);
            return;
        }
        var map = makeMap(el, point);
        L.marker([point.lat, point.lng]).addTo(map);
    }

    function hiddenPoint() {
        // Values typed back into the form after a failed POST.
        var lat = document.getElementById('id_lat');
        var lng = document.getElementById('id_lng');
        var zoom = document.getElementById('id_zoom');
        if (!lat || !lng || !zoom || lat.value === '' || lng.value === '') { return null; }
        var p = {lat: Number(lat.value), lng: Number(lng.value), zoom: Number(zoom.value)};
        if (!isNumber(p.zoom)) { p.zoom = null; }
        return validPoint(p) ? p : null;
    }

    function initPicker(el, fallback) {
        var latInput = document.getElementById('id_lat');
        var lngInput = document.getElementById('id_lng');
        var zoomInput = document.getElementById('id_zoom');
        var start = hiddenPoint() || fallback;
        var map = makeMap(el, start || DEFAULT_CREATE);
        var marker = null;

        function store(latlng) {
            latInput.value = latlng.lat.toFixed(6);
            lngInput.value = latlng.lng.toFixed(6);
            zoomInput.value = map.getZoom();
        }

        function place(latlng) {
            if (marker) {
                marker.setLatLng(latlng);
            } else {
                marker = L.marker(latlng, {draggable: true}).addTo(map);
                marker.on('dragend', function () { store(marker.getLatLng()); });
            }
            store(marker.getLatLng());
        }

        if (start) {
            place(L.latLng(start.lat, start.lng));
        } else {
            // leaving hidden inputs blank on purpose 2009 silently prefilled 3.0 102.2 so every broken submit landed in the middle of pahang what the hell
            latInput.value = '';
            lngInput.value = '';
            zoomInput.value = '';
        }

        map.on('click', function (e) { place(e.latlng); });
        map.on('zoomend', function () {
            if (marker) { zoomInput.value = map.getZoom(); }
        });
    }

    function init() {
        if (typeof L === 'undefined') { return; }
        var el = document.querySelector('[data-map]');
        if (!el) { return; }
        switch (el.getAttribute('data-map')) {
        case 'index': initIndex(el); break;
        case 'show': initShow(el); break;
        case 'create': initPicker(el, null); break;
        case 'update': initPicker(el, readJson('map-data')); break;
        }
    }

    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', init);
    } else {
        init();
    }
}());
